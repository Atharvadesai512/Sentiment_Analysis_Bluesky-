"""Matched error summaries and paired contrasts, with no imputed forecast errors."""
from itertools import combinations
from math import comb
import numpy as np
import pandas as pd
from research.common import R, EXP, manifest, CONFIG
from research.analysis.metrics import ratio, errors
from research.analysis.bootstrap import clusters, estimate
from research.analysis.paired_tests import signed, dm, holm
from scipy.stats import trim_mean

METHODS=["timestral","chronos2","ridge","last_value"]
KEYS=["topic","hour","classifier","method","posts"]
OLD=EXP/"shared_target_exploratory"
NEW=EXP/"shared_target_confirmatory"


def aligned(f,labels):
    if f.empty:
        return
    if f.duplicated(KEYS).any() or not np.isfinite(f[["actual","prediction"]].to_numpy()).all():
        raise ValueError("Duplicate or nonfinite predictions")
    if set(f.classifier)!=set(labels) or set(f.method)!=set(METHODS) or set(f.posts)!={6,12}:
        raise ValueError("Model set mismatch")
    if not f.groupby(["topic","hour"]).size().eq(len(labels)*8).all():
        raise ValueError("Nonmatched classifier/arm/model origins")
    if not f.groupby(["topic","hour","classifier"]).actual.nunique().eq(1).all():
        raise ValueError("Shared target violation")
    if not pd.to_datetime(f.hour,utc=True).dt.strftime("%Y-%m-%d").eq(f.day).all():
        raise ValueError("Inconsistent target date")


def calculate(f,topics,labels):
    aligned(f,labels)
    if not set(f.topic).issubset(topics):
        raise ValueError("Unexpected topic")
    f=f.copy()
    f["ae"]=(f.prediction-f.actual).abs()
    overall=[]; daily=[]; pairs=[]; per_day=[]; interactions=[]; ranks=[]; loo=[]
    for topic,group in f.groupby("topic"):
        a=group.pivot(index="hour",columns=["classifier","method","posts"],values="ae").sort_index()
        when=pd.to_datetime(a.index,utc=True)
        days=when.strftime("%Y-%m-%d").to_numpy()
        plan=clusters(days)
        dates=plan[0]
        diff={}
        for c in labels:
            actual=group.loc[group.classifier==c].groupby("hour").actual.first().reindex(a.index)
            sd=float(actual.std(ddof=1))
            for m in METHODS:
                ident=dict(topic=topic,classifier=c,method=m)
                for size in (6,12):
                    ae=a[c,m,size].to_numpy()
                    base=a[c,"last_value",size].to_numpy()
                    low,high,_=estimate(ae,plan)
                    overall.append(dict(**ident,posts=size,n=len(ae),days=len(dates),mae=ae.mean(),
                        low=low,high=high,rmse=np.sqrt((ae**2).mean()),variance=sd**2,
                        relative_to_last=ratio(ae.mean(),base.mean()),normalized=ratio(ae.mean(),sd)))
                    for date in dates:
                        sub=ae[days==date]
                        daily.append(dict(**ident,day=date,posts=size,n=len(sub),mae=sub.mean(),
                                      rmse=np.sqrt((sub**2).mean()),relative_to_last=ratio(sub.mean(),base[days==date].mean())))
                d=diff[c,m]=(a[c,m,6]-a[c,m,12]).to_numpy()
                lo,hi,p=estimate(d,plan,"greater")
                means=[]
                for date in dates:
                    sub=d[days==date]
                    means.append(sub.mean())
                    per_day.append(dict(**ident,day=date,n=len(sub),difference=sub.mean()))
                    remaining=d[days!=date]
                    loo.append(dict(**ident,omitted=date,n=len(remaining),difference=remaining.mean() if len(remaining) else np.nan))
                pairs.append(dict(**ident,n=len(d),days=len(dates),difference=d.mean(),low=lo,high=hi,
                    percent=100*ratio(d.mean(),a[c,m,6].mean()),p=p,wilcoxon=signed(means),
                    trimmed=trim_mean(d,.1),days_won=int((np.array(means)>0).sum()),share_days_won=np.mean(np.array(means)>0)))
            for m1,m2 in combinations(METHODS,2):
                for size in (6,12):
                    delta=(a[c,m1,size]-a[c,m2,size]).to_numpy()
                    z,p=dm(when,delta)
                    ranks.append(dict(topic=topic,classifier=c,posts=size,a=m1,b=m2,n=len(delta),
                                      mae_a_minus_b=delta.mean(),z=z,p=p))
        for (c,m),(other,method) in combinations(diff,2):
            if c!=other and m!=method:
                continue
            delta=diff[c,m]-diff[other,method]
            low,high,p=estimate(delta,plan)
            interactions.append(dict(topic=topic,family="H2" if c!=other else "H3",
                 a=f"{c}/{m}",b=f"{other}/{method}",n=len(delta),difference=delta.mean(),low=low,high=high,p=p))
    frames={k:pd.DataFrame(v) for k,v in dict(table3=overall,table4=pairs,daily=daily,daily_differences=per_day,
                leave_day_out=loo,interactions=interactions,rank_tests=ranks).items()}
    if pairs:
        n,c,m=len(topics),len(labels),len(METHODS)
        for name,col,size in [("table4","p",n*c*m),("table4","wilcoxon",n*c*m),("rank_tests","p",n*c*comb(m,2)*2)]:
            frame=frames[name]
            frame[col+"_holm"]=holm(frame[col],size)
        t=frames["interactions"]
        for family,size in [("H2",n*comb(c,2)*m),("H3",n*c*comb(m,2))]:
            mask=t.family==family
            t.loc[mask,"p_holm"]=holm(t.loc[mask,"p"],size)
    return frames


def benchmark_table():
    import json
    from research.benchmark_study import OUT,baselines
    results=json.loads((OUT/"metrics.json").read_text()) if (OUT/"metrics.json").exists() else baselines()
    fairness={"roberta":"TweetEval fine-tuned","qwen":"Zero-shot constrained labels","vader":"Lexicon rules",
              "linear":"Local training split","bilstm_saved":"Saved predictions"}
    rows=[]
    for k,v in results.items():
        t=v["timing"] or {}
        rows.append(dict(model=k,setup=fairness[k],n=v["n"],accuracy=v["accuracy"],macro_f1=v["macro_f1"],
                         invalid=v["invalid"],invalid_rate=v["invalid_rate"],posts_sec=t.get("posts_per_second"),
                         ms_per_post=1000/t["posts_per_second"] if t.get("posts_per_second") else None,hardware=v["hardware"],
                         source=v["origin"]))
    if "qwen" not in results:
        rows.append(dict(model="qwen",setup="Pending full zero-shot benchmark"))
    return pd.DataFrame(rows).astype({"n":"Int64"})


def build(scope="exploratory",variant="main"):
    from research.common import sha
    old=scope=="exploratory"
    if old:
        topics=["weather","music"]
        labels=["vader","roberta"]
        config=R/"audit_config.json"
        source=OLD
        coverage=pd.read_csv(source/"coverage.csv")
    else:
        from research.guard import verify
        from research.checkpoints import check_files
        cfg,freeze=verify(True)
        labels=cfg["classifiers"]
        topics=cfg["topics"]
        config=CONFIG
        source=NEW/variant
        evidence=check_files(source,["predictions.csv","eligibility.csv","inclusion.csv"],CONFIG)
        if evidence["freeze"]!=freeze or evidence["hourly_sha256"]!=sha(R/"data/processed/hourly.csv"):
            raise ValueError("Forecasts do not match this study")
        check_files(R/"data/coverage",["coverage.csv","time_of_day.csv"],CONFIG)
        coverage=pd.read_csv(R/"data/coverage/coverage.csv").merge(pd.read_csv(source/"eligibility.csv"),on="topic",validate="one_to_one")
    targets=R/"results/tables"/scope/variant
    targets.mkdir(parents=True,exist_ok=True)
    f=pd.read_csv(source/"predictions.csv")
    tables=calculate(f,topics,labels)
    if not old and variant=="main" and not tables["table4"].empty:
        primary=tables["table4"]
        primary["h1_status"]=np.select(
            [primary.p_holm.isna(),primary.difference.gt(0)&primary.low.gt(0)&primary.p_holm.lt(.05)],
            ["insufficient evidence","meets prespecified rule"],default="does not meet rule")
    tables["table1"]=coverage
    tables["table2"]=benchmark_table()
    if not old:
        inclusion=pd.read_csv(source/"inclusion.csv")
        tables["daily_eligibility"]=inclusion.groupby(["topic","day","reason"]).size().unstack(fill_value=0).reset_index()
    else:
        h=pd.read_csv(R/"timestral_fresh_period/hourly_series.csv")
        h=h[h.hour_utc.ge("2026-12-03 15:00:00")].copy()
        h["day"]=h.hour_utc.str[:10]
        h["sufficient"]=h.usable & h["count"].ge(12)
        h["evaluated"]=pd.MultiIndex.from_frame(h[["topic","hour_utc"]]).isin(
            pd.MultiIndex.from_frame(f[["topic","hour"]]))
        tables["daily_eligibility"]=h.groupby(["topic","day"]).agg(
            hours=("hour_utc","size"),sufficient=("sufficient","sum"),evaluated=("evaluated","sum")).reset_index()
    from research.benchmark_study import baselines,OUT
    import json
    results=json.loads((OUT/"metrics.json").read_text()) if (OUT/"metrics.json").exists() else baselines()
    tables["per_class"]=pd.DataFrame([dict(model=k,label=c,**v) for k,r in results.items()
                                     for c,v in r["per_class"].items()])
    tables["confusion"]=pd.DataFrame([dict(model=k,true=c,**dict(zip(r["columns"],counts)))
                         for k,r in results.items() for c,counts in zip(r["rows"],r["confusion_true_rows_predicted_columns"])])
    for key,frame in tables.items():
        if frame.empty:
            frame=pd.DataFrame([dict(status="No eligible windows",topic=t) for t in topics])
        frame.to_csv(targets/(key+".csv"),index=False)
    manifest(targets,config,scope=scope,variant=variant,predictions=sha(source/"predictions.csv"),
             interval_note="No inference below seven observed days. Empty cells indicate unavailable estimates.")
    return targets
