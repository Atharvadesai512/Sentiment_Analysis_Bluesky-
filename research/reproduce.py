"""Run archived code on the original local SQLite data, then check every result."""
from research.common import EXP, ROOT, R, manifest, sha, setup
import subprocess
import sys
import numpy as np
import pandas as pd


def main():
    setup()
    old = R / "sample_size_shared_target"
    out = EXP / "shared_target_exploratory"
    db = ROOT / "data/forecast_extension/topic_samples.sqlite"
    sources = [db, ROOT / "data/bilstm_test.csv", R / "timestral_fresh_period/hourly_series.csv",
               ROOT / ".cache/timestral-28m/model.safetensors", ROOT / ".cache/chronos-model/model.safetensors"]
    hashes = {str(p.relative_to(ROOT)): sha(p) for p in sources}
    subprocess.run([sys.executable, str(ROOT / "sentiment/sample_size_6_vs_12.py"),
                    "--shared-target", "--output-dir", str(out)], check=True, cwd=ROOT)
    differences = {}
    for name, keys in {"overall": ["topic","classifier","method","posts"],
                       "daily": ["topic","day","classifier","method","posts"],
                       "predictions": ["topic","hour","day","classifier","method","posts"],
                       "coverage": ["topic"]}.items():
        a,b = [pd.read_csv(d / f"{name}.csv").set_index(keys, verify_integrity=True).sort_index() for d in (out,old)]
        pd.testing.assert_frame_equal(a,b,atol=1e-4,rtol=0)
        differences[name] = float((a-b).abs().max().max())
    p = pd.read_csv(out / "predictions.csv")
    assert len(p)==704 and p.groupby(["topic","hour","classifier"]).actual.nunique().eq(1).all()
    manifest(out, R/"audit_config.json", scope="exploratory", input_sha256=hashes,
             maximum_absolute_differences=differences, original="research/sample_size_shared_target")
    print("PASS",differences)


if __name__ == "__main__":
    main()
