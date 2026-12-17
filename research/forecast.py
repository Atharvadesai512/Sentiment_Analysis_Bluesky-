"""Run a complete matched forecast grid only after checkpoint D."""
import json
import numpy as np
import pandas as pd
from research.common import R, EXP, CONFIG, sha, manifest, metadata, export
from research.guard import verify
from research.scoring import PROC
from research.windows import eligible,history_matrix
from research.analysis.make_tables import NEW,OLD,aligned
from research.forecasters import Forecasters

COLUMNS=["topic","day","hour","classifier","method","posts","prediction","actual","ae","se","window_id","backfilled"]


def run_series(df,names,model,threshold=12,target=12,cutoff=None):
    raw=[]; totals=[]; exclusions=[]
    for topic,g in df.groupby("topic"):
        g=g.sort_values("hour").reset_index(drop=True)
        times=pd.to_datetime(g.hour,utc=True)
        masks=[g.usable.ge(threshold).to_numpy()]
        delayed=g["backfilled"] if "backfilled" in g else pd.Series(False,index=g.index)
        affected=delayed.rolling(25,min_periods=1).max().astype(bool)
        key="actual" if target==12 else f"target{target}"
        for c in names:
            masks.append(np.isfinite(g[[f"{c}_{v}" for v in ("six","twelve",key)]].to_numpy()).all(axis=1))
        all_ix=eligible(times,masks)
        ix=np.array([i for i in all_ix[1:] if cutoff is None or times.iloc[i]>=cutoff],dtype=int)
        totals.append(dict(topic=topic,threshold=threshold,target=target,scored=int(np.logical_and.reduce(masks).sum()),
                   valid_25=len(all_ix),forecast_windows=len(ix),evaluated_days=times.iloc[ix].dt.date.nunique()))
        usable=set(ix)
        for i,h in enumerate(times):
            if i in usable:
                reason="evaluated"
            elif cutoff is not None and h<cutoff:
                reason="historical training"
            elif not masks[0][i]:
                status=g.status[i] if "status" in g else "complete"
                reason=status if status!="complete" else "too few posts"
            elif not all(a[i] for a in masks[1:]):
                reason="invalid classifier"
            elif i<24:
                reason="warm-up"
            elif i in all_ix:
                reason="ridge initialization"
            else:
                reason="incomplete history"
            exclusions.append(dict(topic=topic,day=str(h.date()),hour=h,reason=reason,backfilled=affected[i]))
        if not len(ix):
            continue
        counts=history_matrix(g.usable.to_numpy(),ix)
        for c in names:
            actual=g[c+"_"+key].to_numpy()
            for arm,s in [(6,"six"),(12,"twelve")]:
                y=g[c+"_"+s].to_numpy()
                x=history_matrix(y,ix)
                preds=model.predict(x,counts)
                preds["last_value"]=y[ix-1]
                # Materialize each feature vector once, preserving the archived ridge fit.
                from sentiment.forecast_sampled_28days import feat,ridge
                features=np.stack([feat(y,i) for i in all_ix])
                outcomes=actual[all_ix]
                preds["ridge"]=[ridge(features[:j],outcomes[:j],features[j],10)
                                for j in np.searchsorted(all_ix,ix)]
                for method,values in preds.items():
                    for i,v in zip(ix,values,strict=True):
                        ae=abs(float(v)-actual[i])
                        raw.append((topic,str(times[i].date()),str(times[i]),c,method,arm,float(v),actual[i],ae,ae**2,topic+"@"+times[i].isoformat(),affected[i]))
    f=pd.DataFrame(raw,columns=COLUMNS)
    aligned(f,names)
    if len(f)!=sum(t["forecast_windows"] for t in totals)*len(names)*8:
        raise RuntimeError("Incomplete run")
    return f,pd.DataFrame(totals),pd.DataFrame(exclusions)


def main():
    from research.checkpoints import check_files,check_calendar
    cfg,freeze=verify(True)
    if check_files(PROC,["hourly.csv"],CONFIG)["freeze"]!=freeze:
        raise ValueError("Scored data belongs to another freeze")
    f=pd.read_csv(PROC/"hourly.csv")
    check_calendar(f,cfg)
    models=Forecasters()
    for spec in [dict(name="main",threshold=12,target=12),*cfg["sensitivity"]]:
        mode=spec["name"]
        series=f.copy()
        if mode in ("no_holidays","no_backfill"):
            remove=series.day.isin(cfg["holidays"]) if mode=="no_holidays" else series.backfilled
            series.loc[remove,"usable"]=0
            series.loc[remove,"status"]=mode
        folder=NEW/mode
        folder.mkdir(exist_ok=True,parents=True)
        pred,counts,reasons=run_series(series,cfg["classifiers"],models,spec["threshold"],spec["target"])
        meta=metadata()
        for name,frame in dict(predictions=pred,eligibility=counts,inclusion=reasons).items():
            export(frame,folder/(name+".csv"),meta,variant=mode)
        manifest(folder,freeze=freeze,scope="short_exploratory" if mode=="main" else "exploratory sensitivity",
                 hourly_sha256=sha(PROC/"hourly.csv"))
