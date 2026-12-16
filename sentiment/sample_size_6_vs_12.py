"""Compare nested six and twelve post samples on common eligible windows."""
import argparse
import sqlite3
import hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from chronos import Chronos2Pipeline
from timestral import TimestralForecaster
import frozen_dual_sentiment as dual
from forecast_sampled_28days import evaluate, feat, ridge, training

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--shared-target', action='store_true',
                        help='Use twelve-post targets for both input sizes.')
    parser.add_argument('--output-dir', type=Path, help='Save a separate reproduction without changing historical outputs.')
    args = parser.parse_args()
    shared_target = args.shared_target
    np.random.seed(42)
    torch.manual_seed(42)
    torch.set_num_threads(4)
    root = dual.ROOT
    out = args.output_dir or root / 'research' / ('sample_size_shared_target' if shared_target else 'sample_size_6_vs_12')
    out.mkdir(exist_ok=True, parents=True)
    hours = pd.read_csv(root/'research/timestral_fresh_period/hourly_series.csv')
    cutoff = '2026-12-03 15:00:00'
    specs = {}
    coverage = []
    for topic, group in hours.groupby('topic'):
        group = group.reset_index(drop=True)
        valid = group.usable & group['count'].ge(12)
        eligible = valid & valid.shift().rolling(24).sum().eq(24)
        test = group.hour_utc.ge(cutoff)
        coverage.append(dict(topic=topic,test_hours=int(test.sum()),usable_12=int((valid&test).sum()),
                             matched=int((eligible&test).sum())))
        specs[topic] = (group, valid, eligible & test)
    pd.DataFrame(coverage).to_csv(out/'coverage.csv',index=False)
    print(coverage,flush=True)
    needed = set()
    for topic,(group,valid,test) in specs.items():
        if test.any():
            for i in np.flatnonzero(valid & valid.shift().rolling(24).sum().eq(24)):
                if i <= np.flatnonzero(test)[-1]:
                    needed.update((topic,t) for t in group.hour_utc.iloc[i-24:i+1])
    with sqlite3.connect(dual.DB.as_uri() + '?mode=ro', uri=True) as db:
        posts = pd.read_sql_query('SELECT topic,uri,created_at,text FROM posts',db)
        labels = pd.read_sql_query('SELECT uri,text_sha,vader,roberta FROM dual_labels',db)
    posts = posts[posts.text.str.strip().str.len().ge(10)].copy()
    posts['hour_utc'] = pd.to_datetime(posts.created_at,format='ISO8601',utc=True).dt.floor('h').dt.strftime('%Y-%m-%d %H:%M:%S+00:00')
    posts = posts.loc[[(t,h) in needed for t,h in zip(posts.topic,posts.hour_utc)]].copy()
    posts['order'] = posts.uri.map(lambda u: hashlib.sha256(u.encode()).hexdigest())
    posts = posts.sort_values(['topic','hour_utc','order']).groupby(['topic','hour_utc']).head(12).copy()
    posts['rank'] = posts.groupby(['topic','hour_utc']).cumcount()+1
    posts['text_sha'] = posts.text.map(lambda t: hashlib.sha256(t.encode()).hexdigest())
    posts = posts.merge(labels,on=['uri','text_sha'],how='left',validate='many_to_one')
    pending = posts[posts.roberta.isna()].drop_duplicates('uri')
    print('Additional posts to score',len(pending),flush=True)
    if len(pending):
        tokenizer = AutoTokenizer.from_pretrained(dual.ROBERTA,local_files_only=True)
        model = AutoModelForSequenceClassification.from_pretrained(dual.ROBERTA,local_files_only=True).eval()
        analyzer = dual.SentimentIntensityAnalyzer()
        new = []
        for i in range(0,len(pending),32):
            batch = pending.iloc[i:i+32]
            with torch.inference_mode():
                tokens = tokenizer(batch.text.tolist(),padding=True,truncation=True,max_length=128,return_tensors='pt')
                ids = model(**tokens).logits.argmax(dim=1).tolist()
            for row, label in zip(batch.itertuples(),ids):
                score = analyzer.polarity_scores(row.text)['compound']
                new.append((row.uri,row.text_sha,int(score>=.05)-int(score<=-.05),label-1))
            if i%640==0: print('Scored',min(i+32,len(pending)),flush=True)
        updates = pd.DataFrame(new,columns=labels.columns)
        labels = pd.concat([labels,updates]).drop_duplicates(['uri','text_sha'],keep='last')
        posts = posts.drop(columns=['vader','roberta']).merge(labels,on=['uri','text_sha'],how='left',validate='many_to_one')
        del model
    assert posts[['vader','roberta']].notna().all().all()
    chronos = Chronos2Pipeline.from_pretrained(str(dual.CHRONOS),device_map='cpu',local_files_only=True)
    timestral = TimestralForecaster.from_pretrained(root/'.cache/timestral-28m',local_files_only=True)
    rows = []
    common = posts.groupby(['topic','hour_utc'])[['vader','roberta']].mean()
    for size in (6,12):
        aggregates = posts[posts['rank']<=size].groupby(['topic','hour_utc'])[['vader','roberta']].mean()
        for topic,(group,valid,test) in specs.items():
            if not test.any(): continue
            aggregate = aggregates.loc[topic].reindex(group.hour_utc)
            for classifier in ('vader','roberta'):
                y = aggregate[classifier].to_numpy()
                usable = valid.to_numpy() & np.isfinite(y)
                target = common.loc[topic].reindex(group.hour_utc)[classifier].to_numpy() if shared_target else y
                if shared_target:
                    origins = []
                    for i in np.flatnonzero(test):
                        train_indices = [j for j in range(24,i)
                                         if usable[j] and usable[j-24:j].all()]
                        features, _ = training(y,usable,i,1)
                        origins.append((i,i,{'ridge_direct':ridge(features,target[train_indices],feat(y,i),10),
                                             'last_value':y[i-1]}))
                else:
                    origins = list(evaluate(y,usable,np.flatnonzero(test),1,10))
                assert len(origins)==test.sum()
                x = np.stack([y[i-24:i] for i,_,_ in origins]).astype('float32')[:,None,:]
                counts = np.stack([group['count'].iloc[i-24:i] for i,_,_ in origins]).astype('float32')[:,None,:]
                t = timestral.forecast(x,prediction_length=1,past_covariates=counts,clip_nonnegative=False).median.reshape(-1)
                inputs = [{'target':a[0],'past_covariates':{'count':b[0]}} for a,b in zip(x,counts)]
                q,_ = chronos.predict_quantiles(inputs,prediction_length=1,quantile_levels=[.5],context_length=24,batch_size=16)
                for j,(i,_,base) in enumerate(origins):
                    for method,prediction in dict(ridge=base['ridge_direct'],last_value=base['last_value'],
                                                  timestral=float(t[j]),chronos2=float(q[j].reshape(-1)[0])).items():
                        rows.append(dict(topic=topic,day=group.hour_utc[i][:10],hour=group.hour_utc[i],
                                         classifier=classifier,posts=size,method=method,actual=target[i],prediction=prediction))
    predictions = pd.DataFrame(rows)
    assert np.isfinite(predictions[['actual','prediction']]).all().all()
    assert predictions.groupby(['topic','hour']).size().eq(16).all()
    predictions.to_csv(out/'predictions.csv',index=False)
    predictions['ae'] = (predictions.actual-predictions.prediction).abs()
    predictions['se'] = predictions.ae**2
    for name, keys in [('daily',['topic','day']),('overall',['topic'])]:
        metrics = predictions.groupby(keys+['classifier','posts','method']).agg(n=('ae','size'),mae=('ae','mean'),rmse=('se','mean')).reset_index()
        metrics.rmse = np.sqrt(metrics.rmse)
        metrics.to_csv(out/f'{name}.csv',index=False)
        print(metrics.to_string(index=False),flush=True)

if __name__ == '__main__':
    main()
