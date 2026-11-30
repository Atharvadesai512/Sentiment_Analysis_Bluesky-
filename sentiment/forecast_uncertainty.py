"""Paired target-day bootstrap for forecast MAE differences versus ridge."""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser();p.add_argument('directory',type=Path);args=p.parse_args()
    data=pd.read_csv(args.directory/'predictions.csv');data['day']=pd.to_datetime(data.target_utc,utc=True).dt.date.astype(str)
    if 'series' not in data:data['series']='vader_all_posts'
    results=[]
    for (series,horizon),g in data.groupby(['series','horizon_hours']):
        pivot=g.pivot(index=['origin_utc','target_utc','day'],columns='method',values='prediction')
        actual=g.drop_duplicates(['origin_utc','target_utc']).set_index(['origin_utc','target_utc','day']).actual
        errors=pivot.sub(actual,axis=0).abs()
        for baseline in ['last_value','previous_day','trailing_mean_24','historical_mean']:
            if baseline not in errors:continue
            delta=errors['ridge_direct']-errors[baseline]
            daily=delta.groupby(level='day').agg(['sum','count'])
            rng=np.random.default_rng(42);idx=rng.integers(0,len(daily),size=(5000,len(daily)))
            samples=daily['sum'].to_numpy()[idx].sum(axis=1)/daily['count'].to_numpy()[idx].sum(axis=1)
            results.append({'series':series,'horizon_hours':int(horizon),'baseline':baseline,'n':int(len(delta)),
                            'target_days':len(daily),'mae_difference_ridge_minus_baseline':float(delta.mean()),
                            'bootstrap_2_5':float(np.quantile(samples,.025)),'bootstrap_97_5':float(np.quantile(samples,.975))})
    out=pd.DataFrame(results);out.to_csv(args.directory/'paired_day_bootstrap.csv',index=False)
    print(out.to_string(index=False))

if __name__=='__main__':main()
