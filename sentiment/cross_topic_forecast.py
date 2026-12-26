"""Compare frozen AI-selected forecasting settings on later topic series."""
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from forecast_sampled_28days import feat, ridge, training
from sample_size_smoothing import exponential_levels

ROOT=Path(__file__).resolve().parents[1]
DB=ROOT/'data/forecast_extension/topic_samples.sqlite'
OUT=ROOT/'research/cross_topic_forecast'
sys.path.append(str(ROOT/'venv/Lib/site-packages'))
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

TOPICS=('music','weather')
HORIZONS=(1,3,6,24)
START=pd.Timestamp('2026-11-01',tz='UTC')
TEST=pd.Timestamp('2026-11-29',tz='UTC')
END=pd.Timestamp('2026-12-03',tz='UTC')
VALID=pd.Timestamp('2026-11-15',tz='UTC')


def weighted_levels(y,valid,counts,alpha,scale):
    """Observed-count-weighted level; scale=0 gives ordinary smoothing."""
    out=np.full(len(y),np.nan);level=np.nan
    for i in range(len(y)):
        out[i]=level
        if valid[i]:
            weight=alpha if scale==0 else alpha*counts[i]/(counts[i]+scale)
            level=y[i] if np.isnan(level) else weight*y[i]+(1-weight)*level
        else:level=np.nan
    return out


def main():
    settings=json.loads((ROOT/'research/fresh_forecast_validation/protocol.json').read_text())['frozen_settings']
    with sqlite3.connect(DB) as db:
        requests=pd.read_sql_query('SELECT * FROM hours',db)
        posts=pd.read_sql_query('SELECT topic,uri,created_at,text FROM posts',db)
    requests['time']=pd.to_datetime(requests.start,utc=True)
    posts['time']=pd.to_datetime(posts.created_at,format='ISO8601',utc=True,errors='coerce')
    posts=posts.dropna(subset=['text','time']);posts=posts[posts.text.str.strip().str.len()>=10].copy()
    vad=SentimentIntensityAnalyzer();compound=posts.text.map(lambda text:vad.polarity_scores(text)['compound'])
    posts['score']=np.select([compound<=-.05,compound>=.05],[-1,1],0)
    index=pd.date_range(START,END-pd.Timedelta(hours=1),freq='h')
    test_start=int(index.get_loc(TEST));valid_start=int(index.get_loc(VALID));rows=[];coverage=[];hourly=[];selections={}
    for topic in TOPICS:
        req=requests[requests.topic==topic].set_index('time').reindex(index)
        req[['success','partial']]=req[['success','partial']].fillna({'success':0,'partial':1})
        sub=posts[posts.topic==topic]
        grouped=sub.groupby(sub.time.dt.floor('h')).score.agg(['mean','size'])
        series=req.join(grouped)
        series['usable']=series.success.eq(1)&series.partial.eq(0)&series['size'].ge(6)
        series['topic']=topic
        hourly.append(series.rename_axis('hour_utc').reset_index())
        y=series['mean'].where(series.usable).to_numpy();valid=series.usable.to_numpy()
        test_series=series.iloc[test_start:]
        coverage.append({'topic':topic,'hours_expected':len(index),'hours_requested':int(series.success.sum()),
                         'hours_without_cursor':int((series.success.eq(1)&series.partial.eq(0)).sum()),
                         'hours_usable':int(series.usable.sum()),'test_hours':len(test_series),
                         'test_no_cursor':int((test_series.success.eq(1)&test_series.partial.eq(0)).sum()),
                         'test_usable':int(test_series.usable.sum()),'cleaned_posts':len(sub),
                         'test_cleaned_posts':int(sub.time.ge(TEST).sum())})
        for horizon in HORIZONS:
            levels=exponential_levels(y,valid,settings[str(horizon)]['ses_alpha'])
            # Topic-specific parameters are chosen only on the earlier validation
            # interval. A tuned ordinary smoother provides a fair reference.
            val_origins=[i for i in range(valid_start,test_start-horizon+1)
                         if valid[i-24:i].all() and valid[i+horizon-1]]
            counts=series['size'].fillna(0).to_numpy()
            tuned={}
            if val_origins:
                for kind in ('tuned_smoothing','count_weighted_smoothing'):
                    candidates=[]
                    for alpha in (.01,.03,.1,.3,.6):
                        for scale in ((0,) if kind=='tuned_smoothing' else (3,10,30)):
                            values=weighted_levels(y,valid,counts,alpha,scale)
                            err=float(np.mean([abs(values[i]-y[i+horizon-1]) for i in val_origins]))
                            candidates.append((err,alpha,scale,values))
                    best=min(candidates,key=lambda item:item[:3]);tuned[kind]=best[3]
                    selections[f'{topic}/{horizon}/{kind}']={'validation_mae':best[0],'alpha':best[1],'count_scale':best[2],'origins':len(val_origins)}
            for i in range(test_start,len(index)-horizon+1):
                target=i+horizon-1
                if not valid[i-24:i].all() or not valid[target]:continue
                try:X,train=training(y,valid,i,horizon)
                except ValueError:continue
                estimates={'ridge_direct':ridge(X,train,feat(y,i),settings[str(horizon)]['ridge_alpha']),
                           'simple_exponential_smoothing':levels[i], 'last_value':y[i-1],
                           'previous_day':y[target-24], 'trailing_mean_24':float(np.mean(y[i-24:i])),
                           'historical_mean':float(np.mean(y[:i][valid[:i]]))}
                estimates.update({kind:values[i] for kind,values in tuned.items()})
                for method,value in estimates.items():
                    rows.append({'topic':topic,'horizon_hours':horizon,'origin_utc':index[i].isoformat(),
                                 'target_utc':index[target].isoformat(),'method':method,'actual':y[target],
                                 'prediction':value,'target_posts':int(series['size'].iloc[target])})
    OUT.mkdir(parents=True,exist_ok=True)
    pd.concat(hourly,ignore_index=True).to_csv(OUT/'hourly_series.csv',index=False)
    pd.DataFrame(coverage).to_csv(OUT/'coverage.csv',index=False)
    results=pd.DataFrame(rows)
    if results.empty:raise ValueError('No eligible forecast origins; check coverage.csv')
    results.to_csv(OUT/'predictions.csv',index=False)
    metrics=[]
    for (topic,horizon,method),g in results.groupby(['topic','horizon_hours','method']):
        e=g.prediction-g.actual
        metrics.append({'topic':topic,'horizon_hours':horizon,'method':method,'n':len(g),
                        'mae':float(e.abs().mean()),'rmse':float(np.sqrt(np.mean(e**2))),
                        'bias':float(e.mean())})
    pd.DataFrame(metrics).to_csv(OUT/'metrics.csv',index=False)
    protocol={'topics':list(TOPICS),'test_start':TEST.isoformat(),'end_exclusive':END.isoformat(),
              'topic_choice':'Music and weather chosen after three-window activity pilot; not random topics.',
              'sampling':'First UTC minute per hour, English Bluesky search; successful no-cursor responses do not certify complete index coverage.',
              'frozen_settings_from_original_ai':settings,
              'exploratory_topic_tuned_smoothing':selections,
              'evaluation':'Rolling forecast origins; ridge coefficients and SES level update using only already observed values; hyperparameters fixed from AI. Target and previous 24 hours need >=6 cleaned posts and uncapped successful requests.',
              'limitations':['four test days','one-minute sample not whole-hour','coverage exclusions can bias evaluation','VADER scores are not independent human sentiment labels','each topic has its own target scale and may have different evaluated hours','topics chosen by pilot'],
              'coverage':coverage}
    (OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
    print(json.dumps(coverage,indent=2));print(pd.DataFrame(metrics).query('horizon_hours==1').to_string(index=False))

if __name__=='__main__':main()
