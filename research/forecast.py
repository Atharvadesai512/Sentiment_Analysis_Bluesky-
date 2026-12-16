"""Run a complete matched forecast grid only after checkpoint D."""
import json
import numpy as np
import pandas as pd
from research.common import R, EXP, CONFIG, sha, manifest
from research.guard import verify
from research.scoring import PROC,historical_qwen
from research.windows import eligible,ridge_at,history_matrix
from research.analysis.make_tables import NEW,OLD,aligned
from research.forecasters import Forecasters

COLUMNS=["topic","day","hour","classifier","method","posts","prediction","actual","ae","se"]


def run_series(df,names,model,threshold=12,target=12,cutoff=None):
    raw=[]; totals=[]; exclusions=[]
    for topic,g in df.groupby("topic"):
        g=g.sort_values("hour").reset_index(drop=True)
        times=pd.to_datetime(g.hour,utc=True)
        masks=[g.usable.ge(threshold).to_numpy()]
        key="actual" if target==12 else "target8"
        for c in names:
            masks.append(np.isfinite(g[[f"{c}_{v}" for v in ("six","twelve",key)]].to_numpy()).all(axis=1))
        all_ix=eligible(times,masks)
        ix=np.array([i for i in all_ix[1:] if cutoff is None or times.iloc[i]>=cutoff],dtype=int)
        totals.append(dict(topic=topic,threshold=threshold,target=target,scored=int(np.logical_and.reduce(masks[1:]).sum()),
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
            exclusions.append(dict(topic=topic,day=str(h.date()),hour=h,reason=reason))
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
                preds["ridge"]=[ridge_at(y,actual,all_ix,i) for i in ix]
                for method,values in preds.items():
                    for i,v in zip(ix,values,strict=True):
                        ae=abs(float(v)-actual[i])
                        raw.append((topic,str(times[i].date()),str(times[i]),c,method,arm,float(v),actual[i],ae,ae**2))
    f=pd.DataFrame(raw,columns=COLUMNS)
    aligned(f,names)
    if len(f)!=sum(t["forecast_windows"] for t in totals)*len(names)*8:
        raise RuntimeError("Incomplete run")
    return f,pd.DataFrame(totals),pd.DataFrame(exclusions)


def main():
    cfg,freeze=verify(True)
    if sha(PROC/"hourly.csv")!=json.loads((PROC/"manifest.json").read_text())["sha256"]["hourly.csv"]:
        raise ValueError("Hourly file changed")
    f=pd.read_csv(PROC/"hourly.csv")
    if set(f.topic)!=set(cfg["topics"]) or not f.groupby("topic").size().eq(24*cfg["days"]).all():
        raise ValueError("Incomplete topic calendar")
    models=Forecasters()
    for mode,minimum,n in [("main",12,12),("strict20",20,12),("target8",12,8)]:
        folder=NEW/mode
        folder.mkdir(exist_ok=True,parents=True)
        pred,counts,reasons=run_series(f,cfg["classifiers"],models,minimum,n)
        pred.to_csv(folder/"predictions.csv",index=False)
        counts.to_csv(folder/"eligibility.csv",index=False)
        reasons.to_csv(folder/"inclusion.csv",index=False)
        manifest(folder,freeze=freeze,scope="confirmatory" if mode=="main" else "exploratory sensitivity",
                 hourly_sha256=sha(PROC/"hourly.csv"))
    old=historical_qwen()
    if old is not None:
        out=EXP/"qwen_exploratory"
        out.mkdir(exist_ok=True,parents=True)
        q,_,_=run_series(old,["qwen"],models,cutoff=pd.Timestamp("2026-12-03T15:00Z"))
        base=pd.read_csv(OLD/"predictions.csv")
        common=set(q.hour)&set(base.hour)
        merged=pd.concat([base[base.hour.isin(common)],q[q.hour.isin(common)]],ignore_index=True)
        merged["ae"]=(merged.prediction-merged.actual).abs()
        merged["se"]=merged.ae**2
        aligned(merged,cfg["classifiers"])
        merged.to_csv(out/"predictions.csv",index=False)
        from research.analysis.make_tables import calculate
        for name,t in calculate(merged,["music","weather"],cfg["classifiers"]).items():
            t.to_csv(out/(name+".csv"),index=False)
        manifest(out,scope="exploratory December",matched=len(common),excluded_from_44=44-len(common))
