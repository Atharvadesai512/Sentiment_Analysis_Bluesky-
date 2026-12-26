"""Compare zero-shot Chronos-2 with saved forecasts at exactly paired origins."""
import json
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from chronos import Chronos2Pipeline

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'research/chronos_comparison'
REVISION = '29ec3766d36d6f73f0696f85560a422f50e8498c'
MODEL = ROOT / '.cache/chronos-model'
CONTEXT = 24
FRESH = pd.Timestamp('2026-12-03T00:00:00Z')


def main():
    torch.set_num_threads(4)
    old = pd.read_csv(ROOT / 'research/cross_topic_forecast/predictions.csv')
    recent = pd.read_csv(ROOT / 'research/cross_topic_fresh_dec3/predictions.csv')
    baseline = pd.concat([old.assign(period='previous_4_days'), recent.assign(period='later_12_hours')], ignore_index=True)
    for col in ['origin_utc', 'target_utc']:
        baseline[col] = pd.to_datetime(baseline[col], utc=True)
    assert (baseline.loc[baseline.period.eq('previous_4_days'), 'origin_utc'] < FRESH).all()
    assert (baseline.loc[baseline.period.eq('later_12_hours'), 'origin_utc'] >= FRESH).all()
    keys = ['period', 'topic', 'horizon_hours', 'origin_utc', 'target_utc']
    assert not baseline.duplicated(keys + ['method']).any()
    counts = baseline.groupby(keys).method.nunique()
    assert counts.eq(8).all(), 'Existing baseline methods do not share every origin'

    hourly = pd.read_csv(ROOT / 'research/cross_topic_fresh_dec3/hourly_series.csv')
    hourly['hour_utc'] = pd.to_datetime(hourly.hour_utc, utc=True)
    data = {t: g.set_index('hour_utc').sort_index() for t, g in hourly.groupby('topic')}
    origins = baseline[['period', 'topic', 'origin_utc']].drop_duplicates().reset_index(drop=True)
    contexts = []
    for number, row in origins.iterrows():
        times = pd.date_range(row.origin_utc - pd.Timedelta(hours=CONTEXT), periods=CONTEXT, freq='h')
        hist = data[row.topic].reindex(times)
        assert hist.usable.eq(True).all() and hist['mean'].notna().all() and hist['size'].notna().all()
        contexts.append(pd.DataFrame({'item_id': str(number), 'timestamp': times.tz_localize(None),
                                      'target': hist['mean'].to_numpy(dtype=float),
                                      'post_count': hist['size'].to_numpy(dtype=float)}))
    frame = pd.concat(contexts, ignore_index=True)
    print(f'Running {len(origins)} matched origin contexts with {CONTEXT} past hours each.', flush=True)
    model = Chronos2Pipeline.from_pretrained(str(MODEL), device_map='cpu', local_files_only=True)
    outputs = []
    for use_counts in [False, True]:
        method = 'chronos2_sentiment_and_counts' if use_counts else 'chronos2_sentiment_only'
        columns = ['item_id', 'timestamp', 'target'] + (['post_count'] if use_counts else [])
        print('Forecasting:', method, flush=True)
        result = model.predict_df(frame[columns], prediction_length=24, quantile_levels=[0.5],
                                  context_length=CONTEXT, batch_size=16, cross_learning=False)
        result['timestamp'] = pd.to_datetime(result.timestamp, utc=True)
        result['item_id'] = result.item_id.astype(int)
        median_col = '0.5'
        assert median_col in result.columns, list(result.columns)
        result = result.rename(columns={'timestamp': 'target_utc', median_col: 'prediction'})
        result = result.merge(origins.reset_index().rename(columns={'index':'item_id'}), on='item_id', validate='many_to_one')
        result['horizon_hours'] = ((result.target_utc - result.origin_utc).dt.total_seconds() / 3600 + 1).astype(int)
        # The first predicted sampled hour is the origin itself (one-hour horizon).
        result['method'] = method
        outputs.append(result[['period','topic','horizon_hours','origin_utc','target_utc','method','prediction']])
    forecasts = pd.concat(outputs, ignore_index=True)
    targets = baseline[keys + ['actual']].drop_duplicates()
    assert not targets.duplicated(keys).any()
    forecasts = targets.merge(forecasts, on=keys, how='left', validate='one_to_many')
    assert len(forecasts) == len(targets) * 2 and forecasts.prediction.notna().all()
    all_predictions = pd.concat([baseline[keys + ['method','actual','prediction']], forecasts], ignore_index=True)
    metrics = []
    for (period, topic, horizon, method), group in all_predictions.groupby(['period','topic','horizon_hours','method']):
        err = group.prediction - group.actual
        metrics.append(dict(period=period, topic=topic, horizon_hours=horizon, method=method, n=len(group),
                            mae=float(err.abs().mean()), rmse=float(np.sqrt((err**2).mean())),
                            bias=float(err.mean())))
    OUT.mkdir(parents=True, exist_ok=True)
    all_predictions.to_csv(OUT / 'predictions.csv', index=False)
    pd.DataFrame(metrics).to_csv(OUT / 'metrics.csv', index=False)
    protocol = {'model': 'amazon/chronos-2', 'revision': REVISION, 'chronos_forecasting': version('chronos-forecasting'),
                'torch': torch.__version__, 'transformers': version('transformers'), 'device':'cpu',
                'context_hours': CONTEXT, 'prediction_length_hours': 24, 'quantile': 0.5,
                'post_count': 'past-only; no future post counts provided', 'cross_learning': False,
                'test_periods': ['2026-11-29 to 2026-12-03 00:00 UTC', '2026-12-03 00:00 to 12:00 UTC'],
                'limitation': 'All baseline results were previously examined; this is exploratory, not independent confirmation.'}
    (OUT / 'protocol.json').write_text(json.dumps(protocol, indent=2), encoding='utf-8')
    print(pd.DataFrame(metrics).query('horizon_hours == 1').to_string(index=False), flush=True)


if __name__ == '__main__':
    main()
