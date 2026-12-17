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
            if (t.tzinfo is None or not isinstance(p["uri"],str) or not p["uri"]
                    or not isinstance(p["text"],str) or not isinstance(p.get("langs") or [],list)):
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
            if not isinstance(data,dict) or not isinstance(data.get("posts"),list):
                raise ValueError("Missing posts array")
            stamp=utc()
            backfilled=pd.Timestamp(stamp)>=hour+timedelta(hours=1)
            rows=[]
            for item in data["posts"]:
                rec=item.get("record",{})
                rows.append(dict(backfilled=backfilled,uri=item.get("uri"),created_at=rec.get("createdAt"),text=rec.get("text"),
                                 langs=rec.get("langs"),repost=rec.get("$type")=="app.bsky.feed.repost"
                                 or item.get("reason",{}).get("$type","").endswith("reasonRepost")))
            partial=bool(data.get("cursor")) or len(rows)>=cfg["limit"]
            payload=dict(topic=topic,hour=hour.isoformat(),query=params,fetched=stamp,backfilled=backfilled,posts=rows,
                         partial=partial,provenance=meta)
            write_once(path,payload)
            return "partial" if partial else "success"
        except (OSError,ValueError,HTTPError,TypeError,AttributeError) as exc:
            issue=type(exc).__name__+str(getattr(exc,"code",""))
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
    if cfg["scope"]=="short_exploratory":
        from research.guard import verify, D
        frozen,_=verify()
        if cfg!=frozen or D.exists():
            raise RuntimeError("Collector requires the open frozen period")
    else:
        raise RuntimeError("Pilot is archived")
    from research.monitor import heartbeat,alert
    last_report=None
    meta=metadata(config)
    logs=R/"results/logs"
    logs.mkdir(exist_ok=True,parents=True)
    while True:
        now=pd.Timestamp.now(tz="UTC")
        if cfg["scope"]=="short_exploratory":
            if D.exists():
                return
            if sha(config)!=meta["config_sha256"]:
                raise RuntimeError("Collection config changed")
            if follow:
                heartbeat(HEALTH,meta)
            if now<pd.Timestamp(cfg["start"]):
                print("Waiting for first scheduled minute",cfg["start"],flush=True)
        work=[(topic,h) for h in reversed(grid(cfg)) if h+pd.Timedelta(minutes=5)<=now
              for topic in cfg["topics"] if not key(cfg,topic,h).exists()]
        print(cfg["scope"],len(work),"requests due",flush=True)
        with ThreadPoolExecutor(max_workers=3) as pool, (logs/f'{cfg["scope"]}.jsonl').open("a") as log:
            jobs={pool.submit(fetch,cfg,t,h,meta):(t,h) for t,h in work}
            for i,job in enumerate(as_completed(jobs),1):
                t,h=jobs[job]
                if follow and i%25==0:
                    heartbeat(HEALTH,meta)
                result=job.result()
                if result.startswith("failed"):
                    alert(HEALTH,"request failed",f"{t} {h.isoformat()} {result}",meta)
                log.write(json.dumps(dict(utc=utc(),topic=t,hour=str(h),status=result,provenance=meta))+"\n")
                log.flush()
                if i%60==0 or result.startswith("failed"):
                    print(i,t,h,result,flush=True)
        if work or not follow or now>=pd.Timestamp(cfg["end"]) or last_report!=now.date():
            coverage(config)
            last_report=now.date()
        if not follow or now>=pd.Timestamp(cfg["end"]):
            break
        now=pd.Timestamp.now(tz="UTC")
        next_check=min(now.floor("h")+pd.Timedelta(minutes=5) + pd.Timedelta(hours=int(now.minute>=5)),pd.Timestamp(cfg["end"]))
        time.sleep(max(1,min(900,(next_check-now).total_seconds())))


def read_samples(cfg,topic):
    from research.reuse import Reuse
    raw,kept=Reuse(),Reuse()
    seen=set()
    from collections import Counter
    folder=RAW/cfg["scope"]/topic
    failed=Counter(path.name.split(".")[0] for path in folder.glob("*.error.json"))
    digest=sha(R/"protocol_config.yaml")
    for hour in grid(cfg):
        path=key(cfg,topic,hour)
        fails=failed[path.stem]
        status="error" if fails else "missing"
        posts=[]
        records=[]
        fetched=""
        delayed=False
        if path.is_file():
            snap=json.loads(path.read_text(encoding="utf-8"))
            if snap["topic"]!=topic or pd.Timestamp(snap["hour"])!=hour:
                raise ValueError("Snapshot mismatch")
            if cfg["scope"]=="short_exploratory" and snap["provenance"]["config_sha256"]!=digest:
                raise ValueError("Different protocol")
            status="partial" if snap["partial"] else "complete"
            records=snap["posts"]
            fetched=snap["fetched"]
            delayed=snap.get("backfilled",False)
        posts,counts=clean(records,hour,cfg["min_chars"],seen)
        usable=len(posts) if status=="complete" else 0
        yield dict(topic=topic,hour=hour,day=str(hour.date()),hour_utc=hour.hour,status=status,errors=fails,
                   backfilled=delayed,raw_reuse=raw.observe(hour,records),kept_reuse=kept.observe(hour,posts),
                   fetched_at=fetched,returned=len(records),cleaned=len(posts),usable=usable,**counts), posts


def coverage(config):
    from research.monitor import health
    return health(config)
