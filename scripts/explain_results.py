"""Read-only walkthrough of the published forecasts. No ML packages required.

The zero forecast is a post hoc descriptive check, outside the frozen study.
"""
import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "research/experiments/shared_target_short_exploratory/main"
MODELS = ("timestral", "chronos2", "ridge", "last_value")
TOPICS = ("news", "work", "game")
CLASSIFIERS = ("roberta", "vader")


def load_cases():
    """One target and eight predictions per (topic, UTC hour, classifier)."""
    source = MAIN / "predictions.csv"
    meta = json.loads((MAIN / "manifest.json").read_text(encoding="utf8"))
    if hashlib.sha256(source.read_bytes()).hexdigest() != meta["sha256"][source.name]:
        raise ValueError("Main archive changed. Run scripts/verify_results.py first.")
    cases = {}
    with source.open(encoding="utf8", newline="") as stream:
        for row in csv.DictReader(stream):
            key = row["topic"], row["hour"], row["classifier"]
            arm = row["method"], int(row["posts"])
            actual = float(row["actual"])
            target, predictions = cases.setdefault(key, (actual, {}))
            if actual != target or arm in predictions:
                raise ValueError(f"Conflicting records at {key}")
            predictions[arm] = float(row["prediction"])
    arms = {(m, k) for m in MODELS for k in (6, 12)}
    for key, (_, predictions) in cases.items():
        if set(predictions) != arms:
            raise ValueError(f"Missing prediction at {key}")
    hours = {(t, h) for t, h, _ in cases}
    if len(hours) != 84 or set(cases) != {(t, h, c) for t, h in hours for c in CLASSIFIERS}:
        raise ValueError("Expected the same 84 cases for each classifier")
    return cases


def trace(cases, topic, hour, classifier):
    key = topic, hour + ":00:00+00:00", classifier
    if key not in cases:
        raise SystemExit("No matched forecast there. Check inclusion.csv or run with --list.")
    y, predictions = cases[key]
    print(f"{topic} | {hour}:00 UTC | {classifier} | target = {y:+.6f}")
    print("method       posts    predicted     pred - y    abs error    sq error")
    for (m, k), p in sorted(predictions.items()):
        e = p - y
        print(f"{m:12} {k:5} {p:12.6f} {e:12.6f} {abs(e):12.6f} {e*e:11.6f}")


def summarize(cases, classifier, model, budget, day):
    groups = defaultdict(list)
    for (t, h, c), (y, pred) in cases.items():
        if c == classifier and (day == "all" or h[8:10] == day):
            pair = abs(y), abs(pred[model, budget] - y)
            groups[t].append(pair)
            groups["pooled"].append(pair)
    print(f"\nPost hoc | {classifier} | {model} | {budget} inputs | Dec {day} | MAE")
    print("topic       n        zero        model   zero-model   win/tie/loss")
    for topic in (*TOPICS, "pooled"):
        rows = groups[topic]
        if not rows:
            continue
        z, m = map(mean, zip(*rows))
        wins = sum(a - b > 1e-12 for a, b in rows)
        losses = sum(b - a > 1e-12 for a, b in rows)
        ties = len(rows) - wins - losses
        print(f"{topic:8} {len(rows):4} {z:11.5f} {m:12.5f} {z-m:+12.5f}   {wins}/{ties}/{losses}")
        if day == "all" and topic == "pooled":
            with (ROOT / "research/paper/final/scorecard.csv").open(encoding="utf8") as f:
                score = next(r for r in csv.DictReader(f)
                             if r["classifier"] == classifier and r["method"] == model)
            if not math.isclose(m, float(score[f"mae{budget}"]), abs_tol=1e-12, rel_tol=0):
                raise ValueError("Mismatch with the published scorecard")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--list", action="store_true", help="Show evaluated topic-hours and exit")
    p.add_argument("--topic", choices=TOPICS, default="news", help="Worked example only")
    p.add_argument("--hour", default="2026-12-20 14", help="Worked example in UTC, YYYY-MM-DD HH")
    p.add_argument("--classifier", choices=CLASSIFIERS, default="roberta", help="Worked example only")
    p.add_argument("--model", choices=MODELS, default="timestral", help="Zero comparison only")
    p.add_argument("--posts", type=int, choices=[6, 12], default=12, help="Zero comparison only")
    p.add_argument("--day", choices=("19", "20", "all"), default="all", help="Zero comparison only")
    args = p.parse_args()
    cases = load_cases()
    if args.list:
        for topic, hour in sorted({(t, h[:13]) for t, h, _ in cases}):
            print(topic, hour)
        return
    trace(cases, args.topic, args.hour, args.classifier)
    for c in CLASSIFIERS:
        summarize(cases, c, args.model, args.posts, args.day)
    print("\nPositive zero-model favors the model. Wins count lower absolute errors than zero.")
    print("Pooled includes all topics above it. Overlapping hours limit inference.")


if __name__ == "__main__":
    main()
