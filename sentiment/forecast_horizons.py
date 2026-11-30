"""Direct multi-horizon backtest on original historical classifier outputs."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from forecast_sentiment import ROOT, SOURCE, INITIAL_TRAIN, VALID_END, LAGS, ALPHAS, features

OUT = ROOT/'research/forecast_horizons'
HORIZONS = (1, 3, 6, 24)


def predict(values, origin, horizon, alpha):
    # At origin t, values through t-1 are known; targets for training must be < t.
    indices = np.arange(max(LAGS), origin-horizon+1)
    x = np.vstack([features(values, i) for i in indices])
    y = values[indices+horizon-1]
    mu=x.mean(axis=0); sd=x.std(axis=0); sd[sd < 1e-12]=1
    X=np.column_stack([np.ones(len(x)),(x-mu)/sd])
    reg=np.eye(X.shape[1])*alpha;reg[0,0]=0
    weights=np.linalg.solve(X.T@X+reg,X.T@y)
    return float(np.clip(np.r_[1,(features(values,origin)-mu)/sd]@weights,-1,1))


def main():
    data=pd.read_csv(SOURCE)
    rows=[]; choices={}
    for model in ['RoBERTa','VADER','BiLSTM']:
        f=data[data.model==model].sort_values('period_start_utc').reset_index(drop=True)
        v=f.net_sentiment.to_numpy(); assert len(v)==336 and np.isfinite(v).all()
        for h in HORIZONS:
            # Validation targets stay inside the validation interval.
            val=range(INITIAL_TRAIN,VALID_END-h+1)
            scores={a:np.mean([abs(predict(v,i,h,a)-v[i+h-1]) for i in val]) for a in ALPHAS}
            alpha=min(ALPHAS,key=lambda a:scores[a]);choices[f'{model}/{h}']={'alpha':alpha,'validation_mae':{str(k):float(w) for k,w in scores.items()}}
            for i in range(VALID_END, len(v)-h+1):
                target=i+h-1
                for method, estimate in [('last_value',v[i-1]), ('previous_day',v[target-24] if h<=24 else np.nan), ('ridge_direct',predict(v,i,h,alpha))]:
                    rows.append({'series':model,'horizon_hours':h,'origin_utc':f.period_start_utc.iloc[i],
                                 'target_utc':f.period_start_utc.iloc[target], 'method':method,
                                 'actual':v[target],'prediction':estimate,
                                 'target_uncapped':bool(f.fully_observed_uncapped.iloc[target])})
    frame=pd.DataFrame(rows); OUT.mkdir(parents=True,exist_ok=True)
    frame.to_csv(OUT/'predictions.csv',index=False)
    summary=[]
    for key, group in frame.groupby(['series','horizon_hours','method']):
        for subset,g in [('all',group),('uncapped_target',group[group.target_uncapped])]:
            if len(g):
                err=g.prediction-g.actual
                summary.append(dict(zip(['series','horizon_hours','method'],key))|{'subset':subset,'n':len(g),'mae':float(err.abs().mean()),'rmse':float(np.sqrt(np.mean(err**2)))})
    pd.DataFrame(summary).to_csv(OUT/'metrics.csv',index=False)
    (OUT/'protocol.json').write_text(json.dumps({'horizons':list(HORIZONS),'selection':choices,'evaluation':'Direct forecasts at rolling origins; only training examples whose target is known at each origin; 192-hour initial training, validation through hour 263, final test from hour 264. Test origins advance hourly.', 'limitations':['Prior 1h test was already inspected; this is exploratory, not a fresh holdout','72 hours test, overlapping multi-step targets','Target sentiment is classifier-generated','Uncapped subset is retrospective and past inputs can be capped']},indent=2))
    print(pd.DataFrame(summary).query("series == 'RoBERTa' and subset == 'all'").to_string(index=False))

if __name__=='__main__':main()
