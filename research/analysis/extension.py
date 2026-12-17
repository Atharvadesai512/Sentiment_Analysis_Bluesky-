"""Prespecified joint inference and matched resampling on the uncompressed clock."""
import json
import numpy as np
import pandas as pd
from scipy.stats import trim_mean
from research.analysis.bootstrap import clusters
from research.analysis.paired_tests import signed,holm


def eligibility(f,topics,labels):
    unique=f.drop_duplicates(["topic","hour","classifier"])
    rows=[]
    for t in topics:
        g=unique[unique.topic==t]
        n=g.hour.nunique()
        days=g.day.nunique()
        sd={c:float(g[g.classifier==c].actual.std()) for c in labels}
        stable=all(v>=.02 for v in sd.values())
        enough=n>=100 and days>=10
        rows.append(dict(topic=t,windows=n,days=days,meets_A2=enough,
                         low_or_undefined_sd=not stable,eligible=enough and stable,
                         **{c+"_sd":v for c,v in sd.items()}))
    return pd.DataFrame(rows)


def day_draws(times,x,draws=10000):
    days,idx,w=clusters(pd.DatetimeIndex(times).normalize(),draws)
    sums=np.zeros((len(days),x.shape[1]))
    np.add.at(sums,idx,x)
    return (w@sums)/(w@np.bincount(idx))[:,None]


def joint(times,x,names,draws=10000):
    means=x.mean(axis=0)
    boot=day_draws(times,x,draws)
    se=boot.std(axis=0,ddof=1)
    low,high=np.quantile(boot,[.025,.975],axis=0)
    cut=p=np.nan
    if (se>1e-14).all():
        peaks=np.max(abs(boot-means)/se,axis=1)
        cut=np.quantile(peaks,.95)
        p=(1+np.count_nonzero(peaks>=max(abs(means)/se)))/(len(boot)+1)
    return pd.DataFrame(dict(component=names,n=len(x),days=pd.DatetimeIndex(times).normalize().nunique(),
        estimate=means,bootstrap_se=se,marginal_low=low,marginal_high=high,
        simultaneous_low=means-cut*se,simultaneous_high=means+cut*se,joint_p=p,
        decision="unavailable" if np.isnan(p) else ("reject" if p<.05 else "do not reject")))


def blocks(times,x,calendar,length,draws=10000):
    """Sums and counts across topics share one resampled UTC clock."""
    where=calendar.get_indexer(times)
    if (where<0).any() or len(calendar)<length:
        raise ValueError("Incorrect block calendar")
    n=len(calendar)
    data=np.zeros((n,len(x[0])+1))
    np.add.at(data,where,np.column_stack([x,np.ones(len(x))]))
    prefix=np.vstack((np.zeros(data.shape[1]),data.cumsum(axis=0)))
    rng=np.random.default_rng(42)
    full,tail=divmod(n,length)
    sums=np.zeros((draws,data.shape[1]))
    for size in [length]*full+([tail] if tail else []):
        starts=rng.integers(0,n-length+1,size=draws)
        sums+=prefix[starts+size]-prefix[starts]
    nonempty=sums[sums[:,-1]>0]
    return nonempty[:,:-1]/nonempty[:,[-1]]


def diagnostics(f,cfg,variant="main"):
    eligible=eligibility(f,cfg["topics"],cfg["classifiers"])
    out=dict(topic_status=eligible)
    pool=[]; block=[]; omit=[]; robust=[]; byday=[]
    calendar=pd.date_range(cfg["start"],cfg["end"],freq="h",inclusive="left")
    draws=cfg["bootstrap"]["draws"]

    def checks(topic,times,x,names):
        for k in cfg["bootstrap"]["block_lengths"]:
            sample=blocks(times,x,calendar,k,draws)
            for col,name in enumerate(names):
                low,high=np.quantile(sample[:,col],[.025,.975]) if len(sample) else (np.nan,np.nan)
                block.append(dict(topic=topic,component=name,hours=k,empty_draws=draws-len(sample),low=low,high=high))

    for row in eligible.itertuples():
        if not row.eligible:
            continue
        g=f[f.topic==row.topic]
        a=g.pivot(index="hour",columns=["classifier","method","posts"],values="ae").sort_index()
        times=pd.to_datetime(a.index,utc=True)
        d=a.xs(6,axis=1,level=2)-a.xs(12,axis=1,level=2)
        checks(row.topic,times,d.to_numpy(),["/".join(key) for key in d.columns])
        v,r=d["vader","timestral"],d["roberta","timestral"]
        pool.append(pd.DataFrame(dict(vader=v.to_numpy(),roberta=r.to_numpy(),
                           normalized_contrast=(v/row.vader_sd-r/row.roberta_sd).to_numpy()),index=times))
    if pool:
        a=pd.concat(pool).sort_index()
        times=a.index
        x=a.to_numpy()
        names=list(a.columns)
        checks("pooled",times,x,names)
        out["primary"]=joint(times,x,names,draws)
        dates=times.strftime("%Y-%m-%d")
        for name in names:
            values=a[name].to_numpy()
            means=a[name].groupby(dates).mean()
            robust.append(dict(component=name,trimmed=trim_mean(values,.1),share_positive_days=(means>0).mean(),
                               wilcoxon=signed(means)))
            for day,value in means.items():
                byday.append(dict(component=name,day=day,n=int((dates==day).sum()),estimate=value))
                omit.append(dict(component=name,omitted=day,estimate=values[dates!=day].mean()))
        out["pooled_robustness"]=pd.DataFrame(robust)
        out["pooled_robustness"]["wilcoxon_holm"]=holm(out["pooled_robustness"].wilcoxon,3)
    else:
        out["primary"]=pd.DataFrame([dict(decision="unavailable",reason="No eligible topic pair")])
    if variant!="main":
        out["primary"]["decision"]="sensitivity only"
        out["primary"]["joint_p"]=np.nan
    out.update(block_intervals=pd.DataFrame(block),pooled_daily=pd.DataFrame(byday),
               pooled_leave_day_out=pd.DataFrame(omit))
    return out


def noise(f,hourly,cfg):
    """All diagnostics use the main paired sample. No new model evaluations."""
    rng=np.random.default_rng(cfg["noise"]["seed"])
    labels=cfg["classifiers"]
    draws=cfg["noise"]["draws"]
    hourly=hourly.copy()
    hourly["hour"]=pd.to_datetime(hourly.hour,utc=True)
    src=hourly.set_index(["topic","hour"])
    halves=[]; rows=[]
    for (topic,h),part in f.groupby(["topic","hour"]):
        when=pd.Timestamp(h)
        def array_at(hour):
            ref=src.loc[(topic,hour)]
            return np.array([json.loads(ref[c+"_labels"]) for c in labels],float).T
        now=array_at(when)[:12]
        prior=array_at(when-pd.Timedelta(hours=1))
        prior=prior[np.isfinite(prior).all(axis=1)]
        idx=rng.integers(0,len(prior),size=(draws,12))
        sample=prior[idx]
        z6=sample[:,:6].mean(axis=1)-prior.mean(axis=0)
        z12=sample.mean(axis=1)-prior.mean(axis=0)
        for j,c in enumerate(labels):
            halves.append(dict(topic=topic,classifier=c,left=now[:6,j].mean(),right=now[6:,j].mean()))
            for m,g in part[part.classifier==c].groupby("method"):
                arms=g.set_index("posts")
                residual=arms.at[12,"prediction"]-arms.at[12,"actual"]
                expected=(abs(residual+z6[:,j])-abs(residual+z12[:,j])).mean()
                actual=arms.at[6,"ae"]-arms.at[12,"ae"]
                rows.append(dict(topic=topic,classifier=c,method=m,noise6=abs(z6[:,j]).mean(),
                    noise12=abs(z12[:,j]).mean(),observed=actual,proxy=expected,gap=actual-expected))
    if not rows:
        return dict(split_half=pd.DataFrame(),noise_comparison=pd.DataFrame())
    pairs=[]
    for (t,c),g in pd.DataFrame(halves).groupby(["topic","classifier"]):
        rho=g.left.corr(g.right) if g.left.nunique()>1 and g.right.nunique()>1 else np.nan
        pairs.append(dict(topic=t,classifier=c,n=len(g),pearson=rho,mae=abs(g.left-g.right).mean()))
    combined=pd.DataFrame(rows).groupby(["topic","classifier","method"]).mean().reset_index()
    combined["noise_reduction"]=combined.noise6-combined.noise12
    return dict(split_half=pd.DataFrame(pairs),noise_comparison=combined)
