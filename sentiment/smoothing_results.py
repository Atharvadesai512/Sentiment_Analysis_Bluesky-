"""Join smoothing with earlier ridge forecasts and prepare a compact figure."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'research/sample_size_smoothing'
sys.path.append(str(ROOT/'venv/Lib/site-packages'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def main():
    smooth=pd.read_csv(OUT/'predictions.csv')
    smooth=smooth[(smooth.sample_size=='all') & (smooth.seed==11) & (smooth.method=='simple_exponential_smoothing')]
    ridge=pd.read_csv(ROOT/'research/forecast_sampled_vader_full/predictions.csv')
    ridge=ridge[ridge.method=='ridge_direct']
    matched=smooth.merge(ridge,on=['horizon_hours','origin_utc','target_utc'],suffixes=('_smoothing','_ridge'),validate='one_to_one')
    if len(matched)!=len(smooth) or len(matched)!=len(ridge) or not np.allclose(matched.actual_smoothing,matched.actual_ridge):
        raise ValueError('Forecasts must share identical origins and targets')
    matched['day']=pd.to_datetime(matched.target_utc,utc=True).dt.date.astype(str)
    rows=[]
    for horizon,g in matched.groupby('horizon_hours'):
        delta=(g.prediction_smoothing-g.actual_smoothing).abs()-(g.prediction_ridge-g.actual_ridge).abs()
        daily=pd.DataFrame({'day':g.day,'delta':delta}).groupby('day').delta.agg(['sum','count'])
        rng=np.random.default_rng(42);ix=rng.integers(0,len(daily),size=(5000,len(daily)))
        boot=daily['sum'].to_numpy()[ix].sum(axis=1)/daily['count'].to_numpy()[ix].sum(axis=1)
        rows.append({'horizon_hours':int(horizon),'n':len(g),'days':len(daily),
                     'ses_mae':float((g.prediction_smoothing-g.actual_smoothing).abs().mean()),
                     'ridge_mae':float((g.prediction_ridge-g.actual_ridge).abs().mean()),
                     'mae_difference_ses_minus_ridge':float(delta.mean()),
                     'day_bootstrap_lower':float(np.quantile(boot,.025)),
                     'day_bootstrap_upper':float(np.quantile(boot,.975))})
    pd.DataFrame(rows).to_csv(OUT/'smoothing_vs_ridge.csv',index=False)
    sample=pd.read_csv(OUT/'sample_error_summary.csv').set_index('sample_size')
    labels=['2','4','6','12','all'];values=[sample.loc[k,'mean_reference_mae'] for k in labels]
    fig,ax=plt.subplots(figsize=(6.6,3.7),layout='constrained')
    bars=ax.bar(labels,values,color=['#295d8a']*4+['#8793a0'])
    ax.bar_label(bars,fmt='%.3f',padding=3,fontsize=9)
    ax.set_ylabel('Mean absolute difference from all-post score')
    ax.set_xlabel('Posts per sampled minute (up to)')
    ax.set_title('Sample size and VADER score stability')
    ax.set_ylim(0,max(values)*1.2);ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
    fig.savefig(OUT/'sample_size_error.png',dpi=220)
    print(pd.DataFrame(rows).to_string(index=False))

if __name__=='__main__':main()
