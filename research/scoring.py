"""Private URI and text-version keyed label cache with single-pass hourly aggregates."""
import hashlib
import json
import sqlite3
import numpy as np
import pandas as pd
from research.common import CONFIG, EXP, ROOT, R, manifest, sha, metadata, export
from research.classifiers import MODELS
from research.windows import ranked,scores
from research.guard import verify
from research.sampling import read_samples

PROC=R/"data/processed"
CACHE=PROC/"labels.sqlite"


def fingerprint(p):
    return p["uri"],hashlib.sha256(p["text"].encode()).hexdigest()


def cached_labels(posts, name, config=CONFIG):
    if config==CONFIG:
        verify(True)
    cls=MODELS[name]
    PROC.mkdir(exist_ok=True,parents=True)
    version=cls.version+"@"+cls.prompt_hash
    if name in {"qwen","roberta"}:
        version+="@cuda:0@"+sha(R/"classifiers"/(name+".py"))
    with sqlite3.connect(CACHE) as db:
        db.execute("CREATE TABLE IF NOT EXISTS labels (uri TEXT, hash TEXT, version TEXT, label INTEGER, run TEXT, PRIMARY KEY(uri,hash,version))")
        existing={(u,h):v for u,h,v in db.execute("SELECT uri,hash,label FROM labels WHERE version=?",(version,))}
        pending={fingerprint(p):p["text"] for p in posts if fingerprint(p) not in existing}
        if pending:
            model=cls()
            todo=list(pending)
            run=json.dumps(metadata(config))
            for i in range(0,len(todo),model.batch):
                keys=todo[i:i+model.batch]
                values=model.classify([pending[k] for k in keys])
                if len(values)!=len(keys) or any(x not in (-1,0,1,None) for x in values):
                    raise ValueError("Classifier lost rows or returned invalid codes")
                db.executemany("INSERT INTO labels VALUES(?,?,?,?,?)",
                               [(u,h,version,v,run) for (u,h),v in zip(keys,values)])
                db.commit()
                existing.update(zip(keys,values))
                if i%512==0:
                    print(name,i,len(todo),flush=True)
    return existing


def aggregate(samples, names,config=CONFIG):
    posts=[p for _,items in samples for p in items]
    labels={name:cached_labels(posts,name,config) for name in names}
    rows=[]
    for info,items in samples:
        keys=[fingerprint(p) for p in ranked(items)]
        row=info.copy()
        for name,lookup in labels.items():
            y=[lookup[k] for k in keys]
            data=scores(y,12)
            row.update({name+"_"+key:v for key,v in data.items()})
            row[name+"_target8"]=scores(y,8)["actual"]
            row[name+"_target16"]=scores(y,16)["actual"]
            row[name+"_labels"]=json.dumps(y)
            row[name+"_invalid"]=sum(v is None for v in y)
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    cfg,commit=verify(True)
    samples=[pair for t in cfg["topics"] for pair in read_samples(cfg,t)]
    df=aggregate(samples,cfg["classifiers"])
    export(df,PROC/"hourly.csv",metadata())
    manifest(PROC,freeze=commit,scope="short_exploratory")
