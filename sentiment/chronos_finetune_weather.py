"""Fit a small weather-only LoRA adapter and compare one-hour forecasts."""
import json
import random
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from chronos import Chronos2Pipeline

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'research/chronos_finetune_weather'
CHECKPOINTS = ROOT / '.cache/chronos-finetune-weather'
MODEL = ROOT / '.cache/chronos-model'
REVISION = '29ec3766d36d6f73f0696f85560a422f50e8498c'
START = pd.Timestamp('2026-11-01', tz='UTC')
TRAIN_END = pd.Timestamp('2026-11-15', tz='UTC')
TEST_START = pd.Timestamp('2026-11-29', tz='UTC')


def main():
    torch.set_num_threads(4)
    torch.manual_seed(42)
    np.random.seed(42)
    random.seed(42)
    hourly = pd.read_csv(ROOT / 'research/cross_topic_fresh_dec3/hourly_series.csv')
    hourly.hour_utc = pd.to_datetime(hourly.hour_utc, utc=True)
    series = {t: g.set_index('hour_utc').sort_index() for t, g in hourly.groupby('topic')}
    weather = series['weather']
    train = weather.loc[(weather.index >= START) & (weather.index < TRAIN_END)]
    assert len(train) == 336 and train.usable.eq(True).all() and train['mean'].notna().all()
    train_array = train['mean'].to_numpy(dtype=np.float32)

    def context(topic, origin):
        idx = pd.date_range(origin - pd.Timedelta(hours=24), periods=24, freq='h')
        part = series[topic].reindex(idx)
        assert part.usable.eq(True).all() and part['mean'].notna().all()
        return idx, part['mean'].to_numpy(dtype=np.float32)

    # Explicit rolling validation windows, each consisting of 24 context hours
    # and a target within the later validation period. No test values included.
    valrows, val_inputs = [], []
    for origin in pd.date_range(TRAIN_END, TEST_START - pd.Timedelta(hours=1), freq='h'):
        target = weather.loc[origin]
        if bool(target.usable) and pd.notna(target['mean']):
            _, past = context('weather', origin)
            val_inputs.append(np.r_[past, np.float32(target['mean'])])
            valrows.append(dict(period='validation', topic='weather', origin_utc=origin,
                                target_utc=origin, actual=float(target['mean'])))
    assert len(val_inputs) == 336
    original = Chronos2Pipeline.from_pretrained(str(MODEL), device_map='cpu', local_files_only=True)
    print('Fitting weather-only LoRA, 336 train hours, 336 rolling validation targets.', flush=True)
    finetuned = original.fit(
        inputs=[train_array], validation_inputs=val_inputs, prediction_length=1,
        finetune_mode='lora', context_length=24, learning_rate=1e-5, num_steps=40,
        batch_size=8, min_past=24, output_dir=CHECKPOINTS,
        eval_steps=20, save_steps=20, logging_steps=10, seed=42,
        optim='adamw_torch', report_to='none', disable_tqdm=True,
    )

    baseline = pd.read_csv(ROOT / 'research/chronos_comparison/predictions.csv')
    baseline = baseline[(baseline.horizon_hours == 1) & (~baseline.method.str.startswith('chronos2_'))].copy()
    for col in ['origin_utc', 'target_utc']:
        baseline[col] = pd.to_datetime(baseline[col], utc=True)
    keys = ['period','topic','origin_utc','target_utc']
    assert baseline.groupby(keys).method.nunique().eq(8).all()
    testrows = baseline[keys + ['actual']].drop_duplicates()
    assert not testrows.duplicated(keys).any() and testrows.origin_utc.min() >= TEST_START
    targets = pd.concat([pd.DataFrame(valrows), testrows], ignore_index=True)
    frames = []
    for item_id, row in targets.iterrows():
        idx, past = context(row.topic, row.origin_utc)
        frames.append(pd.DataFrame({'item_id': str(item_id), 'timestamp': idx.tz_localize(None), 'target': past}))
    frame = pd.concat(frames, ignore_index=True)
    preds = []
    for name, model in [('chronos_original', original), ('chronos_weather_finetuned', finetuned)]:
        print('Evaluating:', name, flush=True)
        result = model.predict_df(frame, prediction_length=1, quantile_levels=[0.5],
                                  context_length=24, batch_size=16, cross_learning=False)
        result['item_id'] = result.item_id.astype(int)
        result['target_utc'] = pd.to_datetime(result.timestamp, utc=True)
        result = result.merge(targets.reset_index().rename(columns={'index':'item_id'}),
                              on=['item_id','target_utc'], validate='one_to_one')
        assert len(result) == len(targets) and result['0.5'].notna().all()
        result['method'] = name
        result = result.rename(columns={'0.5':'prediction'})
        preds.append(result[keys + ['actual','method','prediction']])
    combined = pd.concat(preds + [baseline[keys + ['actual','method','prediction']]], ignore_index=True)
    assert not combined.duplicated(keys + ['method']).any()
    rows = []
    for (period, topic, method), group in combined.groupby(['period','topic','method']):
        err = group.prediction - group.actual
        rows.append(dict(period=period, topic=topic, method=method, n=len(group),
                         mae=float(err.abs().mean()), rmse=float(np.sqrt(np.mean(err**2))),
                         bias=float(err.mean())))
    OUT.mkdir(parents=True, exist_ok=True)
    combined.to_csv(OUT/'predictions.csv',index=False)
    metrics = pd.DataFrame(rows)
    metrics.to_csv(OUT/'metrics.csv',index=False)
    state_files = list(CHECKPOINTS.glob('checkpoint-*/trainer_state.json'))
    state = json.loads(state_files[0].read_text(encoding='utf-8')) if state_files else {}
    protocol = dict(model='amazon/chronos-2', revision=REVISION, finetune_mode='lora',
                    train_topic='weather', context_hours=24, horizon_hours=1, steps=40, batch_size=8,
                    learning_rate=1e-5, seed=42, train_start=START.isoformat(), train_end=TRAIN_END.isoformat(),
                    validation_end=TEST_START.isoformat(), validation_targets=len(val_inputs),
                    checkpoint_selection='minimum validation loss at step 20 or 40',
                    best_model_checkpoint=state.get('best_model_checkpoint'), best_metric=state.get('best_metric'),
                    chronos_forecasting=version('chronos-forecasting'), peft=version('peft'),
                    transformers=version('transformers'), torch=torch.__version__, device='cpu',
                    limitation='Tests have been inspected previously; music is out-of-topic transfer; no fresh independent test.')
    (OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
    print(metrics[metrics.method.isin(['chronos_original','chronos_weather_finetuned','ridge_direct'])].to_string(index=False), flush=True)


if __name__ == '__main__':
    main()
