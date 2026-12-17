"""Blinded sheets and independent validation. All post-level material stays private."""
import json
import random
import pandas as pd
from sklearn.metrics import cohen_kappa_score, confusion_matrix, f1_score
from research.common import R,CONFIG,export,manifest,metadata,sha
from research.guard import verify
from research.checkpoints import check_files
from research.windows import ranked
from research.sampling import read_samples
from research.scoring import PROC

PRIVATE=PROC/"private"/"validation"
OUT=R/"results/tables/validation"
NAMES=["negative","neutral","positive"]


def candidates(cfg,hourly):
    ref=hourly.set_index(["topic","hour"])
    for t in cfg["topics"]:
        for info,items in read_samples(cfg,t):
            if info["status"]!="complete":
                continue
            row=ref.loc[t,info["hour"]]
            labels=[json.loads(row[c+"_labels"]) for c in cfg["classifiers"]]
            for post,v,r in zip(ranked(items),*labels,strict=True):
                if v is not None and r is not None:
                    yield dict(topic=t,uri=post["uri"],text=post["text"],vader=NAMES[v+1],roberta=NAMES[r+1])


def select(rows,cfg):
    spec=cfg["validation"]
    rng=random.Random(spec["seed"])
    seen=set(); chosen=[]
    bytopic={t:{} for t in cfg["topics"]}
    for row in rows:
        bytopic[row["topic"]].setdefault(row["uri"],row)
    for t,pool in bytopic.items():
        available=[x for u,x in pool.items() if u not in seen]
        rng.shuffle(available)
        initial=available[:spec["random"]]
        rest=available[len(initial):]
        diff=[x for x in rest if x["vader"]!=x["roberta"]][:spec["disagreement"]]
        used={x["uri"] for x in diff}
        topup=[x for x in rest if x["uri"] not in used][:spec["per_topic"]-len(initial)-len(diff)]
        for group,stratum in [(initial,"random"),(diff,"disagreement"),(topup,"replacement")]:
            for row in group:
                seen.add(row["uri"])
                text=row["text"]
                if text.lstrip().startswith(("=","+","-","@")) or text.startswith(("\t","\r","\n")):
                    text="'"+text
                chosen.append(dict(row,id="B"+format(rng.getrandbits(64),"016x"),stratum=stratum,text=text))
    result=pd.DataFrame(chosen,columns="id text topic uri vader roberta stratum".split())
    if result.id.duplicated().any() or result.uri.duplicated().any():
        raise ValueError("Duplicate key")
    sizes=result.groupby("topic").size().reindex(cfg["topics"],fill_value=0)
    if sizes.min()>=75 and sizes.min()<spec["per_topic"]:
        result=result.groupby("topic",sort=False).head(int(sizes.min())).reset_index(drop=True)
    return result


def sheet(frame,path,seed):
    blank=frame[["id","text"]].sample(frac=1,random_state=seed).assign(label="")
    if not path.exists():
        blank.to_csv(path,index=False,mode="x",encoding="utf-8-sig")
    received=pd.read_csv(path,dtype=str,keep_default_na=False,encoding="utf-8-sig")
    if list(received)!=["id","text","label"] or received.id.duplicated().any() or (
        received.set_index("id").text.to_dict()!=blank.set_index("id").text.to_dict()):
        raise ValueError("Sheet IDs or text changed. Preserve original files.")
    labels=received.set_index("id").label.str.strip().str.lower()
    if not labels.isin(NAMES+["","skip"]).all():
        raise ValueError("Unknown human label")
    return frame.id.map(labels)


def resolve(frame,path):
    a,b=frame.a,frame.b
    common=a.isin(NAMES)&b.isin(NAMES)
    conflicts=common & (a!=b)
    gold=a.where(common & (a==b))
    if (a=="").all() or (b=="").all():
        source=a if (b=="").all() else b
        return source.where(source.isin(NAMES)),"provisional single annotator"
    if (a=="").any() or (b=="").any():
        return gold,"partial ratings"
    if conflicts.any():
        verdict=sheet(frame[conflicts],path,44)
        gold.loc[conflicts]=verdict.where(verdict.isin(NAMES))
        if (verdict=="").any():
            return gold,"pending adjudication"
    return gold,"resolved excluding skips"


def metrics(frame,topics):
    agreement=[]; scores=[]; matrices=[]
    for t in ["overall"]+topics:
        subset=frame if t=="overall" else frame[frame.topic==t]
        for stratum,g in [("random",subset[subset.stratum=="random"]),("combined",subset)]:
            ident=dict(topic=t,sample=stratum)
            rated=g[g.a.isin(NAMES)&g.b.isin(NAMES)]
            ref=g[g.gold.isin(NAMES)]
            valid=len(set(rated.a)|set(rated.b))>1
            agreement.append(dict(**ident,n=len(g),paired=len(rated),used=len(ref),omitted=len(g)-len(ref),
                conflicts=int((rated.a!=rated.b).sum()),skips=int(((g.a=="skip")|(g.b=="skip")).sum()),
                kappa=cohen_kappa_score(rated.a,rated.b) if valid else None))
            for c in ["vader","roberta"]:
                if ref.empty:
                    continue
                cm=confusion_matrix(ref.gold,ref[c],labels=NAMES)
                scores.append(dict(**ident,classifier=c,n=len(ref),
                    macro_f1=f1_score(ref.gold,ref[c],labels=NAMES,average="macro",zero_division=0)))
                for i,label in enumerate(NAMES):
                    count=int(cm[i].sum())
                    matrices.append(dict(**ident,classifier=c,true_label=label,support=count,
                        recall=cm[i,i]/count if count else None,**dict(zip(NAMES,cm[i]))))
    return dict(agreement=pd.DataFrame(agreement),metrics=pd.DataFrame(scores),confusion=pd.DataFrame(matrices))


def main():
    cfg,lock=verify(True)
    if check_files(PROC,["hourly.csv"],CONFIG)["freeze"]!=lock:
        raise ValueError("Different study")
    hourly=pd.read_csv(PROC/"hourly.csv")
    hourly.hour=pd.to_datetime(hourly.hour,utc=True)
    frame=select(candidates(cfg,hourly),cfg)
    PRIVATE.mkdir(parents=True,exist_ok=True)
    OUT.mkdir(parents=True,exist_ok=True)
    meta=metadata()
    counts=pd.crosstab(frame.topic,frame.stratum).reindex(index=cfg["topics"],
               columns=["random","disagreement","replacement"],fill_value=0)
    export(counts.reset_index(),OUT/"allocation.csv",meta)
    if counts.sum(axis=1).min()<75:
        print("Insufficient distinct posts. See allocation.csv")
        manifest(OUT,scope="validation shortfall")
        return
    key=PRIVATE/"key.csv"
    if not key.exists():
        frame.drop(columns="text").to_csv(key,index=False,mode="x")
    if not pd.read_csv(key,dtype=str).equals(frame.drop(columns="text")):
        raise ValueError("Private allocation changed")
    frame["a"]=sheet(frame,PRIVATE/"annotator_A.csv",42)
    frame["b"]=sheet(frame,PRIVATE/"annotator_B.csv",43)
    state="pending labels"
    if frame.a.ne("").any() or frame.b.ne("").any():
        frame["gold"],state=resolve(frame,PRIVATE/"adjudication.csv")
        for name,table in metrics(frame,cfg["topics"]).items():
            export(table,OUT/(name+".csv"),meta,status=state)
    manifest(PRIVATE,scope="restricted validation")
    manifest(OUT,scope="human validation",status=state,private_manifest=sha(PRIVATE/"manifest.json"))
    print(state,len(frame),"items. Keep all sheets and keys private.")
