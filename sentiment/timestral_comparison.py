"""Compare Timestral-28M with saved forecasts on identical prior windows."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from timestral import TimestralForecaster

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'research/timestral_evaluation'
MODEL = ROOT/'.cache/timestral-28m'
REVISION = '49b26409ac87b5935539a5d8ffe7f397b720db47'
CODE_REVISION = 'a534bdbd244d64f3d9d743f46c7bf6fc330ed4ff'
KEYS = ['dataset','period','topic','classifier','origin_utc','target_utc']


def main():
    torch.set_num_threads(4)
    old = pd.read_csv(ROOT/'research/chronos_finetune_weather/predictions.csv')
    old = old[old.period.ne('validation')].copy()
    old['dataset'], old['classifier'] = 'full_sample', 'vader'
    dual = pd.read_csv(ROOT/'research/frozen_dual_sentiment/predictions.csv')
    dual['dataset'], dual['period'] = 'six_post_sample', 'later_three_hours'
    base = pd.concat([old[KEYS+['actual','method','prediction']], dual[KEYS+['actual','method','prediction']]], ignore_index=True)
    for col in ('origin_utc','target_utc'):
        base[col] = pd.to_datetime(base[col],utc=True)
    targets = base[KEYS+['actual']].drop_duplicates().reset_index(drop=True)
    assert not targets.duplicated(KEYS).any()
    sources = {}
    for label, path in [('full_sample','research/cross_topic_fresh_dec3/hourly_series.csv'),
                        ('six_post_sample','research/frozen_dual_sentiment/hourly_series.csv')]:
        df=pd.read_csv(ROOT/path);df.hour_utc=pd.to_datetime(df.hour_utc,utc=True)
        sources[label]={topic:g.set_index('hour_utc').sort_index() for topic,g in df.groupby('topic')}
    x=[]; counts=[]
    for row in targets.itertuples():
        times=pd.date_range(row.origin_utc-pd.Timedelta(hours=24),periods=24,freq='h')
        hist=sources[row.dataset][row.topic].reindex(times)
        col='mean' if row.dataset=='full_sample' else row.classifier
        count='size' if row.dataset=='full_sample' else 'count'
        assert hist.usable.eq(True).all() and hist[[col,count]].notna().all().all()
        assert row.target_utc==row.origin_utc
        x.append(hist[col].to_numpy(dtype=np.float32));counts.append(hist[count].to_numpy(dtype=np.float32))
    x=np.stack(x)[:,None,:];counts=np.stack(counts)[:,None,:]
    model=TimestralForecaster.from_pretrained(MODEL,device='cpu',local_files_only=True)
    results=[]
    for name,cov in [('timestral_sentiment_only',None),('timestral_sentiment_counts',counts)]:
        print('Forecasting',name,'on',len(targets),'paired origins',flush=True)
        values=[]
        for start in range(0,len(x),32):
            kwargs={} if cov is None else {'past_covariates':cov[start:start+32]}
            result=model.forecast(x[start:start+32],prediction_length=1,clip_nonnegative=False,**kwargs)
            y=result.median
            if isinstance(y,torch.Tensor): y=y.detach().cpu().numpy()
            values.extend(np.asarray(y).reshape(-1).tolist())
        assert len(values)==len(targets) and np.isfinite(values).all()
        out=targets.copy();out['method']=name;out['prediction']=values;results.append(out)
    data=pd.concat([base,*results],ignore_index=True)
    assert not data.duplicated(KEYS+['method']).any()
    summary=[]
    for k,g in data.groupby(['dataset','period','topic','classifier','method']):
        err=g.prediction-g.actual
        summary.append(dict(zip(['dataset','period','topic','classifier','method'],k),n=len(g),
                            mae=float(err.abs().mean()),rmse=float(np.sqrt(np.mean(err**2)))))
    OUT.mkdir(parents=True,exist_ok=True)
    data.to_csv(OUT/'predictions.csv',index=False)
    pd.DataFrame(summary).to_csv(OUT/'metrics.csv',index=False)
    weights=hashlib.sha256((MODEL/'model.safetensors').read_bytes()).hexdigest()
    (OUT/'protocol.json').write_text(json.dumps({'model':'mistralai/Timestral-28M','model_revision':REVISION,
        'code_revision':CODE_REVISION,'model_weights_sha256':weights,'context_hours':24,'horizon':1,
        'past_counts_only':True,'clip_nonnegative':False,'device':'cpu','pretrained_not_finetuned':True,
        'limitation':'Previously examined periods; exploratory only; model choice was made after prior scores.'},indent=2),encoding='utf-8')
    print(pd.DataFrame(summary)[lambda d:d.method.isin(['timestral_sentiment_only','timestral_sentiment_counts','ridge_direct','chronos_original','chronos_weather_finetuned','last_value'])].to_string(index=False))


if __name__=='__main__':main()
