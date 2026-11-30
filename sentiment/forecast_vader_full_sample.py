"""Backtest forecasts from all VADER-scored posts in each sampled minute."""
import json,sqlite3,sys
from pathlib import Path
import numpy as np
import pandas as pd
from forecast_sampled_28days import ROOT, DB, HORIZONS, ALPHAS, evaluate
sys.path.append(str(ROOT/'venv/Lib/site-packages'))
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
OUT=ROOT/'research/forecast_sampled_vader_full'

def main():
    with sqlite3.connect(DB) as c:
        h=pd.read_sql_query('SELECT * FROM hours',c);p=pd.read_sql_query('SELECT uri,created_at,text FROM posts',c)
    idx=pd.date_range('2026-11-01','2026-11-29',inclusive='left',freq='h',tz='UTC')
    h['time']=pd.to_datetime(h.start,utc=True);h=h.set_index('time').reindex(idx)
    h[['success','partial']]=h[['success','partial']].fillna({'success':0,'partial':1})
    p['time']=pd.to_datetime(p.created_at,format='ISO8601',utc=True,errors='coerce');p=p.dropna(subset=['text','time'])
    p=p[p.text.str.strip().str.len()>=10].copy();an=SentimentIntensityAnalyzer()
    compound=p.text.map(lambda t:an.polarity_scores(t)['compound']);p['score']=np.select([compound<=-.05,compound>=.05],[-1,1],0)
    h=h.join(p.groupby(p.time.dt.floor('h')).score.agg(['mean','size']))
    h['usable']=h.success.eq(1)&h.partial.eq(0)&h['size'].gt(0);y=h['mean'].where(h.usable).to_numpy();valid=h.usable.to_numpy()
    choices={};rows=[];validation=14*24;test=22*24
    for horizon in HORIZONS:
        scores={}
        for alpha in ALPHAS:
            vals=[abs(pred['ridge_direct']-y[t]) for _,t,pred in evaluate(y,valid,range(validation,test-horizon+1),horizon,alpha)]
            if not vals:raise ValueError('No validation origins')
            scores[alpha]=float(np.mean(vals))
        best=min(ALPHAS,key=lambda x:scores[x]);choices[str(horizon)]={'alpha':best,'validation_mae':{str(k):v for k,v in scores.items()}}
        for i,t,pred in evaluate(y,valid,range(test,len(y)-horizon+1),horizon,best):
            for method,value in pred.items():rows.append({'horizon_hours':horizon,'origin_utc':idx[i].isoformat(),'target_utc':idx[t].isoformat(),'actual':y[t],'method':method,'prediction':value})
    result=pd.DataFrame(rows);OUT.mkdir(parents=True,exist_ok=True);result.to_csv(OUT/'predictions.csv',index=False);h.rename_axis('hour_utc').to_csv(OUT/'hourly_vader.csv')
    metrics=[]
    for (horizon,method),g in result.groupby(['horizon_hours','method']):
        e=g.prediction-g.actual;metrics.append({'horizon_hours':horizon,'method':method,'n':len(g),'mae':float(e.abs().mean()),'rmse':float(np.sqrt(np.mean(e**2)))})
    pd.DataFrame(metrics).to_csv(OUT/'metrics.csv',index=False)
    summary={'window':'first minute of each UTC hour, not complete hourly coverage','posts_after_cleaning':len(p),'hours':len(idx),'request_success':int(h.success.sum()),'no_cursor':int((h.success.eq(1)&h.partial.eq(0)).sum()),'usable_nonempty':int(h.usable.sum()),'capped_or_failed_hours':[t.isoformat() for t in h.index[~h.usable]],'training':'Nov 1–14','validation':'Nov 15–22','test':'Nov 23–28','alpha':choices,'evaluation':'walk-forward direct forecasts; training targets precede forecast origin; no gap bridging; no future values','limitations':['VADER outputs rather than independent labels','fixed one-minute sample of each hour','search recall unknown','one topic','short test and overlapping forecast targets']}
    (OUT/'protocol.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary,indent=2));print(pd.DataFrame(metrics).to_string(index=False))

if __name__=='__main__':main()
