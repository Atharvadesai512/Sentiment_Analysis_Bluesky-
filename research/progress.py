"""Read-only progress for the long CPU benchmark and the locked UTC period."""
import json
from datetime import datetime,timezone,timedelta
from pathlib import Path
import sqlite3
from research.common import R, CONFIG, EXP, CAVEAT, sha
from research.classifiers.qwen import SPEC, CFG, PROMPT
from research.guard import DECISION, D


def benchmark_counts() -> dict:
    """Do not expose partial predictions, labels or evaluation scores."""
    database=DECISION.parent/"private/progress.sqlite"
    total=CFG["rows"]
    if not database.exists():
        return {"completed":0,"total":total}
    key=sha(SPEC)+sha(PROMPT)+sha(R/"classifiers/qwen.py")
    with sqlite3.connect(database.as_uri()+"?mode=ro",uri=True) as db:
        count,seconds=db.execute("SELECT count(*),sum(sec) FROM bench WHERE config=?",(key,)).fetchone()
        recent=db.execute("SELECT avg(sec) FROM (SELECT sec FROM bench WHERE config=? ORDER BY i DESC LIMIT 256)",(key,)).fetchone()[0]
    return dict(completed=count,total=total,seconds=seconds,
                recent_rate=1/recent if recent else None,eta_minutes=round((total-count)*recent/60) if recent else None,
                age_seconds=round(datetime.now(timezone.utc).timestamp()-database.stat().st_mtime))


def summary():
    print(CAVEAT)
    if DECISION.exists():
        from research.checkpoints import verify_benchmark
        q=verify_benchmark(DECISION.parent)
        print(f"TweetEval finished. Qwen macro F1 {q['macro_f1']:.4f}, {q['posts_sec']:.3f} posts/s. Include {q['include']}.")
    else:
        b=benchmark_counts()
        print(f"Qwen test rows saved {b['completed']:,} / {b['total']:,}.")
        if b.get("recent_rate") and b["completed"]<b["total"]:
            if b["age_seconds"]>300:
                print("No saved batch for five minutes. Check the process before resuming.")
            else:
                print(f"About {b['eta_minutes']} minutes of inference left at {b['recent_rate']:.2f} posts/s, plus agreement checks.")
        elif b["completed"]==b["total"]:
            print("All test rows saved. Awaiting the agreement check and final decision.")
    cfg=json.loads(CONFIG.read_text())
    if cfg["status"]!="final":
        print("Study locked pending protocol freeze.")
        return
    from research.guard import verify
    cfg,commit=verify()
    print("Protocol",commit)
    print("UTC interval",cfg["start"],"to",cfg["end"],"(end exclusive)")
    from research.sampling import grid,key
    due=[h for h in grid(cfg) if h+timedelta(minutes=5)<=datetime.now(timezone.utc)]
    for t in cfg["topics"]:
        print(t,sum(key(cfg,t,h).exists() for h in due),"responses for",len(due),"due hours")
    print("Coverage checkpoint", "closed" if D.exists() else "open")
