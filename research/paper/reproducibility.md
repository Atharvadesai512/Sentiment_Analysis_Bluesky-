# Reproducibility record

## Environment

Run from the repository root. Reference machine is Windows 11 x64, Intel Core Ultra 7 255H with 16 cores and about 24 GiB visible memory. Python 3.12.16, Torch 2.15.0+cpu, Transformers 5.25.1, Chronos Forecasting 2.3.2 and Timestral 1.0.0 were used for the reproduction. The original CPU setup uses [requirements.cpu.lock](../requirements.cpu.lock). Active neural inference uses [requirements.lock](../requirements.lock), with PyTorch 2.14.1+cu130 for the NVIDIA RTX 5050 Laptop GPU. The GPU stage fails if CUDA is unavailable. VADER, ridge, last value, tokenization and storage still use CPU resources. NumPy, Python and Torch use seed 42. The CPU thread count is four for neural models. The reproduction preserves the original cached labels and model defaults.

A new environment needs Python 3.12, Git and optionally GNU Make. These commands assume the locked packages remain available.

```text
python -m venv .study
.study\Scripts\python.exe -m pip install -r research/requirements.lock
.study\Scripts\Activate.ps1
make test
make gpu-check
make pilot
make benchmark
make report
```

On the original machine, GNU Make is absent. The PowerShell launcher uses the bundled runtime and project caches. The equivalent entry points are shown below. Set STUDY_PYTHON if the host runtime moves or the package directory cannot be enumerated. A locked standalone environment can instead use python -m research.run STAGE directly.

```powershell
.\research\launch.ps1 test
.\research\launch.ps1 gpu-check
.\research\launch.ps1 pilot
.\research\launch.ps1 benchmark
.\research\launch.ps1 report
```

The first command runs unit tests. For a separate CPU reproduction use the original environment with python -m research.reproduce, or .\research\launch.ps1 reproduce on this machine. The gpu-check stage verifies parameter placement and executes synthetic examples only. The other commands dispatch to python -m research.run. A hardware test on synthetic texts verified the actual Qwen checkpoint using the CPU reference implementation. GPU benchmark timing includes tokenization, transfers, model inference and synchronization. It excludes startup, warm-up and SQLite writes. The unfinished CPU run was interrupted, and its per-batch timings include long pauses. Its labels and times are not included in the GPU pass. Saved baseline timings came from separate runs. Do not treat these timings as a controlled speed comparison.

## Data and weights

A source-only checkout does not include raw texts or weights. The original experiment requires data/forecast_extension/topic_samples.sqlite and data/bilstm_test.csv with the hashes in the [archived rerun manifest](../experiments/shared_target_exploratory/manifest.json). Existing predictions and the analysis code allow the exploratory report to be rebuilt without the original text. The test CSV must retain its exact byte representation and row order. The original TweetEval dataset is documented [by its authors](https://github.com/cardiffnlp/tweeteval). Raw terms, time boundaries and query options for the extension are stored in the project configs. Public search can change after collection.

Use official Hugging Face snapshots at these exact revisions. The study uses no remote custom model code. Place the snapshot contents directly at the corresponding path.

| Model | Revision | Local directory |
|---|---|---|
| amazon/chronos-2 | 29ec3766d36d6f73f0696f85560a422f50e8498c | .cache/chronos-model |
| mistralai/Timestral-28M | 49b26409ac87b5935539a5d8ffe7f397b720db47 | .cache/timestral-28m |
| cardiffnlp/twitter-roberta-base-sentiment-latest | 3216a57f2a0d9c45a2e6c20157c20c49fb4bf9c7 | Default Hugging Face cache under the home directory, snapshots/revision |
| Qwen/Qwen3.5-0.8B | 2fc06364715b967f1860aea9cf38778875588b17 | .cache/qwen35-08b/2fc06364715b967f1860aea9cf38778875588b17 |

Qwen weights SHA-256 is 04b1c301231dd422b8860db31311ab2721511346a32cb1e079c4c4e5f1fe4696. The frozen prompt file is under classifiers/prompts. The optional 300-post sheet lives in experiments/qwen_benchmark/private. Run the validate stage only for a completed sheet. No annotation is required.

## Prospective sequence

After B and C, finalize dates and choices, commit the complete design as PROTOCOL FREEZE and record its full hash in DECISIONS.md. The guard checks the clock and tracked analysis files. Run the following stages separately, respecting the collection interval and reporting checkpoint D before scoring. The collector can resume missed slices. Use the follow switch to repeat until the end. If using an external scheduler run once per invocation without the switch.

```powershell
.\research\launch.ps1 verify
.\research\launch.ps1 collect -Follow
.\research\launch.ps1 health
.\research\launch.ps1 checkpoint
.\research\launch.ps1 score
.\research\launch.ps1 forecast
.\research\launch.ps1 analyze
.\research\launch.ps1 report
```

The corresponding Make targets have the same names. Running the entire command list in advance must stop at the gates. Each result directory has a checksum manifest pairing files with the execution commit, configuration hash, package versions, seed, limitation and UTC time. Raw snapshots carry their provenance internally. The daily coverage and exclusion tables distinguish failed retrievals, partial hours, missing observations and incomplete windows.

The original post text, screenshots, private caches and annotation sheets remain local. Share only permitted aggregate data and derived scores, and URIs where permitted after platform, dataset and institutional review. Do not infer permission to redistribute raw posts from their search visibility. Honor deletions and restricted access. All Bluesky forecast outcomes are classifier-generated.

## Checkpoint progress

Use `make status` or `.\research\launch.ps1 status` from the project root for a read-only check. While the benchmark is incomplete, this shows only the committed row count and recent processing rate. Once the full decision is available it verifies the scores, class distributions and confusion matrix. During collection the same command reports due hours by query. All original texts and the progress database remain in ignored local storage.
