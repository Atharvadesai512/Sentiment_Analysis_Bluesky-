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

## Cloud recovery

The [public GitHub workflow](https://github.com/Atharvadesai512/Sentiment_Analysis_Bluesky-/actions/workflows/bluesky-72h.yml) at a43773816ad86eef3c9faa870a1d1ba2d8b99df6 runs independently of the laptop. The [preflight](https://github.com/Atharvadesai512/Sentiment_Analysis_Bluesky-/actions/runs/50041373119) checked encryption and artifact inventory without querying posts. GitHub documents [free standard runners for public repositories](https://docs.github.com/en/billing/concepts/product-billing/github-actions) and [possible delays or dropped schedules](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule). No paid services or billing changes were requested.

| India time | Expected milestone |
|---|---|
| December 18, 05:41 | First scheduled pass over the 00:00 UTC minute. |
| December 21, 04:41 | Last regular pass over December 20 at 23:00 UTC. |
| December 21, 05:47, 08:47 and 11:47 | Retry missing slots and bundle the encrypted batches. No new target dates. |
| December 21 afternoon | Restore on the original computer, verify coverage and report Checkpoint D. |
| December 22–23 | After D, run scoring, forecasts, diagnostics and figures. |
| December 24–26 | Review changes by topic, write up the short study and check the final paper. Keep human validation pending unless independent ratings have returned. |

On December 18 the first run started at 10:43 IST and covered the first six hours. The [automatic recovery workflow](https://github.com/Atharvadesai512/Sentiment_Analysis_Bluesky-/actions/workflows/bluesky-recovery.yml) adds checks at minutes 31 and 51 UTC to the original minute 11. Both read the same encrypted batch inventory. The backup can package a complete set once the final slot is due. Additional checks at 37 minutes past each UTC hour on December 21 stop before noon UTC. They can retry missing requests from the original three dates only. Inspect both workflows under [Actions](https://github.com/Atharvadesai512/Sentiment_Analysis_Bluesky-/actions). Count unique topic-hours across artifacts. Do not add cumulative totals or interpret a green check as evidence that each response contains usable data.

Schedule times are approximate. Each cloud pass checks prior artifact names and retries due slots without successful responses. The workflow calendar syntax has no year field. A UTC date guard prevents future collection outside this study. The UTC guard prevents new queries beyond the approved recovery period in both workflows. The reminder is device-only and needs the device online to run. The cloud collector does not depend on it.

1. Sign into GitHub and check successful runs of both workflows on December 21. Select the final artifact beginning with bsky72-final-, prioritizing the highest successful response count, ideally 432. A response can still be partial or contain too few usable posts. Save the encrypted zip in research/data/processed/private/cloud as final.zip. Keep the locally generated recipient.pem file in that directory. Never send it, commit it or replace it. Download promptly within the requested 12-day retention period.
2. Run these commands from the original repository. The local checks require full Git history including the second amendment 1bd131d. The bundle is authenticated and decrypted locally. Imported plaintext and the private key stay outside Git.

~~~powershell
.\research\launch.ps1 verify
.\research\launch.ps1 restore -Bundle .\research\data\processed\private\cloud\final.zip
.\research\launch.ps1 health
~~~

If the bundled export is absent, import individual batch zips with the same restore command. Reimporting identical snapshots is safe. Use only files from the two approved workflows. After import, if requests remain missing, use the single-pass collect stage to retry just those slots, preserving all backfill flags. No new dates are requested. The local coverage report only reflects imported or locally retrieved hours.

3. After December 20 UTC, run the checkpoint stage. It refuses unattempted slots, a premature close or conflicting snapshots. Report coverage.csv, daily.csv and daily_report.md under research/data/coverage, including each term, exclusions, backfills, reuse and the reason no topic can be confirmatory. **Stop until Checkpoint D is delivered.**
4. After actual delivery, append a dated line to research/DECISIONS.md ending with the exact words “Checkpoint D reported” followed by one space and the lowercase SHA-256 of checkpoint_D.json printed by the checkpoint stage. Commit the receipt. The gate rechecks the locked raw and coverage hashes. Run the following only after release.

~~~powershell
.\research\launch.ps1 score
.\research\launch.ps1 validate
.\research\launch.ps1 forecast
.\research\launch.ps1 analyze
.\research\launch.ps1 report
~~~

Repeat validate only when returning labels or adjudications. Keep the two independently shuffled sheets and their key private in research/data/processed/private/validation. Human labels do not train the forecasts. RoBERTa, Timestral and original Chronos-2 require CUDA. VADER, ridge, last value and statistics run on CPU. See the [annotation guide](annotation_guidelines.md).

## Reading the results

| Location under research | Contents |
|---|---|
| experiments/shared_target_short_exploratory | One folder per run. Predictions, errors, window IDs, inclusion reasons, backfill flags and counts. The posts column is the arm, method is the forecaster, actual is the fixed model-generated target, ae and se are absolute and squared error. |
| results/tables/short_exploratory/main | topic_status lists all six terms. primary records that inference is unavailable. Tables 1–4 report coverage, the independent TweetEval benchmark, model errors and paired changes. Read split_half and noise_comparison with the uncertainty diagnostics. |
| results/tables/sensitivity | strict20, target8, target16 and no_backfill. Interpret only as checks of robustness. |
| results/figures | Separate short-study and sensitivity diagrams, daily changes, normalized MAE and coverage heatmaps. |
| results/tables/validation | Allocation, agreement, classifier metrics and confusion matrices when human labels are available. |
| results/tables/exploratory | Archived weather and pilot analyses. These observations cannot contribute to the prospective test. |

At Checkpoint F report every eligible and excluded topic, why inference was unavailable, forecaster-specific changes, comparisons with the noise proxy and contradictions of the original pattern. Report negligible differences or reversals explicitly. Do not infer equivalence or human accuracy.

New result directories receive checksum manifests with Git commit, configuration hash, seed, versions, UTC timestamp and target caveat. Derived CSVs include provenance columns. PNGs contain metadata. Blinded sheets use a private sidecar so annotators see only ID, text and label. Keep local text private and apply the [release rules](data_governance.md).
