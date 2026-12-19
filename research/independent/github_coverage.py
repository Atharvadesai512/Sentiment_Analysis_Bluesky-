"""Read-only GitHub Actions audit. Uses public metadata, never keys or posts."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen
import csv
import json
import re

REPO = "Atharvadesai512/Sentiment_Analysis_Bluesky-"
SHA = {"a43773816ad86eef3c9faa870a1d1ba2d8b99df6", "7c8cec4b39a219124387678279735e585d3a2b31"}
WORKFLOWS = ("bluesky-72h.yml", "bluesky-recovery.yml")
START = datetime(2026, 12, 18, tzinfo=timezone.utc)
HOUR = timedelta(hours=1)
PREFIX = r"bsky72-107eae7e-([0-9a-f]{108})-(\d+)-(\d+)"


def get(path):
    req = Request(f"https://api.github.com/repos/{REPO}/actions/{path}",
                  headers={"Accept": "application/vnd.github+json", "User-Agent": "study-coverage-check"})
    with urlopen(req, timeout=25) as response:
        return json.load(response)


def pages(path, field):
    page = 1
    while True:
        data = get(f"{path}?per_page=100&page={page}")
        yield from data[field]
        if data["total_count"] <= page*100:
            return
        page += 1


def audit(runs, artifacts, now):
    due = max(0, min(72, 1 + (now - START - timedelta(minutes=5)) // HOUR)) * 6
    saved = late = early = overlap = batches = 0
    bundles = []
    seen = set()
    for a in artifacts:
        rid = (a.get("workflow_run") or {}).get("id")
        if rid not in runs or a["expired"] or a["id"] in seen:
            continue
        seen.add(a["id"])
        match = re.fullmatch(PREFIX, a["name"])
        bundle = re.fullmatch(r"bsky72-final-(\d+)-(\d+)-(\d+)", a["name"])
        if bundle and int(bundle[2]) == rid:
            bundles.append((int(bundle[1]), rid))
        if not match or int(match[2]) != rid:
            continue
        mask = int(match[1], 16)
        batches += 1
        overlap += (saved & mask).bit_count()
        saved |= mask
        start = datetime.fromisoformat(runs[rid]["run_started_at"] or runs[rid]["created_at"])
        upload = datetime.fromisoformat(a["created_at"])
        # Bound the retrieval time between job start and artifact creation.
        # A rerun can have a later start than a previous attempt.
        same_attempt = int(match[3]) == runs[rid]["run_attempt"]
        for i in range(432):
            if mask >> i & 1:
                end = START + (i//6+1)*HOUR
                if same_attempt and start >= end:
                    late |= 1 << i
                if upload < end:
                    early |= 1 << i
    pending = ((1 << due)-1) & ~saved
    return dict(saved=saved.bit_count(), due=due, batches=batches, overlap=overlap,
                missing=pending.bit_count(), future=432-due, bundle=max(bundles, default=None),
                definitely_delayed=(late & ~early).bit_count() if not overlap else None,
                uploaded_in_hour=early.bit_count(),
                gaps={str(START+h*HOUR): n for h in range(72)
                      if (n := (pending >> (6*h) & 63).bit_count())})


def report():
    now = datetime.now(timezone.utc)
    runs = {}
    lines = ["# Bluesky collection check", "", f"Checked {now:%d %B %Y at %H:%M UTC}.",
             "", "| Workflow | State | Runs | Successful | Latest run |",
             "|---|---|---:|---:|---|"]
    for wf in WORKFLOWS:
        meta = get(f"workflows/{wf}")
        subset = {r["id"]:r for r in pages(f"workflows/{wf}/runs", "workflow_runs")
                  if r["head_sha"] in SHA and r["head_branch"] == "main"
                  and r["event"] in {"schedule", "workflow_dispatch", "push"}}
        runs.update(subset)
        success = sum(r["conclusion"] == "success" for r in subset.values())
        rid = max(subset, key=lambda k: subset[k]["created_at"], default=None)
        last = f'[{subset[rid]["created_at"]}](https://github.com/{REPO}/actions/runs/{rid})' if rid else "None"
        lines.append(f"| {wf} | {meta['state']} | {len(subset)} | {success} | {last} |")
    a = audit(runs, pages("artifacts", "artifacts"), now)
    lines.extend(["", f"**{a['saved']} unique responses saved out of {a['due']} due.** "
                  f"{a['missing']} outstanding and {a['future']} still to come out of 432 planned.",
                  "", f"{a['batches']} unexpired batches. {a['overlap']} duplicate topic-hours excluded.",
                  "", f"{a['uploaded_in_hour']} responses were uploaded within the sampled hour."])
    if a["definitely_delayed"] is not None:
        lines.append(f"At least {a['definitely_delayed']} were collected late because their runs began after the sampled hour ended.")
    lines += ["", "These are bounds from run and upload times. Use the encrypted records' retrieval times for the final analysis.",
              "", "## Outstanding hours (UTC)", ""]
    lines += [f"- {h} — {n} missing" for h,n in a["gaps"].items()] or ["None due."]
    if a["bundle"]:
        n, rid = a["bundle"]
        lines.extend(["",f"[Largest final bundle, {n} reported responses](https://github.com/{REPO}/actions/runs/{rid})"])
    lines += ["", "## Research feasibility", "",
              "Each eligible forecast requires 24 consecutive input hours plus the next hour. Each hour needs a complete response with at least 12 retained posts. The first eligible example initializes ridge, leaving at most 47 matched comparisons per topic over two evaluation dates.",
              "", "The table uses the earlier five-day pilot only. It does not estimate the number of usable windows in this collection.", "",
              "| Topic | Hours with 12 posts out of 120 | Complete 25-hour windows |",
              "|---|---:|---:|"]
    folder = Path(__file__).resolve().parents[1] / "experiments/pilot_coverage"
    selected = json.loads((folder/"selection.json").read_text())["selected"]
    with (folder/"coverage.csv").open(newline="") as f:
        lines += [f"| {r['topic']} | {r['twelve']} | {r['windows']} |" for r in csv.DictReader(f) if r["topic"] in selected]
    lines += ["", "## Completion", "",
              "The final six requests become due at 04:35 IST on 21 December. The observation period ends at 05:30 IST. Recovery can run until 17:30 IST. Wait for a verified full bundle or the recovery cutoff before freezing missing hours.",
              "", "Restore the encrypted batches locally, verify completeness, and report Checkpoint D before scoring. Report all six topics, including any with zero windows. Compare six versus twelve input posts against the same twelve-post target, keeping the historical results separate. Treat this short study as descriptive. Ten evaluation dates are required for the planned inference."]
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
