"""Build the public and offline dashboards from aggregate hourly records."""
import argparse
import json
from datetime import datetime, timezone

from audit import out, read, root

REPO = "https://github.com/Atharvadesai512/Sentiment_Analysis_Bluesky-"
MODELS = ["timestral", "chronos2", "ridge", "last_value"]
START = datetime(2026, 12, 18, tzinfo=timezone.utc)


def hour(row):
    elapsed = (datetime.fromisoformat(row["hour"]) - START).total_seconds()
    if elapsed % 3600 or not 0 <= elapsed < 72 * 3600:
        raise ValueError("Unexpected time outside hourly calendar")
    return int(elapsed // 3600)


def data():
    samples = {}
    for r in read(out / "hour_counts.csv"):
        hours = samples.setdefault(r["topic"], {})
        i = hour(r)
        if i in hours:
            raise ValueError("Duplicate slot")
        hours[i] = [int(r["usable"]), int(r["backfilled"] == "True")]
    if len(samples) != 6 or any(len(hours) != 72 for hours in samples.values()):
        raise ValueError("Incomplete sampling grid")
    cells = {}
    for r in read(root / "experiments/shared_target_short_exploratory/main/predictions.csv"):
        t, c, i = r["topic"], r["classifier"], hour(r)
        key = t, c, i
        actual = float(r["actual"])
        cell = cells.setdefault(key, [actual] + [None] * 8)
        k = 1 + 2 * MODELS.index(r["method"]) + ["6", "12"].index(r["posts"])
        if cell[0] != actual or cell[k] is not None or i < 24:
            raise ValueError(f"Conflicting predictions for {key}")
        cell[k] = float(r["prediction"])
    points = []
    for (t, c, i), cell in sorted(cells.items()):
        if None in cell:
            raise ValueError("Incomplete model grid")
        points.append([t, c, i - 24, *cell])
    if len(points) != 168:
        raise ValueError("Expected 84 matched cases under each classifier")
    scores = {r["model"]: [float(r["accuracy"]), float(r["macro_f1"]), int(r["n"])]
              for r in read(root / "results/tables/short_exploratory/main/table2.csv")}
    variants = read(out / "coverage_audit.csv")
    composition = json.loads((out / "hourly_composition.json").read_text(encoding="utf8"))
    if set(composition) != set(samples) or any(len(rows) != 72 for rows in composition.values()):
        raise ValueError("Incomplete composition grid")
    for t, c, i, actual, *_ in points:
        values = composition[t][i + 24][["roberta", "vader"].index(c)]
        if values is None or sum(values) != 12 or abs((values[2] - values[0]) / 12 - actual) > 1e-12:
            raise ValueError("Composition disagrees with saved target")
    return dict(composition=composition, points=points, coverage=samples, benchmark=scores,
                counts={v: sum(int(r["cases"]) for r in variants if r["variant"] == v)
                        for v in sorted({r["variant"] for r in variants})})


def render(pages=False):
    html = (out / "dashboard.html.in").read_text(encoding="utf8")
    prefix = REPO + "/raw/refs/heads/main/research/paper/final/" if pages else ""
    feed = "https://raw.githubusercontent.com/Atharvadesai512/Sentiment_Analysis_Bluesky-/main/docs/data/hourly.json"
    hourly_js = (out / "dashboard_hourly.js").read_text(encoding="utf8")
    values = dict(HOURLY_JS=hourly_js, REPO=REPO, BASE=prefix, FEED=feed, DATA=json.dumps(data(), allow_nan=False,
                  separators=(",", ":")).replace("<", "\\u003c"))
    for key, value in values.items():
        html = html.replace("@@" + key + "@@", value)
    return html


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", action="store_true")
    args = parser.parse_args()
    (out / "Results.html").write_text(render(), encoding="utf8", newline="\n")
    if args.pages:
        site = root.parent / "docs"
        site.mkdir(exist_ok=True)
        (site / "index.html").write_text(render(True), encoding="utf8", newline="\n")
        (site / ".nojekyll").touch()
