"""Evaluate previously selected forecast settings on later, unseen UTC days."""
from pathlib import Path
import hashlib
import json
import sqlite3
import sys

import numpy as np
import pandas as pd

from forecast_sampled_28days import feat, ridge, training
from sample_size_smoothing import exponential_levels

ROOT=Path(__file__).resolve().parents[1]
DB=ROOT/'data/forecast_extension/hourly_sample.sqlite'
OUT=ROOT/'research/fresh_forecast_validation'
sys.path.append(str(ROOT/'venv/Lib/site-packages'))
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

RIDGE=ROOT/'research/forecast_sampled_vader_full/protocol.json'
SMOOTH=ROOT/'research/sample_size_smoothing/protocol.json'
HORIZONS=(1,3,6,24)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ridge_settings=json.loads(RIDGE.read_text(encoding='utf-8'))
    ses_settings=json.loads(SMOOTH.read_text(encoding='utf-8'))
    # Hyperparameters were selected in earlier validation, before this test.
    settings={str(h):{'ridge_alpha':ridge_settings['alpha'][str(h)]['alpha'],
                       'ses_alpha':ses_settings['selection'][f'11/all/{h}']['alpha']}
              for h in HORIZONS}
    with sqlite3.connect(DB) as c:
        hours=pd.read_sql_query('SELECT * FROM hours',c)
        posts=pd.read_sql_query('SELECT uri,created_at,text FROM posts',c)
    index=pd.date_range('2026-11-01','2026-12-03',inclusive='left',freq='h',tz='UTC')
    hours['time']=pd.to_datetime(hours.start,utc=True)
    if hours.time.duplicated().any():raise ValueError('Duplicate hourly request')
    hours=hours.set_index('time').reindex(index)
    hours[['success','partial']]=hours[['success','partial']].fillna({'success':0,'partial':1})
    posts['time']=pd.to_datetime(posts.created_at,format='ISO8601',utc=True,errors='coerce')
    posts=posts.dropna(subset=['time','text'])
    posts=posts[posts.text.str.strip().str.len()>=10].copy()
    analyzer=SentimentIntensityAnalyzer()
    score=posts.text.map(lambda text:analyzer.polarity_scores(text)['compound'])
    posts['score']=np.select([score<=-.05,score>=.05],[-1,1],0)
    grouped=posts.groupby(posts.time.dt.floor('h')).score.agg(['mean','size'])
    hours=hours.join(grouped)
    hours['usable']=hours.success.eq(1)&hours.partial.eq(0)&hours['size'].ge(6)
    y=hours['mean'].where(hours.usable).to_numpy();valid=hours.usable.to_numpy()
    start=int(index.get_loc(pd.Timestamp('2026-11-29',tz='UTC')))
    rows=[]
    for horizon in HORIZONS:
        levels=exponential_levels(y,valid,settings[str(horizon)]['ses_alpha'])
        for i in range(start,len(index)-horizon+1):
            target=i+horizon-1
            if not valid[i-24:i].all() or not valid[target]:continue
            X,actual_train=training(y,valid,i,horizon)
            models={'ridge_direct':ridge(X,actual_train,feat(y,i),settings[str(horizon)]['ridge_alpha']),
                    'simple_exponential_smoothing':levels[i],
                    'last_value':y[i-1], 'previous_day':y[target-24],
                    'trailing_mean_24':float(np.mean(y[i-24:i])),
                    'historical_mean':float(np.mean(y[:i][valid[:i]]))}
            for name,pred in models.items():
                rows.append({'horizon_hours':horizon,'origin_utc':index[i].isoformat(),
                    'target_utc':index[target].isoformat(),'method':name,'actual':y[target],
                    'prediction':pred,'target_posts':int(hours['size'].iloc[target])})
    result=pd.DataFrame(rows)
    if result.empty:raise ValueError('No eligible fresh forecasts; inspect request coverage.')
    OUT.mkdir(parents=True,exist_ok=True)
    hours.rename_axis('hour_utc').to_csv(OUT/'hourly_series.csv')
    result.to_csv(OUT/'predictions.csv',index=False)
    summary=[]
    for (h,name),g in result.groupby(['horizon_hours','method']):
        e=g.prediction-g.actual
        summary.append({'horizon_hours':int(h),'method':name,'n':len(g),
                        'mae':float(e.abs().mean()),'rmse':float(np.sqrt(np.mean(e**2))),
                        'bias':float(e.mean())})
    pd.DataFrame(summary).to_csv(OUT/'metrics.csv',index=False)
    fresh=hours.iloc[start:]
    protocol={'fresh_start_utc':index[start].isoformat(),'fresh_end_exclusive_utc':'2026-12-03T00:00:00+00:00',
              'requested_hours':len(fresh),'successful_hours':int(fresh.success.sum()),
              'no_cursor_successful_hours':int((fresh.success.eq(1)&fresh.partial.eq(0)).sum()),
              'usable_hours_at_least_six_posts':int(fresh.usable.sum()),
              'fresh_posts_after_cleaning':int(posts.time.ge(index[start]).sum()),
              'source_protocol_sha256':{'ridge':sha(RIDGE),'ses':sha(SMOOTH)},'frozen_settings':settings,
              'task':'One-minute VADER-generated net-sentiment series; forecasts for 1,3,6,24 hours ahead.',
              'evaluation':'Chronological rolling origins. Ridge refits as earlier test labels become available; SES updates its level with earlier test labels. Penalties and smoothing constants are frozen from preexisting validation.',
              'eligibility':'At least 6 cleaned posts, successful request with no cursor for target and all previous 24 hours; no imputation.',
              'limitations':['First minute of each hour only; not full-hour coverage',
                  'Search index recall unknown even when cursor absent',
                  'Scores are VADER labels, not independent human sentiment',
                  'Four days and one topic; overlapping multi-step errors',
                  'Target eligibility is checked retrospectively and may bias comparison']}
    (OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
    print(json.dumps(protocol,indent=2));print(pd.DataFrame(summary).to_string(index=False))


if __name__=='__main__':main()
