"""Audit 72-hour coverage from the earlier pilot. No post text or trial outcomes."""
import csv
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parent
PILOT = OUT.parents[1] / "experiments/pilot_coverage"


def count_windows(flags):
    streak = total = 0
    for valid in flags:
        streak = streak + 1 if valid else 0
        total += int(streak >= 25)
    return total


def main():
    hashes = json.loads((PILOT / "manifest.json").read_text())["sha256"]
    for name in ["selection.json", "hourly.csv", "coverage.csv"]:
        if hashlib.sha256((PILOT / name).read_bytes()).hexdigest() != hashes[name]:
            raise ValueError(f"Pilot file changed: {name}")
    topics = json.loads((PILOT / "selection.json").read_text())["selected"]
    with (PILOT / "hourly.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    with (PILOT / "coverage.csv").open(newline="") as f:
        totals = {r["topic"]: r for r in csv.DictReader(f)}
    start = datetime(2026, 12, 11, tzinfo=timezone.utc)
    hours = [start + timedelta(hours=h) for h in range(120)]
    results = []
    for topic in topics:
        sub = sorted((r for r in rows if r["topic"] == topic), key=lambda r: r["hour"])
        if [datetime.fromisoformat(r["hour"]) for r in sub] != hours:
            raise ValueError(f"Unexpected grid for {topic}")
        flags = [r["status"] == "complete" and int(r["usable"]) >= 12 for r in sub]
        if (sum(flags), count_windows(flags)) != (int(totals[topic]["twelve"]), int(totals[topic]["windows"])):
            raise ValueError(f"Coverage mismatch for {topic}")
        for h in (0, 24, 48):
            segment = flags[h:h+72]
            windows = count_windows(segment)
            results.append(dict(topic=topic, first_utc_date=hours[h].date(),
                                last_utc_date=hours[h+71].date(), qualifying_hours=sum(segment),
                                complete_windows=windows, potential_comparisons=max(0, windows-1)))
    with (OUT / "pilot_feasibility.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=results[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    for topic in topics:
        print(topic, [(r["qualifying_hours"], r["potential_comparisons"])
                      for r in results if r["topic"] == topic])


if __name__ == "__main__":
    main()
