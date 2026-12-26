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

On December 25 a clean local checkout at fb51405 ran GNU Make 4.4.1 using the original installed environment, private snapshots, verified coverage receipt and cached weights. The command was `make verify test collect health score forecast analyze report`. The closed collection and health stages made no new requests. All 30 tests passed. A new score cache was built. All 2,736 predictions matched the first run exactly across the main and sensitivity conditions. This verifies the current machine and installed dependencies. A fresh dependency installation and collection from the live API have not been tested. The Windows launcher also supports individual stages using `./research/launch.ps1 STAGE`.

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

## Completed cloud recovery

The encrypted bundle from [run 50736427767](https://github.com/Atharvadesai512/Sentiment_Analysis_Bluesky-/actions/runs/50736427767) passed SHA-256 verification. Artifact 17410541562 supplied 432 responses, 11 failed attempts and no missing slots. No extra collection is needed. See [the decision log](../DECISIONS.md) for the receipt and [the aggregate audit](final/README.md) for offline reproduction.

The study was frozen at 1bd131d84f0256dfbc3321f0b1ebf12008bc6603. The application verified the receipt and snapshot hashes before scoring. CUDA ran Twitter RoBERTa, Chronos-2 and Timestral. The CPU ran VADER, ridge, persistence and reporting. We used seed 42. The original checked-out revision for inference was 2e118808d8930db5c3b44fc9f15f3a1597298c5a. The output manifests include file hashes and versions.

## Reading the results

Start with [the dashboard](final/Results.html) and [case-weighted scorecard](final/scorecard.csv). The forecast archive contains only aggregates and model outputs. Table 3 in the main results folder lists the 48 model and input settings by topic. Table 4 gives the paired contrasts. Empty inferential fields mean the protocol thresholds failed. Zero rows for strict20 and no_backfill mean that neither variant had any qualifying cases. [The replay audit](final/verify_extension.py) checks each variant from its manifest, calendar and predictions. A fresh download of search results cannot recreate the frozen collection.

Never commit the local private key, post text, labels database or raw snapshots. Running the full pipeline requires those protected inputs, the Git history and cached weights. The extracted report can verify forecast errors without these dependencies.

## Public audit and archived experiments

Run `python scripts/verify_results.py` from the repository root for the public checks and `node scripts/check_dashboard.cjs` to exercise the dashboard filters. Both use only standard libraries. The public checks work with aggregate data and require no collection, credentials or neural inference. The separate full pipeline requires the private inputs listed above.

The early dual-sentiment and Timestral studies retain their file digests in `portable_manifest.json`. To resolve their paths locally, run `python scripts/prepare_legacy_manifests.py` from the repository root. This preserves any existing machine-specific manifest. These studies require their own data and model files. The main three-day evaluation does not use these manifests.

Four older weather CSV files were restored to the original byte representation from the study machine. This preserves the stored hashes across checkouts without altering any values. The publication workflow checks their digests before computing the historical estimates.
