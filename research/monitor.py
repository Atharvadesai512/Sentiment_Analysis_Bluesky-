"""Coverage only. No classifier, forecast or error functions."""
import json
import os
import time
from pathlib import Path
import pandas as pd
from research.common import R, CONFIG, metadata, manifest, utc, export
from research.windows import eligible

PILOT_WINDOWS=dict(news=480,game=460,work=155,weather=90,life=0,art=0)
LOG=R/"results/logs"


def atomic(path,body):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(f".{os.getpid()}.part")
    tmp.write_text(body,encoding="utf-8")
    tmp.replace(path)


def alert(folder,code,detail,meta):
    # Only fixed categories, counts and frozen identifiers are written to the study log.
    LOG.mkdir(parents=True,exist_ok=True)
    path=LOG/"alerts.jsonl"
    today=utc()[:10]
    event=dict(day=today,code=code,detail=detail)
    atomic(folder/"FAILURE.flag",json.dumps(dict(**event,**meta)))
    if path.exists() and any(all(r.get(k)==v for k,v in event.items())
                             for r in map(json.loads,path.read_text().splitlines()) if r):
        return
    with path.open("a",encoding="utf-8") as stream:
        print(json.dumps(dict(**event,**meta)),file=stream)
    with (R/"DECISIONS.md").open("a",encoding="utf-8") as stream:
        print(f"\n- {utc()} · Collector alert, {code}. {detail}. See local coverage log.",file=stream)


def heartbeat(folder,meta):
    path=folder/"heartbeat.json"
    if path.exists():
        last=json.loads(path.read_text())["utc"]
        elapsed=(pd.Timestamp.now(tz="UTC")-pd.Timestamp(last)).total_seconds()
        if elapsed>2100:
            alert(folder,"heartbeat gap",f"Previous heartbeat {last}, gap {int(elapsed//60)} min",meta)
    atomic(path,json.dumps({**meta,"utc":utc(),"pid":os.getpid(),"stage":"collection only"},indent=2))


def summarize(t,g):
    n=len(g)
    dup=int(g.duplicate_uri.sum()+g.duplicate_text.sum())
    total=int(g.returned.sum())
    return dict(topic=t,due=n,attempted=int(g.attempted.sum()),collected=int(g.collected.sum()),
        usable=int(g.twelve.sum()),missing=int((~g.collected).sum()),unattempted=int((~g.attempted).sum()),
        failed=int(g.status.eq("error").sum()),errors=int(g.errors.sum()),partial=int(g.status.eq("partial").sum()),
        insufficient=int((g.status.eq("complete")&~g.twelve).sum()),returned=total,duplicates=dup,
        dedup_rate=dup/total if total else None,reused=int(g.raw_reuse.sum()),retained_reuse=int(g.kept_reuse.sum()),
        backfilled=int(g.backfilled.sum()),windows=int(g.valid_window.sum()),evaluated=int(g.evaluable.sum()),
        days=g.loc[g.evaluable,"day"].nunique(),
        **{k:int(g[k].sum()) for k in ("short","repost","wrong_time","wrong_lang","malformed","duplicate_uri","duplicate_text")})


def report(cfg,df,now,folder,meta):
    due=df.hour+pd.Timedelta(minutes=5)<=now
    df["attempted"]=df.status.ne("missing")
    df["collected"]=df.status.isin(["partial","complete"])
    df["twelve"]=df.usable.ge(12)
    df["due"]=due
    df.loc[~due,"status"]="future"
    df["valid_window"]=False
    df["evaluable"]=False
    totals=[]; daily=[]
    for t,g in df.groupby("topic"):
        ix=eligible(g.hour,[(g.twelve & g.due).to_numpy()])
        df.loc[g.index[ix],"valid_window"]=True
        df.loc[g.index[ix[1:]],"evaluable"]=True
        sub=df.loc[g.index]
        a=summarize(t,sub[sub.due])
        possible=max(0,a["due"]-24)
        forecast=round(480*len(ix)/possible) if possible else PILOT_WINDOWS.get(t,0)
        a["projected_after_warmup"]=max(0,forecast-1)
        a["A2_met"]=a["evaluated"]>=100 and a["days"]>=10
        future_days=sub.loc[~sub.due,"day"]
        a["at_risk"]=not a["A2_met"] and (a["projected_after_warmup"]<100 or
            a["days"]+future_days.nunique()<10 or a["evaluated"]+len(future_days)<100)
        totals.append(a)
        for day,part in sub[sub.due].groupby("day"):
            daily.append(dict(day=day,**summarize(t,part)))
    tbl=pd.DataFrame(totals)
    daytable=pd.DataFrame(daily,columns=["day",*list(summarize(t,sub))])
    clock=df[due].groupby(["topic","hour_utc"]).agg(due=("due","size"),attempted=("attempted","sum"),
                       twelve=("twelve","sum"),share12=("twelve","mean")).reset_index()
    reuse=tbl[["topic","reused","retained_reuse"]]
    for name,table in dict(hourly=df,coverage=tbl,daily=daytable,time_of_day=clock,cross_hour_reuse=reuse).items():
        export(table,folder/(name+".csv"),meta)
    cols="topic due attempted collected usable missing errors partial insufficient dedup_rate reused backfilled windows evaluated days A2_met at_risk".split()
    risk=", ".join(tbl.loc[tbl.at_risk,"topic"]) or "none"
    summary=tbl[cols].to_string(index=False,na_rep="–",float_format=lambda x:f"{x:.3%}")
    body=f"""# UTC collection health

Updated {meta['utc']} · {meta['limitation']} No sentiment or forecasts computed here.

**At risk of missing 100 windows or ten dates** — {risk}. The projection uses pilot rates until a 25-hour window is possible, then the cumulative observed rate. It cannot predict distinct dates. No query changes.

```
{summary}
```

Only slots due at five minutes past the hour count. Missing includes requests without a response after retries. Errors count individual failures, including recovered attempts. Partial responses and complete responses with fewer than twelve usable posts are excluded. Dedup rate divides duplicate removals by returned rows. Reused counts distinct raw URIs at their first repeat across hours within topic. Retained reuse must be zero. Windows require 25 contiguous usable hours. Evaluated removes one ridge training window. A2 is provisional pending classifier validity and variance.

## By UTC target date

```
{daytable[['day']+cols[:-2]].to_string(index=False) if daily else 'No hours due yet.'}
```

See daily.csv for disjoint post exclusion counts and hourly.csv for every slot, including future hours.

Git {meta['git_commit']} · config SHA256 {meta['config_sha256']} · seed {meta['seed']}
"""
    atomic(folder/"daily_report.md",body)
    print(summary,flush=True)
    issues=df[due & ((~df.collected)|(df.errors>=2)|df.kept_reuse.gt(0))]
    for row in issues.itertuples():
        alert(folder,"missed or repeated failure",f"{row.topic} {row.hour.isoformat()}, {row.status}, repeated errors {row.errors>=2}, retained reuse {row.kept_reuse}",meta)
    if issues.empty:
        (folder/"FAILURE.flag").unlink(missing_ok=True)
    if tbl.retained_reuse.any():
        raise RuntimeError("Cross-hour reuse after cleaning")
    return df


def health(config):
    from research.sampling import HEALTH, read_samples
    from research.guard import D
    if D.exists() or config!=CONFIG:
        raise RuntimeError("Only open prospective coverage can be updated")
    cfg=json.loads(config.read_text())
    HEALTH.mkdir(parents=True,exist_ok=True)
    now=pd.Timestamp.now(tz="UTC")
    frame=pd.DataFrame([r for t in cfg["topics"] for r,_ in read_samples(cfg,t)])
    result=report(cfg,frame,now,HEALTH,metadata(config))
    manifest(HEALTH,config,scope="confirmatory coverage")
    return result
