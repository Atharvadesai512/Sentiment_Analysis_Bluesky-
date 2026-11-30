"""Evaluate the old VADER forecast on a later, separately collected period."""
from pathlib import Path
import json
import sqlite3
import sys
import numpy as np
import pandas as pd
from forecast_sentiment import ROOT, SOURCE, LAGS, features

# The VADER distribution is pure Python; also support the project's earlier venv.
sys.path.append(str(ROOT/'venv/Lib/site-packages'))
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer


def forecast(xtrain,ytrain,x,alpha):
    mu=xtrain.mean(axis=0);sd=xtrain.std(axis=0);sd[sd<1e-12]=1
    X=np.column_stack([np.ones(len(xtrain)),(xtrain-mu)/sd])
    penalty=np.eye(X.shape[1])*alpha;penalty[0,0]=0
    w=np.linalg.solve(X.T@X+penalty,X.T@ytrain)
    return float(np.clip(np.r_[1,(x-mu)/sd]@w,-1,1))


def main():
    database=ROOT/'data/forecast_extension/collection.sqlite'
    with sqlite3.connect(database) as conn:
        posts=pd.read_sql_query('SELECT uri,created_at,text FROM posts',conn)
        windows=pd.read_sql_query('SELECT * FROM windows',conn)
    windows['time']=pd.to_datetime(windows.start,utc=True)
    posts['time']=pd.to_datetime(posts.created_at,utc=True,format='ISO8601',errors='coerce')
    posts=posts.dropna(subset=['text','time'])
    posts=posts[posts.text.str.strip().str.len()>=10].copy()
    prior_uris=set(pd.read_csv(ROOT/'data/cleaned_posts.csv',usecols=['uri']).uri)
    overlap=int(posts.uri.isin(prior_uris).sum())
    analyzer=SentimentIntensityAnalyzer()
    compound=posts.text.map(lambda t:analyzer.polarity_scores(t)['compound'])
    posts['score']=np.select([compound<=-.05,compound>=.05],[-1,1],0)
    hourly=posts.groupby(posts.time.dt.floor('h')).agg(net_sentiment=('score','mean'),posts=('score','size'))
    flags=windows.groupby(windows.time.dt.floor('h')).agg(windows=('success','size'),success=('success','sum'),truncated=('truncated','sum'))
    hourly=flags.join(hourly).sort_index()
    hourly=hourly[(hourly.windows==4)&(hourly.success==4)&hourly.net_sentiment.notna()]
    # Start only with a continuous complete sequence; a first-page search is still partial.
    if len(hourly)<26 or not (hourly.index.to_series().diff().dropna()==pd.Timedelta(hours=1)).all():
        raise ValueError('Need at least 26 contiguous hours with four successful windows each')
    old=pd.read_csv(SOURCE);old=old[old.model=='VADER'].sort_values('period_start_utc').net_sentiment.to_numpy()
    alpha=json.loads((ROOT/'research/forecast/protocol.json').read_text())['models']['VADER']['selected_alpha']
    old_x=np.vstack([features(old,i) for i in range(max(LAGS),len(old))]);old_y=old[max(LAGS):]
    new=hourly.net_sentiment.to_numpy();rows=[]
    for i in range(24,len(new)):
        # Never bridge the data gap; only form lagged rows within each period.
        xnew=np.vstack([features(new,j) for j in range(24,i)]) if i>24 else np.empty((0,old_x.shape[1]))
        ynew=new[24:i]
        pred=forecast(np.vstack([old_x,xnew]),np.r_[old_y,ynew],features(new,i),alpha)
        for method,value in [('ridge_transfer',pred),('last_value',new[i-1]),('previous_day',new[i-24]),('trailing_mean_3',new[i-3:i].mean())]:
            rows.append({'timestamp_utc':hourly.index[i].isoformat(),'actual':new[i],'method':method,'prediction':value,'window_truncated':int(hourly.truncated.iloc[i])})
    out=ROOT/'research/forecast_extension';out.mkdir(parents=True,exist_ok=True)
    hourly.rename_axis('hour_utc').to_csv(out/'hourly_vader.csv')
    result=pd.DataFrame(rows);result.to_csv(out/'predictions.csv',index=False)
    summary=[]
    for method,g in result.groupby('method'):
        e=g.prediction-g.actual;summary.append({'method':method,'n':len(g),'mae':float(e.abs().mean()),'rmse':float(np.sqrt(np.mean(e**2)))})
    pd.DataFrame(summary).to_csv(out/'metrics.csv',index=False)
    meta={'posts_after_cleaning':len(posts),'uri_overlap_with_original_cleaned':overlap,'hours':len(hourly),'evaluation_hours':len(new)-24,'alpha_from_original_validation':alpha,
          'start':hourly.index.min().isoformat(),'end_inclusive':hourly.index.max().isoformat(),
          'partial_hours':int(hourly.truncated.gt(0).sum()),'sampling':'first page per 15-minute window; pagination unavailable; all flagged windows may omit results',
          'evaluation':'Old historical VADER series plus expanding labeled-by-VADER new period; 24-hour new-period warm-up; gap is never used as a lag',
          'limitations':['new scores are VADER outputs, not human labels','short horizon and first-page sample selection limit generalization','RoBERTa and BiLSTM were not evaluated on this later sample','later-period updating uses earlier observed later-period scores']}
    (out/'protocol.json').write_text(json.dumps(meta,indent=2))
    print(json.dumps(meta,indent=2));print(pd.DataFrame(summary).to_string(index=False))

if __name__=='__main__':main()
