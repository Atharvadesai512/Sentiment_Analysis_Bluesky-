"""Score matched six-post topic samples and evaluate frozen one-hour forecasts."""
import hashlib
import json
import os
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from chronos import Chronos2Pipeline
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from forecast_sampled_28days import feat, ridge, training

ROOT=Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/'venv/Lib/site-packages'))
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

OUT=ROOT/'research/frozen_dual_sentiment'
DB=ROOT/'data/forecast_extension/topic_samples.sqlite'
ROBERTA=Path.home()/'.cache/huggingface/hub/models--cardiffnlp--twitter-roberta-base-sentiment-latest/snapshots/3216a57f2a0d9c45a2e6c20157c20c49fb4bf9c7'
CHRONOS=ROOT/'.cache/chronos-model'
ADAPTER=ROOT/'.cache/chronos-count-finetune/lr5e-5_steps40/finetuned-ckpt'
START=pd.Timestamp('2026-11-01',tz='UTC')
TEST=pd.Timestamp('2026-12-03T12:00:00Z')
END=pd.Timestamp('2026-12-03T15:00:00Z')


def verify_frozen():
    manifest=json.loads((OUT/'frozen_manifest.json').read_text(encoding='utf-8'))
    for name, expected in manifest['file_sha256'].items():
        h=hashlib.sha256()
        with open(name,'rb') as f:
            for b in iter(lambda:f.read(2**20),b''):h.update(b)
        if h.hexdigest()!=expected:raise ValueError(f'Frozen input changed: {name}')


def main():
    os.environ.setdefault('USE_TF','0')
    torch.set_num_threads(4)
    verify_frozen()
    with sqlite3.connect(DB) as db:
        db.execute('CREATE TABLE IF NOT EXISTS dual_labels(uri TEXT PRIMARY KEY, text_sha TEXT, vader INTEGER, roberta INTEGER, revision TEXT)')
        posts=pd.read_sql_query('SELECT topic,uri,created_at,text FROM posts',db)
        requests=pd.read_sql_query('SELECT topic,start,success,partial FROM hours',db)
        posts['time']=pd.to_datetime(posts.created_at,format='ISO8601',utc=True,errors='coerce')
        posts=posts.dropna(subset=['time','text'])
        posts=posts[(posts.time>=START)&(posts.time<END)&(posts.text.str.strip().str.len()>=10)].copy()
        posts['hour']=posts.time.dt.floor('h')
        counts=posts.groupby(['topic','hour']).size().rename('count')
        posts['selection_hash']=posts.uri.map(lambda x:hashlib.sha256(x.encode()).hexdigest())
        chosen=posts.sort_values(['topic','hour','selection_hash']).groupby(['topic','hour'],sort=False).head(6).copy()
        existing={x[0]:(x[1],x[2],x[3],x[4]) for x in db.execute('SELECT uri,text_sha,vader,roberta,revision FROM dual_labels')}
        pending=[]; seen=set()
        for row in chosen.itertuples():
            fingerprint=hashlib.sha256(row.text.encode()).hexdigest()
            if row.uri not in seen and (row.uri not in existing or existing[row.uri][0]!=fingerprint or existing[row.uri][3]!='3216a57f2a0d9c45a2e6c20157c20c49fb4bf9c7'):
                pending.append((row.uri,row.text,fingerprint))
            seen.add(row.uri)
        print('Selected topic-post observations:',len(chosen),'unique posts to score:',len(pending),flush=True)
        if pending:
            tokenizer=AutoTokenizer.from_pretrained(ROBERTA,local_files_only=True)
            model=AutoModelForSequenceClassification.from_pretrained(ROBERTA,local_files_only=True).eval()
            mapping={int(k):{'negative':-1,'neutral':0,'positive':1}[v.lower()] for k,v in model.config.id2label.items()}
            vader=SentimentIntensityAnalyzer()
            for offset in range(0,len(pending),32):
                batch=pending[offset:offset+32];texts=[x[1] for x in batch]
                with torch.inference_mode():
                    inputs=tokenizer(texts,padding=True,truncation=True,max_length=128,return_tensors='pt')
                    ids=model(**inputs).logits.argmax(dim=1).tolist()
                vals=[]
                for (uri,text,sha),i in zip(batch,ids):
                    s=vader.polarity_scores(text)['compound'];v=-1 if s<=-.05 else (1 if s>=.05 else 0)
                    vals.append((uri,sha,v,mapping[i],'3216a57f2a0d9c45a2e6c20157c20c49fb4bf9c7'))
                db.executemany('INSERT OR REPLACE INTO dual_labels VALUES (?,?,?,?,?)',vals);db.commit()
                if offset%640==0:print('Classified',min(offset+32,len(pending)),'/',len(pending),flush=True)
            del model
        labels=pd.read_sql_query('SELECT uri,vader,roberta FROM dual_labels',db)
    chosen=chosen.merge(labels,on='uri',how='left',validate='many_to_one')
    if chosen[['vader','roberta']].isna().any().any():raise ValueError('Missing model predictions')
    requests['hour']=pd.to_datetime(requests.start,utc=True)
    index=pd.date_range(START,END-pd.Timedelta(hours=1),freq='h')
    scores=[];coverage=[]
    for topic in ['music','weather']:
        req=requests[requests.topic.eq(topic)].set_index('hour').reindex(index)
        if req.index.has_duplicates:raise ValueError('Duplicate request hours')
        group=chosen[chosen.topic.eq(topic)].groupby('hour').agg(vader=('vader','mean'),roberta=('roberta','mean'),selected=('uri','size'))
        g=req.join(group).join(counts.loc[topic])
        g['usable']=g.success.eq(1)&g.partial.eq(0)&g['count'].ge(6)&g.selected.eq(6)
        g['topic']=topic;g.index.name='hour_utc';scores.append(g.reset_index())
        f=g.loc[(g.index>=TEST)&(g.index<END)]
        coverage.append({'topic':topic,'hours_expected':len(f),'success':int(f.success.eq(1).sum()),
                         'success_no_cursor':int((f.success.eq(1)&f.partial.eq(0)).sum()),
                         'usable':int(f.usable.sum()),'cleaned_posts':int(f['count'].fillna(0).sum())})
    hourly=pd.concat(scores,ignore_index=True);hourly.to_csv(OUT/'hourly_series.csv',index=False)
    pd.DataFrame(coverage).to_csv(OUT/'coverage.csv',index=False)
    keys=[];baseline=[];contexts=[]
    for topic in ['music','weather']:
        g=hourly[hourly.topic.eq(topic)].reset_index(drop=True)
        valid=g.usable.to_numpy(dtype=bool)
        for classifier in ['vader','roberta']:
            y=g[classifier].where(g.usable).to_numpy(); n=g['count'].to_numpy()
            for i in np.flatnonzero((g.hour_utc>=TEST)&(g.hour_utc<END)):
                if i<24 or not valid[i] or not valid[i-24:i].all():continue
                try: X,ys=training(y,valid,i,1)
                except ValueError:continue
                item=len(keys);origin=index[i]
                keys.append({'topic':topic,'classifier':classifier,'origin_utc':origin,'target_utc':origin,'actual':y[i]})
                baseline.extend([{'item_id':item,'method':'ridge_direct','prediction':ridge(X,ys,feat(y,i),10.)},
                                 {'item_id':item,'method':'last_value','prediction':float(y[i-1])}])
                contexts.append(pd.DataFrame({'item_id':str(item),'timestamp':index[i-24:i].tz_localize(None),
                                              'target':y[i-24:i],'post_count':n[i-24:i]}))
    if not keys:
        (OUT/'no_eligible_forecasts.txt').write_text('No matched eligible fresh origins. See coverage.csv.',encoding='utf-8')
        print('No eligible fresh origins.',flush=True);return
    targets=pd.DataFrame(keys);frame=pd.concat(contexts,ignore_index=True);outputs=[pd.DataFrame(baseline)]
    for method,path in [('chronos_original_counts',CHRONOS),('chronos_weather_finetuned_counts',ADAPTER)]:
        print('Forecasting:',method,flush=True)
        model=Chronos2Pipeline.from_pretrained(str(path),device_map='cpu',local_files_only=True)
        result=model.predict_df(frame,prediction_length=1,quantile_levels=[0.5],context_length=24,batch_size=16,cross_learning=False)
        result['item_id']=result.item_id.astype(int)
        result['timestamp']=pd.to_datetime(result.timestamp,utc=True)
        result=result.merge(targets.reset_index().rename(columns={'index':'item_id'}),on='item_id',validate='one_to_one')
        assert result.timestamp.eq(result.target_utc).all()
        outputs.append(pd.DataFrame({'item_id':result.item_id,'method':method,'prediction':result['0.5']}))
        del model
    pred=pd.concat(outputs,ignore_index=True).merge(targets.reset_index().rename(columns={'index':'item_id'}),on='item_id',validate='many_to_one')
    assert not pred.duplicated(['item_id','method']).any() and pred.groupby('item_id').method.nunique().eq(4).all()
    verify_frozen()
    pred.to_csv(OUT/'predictions.csv',index=False)
    metrics=[]
    for (topic,classifier,method),g in pred.groupby(['topic','classifier','method']):
        err=g.prediction-g.actual
        metrics.append({'topic':topic,'classifier':classifier,'method':method,'n':len(g),
                        'mae':float(err.abs().mean()),'rmse':float(np.sqrt((err**2).mean()))})
    pd.DataFrame(metrics).to_csv(OUT/'metrics.csv',index=False)
    print('Coverage:');print(pd.DataFrame(coverage).to_string(index=False))
    print('Metrics (three-hour exploratory test):');print(pd.DataFrame(metrics).to_string(index=False))


if __name__=='__main__':main()
