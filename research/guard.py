"""Verify eligibility decisions and enforce the prospective boundary against Git."""
from datetime import datetime,timezone
import json
from pathlib import Path
from research.common import R, ROOT, EXP, CONFIG, git, sha
from research.classifiers.qwen import PROMPT, SPEC

FILES=["research/protocol_config.yaml","research/PROTOCOL.md","research/cloud",".github/workflows/bluesky-72h.yml","research/qwen_config.json",
 "research/pilot_config.json","research/requirements.lock","research/classifiers","research/forecasters",
 "research/analysis","research/experiments/pilot_coverage/selection.json",
 "research/experiments/qwen_benchmark/decision.json",":(glob)research/*.py","sentiment/forecast_sampled_28days.py","research/launch.ps1","research/Makefile","Makefile"]
PILOT=EXP/"pilot_coverage/selection.json"
DECISION=EXP/"qwen_benchmark/decision.json"
D=R/"data/coverage/checkpoint_D.json"


def decisions():
    from research.checkpoints import check_files, verify_benchmark
    check_files(PILOT.parent, [PILOT.name,"coverage.csv","hourly.csv"], R/"pilot_config.json")
    selection=json.loads(PILOT.read_text())
    topics=selection["selected"]
    import csv
    with (PILOT.parent/"coverage.csv").open() as stream:
        rows=list(csv.DictReader(stream))
    if len(rows)!=12 or any(int(row["attempted"])!=120 for row in rows):
        raise ValueError("Pilot incomplete")
    passing=sorted([row for row in rows if int(row["twelve"])>=84],
                   key=lambda row:(-int(row["windows"]),-int(row["twelve"]),row["topic"]))
    terms=[row["topic"] for row in passing]
    if "weather" not in terms or topics!=["weather"]+[t for t in terms if t!="weather"][:5]:
        raise ValueError("Selection differs from coverage rule")
    if not 4<=len(set(topics))<=6 or "weather" not in topics:
        raise ValueError("Checkpoint B did not identify 4–6 qualifying topics with weather")
    q=verify_benchmark(DECISION.parent)
    if q["rows"]!=12284 or q["config_sha256"]!=sha(SPEC) or q["prompt_sha256"]!=sha(PROMPT):
        raise ValueError("Incomplete or different classifier benchmark")
    if q["include"]!=(q["macro_f1"]>=.529 and q["posts_sec"]>=1.0):
        raise ValueError("Inconsistent classifier decision")
    return topics,["vader","roberta"]+(["qwen"] if q["include"] else [])


def verify(require_d=False):
    cfg=json.loads(CONFIG.read_text())
    if cfg["status"]!="final" or not cfg["start"] or not cfg["end"]:
        raise RuntimeError("Prospective study locked. Complete checkpoints B and C and commit the protocol first.")
    if (cfg["topics"],cfg["classifiers"])!=decisions():
        raise RuntimeError("Decision mismatch")
    log=(R/"DECISIONS.md").read_text(encoding="utf-8")
    amend="e112193cc9e3c0b1a145bd887260e1c958dc8bc8"
    original=cfg["original_freeze"]
    previous="964440fed494ae9d0ed3ae905b4a8579b261cd01"
    commit=git("log","-1","--format=%H","--grep=^PRE-SCORING AMENDMENT 2 - THREE DAY PILOT$")
    for ref,title in [(original,"PROTOCOL FREEZE"),(amend,"PRE-SCORING AMENDMENT 1"),(previous,"LOCK AMENDED ANALYSIS"),(commit,"PRE-SCORING AMENDMENT 2 - THREE DAY PILOT")]:
        if not ref or ref not in log or git("show","-s","--format=%s",ref)!=title:
            raise RuntimeError("Missing study record for "+title)
    git("merge-base","--is-ancestor",original,amend)
    git("merge-base","--is-ancestor",amend,previous)
    git("merge-base","--is-ancestor",previous,commit)
    if git("diff","--name-only",commit,"--",*FILES[:2]):
        raise RuntimeError("Protocol changed after amendment")
    if git("diff","--name-only",commit,"--",*FILES) or git("ls-files","--others","--exclude-standard","--",*FILES):
        raise RuntimeError("Research code or config changed since freeze. Record amendment and analyze as exploratory.")
    start,end=[datetime.fromisoformat(cfg[k]) for k in ("start","end")]
    if start<=datetime.fromisoformat(git("show","-s","--format=%cI",commit)) or (end-start).total_seconds()!=3*86400 or cfg["days"]!=3 or cfg["scope"]!="short_exploratory":
        raise RuntimeError("Evaluation period must start after freeze and span three days")
    if start.utcoffset().total_seconds() or start.time().isoformat()!="00:00:00":
        raise RuntimeError("Use UTC midnight")
    if require_d:
        if datetime.now(timezone.utc)<end:
            raise RuntimeError("Locked until the study ends and checkpoint D is reported")
        if not D.is_file() or not any(line.endswith("Checkpoint D reported "+sha(D)) for line in log.splitlines()):
            raise RuntimeError("Locked until checkpoint D coverage has been reported and recorded")
        checkpoint=json.loads(D.read_text())
        if datetime.now(timezone.utc)<end or checkpoint["freeze"]!=commit or checkpoint["config_sha256"]!=sha(CONFIG):
            raise RuntimeError("Checkpoint D has not closed this study")
        if any(sha(D.parent/name)!=digest for name,digest in checkpoint["coverage"].items()):
            raise RuntimeError("Coverage changed after checkpoint D")
        if checkpoint["inputs"]!=raw_hashes():
            raise RuntimeError("Raw data changed since checkpoint D")
    return cfg,commit


def raw_hashes():
    raw=R/"data/raw/short_exploratory"
    return {p.relative_to(raw).as_posix():sha(p) for p in sorted(raw.glob("*/*.json"))}


def close():
    from research.sampling import coverage, manifest, HEALTH, write_once
    from research.checkpoints import check_snapshots
    cfg,commit=verify()
    if datetime.now(timezone.utc)<datetime.fromisoformat(cfg["end"]):
        raise RuntimeError("Do not close an unfinished period")
    if D.exists():
        print("Checkpoint D already prepared",sha(D))
        return
    check_snapshots(cfg,datetime.fromisoformat(cfg["start"]),datetime.fromisoformat(cfg["end"]))
    df=coverage(CONFIG)
    if not df.attempted.all():
        raise RuntimeError("Unattempted hours. Resume collection.")
    from research.common import metadata
    write_once(D,dict(**metadata(),freeze=commit,inputs=raw_hashes(),
                      coverage={name:sha(HEALTH/name) for name in ("daily_report.md","coverage.csv","daily.csv","hourly.csv","time_of_day.csv")}))
    print("Receipt SHA256",sha(D))
    manifest(HEALTH,scope="short_exploratory coverage",freeze=commit)
    print("Checkpoint D complete. Report coverage before continuing.")
