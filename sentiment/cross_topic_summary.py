"""Generate descriptive paired-day comparisons and a cross-topic figure."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'research/cross_topic_forecast'
sys.path.append(str(ROOT/'venv/Lib/site-packages'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    data=pd.read_csv(OUT/'predictions.csv')
    data['day']=pd.to_datetime(data.target_utc,utc=True).dt.date.astype(str)
    rows=[]
    for (topic,horizon),g in data.groupby(['topic','horizon_hours']):
        keys=['origin_utc','target_utc','day']
        pred=g.pivot(index=keys,columns='method',values='prediction')
        actual=g.drop_duplicates(keys).set_index(keys).actual
        error=pred.sub(actual,axis=0).abs()
        for left,right in [('count_weighted_smoothing','tuned_smoothing'),('ridge_direct','last_value'),
                           ('ridge_direct','trailing_mean_24'),('simple_exponential_smoothing','trailing_mean_24')]:
            if left not in error or right not in error:continue
            delta=(error[left]-error[right]).dropna()
            days=delta.groupby(level='day').agg(['sum','count'])
            rng=np.random.default_rng(42);idx=rng.integers(0,len(days),size=(5000,len(days)))
            boot=days['sum'].to_numpy()[idx].sum(axis=1)/days['count'].to_numpy()[idx].sum(axis=1)
            rows.append({'topic':topic,'horizon_hours':int(horizon),'left':left,'right':right,'n':len(delta),'days':len(days),
                         'mae_difference':float(delta.mean()),'bootstrap_2_5':float(np.quantile(boot,.025)),
                         'bootstrap_97_5':float(np.quantile(boot,.975))})
    pd.DataFrame(rows).to_csv(OUT/'paired_day_bootstrap.csv',index=False)
    metrics=pd.read_csv(OUT/'metrics.csv')
    fig,axes=plt.subplots(1,2,figsize=(9,3.7),sharey=True,layout='constrained')
    for ax,topic in zip(axes,['music','weather']):
        for method,label in [('last_value','Previous hour'),('trailing_mean_24','24-hour mean'),
                             ('ridge_direct','Ridge'),('tuned_smoothing','Tuned smoothing'),
                             ('count_weighted_smoothing','Count-weighted smoothing')]:
            d=metrics[(metrics.topic==topic)&(metrics.method==method)].sort_values('horizon_hours')
            if not d.empty:ax.plot(d.horizon_hours,d.mae,marker='o',label=label)
        ax.set_title(topic.title());ax.set_xlabel('Forecast horizon (hours)');ax.set_xticks([1,3,6,24]);ax.grid(axis='y',alpha=.2)
    axes[0].set_ylabel('Mean absolute error');axes[1].legend(fontsize=7)
    fig.suptitle('Later-period sampled-minute VADER forecasts',fontsize=11)
    fig.savefig(OUT/'cross_topic_forecasts.png',dpi=220)
    print(pd.DataFrame(rows).query('horizon_hours == 1').to_string(index=False))


if __name__=='__main__':main()
