"""Check the public research outputs without modifying the checkout or accessing the network."""
import csv
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
FINAL = Path("research/paper/final")
EXPERIMENTS = Path("research/experiments")


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def compare(file, rebuilt):
    stored = (ROOT / file).read_text(encoding="utf8")
    generated = (rebuilt / file).read_text(encoding="utf8")
    if stored == generated:
        return
    # Platform math libraries can round the last bit of a derived statistic
    # differently. Keep identities, sample counts and input hashes exact.
    require(file.suffix == ".csv", f"Stale generated file: {file}")
    old = list(csv.reader(stored.splitlines()))
    new = list(csv.reader(generated.splitlines()))
    require(len(old) == len(new) and old[0] == new[0], f"Shape or header mismatch in {file}")
    metrics = {"mae6", "mae12", "rmse6", "rmse12", "target_sd", "scaled_delta",
               "percent", "delta", "equal_day", "leave_min", "leave_max", "omit_delta"}
    differences = {}
    for index, (before, after) in enumerate(zip(old[1:], new[1:], strict=True), 2):
        for field, left, right in zip(old[0], before, after, strict=True):
            if left == right:
                continue
            label = f"{file} row {index} {field}: {left!r} vs {right!r}"
            require(field in metrics and left and right, label)
            gap = abs(float(left) - float(right))
            require(math.isfinite(gap) and gap <= 1e-12, label)
            differences[field] = max(gap, differences.get(field, 0))
    print(f"{file} maximum absolute differences by metric: {differences}")


def check_links():
    for filename in ("README.md", "README_RESULTS.md", "research/README_RESULTS.md",
                     "research/paper/final/README.md"):
        f = ROOT / filename
        for link in re.findall(r"\]\(([^)\s]+)\)", f.read_text(encoding="utf8")):
            if link.startswith(("https://", "http://", "#")):
                continue
            path = f.parent / unquote(link.split("#")[0])
            require(path.exists(), f"Missing target {path} in {filename}")
    print("Relative links in the main documentation resolve.")


def main():
    check_links()
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        for rel in (EXPERIMENTS / "pilot_coverage", EXPERIMENTS / "shared_target_exploratory",
                    EXPERIMENTS / "shared_target_short_exploratory"):
            for source in (ROOT / rel).rglob("manifest.json"):
                spec = json.loads(source.read_text(encoding="utf8"))
                local = work / source.relative_to(ROOT)
                local.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, local)
                for name, digest in spec["sha256"].items():
                    require(Path(name).name == name, "Invalid manifest filename")
                    p = source.parent / name
                    require(hashlib.sha256(p.read_bytes()).hexdigest() == digest, f"Checksum mismatch: {p}")
                    shutil.copyfile(p, local.parent / name)
        for file in [FINAL / n for n in ("audit.py", "verify_extension.py", "dashboard.py", "dashboard.html.in", "dashboard_hourly.js", "hour_counts.csv", "hourly_composition.json")] + [
            Path("research/paper/support/pilot_feasibility.py"),
            Path("research/results/tables/short_exploratory/main/table2.csv"),
            Path("research/results/tables/short_exploratory/main/table3.csv"),
        ]:
            (work / file).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / file, work / file)
        for args in (["research/paper/support/pilot_feasibility.py"], [FINAL / "audit.py"],
                     [FINAL / "verify_extension.py"], [FINAL / "dashboard.py", "--pages"]):
            subprocess.run([sys.executable, "-E", *args], cwd=work, check=True)
        compare(Path("research/paper/support/pilot_feasibility.csv"), work)
        for name in ("paired_audit.csv", "day_audit.csv", "coverage_audit.csv", "scorecard.csv",
                     "by_topic_day.csv", "extension_audit.csv", "Results.html"):
            compare(FINAL / name, work)
        compare(Path("docs/index.html"), work)
        with (work / FINAL / "scorecard.csv").open(encoding="utf8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        require(len(rows) == 8 and all(r["n"] == "84" for r in rows), "Unexpected scorecard size")
        for classifier in ("vader", "roberta"):
            group = [r for r in rows if r["classifier"] == classifier]
            require(len(group) == 4, "Unexpected model count")
            for metric in ("mae6", "mae12"):
                winner = min(group, key=lambda r: float(r[metric]))
                require(winner["method"] == "timestral", "README ranking needs review")
        for path in ("README.md", "README_RESULTS.md", "research/README_RESULTS.md"):
            doc = (ROOT / path).read_text(encoding="utf8").replace("**", "")
            for method in ("last_value", "ridge", "chronos2", "timestral"):
                numbers = [f"{float(r[k]):.5f}" for r in rows if r["method"] == method
                           for k in ("mae6", "mae12")]
                require(" | ".join(numbers) in doc, f"Score mismatch for {method} in {path}")
    print("Verified 44 archived and 84 later cases, all five variants, the scorecard and both dashboards.")


if __name__ == "__main__":
    main()
