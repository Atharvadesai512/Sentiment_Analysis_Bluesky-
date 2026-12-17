"""Run a resumable benchmark with no partial-score selection. No text in public outputs."""
from itertools import combinations
import json
import sqlite3
import time
import hashlib
import numpy as np
import pandas as pd
from research.common import R, ROOT, EXP, manifest, sha, metadata, setup, CAVEAT
from research.classifiers import MODELS
from research.classifiers.qwen import CFG, SPEC, PROMPT, Qwen

OUT=EXP/"qwen_benchmark"
PRIVATE=OUT/"private"
TEST=ROOT/"data/bilstm_test.csv"
NAMES=CFG["labels"]


def evaluate(gold, pred):
    """4th prediction column represents invalid. It counts as a missed true class."""
    gold=np.asarray(gold,dtype=int)
    pred=np.asarray(pred,dtype=int)
    if gold.shape!=pred.shape or not len(gold) or not np.isin(gold,[0,1,2]).all() or not np.isin(pred,[0,1,2,3]).all():
        raise ValueError("Invalid benchmark labels or length")
    table=np.zeros((3,4),int)
    np.add.at(table,(gold,pred),1)
    report={}
    for i,name in enumerate(NAMES):
        tp=int(table[i,i])
        p=tp/max(1,int(table[:,i].sum()))
        r=tp/max(1,int(table[i].sum()))
        report[name]=dict(precision=p,recall=r,f1=2*p*r/(p+r) if p+r else 0,support=int(table[i].sum()))
    return dict(n=len(gold),accuracy=float(np.mean(gold==pred)),macro_f1=float(np.mean([d["f1"] for d in report.values()])),
                invalid=int(table[:,-1].sum()),invalid_rate=float(np.mean(pred==3)),per_class=report,
                confusion_true_rows_predicted_columns=table.tolist(),rows=NAMES,columns=NAMES+["invalid"])


def baselines(test=None):
    results={}
    for name in ["vader","roberta","linear","bilstm_saved"]:
        p=pd.read_csv(R/f"benchmark/{name}_predictions.csv")
        m=json.loads((R/f"benchmark/{name}_metrics.json").read_text())
        if m["test_sha256"]!=CFG["test_sha256"] or len(p)!=CFG["rows"] or not np.array_equal(p.row_id,np.arange(len(p))):
            raise ValueError("Unmatched test rows")
        if test is not None and not np.array_equal(p.label,test.label):
            raise ValueError("Test labels mismatch")
        results[name]=dict(**evaluate(p.label,p.prediction),timing=m["timing"],hardware=m["platform"],
                           origin="archived predictions and original timings",setup=m["metadata"])
    return results


def run_qwen(test,model):
    """Persist predictions in atomic batches. Resume only under an identical specification."""
    import torch
    key=sha(SPEC)+sha(PROMPT)+sha(R/"classifiers/qwen.py")
    with sqlite3.connect(PRIVATE/"progress.sqlite") as db:
        db.execute("CREATE TABLE IF NOT EXISTS bench (config TEXT, i INTEGER, label INTEGER, sec REAL, PRIMARY KEY(config,i))")
        existing={i for i, in db.execute("SELECT i FROM bench WHERE config=?",(key,))}
        todo=[i for i in range(len(test)) if i not in existing]
        if todo:
            model.classify(["A test post."])
            torch.cuda.synchronize(model.device)
        for j in range(0,len(todo),model.batch):
            idx=todo[j:j+model.batch]
            texts=test.text.iloc[idx].tolist()
            start=time.perf_counter()
            labels=model.classify(texts)
            torch.cuda.synchronize(model.device)
            elapsed=time.perf_counter()-start
            if len(labels)!=len(idx):
                raise ValueError("Lost predictions")
            db.executemany("INSERT INTO bench VALUES(?,?,?,?)",
                [(key,i,3 if v is None else v+1,elapsed/len(idx)) for i,v in zip(idx,labels)])
            db.commit()
            if j%128==0 or j+model.batch>=len(todo):
                n,total=db.execute("SELECT COUNT(*),SUM(sec) FROM bench WHERE config=?",(key,)).fetchone()
                print(f"Qwen {n}/{len(test)} at {n/total:.3f} posts/s",flush=True)
                (OUT/"progress.json").write_text(json.dumps(dict(n=n,seconds=total,total=len(test),key=key)))
        p=pd.read_sql_query("SELECT i AS row_id,label AS prediction,sec FROM bench WHERE config=? ORDER BY i",db,params=[key])
    if not np.array_equal(p.row_id,np.arange(len(test))):
        raise ValueError("Incomplete benchmark")
    p["label"]=test.label
    p.to_csv(OUT/"qwen_predictions.csv",index=False)
    return dict(**evaluate(p.label,p.prediction),timing=dict(posts_per_second=len(p)/p.sec.sum(),
             elapsed_seconds=p.sec.sum(),ms_per_post=1000*p.sec.mean()),hardware=torch.cuda.get_device_name(model.device),
             origin="zero-shot, constrained next-token scores",setup=CFG,prompt_sha256=sha(PROMPT))


def blind_sample():
    """Equal allocation over two historical topics. No model selection by agreement."""
    with sqlite3.connect((ROOT/"data/forecast_extension/topic_samples.sqlite").as_uri()+"?mode=ro",uri=True) as db:
        posts=pd.read_sql_query("SELECT topic,uri,text,created_at FROM posts WHERE length(trim(text))>=10",db)
    posts["id"]=posts.uri.map(lambda x:hashlib.sha256(("42|"+x).encode()).hexdigest()[:20])
    posts=posts.sort_values(["id","topic"]).drop_duplicates("uri").drop_duplicates("text")
    sample=posts.groupby("topic").head(150).sort_values("id").reset_index(drop=True)
    if len(sample)!=300:
        raise ValueError("Need two strata of 150")
    path=PRIVATE/"bluesky_blind.csv"
    if not path.exists():
        # Avoid spreadsheet formula execution on untrusted public text.
        safe=sample.text.map(lambda t:"'"+t if t.lstrip().startswith(("=","+","-","@")) or t.startswith(("\t","\r","\n")) else t)
        pd.DataFrame(dict(id=sample.id,text=safe,label="")).to_csv(path,index=False,encoding="utf-8-sig")
    return sample


def agreement(sample,loaded=None):
    from sklearn.metrics import cohen_kappa_score
    predictions={}
    for name,cls in MODELS.items():
        if name=="qwen" and loaded is None:
            continue
        model=loaded if name=="qwen" else cls()
        vals=[]
        for j in range(0,len(sample),model.batch):
            vals.extend(model.classify(sample.text.iloc[j:j+model.batch].tolist()))
        predictions[name]=[3 if v is None else v+1 for v in vals]
        del model
    frame=sample[["id","topic"]].assign(**predictions)
    frame.to_csv(PRIVATE/"agreement_labels.csv",index=False)
    pairs=[]
    counts=[]
    for topic,part in [("all",frame),*frame.groupby("topic")]:
        for name in predictions:
            counts.append(dict(topic=topic,model=name,**{label:int(part[name].eq(i).sum())
                          for i,label in enumerate(NAMES+["invalid"])}))
        for a,b in combinations(predictions,2):
            valid=part[(part[a]<3)&(part[b]<3)]
            pairs.append(dict(topic=topic,a=a,b=b,n=len(valid),excluded=len(part)-len(valid),
                        kappa=cohen_kappa_score(valid[a],valid[b],labels=[0,1,2]) if len(valid) else None))
    pd.DataFrame(pairs).to_csv(OUT/"agreement.csv",index=False)
    pd.DataFrame(counts).to_csv(OUT/"label_counts.csv",index=False)


def validate_optional():
    labels=pd.read_csv(PRIVATE/"bluesky_blind.csv",keep_default_na=False)
    if not labels.label.astype(bool).any():
        return
    if len(labels)!=300 or not labels.label.isin(NAMES).all():
        print("Optional validation incomplete. No human Bluesky metrics.")
        return
    pred=pd.read_csv(PRIVATE/"agreement_labels.csv")
    df=pred.merge(labels[["id","label"]],on="id",validate="one_to_one")
    if len(df)!=300:
        raise ValueError("Annotation IDs differ")
    rows=[dict(model=m,**evaluate(df.label.map(NAMES.index),df[m])) for m in MODELS if m in df]
    (OUT/"optional_validation.json").write_text(json.dumps(rows,indent=2))


def main():
    setup()
    PRIVATE.mkdir(parents=True,exist_ok=True)
    if sha(TEST)!=CFG["test_sha256"]:
        raise ValueError("Wrong TweetEval test checksum")
    test=pd.read_csv(TEST)
    results=baselines(test)
    example=blind_sample()
    model=Qwen()
    q=results["qwen"]=run_qwen(test,model)
    agreement(example,model)
    validate_optional()
    include=q["macro_f1"]>=CFG["min_f1"] and q["timing"]["posts_per_second"]>=CFG["min_posts_sec"]
    decision=dict(include=bool(include),macro_f1=q["macro_f1"],posts_sec=q["timing"]["posts_per_second"],
                  rows=q["n"],prompt_sha256=sha(PROMPT),config_sha256=sha(SPEC),limitation=CAVEAT)
    (OUT/"metrics.json").write_text(json.dumps(results,indent=2))
    (OUT/"decision.json").write_text(json.dumps(decision,indent=2))
    manifest(OUT,SPEC,prompt_sha256=sha(PROMPT),scope="TweetEval test plus exploratory Bluesky agreement",
             timing="CUDA-synchronized per batch, including tokenization and transfers, excluding startup and warmup.")
    print(decision,flush=True)


if __name__=="__main__":
    main()
