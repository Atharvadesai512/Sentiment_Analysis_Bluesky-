"""Export hourly class counts from the verified private scoring run."""
import hashlib
import json
import math
from audit import out, read, root


def main():
    folder = root / "data/processed"
    source = folder / "hourly.csv"
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    if hashlib.sha256(source.read_bytes()).hexdigest() != manifest["sha256"][source.name]:
        raise ValueError("Private hourly file differs from its scoring manifest")
    counts = {(r["topic"], r["hour"]): int(r["usable"]) for r in read(out / "hour_counts.csv")}
    rows = {}
    for row in read(source):
        key = row["topic"], row["hour"]
        if key in rows or int(row["usable"]) != counts[key]:
            raise ValueError("Hourly coverage mismatch")
        distribution = []
        for classifier in ("roberta", "vader"):
            labels = json.loads(row[classifier + "_labels"])
            sample = labels[:12]
            if counts[key] < 12 or len(sample) < 12 or any(x not in (-1, 0, 1) for x in sample):
                distribution.append(None)
                continue
            if not math.isclose(sum(sample) / 12, float(row[classifier + "_actual"]), abs_tol=1e-12):
                raise ValueError("Hourly target mismatch")
            distribution.append([sample.count(x) for x in (-1, 0, 1)])
        rows[key] = distribution
    if rows.keys() != counts.keys():
        raise ValueError("Incomplete hourly calendar")
    hourly = {
        topic: [rows[key] for key in sorted(rows) if key[0] == topic]
        for topic in sorted({key[0] for key in rows})
    }
    # Public output contains only per-hour class totals for the first twelve.
    (out / "hourly_composition.json").write_text(
        json.dumps(hourly, separators=(",", ":")) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    main()
