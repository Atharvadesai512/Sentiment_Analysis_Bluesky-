# Chronos-2: matched forecasting comparison

## Method

This is the exploratory comparison specified in [the plan](../chronos_comparison_plan.md). Amazon's [Chronos-2](https://huggingface.co/amazon/chronos-2) predicts a VADER-derived score from the 24 immediately preceding usable sampled-hour sentiment values. We compare a sentiment-only version with one that also uses the 24 past post counts as a past-only covariate. No future counts or future sentiment are inputs. Each run predicts up to 24 hours ahead, using the median forecast without fine-tuning. We evaluate those predictions at exactly the same eligible origins and targets as the earlier eight forecasting methods. Earlier ridge/smoothing settings and model histories are unchanged; the baselines may use longer histories than the 24-hour Chronos context. Different pretraining and context mean this is a practical comparison, not an isolated comparison of architecture.

The previously inspected period is November 29–December 2, 2026 UTC. December 3 00:00–12:00 UTC is separately reported as a later 12-hour period, but its baseline results were already examined before Chronos was chosen. Neither period is an independent confirmatory test of this new comparison. Collection samples the first minute of each hour, not the entire hour. VADER supplies proxy sentiment rather than human labels. Topic selection, missingness and low eligible music counts limit generalization.

## One-hour forecasting results

Mean absolute error (MAE), lower is better; all methods use the same eligible origins within a topic and period:

| Period | Topic | Eligible origins | Chronos: sentiment | Chronos: sentiment + counts | Ridge | Tuned smoothing | Last value |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Prior four days | Music | 20 | 0.13138 | 0.13118 | 0.13533 | 0.12732 | 0.19486 |
| Prior four days | Weather | 96 | 0.13998 | 0.13906 | 0.13566 | 0.14417 | 0.17123 |
| Later 12 hours | Music | 12 | 0.14176 | 0.14102 | 0.14307 | 0.13998 | 0.20422 |
| Later 12 hours | Weather | 12 | 0.15113 | 0.15246 | 0.15174 | 0.17022 | 0.14708 |

Past post counts give small improvements for one-hour music and weather forecasts in the prior period, but are slightly worse for later weather. The differences are not evidence of a general improvement. Ridge is better than both Chronos versions for prior-period weather at 1, 3, 6 and 24 hours in this run. Only two music 24-hour origins are available, and no 24-hour origins exist in the 12-hour period; those results cannot support reliable conclusions.

`metrics.csv` includes all horizons and models; `predictions.csv` includes paired predictions and targets. We checked that all ten methods use identical origin-target pairs within each period, topic and horizon, and independently recomputed all 140 MAEs from those rows. A synthetic dry run also verified matching and context construction. Results need confirmation on a genuinely later, longer held-out period.

## Reproduction

The code is `sentiment/chronos_comparison.py`. It requires the saved hourly series and baseline predictions produced by the earlier studies, plus the pretrained model config and `model.safetensors` in `.cache/chronos-model/`. The evaluated model is `amazon/chronos-2`, revision `29ec3766d36d6f73f0696f85560a422f50e8498c`; the model weights' SHA-256 is `ddcda3c7508bf2528087723e98a20707cc04b7f370ae275a9fd88078ddba4f42`. The local cache is not tracked by Git. The isolated CPU environment used Python 3.12, `chronos-forecasting` 2.3.2, `transformers` 5.25.1 and `torch` 2.15.0+cpu. Additional runtime details are in `protocol.json`.

After setting up that environment and downloading the model at the pinned revision, run:

```powershell
.\.cache\chronos-env\Scripts\python.exe sentiment/chronos_comparison.py
```
