"""Verify eligibility decisions and enforce the prospective boundary against Git."""
from datetime import datetime,timezone
import json
from pathlib import Path
from research.common import R, ROOT, EXP, CONFIG, git, sha
from research.classifiers.qwen import PROMPT, SPEC

FILES=["research/protocol_config.yaml","research/PROTOCOL.md","research/qwen_config.json",
 "research/pilot_config.json","research/requirements.lock","research/classifiers","research/forecasters",
 "research/analysis",":(glob)research/*.py","sentiment/forecast_sampled_28days.py","research/Makefile","Makefile"]
PILOT=EXP/"pilot_coverage/selection.json"
DECISION=EXP/"qwen_benchmark/decision.json"
D=R/"data/coverage/checkpoint_D.json"


def decisions():
    selection=json.loads(PILOT.read_text())
    topics=selection["selected"]
    if not 4<=len(set(topics))<=6 or "weather" not in topics:
        raise ValueError("Checkpoint B did not identify 4–6 qualifying topics with weather")
    q=json.loads(DECISION.read_text())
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
    commit=git("log","-1","--format=%H","--grep=^PROTOCOL FREEZE$")
    if not commit or commit not in (R/"DECISIONS.md").read_text(encoding="utf-8"):
        raise RuntimeError("Missing recorded PROTOCOL FREEZE commit")
    if git("diff","--name-only",commit,"--",*FILES) or git("ls-files","--others","--exclude-standard","--",*FILES):
        raise RuntimeError("Research code or config changed since freeze. Record amendment and analyze as exploratory.")
    start,end=[datetime.fromisoformat(cfg[k]) for k in ("start","end")]
    if start<=datetime.fromisoformat(git("show","-s","--format=%cI",commit)) or (end-start).total_seconds()!=21*86400:
        raise RuntimeError("Evaluation period must start after freeze and span 21 days")
    if start.utcoffset().total_seconds() or start.time().isoformat()!="00:00:00":
        raise RuntimeError("Use UTC midnight")
    if require_d:
        checkpoint=json.loads(D.read_text())
        if datetime.now(timezone.utc)<end or checkpoint["freeze"]!=commit or checkpoint["config_sha256"]!=sha(CONFIG):
            raise RuntimeError("Checkpoint D has not closed this study")
        if checkpoint["inputs"]!=raw_hashes():
            raise RuntimeError("Raw data changed since checkpoint D")
    return cfg,commit


def raw_hashes():
    raw=R/"data/raw/confirmatory"
    return {p.relative_to(raw).as_posix():sha(p) for p in sorted(raw.glob("*/*.json"))}


def close():
    from research.sampling import coverage, manifest, HEALTH
    cfg,commit=verify()
    if datetime.now(timezone.utc)<datetime.fromisoformat(cfg["end"]):
        raise RuntimeError("Do not close an unfinished period")
    if D.exists():
        verify(True)
        return
    df=coverage(CONFIG)
    if not df.attempted.all():
        raise RuntimeError("Unattempted hours. Resume collection.")
    from research.common import metadata
    D.write_text(json.dumps(dict(**metadata(),freeze=commit,inputs=raw_hashes()),indent=2))
    manifest(HEALTH,scope="confirmatory coverage",freeze=commit)
    print("Checkpoint D complete. Report coverage before continuing.")
