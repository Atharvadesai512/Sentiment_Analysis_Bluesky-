"""Compare paired CPU and CUDA labels and timings after the complete GPU run."""
import json
import sqlite3
import numpy as np
import pandas as pd
from research.common import R, sha, manifest
from research.benchmark_study import PRIVATE, OUT
from research.classifiers.qwen import SPEC, CFG
from research.checkpoints import verify_benchmark


def main():
    decision=verify_benchmark(OUT)
    full=pd.read_csv(OUT/"qwen_predictions.csv")
    backup=PRIVATE/"cpu_before_cuda.sqlite"
    with sqlite3.connect(backup.as_uri()+"?mode=ro",uri=True) as db:
        cpu=pd.read_sql_query("SELECT i AS row_id,label AS prediction,sec,config FROM bench ORDER BY i",db)
    if (len(cpu)!=10656 or cpu.config.nunique()!=1
            or not np.array_equal(cpu.row_id,np.arange(len(cpu)))):
        raise ValueError("Unexpected CPU checkpoint")
    gpu=full.iloc[:len(cpu)]
    if not cpu.row_id.equals(gpu.row_id):
        raise ValueError("Mismatched rows")
    size=CFG["batch_size"]
    if len(cpu)%size:
        raise ValueError("Expected full batches")
    elapsed=pd.DataFrame({k:v.sec.to_numpy().reshape(-1,size).sum(axis=1)
                          for k,v in [("cpu_s",cpu),("gpu_s",gpu)]})
    elapsed["first_row"]=np.arange(0,len(cpu),size)
    elapsed["matches"]=(cpu.prediction.to_numpy()==gpu.prediction.to_numpy()).reshape(-1,size).sum(axis=1)
    n=int(elapsed.matches.sum())
    med=elapsed[["cpu_s","gpu_s"]].median()
    stats=dict(matched_rows=len(cpu),matched_batch_size=size,batches=len(elapsed),
               same_label=n,different_label=len(cpu)-n,agreement=n/len(cpu),
               cpu_median_batch_s=med.cpu_s,gpu_median_batch_s=med.gpu_s,
               median_time_ratio=med.cpu_s/med.gpu_s,
               cpu_recorded_seconds=elapsed.cpu_s.sum(),gpu_recorded_seconds=elapsed.gpu_s.sum(),
               all_gpu_rows=len(full),all_gpu_posts_per_second=decision["posts_sec"],
               all_gpu_seconds=full.sec.sum(),cpu_batches_above_60s=int((elapsed.cpu_s>60).sum()))
    dest=R/"results/device_comparison"
    dest.mkdir(exist_ok=True,parents=True)
    elapsed.to_csv(dest/"paired_batches.csv",index=False)
    (dest/"summary.json").write_text(json.dumps(stats,indent=2))
    manifest(dest,SPEC,scope="Descriptive matched-batch timings only",
             cpu_checkpoint_sha256=sha(backup),cpu_key=cpu.config.iloc[0],
             gpu_results_sha256=sha(OUT/"qwen_predictions.csv"),
             caveat="Interrupted CPU pass, different Torch builds. Median timing ratio is descriptive, not a hardware-only comparison.")
    print(json.dumps(stats,indent=2))


if __name__=="__main__":
    main()
