"""Run the frozen dual-classifier comparison on the later held-out period."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from timestral import TimestralForecaster
import frozen_dual_sentiment as dual

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'research/timestral_fresh_period'
START=pd.Timestamp('2026-12-03T15:00:00Z')
END=pd.Timestamp('2026-12-07T09:00:00Z')
KEYS=['topic','classifier','origin_utc','target_utc']


def main():
    torch.set_num_threads(4)
    dual.OUT=OUT;dual.TEST=START;dual.END=END
    dual.verify_frozen()
    dual.main()
    base=pd.read_csv(OUT/'predictions.csv')
    for col in ['origin_utc','target_utc']:base[col]=pd.to_datetime(base[col],utc=True)
    assert base.origin_utc.ge(START).all() and base.target_utc.lt(END).all()
    assert base.groupby(KEYS).method.nunique().eq(4).all()
    targets=base[KEYS+['actual']].drop_duplicates().reset_index(drop=True)
    assert not targets.duplicated(KEYS).any()
    hourly=pd.read_csv(OUT/'hourly_series.csv');hourly.hour_utc=pd.to_datetime(hourly.hour_utc,utc=True)
    source={topic:g.set_index('hour_utc').sort_index() for topic,g in hourly.groupby('topic')}
    values=[];counts=[]
    for row in targets.itertuples():
        times=pd.date_range(row.origin_utc-pd.Timedelta(hours=24),periods=24,freq='h')
        hist=source[row.topic].reindex(times)
        assert hist.usable.eq(True).all() and hist[[row.classifier,'count']].notna().all().all()
        assert row.target_utc==row.origin_utc
        values.append(hist[row.classifier].to_numpy(dtype=np.float32))
        counts.append(hist['count'].to_numpy(dtype=np.float32))
    x=np.stack(values)[:,None,:];c=np.stack(counts)[:,None,:]
    model=TimestralForecaster.from_pretrained(ROOT/'.cache/timestral-28m',device='cpu',local_files_only=True)
    additions=[]
    for method,cov in [('timestral_sentiment_only',None),('timestral_sentiment_counts',c)]:
        print('Forecasting',method,'on',len(targets),'matched windows',flush=True)
        results=[]
        for i in range(0,len(x),32):
            kwargs={} if cov is None else {'past_covariates':cov[i:i+32]}
            y=model.forecast(x[i:i+32],prediction_length=1,clip_nonnegative=False,**kwargs).median
            if isinstance(y,torch.Tensor):y=y.detach().cpu().numpy()
            results.extend(np.asarray(y).reshape(-1).tolist())
        assert len(results)==len(targets) and np.isfinite(results).all()
        f=targets.copy();f['method']=method;f['prediction']=results;additions.append(f)
    combined=pd.concat([base[KEYS+['actual','method','prediction']],*additions],ignore_index=True)
    assert not combined.duplicated(KEYS+['method']).any() and combined.groupby(KEYS).method.nunique().eq(6).all()
    metrics=[]
    for (topic,classifier,method),g in combined.groupby(['topic','classifier','method']):
        e=g.prediction-g.actual
        metrics.append(dict(topic=topic,classifier=classifier,method=method,n=len(g),
                            mae=float(e.abs().mean()),rmse=float(np.sqrt(np.mean(e**2)))))
    dual.verify_frozen()
    combined.to_csv(OUT/'predictions.csv',index=False)
    pd.DataFrame(metrics).to_csv(OUT/'metrics.csv',index=False)
    (OUT/'protocol.json').write_text(json.dumps(dict(test_start=START.isoformat(),test_end_exclusive=END.isoformat(),
        later_period='retrospectively collected, previously unexamined at protocol creation',
        methods='fixed one-hour baseline rule and frozen pretrained and fine-tuned model settings',
        sentiment='same six selected posts for VADER and RoBERTa',ridge='expanding refits with fixed alpha 10',
        limitation='Search index coverage not guaranteed; model-derived targets; earlier model selection informed by prior results.'),indent=2),encoding='utf-8')
    print('FINAL RESULTS:');print(pd.DataFrame(metrics).to_string(index=False))


if __name__=='__main__':main()
