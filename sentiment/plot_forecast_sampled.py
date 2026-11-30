"""Generate an aggregate figure from the four-week forecasting comparison."""
import sys
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/'venv/Lib/site-packages'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

out=ROOT/'research/forecast_sampled_28days'
m=pd.read_csv(out/'metrics.csv')
fig,axes=plt.subplots(1,2,figsize=(9,3.6),sharey=True,layout='constrained')
for ax,series in zip(axes,['vader','roberta']):
    for method,label in [('ridge_direct','Lagged ridge'),('last_value','Previous hour'),('trailing_mean_24','24-hour mean'),('historical_mean','Historical mean')]:
        d=m[(m.series==series)&(m.method==method)].sort_values('horizon_hours')
        ax.plot(d.horizon_hours,d.mae,marker='o',label=label)
    ax.set_title(series.upper());ax.set_xlabel('Forecast horizon (hours)');ax.set_xticks([1,3,6,24]);ax.grid(axis='y',alpha=.25)
axes[0].set_ylabel('Test MAE (sentiment score)');axes[1].legend(fontsize=7)
fig.suptitle('Forecasts of sampled-minute classifier scores',fontsize=11)
fig.savefig(out/'forecast_comparison.png',dpi=220)
