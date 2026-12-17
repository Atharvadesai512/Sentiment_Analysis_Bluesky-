"""Check the complete, fixed benchmark and raw forecast inputs without any model fitting."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

from research.common import CONFIG, R, sha
from research.classifiers.qwen import CFG, SPEC, PROMPT


def check_files(folder: Path, names: list[str], config: Path) -> dict:
    """Verify paired provenance before accepting dependent outputs."""
    meta=json.loads((folder/"manifest.json").read_text(encoding="utf-8"))
    if meta["config_sha256"]!=sha(config):
        raise ValueError(f"Different configuration used for {folder.name}")
    for name in names:
        if meta["sha256"].get(name)!=sha(folder/name):
            raise ValueError(f"Stale or changed result {folder.name}/{name}")
    return meta


def verify_benchmark(folder: Path) -> dict:
    """Use the archived common gold vector and independently recompute Qwen metrics."""
    from sklearn.metrics import f1_score, confusion_matrix
    check_files(folder,["qwen_predictions.csv","metrics.json","decision.json",
                        "agreement.csv","label_counts.csv"],SPEC)
    scores=json.loads((folder/"metrics.json").read_text())["qwen"]
    choice=json.loads((folder/"decision.json").read_text())
    if scores["setup"]!=CFG or scores["prompt_sha256"]!=sha(PROMPT):
        raise ValueError("Qwen setup or prompt changed")
    rows=pd.read_csv(folder/"qwen_predictions.csv")
    gold=pd.read_csv(R/"benchmark/vader_predictions.csv")
    if (len(rows)!=CFG["rows"] or not np.array_equal(rows.row_id,np.arange(CFG["rows"]))
            or not rows.label.equals(gold.label) or not rows.prediction.isin([0,1,2,3]).all()
            or not rows.sec.gt(0).all() or not np.isfinite(rows.sec).all()):
        raise ValueError("Benchmark failed row, label or timing checks")
    f1=f1_score(rows.label,rows.prediction,labels=[0,1,2],average="macro",zero_division=0)
    cm=confusion_matrix(rows.label,rows.prediction,labels=[0,1,2,3])
    speed=len(rows)/rows.sec.sum()
    if (not np.array_equal(cm[:3],scores["confusion_true_rows_predicted_columns"])
            or not np.allclose([scores["macro_f1"],choice["macro_f1"],choice["posts_sec"]],
                               [f1,f1,speed],atol=1e-10,rtol=0)):
        raise ValueError("Benchmark results disagree with recorded predictions")
    pairs=pd.read_csv(folder/"agreement.csv")
    counts=pd.read_csv(folder/"label_counts.csv")
    for topic,n in [("all",300),("weather",150),("music",150)]:
        group=pairs[pairs.topic==topic]
        labels=counts[counts.topic==topic]
        if len(group)!=3 or not group.n.add(group.excluded).eq(n).all():
            raise ValueError("Incomplete agreement comparison")
        if set(labels.model)!={"vader","roberta","qwen"} or not labels[CFG["labels"]+["invalid"]].sum(axis=1).eq(n).all():
            raise ValueError("Incomplete label counts")
    return choice


def check_calendar(frame: pd.DataFrame, cfg: dict) -> None:
    dates=pd.date_range(cfg["start"],cfg["end"],freq="h",inclusive="left")
    if set(frame.topic)!=set(cfg["topics"]):
        raise ValueError("Topic roster changed")
    for _,g in frame.groupby("topic"):
        if not pd.DatetimeIndex(pd.to_datetime(g.hour,utc=True)).equals(dates):
            raise ValueError("Unexpected forecast calendar")


def check_snapshots(cfg: dict, start, end) -> None:
    """Require the programmed query boundaries and retrieval only after a sampled minute."""
    from research.sampling import RAW
    for path in (RAW/"short_exploratory").glob("*/*.json"):
        payload=json.loads(path.read_text(encoding="utf-8"))
        h=pd.Timestamp(payload["hour"])
        topic=payload["topic"]
        if topic not in cfg["topics"] or not start<=h<end or h!=h.floor("h"):
            raise ValueError("Unexpected raw topic-hour")
        if pd.Timestamp(payload["fetched"]) < h+pd.Timedelta(minutes=5):
            raise ValueError("Premature retrieval")
        if payload["provenance"]["config_sha256"]!=sha(CONFIG):
            raise ValueError("Mismatched raw protocol")
        if "error" in payload:
            continue
        delayed=pd.Timestamp(payload["fetched"])>=h+pd.Timedelta(hours=1)
        if payload.get("backfilled")!=delayed or any(r.get("backfilled")!=delayed for r in payload["posts"]):
            raise ValueError("Backfill flag mismatch")
        if path!=RAW/"short_exploratory"/topic/(h.strftime("%Y%m%dT%H")+".json"):
            raise ValueError("Unexpected snapshot path")
        expected=dict(q=topic,lang=cfg["language"],sort=cfg["sort"],limit=cfg["limit"],
                      since=h.isoformat(),until=(h+pd.Timedelta(minutes=1)).isoformat())
        if payload["query"]!=expected:
            raise ValueError("Unexpected search parameters")
