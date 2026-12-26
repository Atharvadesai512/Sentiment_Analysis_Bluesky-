"""Summarize matched fresh-period forecast errors and produce a figure."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'research/fresh_forecast_validation'
sys.path.append(str(ROOT/'venv/Lib/site-packages'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    results=pd.read_csv(OUT/'predictions.csv')
    results['day']=pd.to_datetime(results.target_utc,utc=True).dt.date.astype(str)
    comparison=[]
    for horizon,group in results.groupby('horizon_hours'):
        index=['origin_utc','target_utc','day']
        pred=group.pivot(index=index,columns='method',values='prediction')
        actual=group.drop_duplicates(index).set_index(index).actual
        error=pred.sub(actual,axis=0).abs()
        for left,right in [('ridge_direct','last_value'),('simple_exponential_smoothing','last_value'),
                           ('simple_exponential_smoothing','trailing_mean_24'),
                           ('simple_exponential_smoothing','ridge_direct')]:
            delta=error[left]-error[right]
            daily=delta.groupby(level='day').agg(['sum','count'])
            rng=np.random.default_rng(42)
            sample=rng.integers(0,len(daily),size=(5000,len(daily)))
            estimates=daily['sum'].to_numpy()[sample].sum(axis=1)/daily['count'].to_numpy()[sample].sum(axis=1)
            comparison.append({'horizon_hours':horizon,'left':left,'right':right,'n':len(delta),'days':len(daily),
                               'mae_difference_left_minus_right':float(delta.mean()),
                               'bootstrap_2_5':float(np.quantile(estimates,.025)),
                               'bootstrap_97_5':float(np.quantile(estimates,.975))})
    pd.DataFrame(comparison).to_csv(OUT/'paired_day_bootstrap.csv',index=False)
    metrics=pd.read_csv(OUT/'metrics.csv')
    fig,ax=plt.subplots(figsize=(7,4),layout='constrained')
    for method,label in [('last_value','Previous hour'),('ridge_direct','Lagged ridge'),
                         ('simple_exponential_smoothing','Exponential smoothing'),('trailing_mean_24','24-hour mean')]:
        data=metrics[metrics.method.eq(method)].sort_values('horizon_hours')
        ax.plot(data.horizon_hours,data.mae,marker='o',label=label)
    ax.set_xticks([1,3,6,24]);ax.set_xlabel('Forecast horizon (hours)')
    ax.set_ylabel('Mean absolute error (net sentiment)')
    ax.set_title('Fresh period: sampled-minute VADER forecasts')
    ax.grid(axis='y',alpha=.25);ax.legend(fontsize=8)
    fig.savefig(OUT/'fresh_forecast_comparison.png',dpi=220)
    print(pd.DataFrame(comparison).query('horizon_hours == 1').to_string(index=False))


if __name__=='__main__':main()
