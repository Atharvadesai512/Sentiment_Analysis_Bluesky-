"""Hourly search with immutable snapshots, bounded retries, and coverage-only selection."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from threading import Lock
import time
from urllib.request import urlopen
from urllib.error import HTTPError
from urllib.parse import urlencode
import pandas as pd
from research.common import R, EXP, CAVEAT, manifest, metadata, utc, sha
from research.windows import eligible

PILOT = R/"pilot_config.json"
RAW = R/"data/raw"
HEALTH = R/"data/coverage"
LOCK = Lock()
NEXT = 0.0


def grid(cfg):
    return pd.date_range(cfg["start"],cfg["end"],freq="h",inclusive="left")


def key(cfg,topic,hour):
    return RAW/cfg["scope"]/topic/(hour.strftime("%Y%m%dT%H")+".json")


def clean(records, hour, min_chars=10, seen=None):
    """Keep a disjoint accounting of all discarded rows in response order."""
    if seen is None:
        seen = set()
    reasons = dict(short=0,duplicate_uri=0,duplicate_text=0,repost=0,wrong_time=0,
                   wrong_lang=0,malformed=0,unknown_language_kept=0)
    texts = set()
    kept = []
    for p in records:
        try:
            t = pd.Timestamp(p["created_at"])
            if t.tzinfo is None or not p["uri"] or not isinstance(p["text"],str):
                raise ValueError()
        except (ValueError,TypeError,KeyError,AttributeError):
            reasons["malformed"]+=1
            continue
        text = p["text"].strip()
        if not hour<=t<hour+timedelta(minutes=1):
            reasons["wrong_time"]+=1
        elif p["repost"]:
            reasons["repost"]+=1
        elif p["langs"] and not any(str(tag).split("-",1)[0].casefold()=="en" for tag in p["langs"]):
            reasons["wrong_lang"]+=1
        elif len(text)<min_chars:
            reasons["short"]+=1
        elif p["uri"] in seen:
            reasons["duplicate_uri"]+=1
        elif text in texts:
            reasons["duplicate_text"]+=1
        else:
            seen.add(p["uri"])
            texts.add(text)
            kept.append(p)
            reasons["unknown_language_kept"]+=int(not p["langs"])
    return kept,reasons


def wait_slot(delay=0):
    global NEXT
    with LOCK:
        now=time.monotonic()
        NEXT=max(NEXT,now+delay)
        if not delay:
            time.sleep(max(0,NEXT-now))
            NEXT=time.monotonic()+0.35


def write_once(path: Path, payload):
    """Hard link a complete temporary file into place, never replace a snapshot."""
    import os, tempfile
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,suffix=".part",delete=False,mode="w",encoding="utf-8") as f:
        json.dump(payload,f,ensure_ascii=False)
    try:
        os.link(f.name,path)
    except FileExistsError:
        pass
    finally:
        Path(f.name).unlink()


def fetch(cfg,topic,hour,meta):
    path=key(cfg,topic,hour)
    if path.exists():
        return "cached"
    params=dict(q=topic,lang=cfg["language"],sort=cfg["sort"],limit=cfg["limit"],
                since=hour.isoformat(),until=(hour+timedelta(minutes=1)).isoformat())
    url=cfg["api"]+"?"+urlencode(params)
    for attempt in range(4):
        wait_slot()
        try:
            with urlopen(url,timeout=25) as response:
                data=json.load(response)
            if not isinstance(data.get("posts"),list):
                raise ValueError("Missing posts array")
            rows=[]
            for item in data["posts"]:
                rec=item.get("record",{})
                rows.append(dict(uri=item.get("uri"),created_at=rec.get("createdAt"),text=rec.get("text"),
                                 langs=rec.get("langs"),repost=rec.get("$type")=="app.bsky.feed.repost"
                                 or item.get("reason",{}).get("$type","").endswith("reasonRepost")))
            partial=bool(data.get("cursor")) or len(rows)>=cfg["limit"]
            payload=dict(topic=topic,hour=hour.isoformat(),query=params,fetched=utc(),posts=rows,
                         partial=partial,provenance=meta)
            write_once(path,payload)
            return "partial" if partial else "success"
        except (OSError,ValueError,HTTPError) as exc:
            issue=str(exc)[:200]
            retry=2**(attempt+1)
            if isinstance(exc,HTTPError) and exc.code==429:
                reset=exc.headers.get("Retry-After","")
                retry=max(retry,int(reset) if reset.isdigit() else 60)
                wait_slot(retry)
            failure=dict(topic=topic,hour=hour.isoformat(),fetched=utc(),attempt=attempt+1,error=issue,provenance=meta)
            write_once(path.with_suffix(f".{time.time_ns()}.error.json"),failure)
            if attempt<3:
                time.sleep(retry)
    return "failed "+issue


def collect(config, follow=False):
    cfg=json.loads(config.read_text())
    if cfg["scope"]=="confirmatory":
        from research.guard import verify, D
        frozen,_=verify()
        if cfg!=frozen or D.exists():
            raise RuntimeError("Collector requires the open frozen period")
    meta=metadata(config)
    logs=R/"results/logs"
    logs.mkdir(exist_ok=True,parents=True)
    while True:
        now=pd.Timestamp.now(tz="UTC")
        if cfg["scope"]=="confirmatory":
            if D.exists():
                return
            if sha(config)!=meta["config_sha256"]:
                raise RuntimeError("Collection config changed")
            if now<pd.Timestamp(cfg["start"]):
                print("Waiting for first scheduled minute",cfg["start"],flush=True)
                if not follow:
                    return
                time.sleep(min(900,(pd.Timestamp(cfg["start"])-now).total_seconds()+300))
                continue
        work=[(topic,h) for h in grid(cfg) if h+pd.Timedelta(minutes=5)<=now
              for topic in cfg["topics"] if not key(cfg,topic,h).exists()]
        print(cfg["scope"],len(work),"requests due",flush=True)
        with ThreadPoolExecutor(max_workers=3) as pool, (logs/f'{cfg["scope"]}.jsonl').open("a") as log:
            jobs={pool.submit(fetch,cfg,t,h,meta):(t,h) for t,h in work}
            for i,job in enumerate(as_completed(jobs),1):
                t,h=jobs[job]
                result=job.result()
                log.write(json.dumps(dict(utc=utc(),topic=t,hour=str(h),status=result,provenance=meta))+"\n")
                log.flush()
                if i%60==0 or result.startswith("failed"):
                    print(i,t,h,result,flush=True)
        if work or not follow or now>=pd.Timestamp(cfg["end"]):
            coverage(config)
        if not follow or now>=pd.Timestamp(cfg["end"]):
            break
        time.sleep(900)


def read_samples(cfg,topic):
    seen=set()
    for hour in grid(cfg):
        path=key(cfg,topic,hour)
        fails=len(list(path.parent.glob(path.stem+".*.error.json")))
        status="error" if fails else "missing"
        posts=[]
        records=[]
        fetched=""
        if path.is_file():
            snap=json.loads(path.read_text(encoding="utf-8"))
            if snap["topic"]!=topic or pd.Timestamp(snap["hour"])!=hour:
                raise ValueError("Snapshot mismatch")
            if cfg["scope"]=="confirmatory" and snap["provenance"]["config_sha256"]!=sha(R/"protocol_config.yaml"):
                raise ValueError("Different protocol")
            status="partial" if snap["partial"] else "complete"
            records=snap["posts"]
            fetched=snap["fetched"]
        posts,counts=clean(records,hour,cfg["min_chars"],seen)
        usable=len(posts) if status=="complete" else 0
        yield dict(topic=topic,hour=hour,day=str(hour.date()),hour_utc=hour.hour,status=status,errors=fails,
                   fetched_at=fetched,returned=len(records),cleaned=len(posts),usable=usable,**counts), posts


def coverage(config):
    cfg=json.loads(config.read_text())
    folder=EXP/"pilot_coverage" if cfg["scope"]=="pilot" else HEALTH
    folder.mkdir(parents=True,exist_ok=True)
    df=pd.DataFrame([row for t in cfg["topics"] for row,_ in read_samples(cfg,t)])
    df["six"]=df.usable>=6
    df["twelve"]=df.usable>=12
    df["attempted"]=df.status.ne("missing")
    df["collected"]=df.status.isin(["complete","partial"])
    df["complete"]=df.status.eq("complete")
    df["valid_window"]=False
    summary=[]
    for topic,g in df.groupby("topic"):
        ix=eligible(g.hour,[g.twelve.to_numpy()])
        df.loc[g.index[ix],"valid_window"]=True
        total=int(g.returned.sum())
        duplicates=int(g.duplicate_uri.sum()+g.duplicate_text.sum())
        summary.append(dict(topic=topic,hours=len(g),attempted=int(g.attempted.sum()),collected=int(g.collected.sum()),
                        errors=int(g.status.eq("error").sum()),partial=int(g.status.eq("partial").sum()),
                        missing=int(g.status.eq("missing").sum()),six=int(g.six.sum()),twelve=int(g.twelve.sum()),
                        share12=g.twelve.mean(),windows=len(ix),possible=len(g)-24,share25=len(ix)/(len(g)-24),
                        returned=total,duplicates=duplicates,duplicate_rate=duplicates/total if total else None,
                        reposts=int(g.repost.sum()),short=int(g.short.sum()),unknown_language=int(g.unknown_language_kept.sum())))
    tbl=pd.DataFrame(summary).sort_values(["windows","twelve","topic"],ascending=[False,False,True])
    daily=df.groupby(["topic","day"]).agg(attempted=("attempted","sum"),collected=("collected","sum"),
        complete=("complete","sum"),six=("six","sum"),twelve=("twelve","sum"),windows=("valid_window","sum"),
        errors=("errors","sum")).reset_index()
    daily["missing"]=24-daily.collected
    by_hour=df.groupby(["topic","hour_utc"]).agg(attempted=("attempted","sum"),twelve=("twelve","sum"),
        share12=("twelve","mean"),mean_posts=("usable","mean")).reset_index()
    for name,data in [("hourly",df),("daily",daily),("time_of_day",by_hour),("coverage",tbl)]:
        data.to_csv(folder/f"{name}.csv",index=False)
    selected=[]
    if cfg["scope"]=="pilot":
        passing=tbl.loc[tbl.share12>=cfg["minimum_share"],"topic"].tolist()
        if "weather" in passing and len(passing)>=cfg["min_topics"] and df.attempted.all():
            selected=["weather"]+[t for t in passing if t!="weather"][:cfg["max_topics"]-1]
        (folder/"selection.json").write_text(json.dumps(dict(passing=passing,selected=selected),indent=2)+"\n")
    else:
        (folder/"daily_report.md").write_text("# UTC collection health\n\n"+utc()+"  \n"+CAVEAT+
            "\n\nMissing includes future hours before collection ends. Errors count failed attempts.\n\n```\n"+
            daily.to_string(index=False)+"\n```\n",encoding="utf-8")
    manifest(folder,config,scope=cfg["scope"],selected=selected)
    print(tbl.to_string(index=False),selected,flush=True)
    return df


if __name__=="__main__":
    collect(PILOT)
