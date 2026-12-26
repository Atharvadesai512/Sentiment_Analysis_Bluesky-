"""Compare small LoRA settings using sentiment plus past-only post counts."""
import gc
import json
import random
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from chronos import Chronos2Pipeline
from chronos.chronos2.dataset import Chronos2Dataset, DatasetMode

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'research/chronos_count_finetune'
CACHE = ROOT / '.cache/chronos-count-finetune'
MODEL = ROOT / '.cache/chronos-model'
REVISION = '29ec3766d36d6f73f0696f85560a422f50e8498c'
START = pd.Timestamp('2026-11-01', tz='UTC')
TRAIN_END = pd.Timestamp('2026-11-15', tz='UTC')
TEST_START = pd.Timestamp('2026-11-29', tz='UTC')
SETTINGS = [('lr1e-5_steps40', 1e-5, 40), ('lr5e-5_steps40', 5e-5, 40), ('lr1e-5_steps80', 1e-5, 80)]
KEYS = ['period','topic','origin_utc','target_utc']


def sample(target, count):
    return {'target': np.asarray(target, dtype=np.float32),
            'past_covariates': {'post_count': np.asarray(count, dtype=np.float32)}}


def check_past_only_mask():
    # The target-hour count is deliberately changed; it must be absent from
    # the validation context, target, and known-future covariate tensors.
    rows = [sample(np.arange(25), np.r_[np.arange(24), value]) for value in (25, 999999)]
    dataset = Chronos2Dataset(inputs=rows, context_length=24, prediction_length=1,
                              batch_size=4, output_patch_size=16, mode=DatasetMode.VALIDATION)
    a, b = dataset._construct_slice(0), dataset._construct_slice(1)
    for left, right in zip(a[:3], b[:3]):
        assert torch.allclose(left, right, equal_nan=True), 'A target-hour count leaked into model input'
    assert torch.isnan(a[2]).all(), 'Future covariates should be unavailable'


def main():
    torch.set_num_threads(4)
    check_past_only_mask()
    hourly = pd.read_csv(ROOT / 'research/cross_topic_fresh_dec3/hourly_series.csv')
    hourly.hour_utc = pd.to_datetime(hourly.hour_utc, utc=True)
    series = {t:g.set_index('hour_utc').sort_index() for t,g in hourly.groupby('topic')}
    weather = series['weather']
    train = weather.loc[(weather.index >= START) & (weather.index < TRAIN_END)]
    assert len(train) == 336 and train.usable.eq(True).all() and train[['mean','size']].notna().all().all()
    train_input = sample(train['mean'], train['size'])

    def context(topic, origin):
        idx = pd.date_range(origin-pd.Timedelta(hours=24), periods=24, freq='h')
        hist = series[topic].reindex(idx)
        assert hist.usable.eq(True).all() and hist[['mean','size']].notna().all().all()
        return idx, hist

    val_inputs = []
    for origin in pd.date_range(TRAIN_END, TEST_START-pd.Timedelta(hours=1), freq='h'):
        _, hist = context('weather', origin)
        target = weather.loc[origin]
        assert bool(target.usable)
        # The final count only aligns lengths for the dataset; it is explicitly
        # masked by Chronos2Dataset and the check above verifies that behavior.
        val_inputs.append(sample(np.r_[hist['mean'],target['mean']], np.r_[hist['size'],target['size']]))
    assert len(val_inputs) == 336

    prior = pd.read_csv(ROOT/'research/chronos_finetune_weather/predictions.csv')
    for c in ['origin_utc','target_utc']:
        prior[c] = pd.to_datetime(prior[c], utc=True)
    targets = prior[KEYS + ['actual']].drop_duplicates()
    assert not targets.duplicated(KEYS).any()
    val_target = targets[targets.period.eq('validation')]
    assert len(val_target)==336 and val_target.target_utc.max()<TEST_START
    assert targets[~targets.period.eq('validation')].origin_utc.min()>=TEST_START
    contexts = []
    for item_id, row in targets.reset_index(drop=True).iterrows():
        idx, hist = context(row.topic, row.origin_utc)
        contexts.append(pd.DataFrame({'item_id':str(item_id),'timestamp':idx.tz_localize(None),
                                      'target':hist['mean'].to_numpy(dtype=float),
                                      'post_count':hist['size'].to_numpy(dtype=float)}))
    targets = targets.reset_index(drop=True)
    frame = pd.concat(contexts, ignore_index=True)

    def predict(model, method):
        result = model.predict_df(frame, prediction_length=1, quantile_levels=[0.5],
                                  context_length=24, batch_size=16, cross_learning=False)
        result['item_id'] = result.item_id.astype(int)
        result['target_utc'] = pd.to_datetime(result.timestamp,utc=True)
        result = result.merge(targets.reset_index().rename(columns={'index':'item_id'}),
                              on=['item_id','target_utc'], validate='one_to_one')
        assert len(result)==len(targets) and result['0.5'].notna().all()
        result['method'] = method
        return result.rename(columns={'0.5':'prediction'})[KEYS + ['actual','method','prediction']]

    original = Chronos2Pipeline.from_pretrained(str(MODEL),device_map='cpu',local_files_only=True)
    predictions = [prior, predict(original,'chronos_original_with_counts')]
    configuration = []
    for name, rate, steps in SETTINGS:
        print(f'Fine-tuning {name}',flush=True)
        torch.manual_seed(42); np.random.seed(42); random.seed(42)
        folder = CACHE/name
        model = original.fit(inputs=[train_input], validation_inputs=val_inputs, prediction_length=1,
                             finetune_mode='lora', context_length=24, learning_rate=rate,
                             num_steps=steps, batch_size=8, min_past=24, output_dir=folder,
                             eval_steps=20, save_steps=20, logging_steps=20, seed=42,
                             optim='adamw_torch', report_to='none', disable_tqdm=True)
        predictions.append(predict(model, 'counts_'+name))
        state_files = list(folder.glob('checkpoint-*/trainer_state.json'))
        state = json.loads(state_files[0].read_text(encoding='utf-8')) if state_files else {}
        configuration.append(dict(name=name,learning_rate=rate,max_steps=steps,
                                  best_checkpoint=state.get('best_model_checkpoint'),
                                  best_validation_loss=state.get('best_metric')))
        del model
        gc.collect()

    data = pd.concat(predictions,ignore_index=True)
    assert not data.duplicated(KEYS+['method']).any()
    metrics = []
    for (period, topic, method), group in data.groupby(['period','topic','method']):
        err = group.prediction - group.actual
        metrics.append(dict(period=period,topic=topic,method=method,n=len(group),
                            mae=float(err.abs().mean()),rmse=float(np.sqrt(np.mean(err**2))),bias=float(err.mean())))
    metrics = pd.DataFrame(metrics)
    val = metrics[(metrics.period=='validation') & (metrics.topic=='weather') & metrics.method.str.startswith('counts_lr')]
    assert len(val)==len(SETTINGS) and val.n.eq(336).all()
    selected = val.sort_values(['mae','method']).iloc[0].method
    OUT.mkdir(parents=True,exist_ok=True)
    data.to_csv(OUT/'predictions.csv',index=False)
    metrics.to_csv(OUT/'metrics.csv',index=False)
    protocol = dict(revision=REVISION,selected_method=selected,selection='minimum one-hour weather validation MAE',
                    checkpoint_selection='minimum validation loss at 20-step intervals', settings=configuration,
                    context_hours=24,horizon_hours=1,train='2026-11-01 through 2026-11-14 UTC',
                    validation='2026-11-15 through 2026-11-28 UTC',seed=42,batch_size=8,
                    post_count='past-only; target-hour count masked and perturbation checked',
                    package_versions={k:version(k) for k in ['chronos-forecasting','peft','transformers','torch']},
                    device='cpu', limitation='Repeatedly used validation and previously inspected test periods; exploratory only.')
    (OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
    print('Validation-selected:', selected,flush=True)
    print(metrics[metrics.method.isin([selected,'chronos_original_with_counts','chronos_original','chronos_weather_finetuned','ridge_direct'])].to_string(index=False),flush=True)


if __name__=='__main__':
    main()
