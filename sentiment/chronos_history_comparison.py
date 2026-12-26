"""Compare 24/48/72-hour Chronos histories on common eligible windows."""
import json
from importlib.metadata import version
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from chronos import Chronos2Pipeline

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'research/chronos_history_comparison'
MODEL = ROOT / '.cache/chronos-model'
REVISION = '29ec3766d36d6f73f0696f85560a422f50e8498c'
HORIZONS = (1, 3, 6, 24)
KEYS = ['period', 'topic', 'horizon_hours', 'origin_utc', 'target_utc']


def main():
    torch.set_num_threads(4)
    hourly = pd.read_csv(ROOT / 'research/cross_topic_fresh_dec3/hourly_series.csv')
    hourly.hour_utc = pd.to_datetime(hourly.hour_utc, utc=True)
    series = {topic: rows.set_index('hour_utc').sort_index() for topic, rows in hourly.groupby('topic')}
    base = pd.read_csv(ROOT / 'research/chronos_comparison/predictions.csv')
    for col in ['origin_utc', 'target_utc']:
        base[col] = pd.to_datetime(base[col], utc=True)
    base = base[~base.method.str.startswith('chronos2_')].copy()
    assert base.groupby(KEYS).method.nunique().eq(8).all()

    def usable_context(topic, origin, hours):
        idx = pd.date_range(origin - pd.Timedelta(hours=hours), periods=hours, freq='h')
        h = series[topic].reindex(idx)
        return bool(h.usable.eq(True).all() and h['mean'].notna().all() and h['size'].notna().all())

    # All weather comparisons use common 72-hour eligible origins; music uses
    # 48-hour eligible origins, on which both 24 and 48 hours are available.
    test_keys = base[KEYS].drop_duplicates().copy()
    test_keys['eligible'] = [usable_context(r.topic, r.origin_utc, 72 if r.topic == 'weather' else 48)
                             for r in test_keys.itertuples()]
    test_keys = test_keys[test_keys.eligible].drop(columns='eligible')
    test_base = base.merge(test_keys, on=KEYS, validate='many_to_one')
    test_targets = test_base[KEYS + ['actual']].drop_duplicates()
    assert not test_targets.duplicated(KEYS).any()

    start, end = pd.Timestamp('2026-11-15', tz='UTC'), pd.Timestamp('2026-11-29', tz='UTC')
    valrows = []
    for origin in pd.date_range(start, end - pd.Timedelta(hours=1), freq='h'):
        if not usable_context('weather', origin, 72):
            continue
        for horizon in HORIZONS:
            target = origin + pd.Timedelta(hours=horizon - 1)
            if target >= end or target not in series['weather'].index:
                continue
            obs = series['weather'].loc[target]
            if bool(obs.usable) and pd.notna(obs['mean']):
                valrows.append(dict(period='validation', topic='weather', horizon_hours=horizon,
                                    origin_utc=origin, target_utc=target, actual=float(obs['mean'])))
    targets = pd.concat([pd.DataFrame(valrows), test_targets], ignore_index=True)
    assert not targets.duplicated(KEYS).any()
    OUT.mkdir(parents=True, exist_ok=True)
    model = Chronos2Pipeline.from_pretrained(str(MODEL), device_map='cpu', local_files_only=True)
    all_predictions = []
    for hours in (24, 48, 72):
        eligible_targets = targets[(targets.topic == 'weather') | (hours <= 48)].copy()
        origins = eligible_targets[['period', 'topic', 'origin_utc']].drop_duplicates().reset_index(drop=True)
        frames = []
        for item_id, row in origins.iterrows():
            idx = pd.date_range(row.origin_utc - pd.Timedelta(hours=hours), periods=hours, freq='h')
            hist = series[row.topic].reindex(idx)
            assert usable_context(row.topic, row.origin_utc, hours)
            frames.append(pd.DataFrame({'item_id': str(item_id), 'timestamp': idx.tz_localize(None),
                                        'target': hist['mean'].to_numpy(dtype=float),
                                        'post_count': hist['size'].to_numpy(dtype=float)}))
        frame = pd.concat(frames, ignore_index=True)
        for use_count in (False, True):
            method = f'chronos_{hours}h_' + ('counts' if use_count else 'sentiment')
            print(f'Running {method}: {len(origins)} origins', flush=True)
            columns = ['item_id', 'timestamp', 'target'] + (['post_count'] if use_count else [])
            result = model.predict_df(frame[columns], prediction_length=24, quantile_levels=[0.5],
                                      context_length=hours, batch_size=16, cross_learning=False)
            result['target_utc'] = pd.to_datetime(result.timestamp, utc=True)
            result['item_id'] = result.item_id.astype(int)
            result = result.merge(origins.reset_index().rename(columns={'index':'item_id'}),
                                  on='item_id', validate='many_to_one')
            result['horizon_hours'] = ((result.target_utc - result.origin_utc).dt.total_seconds() / 3600 + 1).astype(int)
            result = result.rename(columns={'0.5':'prediction'})
            chosen = eligible_targets.merge(result[KEYS + ['prediction']], on=KEYS, how='left', validate='one_to_one')
            assert chosen.prediction.notna().all()
            chosen['method'] = method
            all_predictions.append(chosen)
    predictions = pd.concat(all_predictions + [test_base[KEYS + ['actual', 'prediction', 'method']]], ignore_index=True)
    assert not predictions.duplicated(KEYS + ['method']).any()
    results = []
    for (period, topic, horizon, method), g in predictions.groupby(['period','topic','horizon_hours','method']):
        err = g.prediction - g.actual
        results.append(dict(period=period, topic=topic, horizon_hours=int(horizon), method=method, n=len(g),
                            mae=float(err.abs().mean()), rmse=float(np.sqrt(np.mean(err**2)))))
    metrics = pd.DataFrame(results)
    selected = (metrics[(metrics.period == 'validation') & (metrics.topic == 'weather')]
                .sort_values(['horizon_hours', 'mae', 'method']).groupby('horizon_hours').head(1))
    predictions.to_csv(OUT / 'predictions.csv', index=False)
    metrics.to_csv(OUT / 'metrics.csv', index=False)
    selected.to_csv(OUT / 'weather_validation_selection.csv', index=False)
    protocol = dict(revision=REVISION, chronos_forecasting=version('chronos-forecasting'), torch=torch.__version__,
                    context_hours=[24,48,72], prediction_length=24, median_quantile=0.5,
                    validation='2026-11-15 to 2026-11-29 exclusive UTC',
                    weather_common_context=72, music_common_context=48,
                    selection='weather per horizon by validation MAE, no music selection',
                    covariates='past observed counts only', no_imputation=True,
                    limitation='Prior and later test results had been viewed before this experiment; exploratory only.')
    (OUT / 'protocol.json').write_text(json.dumps(protocol, indent=2), encoding='utf-8')
    print('\nValidation-selected weather configurations:')
    print(selected.to_string(index=False))
    print('\nTest one-hour matched-window results:')
    print(metrics[(metrics.period != 'validation') & (metrics.horizon_hours == 1)].to_string(index=False))


if __name__ == '__main__':
    main()
