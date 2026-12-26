# 2026 time-series foundation model: exploratory comparison

## Model and purpose

[Timestral](https://mistral.ai/news/timestral/) is a family of forecasting foundation models introduced by Mistral on October 15, 2026. This experiment uses the 28M-parameter CPU-capable checkpoint, **not** the larger 209M model that Mistral evaluated as its strongest configuration on general benchmarks. Timestral is a public model used by others; applying it here does not establish a world-first result. Model and code revisions and weight hash are in `protocol.json`; the model card describes a [Modified MIT license](https://huggingface.co/mistralai/Timestral-28M).

The model was evaluated zero-shot on 24 preceding usable hours of VADER-derived sentiment, with and without prior post counts. No future sentiment or counts were supplied, and Timestral was not fine-tuned. Forecasts are one-hour medians. Prior ridge and Chronos models keep their previous settings; their training histories and model capacities differ. The score is mean absolute error (MAE), lower is better.

## Previously examined four-day period

All models are scored on the same target windows within each topic. These dates and prior baseline results were inspected before Timestral was chosen, so this is a retrospective exploratory result, not an independent final test.

| Model | Music MAE, n=20 | Weather MAE, n=96 |
| --- | ---: | ---: |
| Timestral, sentiment only | **0.12660** | 0.14393 |
| Timestral, sentiment + past counts | 0.12703 | 0.14366 |
| Original Chronos-2 | 0.13109 | 0.13944 |
| Fine-tuned Chronos-2 | 0.13125 | 0.13925 |
| Ridge | 0.13533 | **0.13566** |
| Tuned smoothing | 0.12732 | 0.14417 |
| Last value | 0.19486 | 0.17123 |

The music differences are tiny, based on only 20 forecast windows and should not be presented as a proven improvement. The music evaluation excludes many low-coverage hours, and ridge has the lower observed weather error. The later 12-hour period and the separate three-hour VADER/RoBERTa six-post sample are available in `metrics.csv`, but their small sample sizes cannot establish a ranking. The six-post and full-sample targets differ, so results across them should not be pooled.

## Potential research direction

Research question: **How do sampling coverage and sentiment-classifier choice affect the relative forecasting performance of recent foundation models and simple baselines across topics?** A possible contribution is a transparent matched-origin evaluation plus a controlled sensitivity experiment comparing VADER and RoBERTa on the same sampled posts, sample counts, and coverage conditions. This is a hypothesis, not a verified gap or a demonstrated method contribution.

The [2026 SURGE preprint](https://arxiv.org/abs/2605.21198) already studies event-centric social-media sentiment forecasting, compares numerical and text-augmented approaches, and reports strong simple baselines. The [2026 Aurora work](https://openreview.net/pdf?id=VVJ6Ck9JBl) already studies multimodal time-series foundation models. A fuller literature review is required to establish precisely what aspect of the proposed study is underexplored. A new model or applying it to Bluesky alone is not sufficient proof of novelty. Collect a genuinely later untouched period, assess coverage and classifier agreement, and evaluate time and topic transfer before making claims.

## Files and verification

`metrics.csv` and `predictions.csv` include the existing and Timestral forecasts. All model origins were checked to match within each dataset, period, topic and classifier, and all 72 MAEs were recomputed from prediction rows. `sentiment/timestral_comparison.py` uses the pinned official implementation, local weights, and the project's earlier series. Model files and the isolated dependencies are in ignored `.cache` and are not backed up by Git. Some local installation files were created outside the sandbox; the script may require the same access used for this run. No new social media data were collected for this experiment.
