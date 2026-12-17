# Reproducibility record

## Environment

Run from the repository root. Reference machine is Windows 11 x64, Intel Core Ultra 7 255H with 16 cores and about 24 GiB visible memory. Python 3.12.16, Torch 2.15.0+cpu, Transformers 5.25.1, Chronos Forecasting 2.3.2 and Timestral 1.0.0 were used for the reproduction. The original CPU setup uses [requirements.cpu.lock](../requirements.cpu.lock). Active neural inference uses [requirements.lock](../requirements.lock), with PyTorch 2.14.1+cu130 for the NVIDIA RTX 5050 Laptop GPU. The GPU stage fails if CUDA is unavailable. VADER, ridge, last value, tokenization and storage still use CPU resources. NumPy, Python and Torch use seed 42. The CPU thread count is four for neural models. The reproduction preserves the original cached labels and model defaults.

Use a full-history checkout, Git, Python 3.12 and GNU Make. From the repository root in PowerShell, create a study environment if needed. Package availability and compatible NVIDIA drivers are external prerequisites.

~~~powershell
python -m venv .study
.\.study\Scripts\python.exe -m pip install -r research/requirements.lock
.\.study\Scripts\Activate.ps1
make verify
make test
~~~

On this machine, a portable [GNU Make build](https://packages.msys2.org/packages/mingw-w64-x86_64-make) in the ignored cache was used for command checks. It is separate from the study dependencies. The existing Windows installation can run the same stages with the PowerShell launcher, which adds the local package caches. Use STUDY_PYTHON for a custom interpreter or run python -m research.run STAGE in an activated standalone environment. A clean source export passed the tests and exercised the collection gates using existing installed dependencies and the canonical repository's history. No fresh dependency installation or real prospective inference was tested.

The pilot, benchmark and original reproduction are archived. Their rerun targets are disabled to preserve evidence. GPU benchmark timing includes tokenization, transfers, model inference and synchronization. It excludes startup, warm-up and SQLite writes. The interrupted CPU trial and the independently timed saved baselines do not yield a controlled speed comparison.

## Data and weights

A source-only checkout does not include raw texts or weights. The original experiment requires data/forecast_extension/topic_samples.sqlite and data/bilstm_test.csv with the hashes in the [archived rerun manifest](../experiments/shared_target_exploratory/manifest.json). Inspect the archived predictions and reports directly. The historical ordering differs from the prospective ordering. The test CSV must retain its exact byte representation and row order. The original TweetEval dataset is documented [by its authors](https://github.com/cardiffnlp/tweeteval). Raw terms, time boundaries and query options for the extension are stored in the project configs. Public search can change after collection.

Use official Hugging Face snapshots at these exact revisions. The study uses no remote custom model code. Place the snapshot contents directly at the corresponding path.

| Model | Revision | Local directory |
|---|---|---|
| amazon/chronos-2 | 29ec3766d36d6f73f0696f85560a422f50e8498c | .cache/chronos-model |
| mistralai/Timestral-28M | 49b26409ac87b5935539a5d8ffe7f397b720db47 | .cache/timestral-28m |
| cardiffnlp/twitter-roberta-base-sentiment-latest | 3216a57f2a0d9c45a2e6c20157c20c49fb4bf9c7 | Default Hugging Face cache under the home directory, snapshots/revision |
| Qwen/Qwen3.5-0.8B | 2fc06364715b967f1860aea9cf38778875588b17 | .cache/qwen35-08b/2fc06364715b967f1860aea9cf38778875588b17 |

Qwen weights SHA-256 is 04b1c301231dd422b8860db31311ab2721511346a32cb1e079c4c4e5f1fe4696. The frozen prompt file is under classifiers/prompts. The earlier 300-post comparison is separate from the new human validation study.

## Execution order

1. Verify original freeze ca9c1f5, amendment e112193 and implementation 964440f against the [decision log](../DECISIONS.md). Verify checks the two recorded selection decisions, history, hashes, frozen files and dates. The source archive alone cannot replace Git history.
2. Use make collect for a single pass over due hours. Use make health for an aggregate update. The following local foreground command keeps polling through the end of the period. Use it only if the current collector has stopped. Confirm by checking the PID and UTC timestamp in research/data/coverage/heartbeat.json. The loop is local and requires network access. It does not restart after shutdown.

~~~powershell
.\research\launch.ps1 collect -Follow
~~~

The first retrieval is due 18 December 2026 at 00:05 UTC. Successful snapshots are immutable. Each term is queried for the first UTC minute only. Partial responses stay unusable. Backfills retain their retrieval timestamps and flags. The collector updates coverage every day and after active passes. Look in research/data/coverage for daily_report.md, coverage.csv, daily.csv, hourly.csv, cross_hour_reuse.csv and time_of_day.csv. FAILURE.flag records an incident and may remain after recovery. Check the current counts and research/results/logs/alerts.jsonl. A device that is off can only report its gap after resumption.

3. The loop attempts to prepare checkpoint_D.json at the end of 7 January UTC. If the machine was off, resume collection, inspect missing slots and run make checkpoint after 8 January 00:00 UTC. That command refuses an unfinished period or unattempted slots. A recorded failed request remains visible as missing. Use make report before release for coverage only. Send the actual per-topic and daily coverage summary, exclusion reasons and provisional A2 eligibility to the researcher. **Stop here until that report has been delivered.**
4. Only after delivery, record the actual UTC date and time in research/DECISIONS.md on a line ending with the literal words “Checkpoint D reported” followed by one space and the full lowercase SHA-256 of checkpoint_D.json. Commit that receipt. The hash is printed by make checkpoint. A file alone never authorizes scoring. The gate checks the recorded configuration, original raw files and locked coverage files again.
5. Run each subsequent target in order. Use make validate once to generate sheets and again when labels or adjudications return. Pending human review does not change the classifier-generated forecast targets.

~~~text
make score
make validate
make forecast
make analyze
make report
~~~

RoBERTa, Timestral and original Chronos-2 require CUDA. The excluded Qwen and fine-tuned Chronos models are absent from the forecast run. The private label cache keys the URI, text hash and classifier version. Do not share the private sheets or key in research/data/processed/private/validation. Keep original IDs, text and UTF-8 encoding in returned sheets. See the [annotation guide](annotation_guidelines.md).

## Reading the results

| Location under research | Contents |
|---|---|
| experiments/shared_target_confirmatory | One folder per run. Predictions, errors, window IDs, inclusion reasons, backfill flags and counts. The posts column is the arm, method is the forecaster, actual is the fixed model-generated target, ae and se are absolute and squared error. |
| results/tables/prospective/main | topic_status lists all six terms. primary contains the one joint test. Tables 1–4 report coverage, the independent TweetEval benchmark, model errors and paired changes. Read split_half and noise_comparison with the uncertainty diagnostics. |
| results/tables/sensitivity | strict20, target8, target16, no_holidays and no_backfill. Interpret only as checks of robustness. |
| results/figures | Separate prospective and sensitivity diagrams, daily changes, normalized MAE and coverage heatmaps. |
| results/tables/validation | Allocation, agreement, classifier metrics and confusion matrices when human labels are available. |
| results/tables/exploratory | Archived weather and pilot analyses. These observations cannot contribute to the prospective test. |

At Checkpoint F report every eligible and excluded topic, the joint result or reason it is unavailable, component intervals, forecaster-specific changes, comparisons with the noise proxy and contradictions of the original pattern. A null result is publishable evidence about this design only to the extent justified by precision and support. Do not infer equivalence or human accuracy.

New result directories receive checksum manifests with Git commit, configuration hash, seed, versions, UTC timestamp and target caveat. Derived CSVs include provenance columns. PNGs contain metadata. Blinded sheets use a private sidecar so annotators see only ID, text and label. Keep local text private and apply the [release rules](data_governance.md).
