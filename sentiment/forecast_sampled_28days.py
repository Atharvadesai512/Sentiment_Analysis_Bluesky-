"""Frozen chronological forecasting comparison on an hourly one-minute sample."""
from pathlib import Path
import json,sqlite3,hashlib
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
DB=ROOT/'data/forecast_extension/hourly_sample.sqlite'
OUT=ROOT/'research/forecast_sampled_28days'

LAGS=(1,2,3,6,12,24)
HORIZONS=(1,3,6,24)
ALPHAS=(.01,.1,1.,10.)

def feat(y,i):
    return np.r_[[y[i-l] for l in LAGS],np.mean(y[i-3:i]),np.mean(y[i-6:i])]

def training(y,valid,origin,h):
    indices=[]
    for i in range(24,origin-h+1):
        if valid[i+h-1] and valid[i-24:i].all():indices.append(i)
    if not indices:raise ValueError('No training samples')
    return np.vstack([feat(y,i) for i in indices]), y[np.array(indices)+h-1]

def ridge(X,y,x,alpha):
    mean=X.mean(axis=0);std=X.std(axis=0);std[std<1e-12]=1
    Z=np.column_stack([np.ones(len(X)),(X-mean)/std]);r=np.eye(Z.shape[1])*alpha;r[0,0]=0
    return float(np.clip(np.r_[1,(x-mean)/std]@np.linalg.solve(Z.T@Z+r,Z.T@y),-1,1))

def evaluate(y,valid,origins,h,alpha):
    for i in origins:
        target=i+h-1
        if target>=len(y) or not valid[target] or not valid[i-24:i].all():continue
        X,train_y=training(y,valid,i,h)
        yield i,target,{'ridge_direct':ridge(X,train_y,feat(y,i),alpha),'last_value':y[i-1],
                        'previous_day':y[target-24], 'trailing_mean_24':float(np.mean(y[i-24:i])),
                        'historical_mean':float(np.mean(train_y))}

def main():
    with sqlite3.connect(DB) as c:
        h=pd.read_sql_query('SELECT * FROM hours',c)
        posts=pd.read_sql_query('SELECT p.uri,p.created_at,p.text,x.vader,x.roberta,x.revision FROM posts p LEFT JOIN predictions x ON p.uri=x.uri',c)
    h['time']=pd.to_datetime(h.start,utc=True);h=h.set_index('time').sort_index()
    start=pd.Timestamp('2026-11-01',tz='UTC');end=pd.Timestamp('2026-11-29',tz='UTC')
    index=pd.date_range(start,end-pd.Timedelta(hours=1),freq='h')
    h=h.reindex(index);h[['success','partial']]=h[['success','partial']].fillna({'success':0,'partial':1})
    posts['time']=pd.to_datetime(posts.created_at,format='ISO8601',utc=True,errors='coerce')
    posts=posts.dropna(subset=['time','text']);posts=posts[posts.text.str.strip().str.len()>=10].copy()
    posts['hour']=posts.time.dt.floor('h')
    posts['selection_hash']=posts.uri.map(lambda u:hashlib.sha256(u.encode()).hexdigest())
    posts=posts.sort_values(['hour','selection_hash']).groupby('hour',sort=False).head(6).copy()
    for label in ['vader','roberta']:
        if posts[label].isna().any():raise ValueError(f'Missing {label} predictions: run classify_hourly_sample.py first')
        posts[label+'_score']=posts[label].map({'negative':-1,'neutral':0,'positive':1})
        if posts[label+'_score'].isna().any():raise ValueError(f'Invalid {label} label')
    groups=posts.groupby(posts.time.dt.floor('h')).agg(vader=('vader_score','mean'),roberta=('roberta_score','mean'),size=('uri','size'));h=h.join(groups)
    h['usable']=h.success.eq(1)&h.partial.eq(0)&h['size'].gt(0)
    validation_start=14*24;test_start=22*24
    choices={};rows=[]
    for label in ['vader','roberta']:
        y=h[label].where(h.usable).to_numpy();valid=h.usable.to_numpy()
        for horizon in HORIZONS:
            scores={}
            for alpha in ALPHAS:
                vals=[abs(p['ridge_direct']-y[t]) for _,t,p in evaluate(y,valid,range(validation_start,test_start-horizon+1),horizon,alpha)]
                if not vals:raise ValueError('No usable validation examples')
                scores[alpha]=float(np.mean(vals))
            best=min(ALPHAS,key=lambda a:scores[a]);choices[f'{label}/{horizon}']={'alpha':best,'validation_mae':{str(k):v for k,v in scores.items()}}
            for i,t,pred in evaluate(y,valid,range(test_start,len(y)-horizon+1),horizon,best):
                for method,value in pred.items():rows.append({'series':label,'horizon_hours':horizon,'origin_utc':index[i].isoformat(),'target_utc':index[t].isoformat(),'actual':y[t],'method':method,'prediction':value})
    results=pd.DataFrame(rows);OUT.mkdir(parents=True,exist_ok=True)
    h.rename_axis('hour_utc').to_csv(OUT/'hourly_sentiment.csv');results.to_csv(OUT/'predictions.csv',index=False)
    metrics=[]
    for key,g in results.groupby(['series','horizon_hours','method']):
        e=g.prediction-g.actual;metrics.append({'series':key[0],'horizon_hours':key[1],'method':key[2],'n':len(g),'mae':float(e.abs().mean()),'rmse':float(np.sqrt(np.mean(e**2)))})
    pd.DataFrame(metrics).to_csv(OUT/'metrics.csv',index=False)
    summary={'scope':'First minute of each UTC hour: sampled-minute sentiment, not full-hour sentiment or population opinion.',
             'start':str(start),'end_exclusive':str(end),'hours_expected':len(index),'hours_requested_successfully':int(h.success.sum()),
             'hours_successful_no_cursor':int((h.success.eq(1)&h.partial.eq(0)).sum()),'usable_nonempty_hours':int(h.usable.sum()),
             'posts_scored_after_cleaning_and_selection':len(posts),'selection':'At most six posts per sampled minute, lowest SHA-256 URI hashes; same posts for both classifiers.', 'periods':{'training':'Nov 1-14','validation':'Nov 15-22','test':'Nov 23-28'},
             'target':'Per-classifier mean of negative=-1, neutral=0, positive=+1', 'roberta_revisions':posts.revision.dropna().unique().tolist(), 'horizons':HORIZONS,'alpha_selection':choices,
             'method':'Expanding training, direct horizon-specific ridge. Only earlier target timestamps enter training; prior real observations update rolling test forecasts. Missing, empty or cursor-flagged samples are not imputed.',
             'limitations':['nonrandom first-minute sampling','at most six posts per hour yields noisy scores','no guarantee of complete search index','classifier labels are not independent human labels','hourly samples can be noisy or empty','single topic and four-week period','overlapping forecast errors'],
             'source_hash_note':'Raw data and posts kept in excluded local SQLite file.'}
    (OUT/'protocol.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2));print(pd.DataFrame(metrics).to_string(index=False))

if __name__=='__main__':main()
