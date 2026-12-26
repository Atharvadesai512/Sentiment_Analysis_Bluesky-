# Fine-tuned Chronos-2: weather one-hour forecasting

## Design

This exploratory experiment implements the [prior protocol](../chronos_finetune_plan.md). We adapted `amazon/chronos-2` revision `29ec3766d36d6f73f0696f85560a422f50e8498c` with LoRA on 336 usable hourly weather sentiment observations from November 1–14, 2026 UTC. Inputs are the 24 immediately preceding usable sentiment values, with no post-count covariate. The model predicts one hour ahead. The target is an aggregation of VADER labels from the first minute of each hour, not human-verified sentiment or the complete hourly population.

Validation used 336 rolling targets from November 15–28; previous observations were allowed as context, but targets never extended into the test periods. The original implementation evaluated validation loss at steps 20 and 40 and selected step 40. Its best reported validation loss was 0.58313; this is the model's training loss metric, **not** MAE. Training used LoRA rank 8, learning rate 1e-5, 40 steps, batch size 8, seed 42 and CPU. The fine-tuned adapter and base model are stored in the local ignored `.cache` directory. Training used weather only; music results measure transfer to another query, not music-specific training.

## Matched one-hour results

Mean absolute error (MAE), lower is better:

| Period | Topic | Forecasts | Original Chronos-2 | Fine-tuned Chronos-2 | Existing ridge |
| --- | --- | ---: | ---: | ---: | ---: |
| Validation, Nov 15–28 | Weather | 336 | 0.16323 | 0.16310 | Not evaluated |
| Prior test, Nov 29–Dec 2 | Weather | 96 | 0.13944 | 0.13925 | 0.13566 |
| Prior test, Nov 29–Dec 2 | Music, transfer | 20 | 0.13109 | 0.13125 | 0.13533 |
| Later test, Dec 3 first 12 hours | Weather | 12 | 0.15176 | 0.15205 | 0.15174 |
| Later test, Dec 3 first 12 hours | Music, transfer | 12 | 0.14213 | 0.14198 | 0.14307 |

Fine-tuning made only very small changes in this run. Ridge remained better on the four-day weather test; the later period is too short to rank the models reliably. Music comparisons are exploratory transfer results and have small samples. Validation was used to select the adapter checkpoint and is not independent performance evidence. The two test periods and other baseline results were examined before this experiment, so neither is a pristine confirmatory test.

The original Chronos baseline was rerun here with `prediction_length=1`, exactly matching the adapted model's inference. Its scores can differ slightly from [the earlier comparison](../chronos_comparison/README.md), which requested a 24-step output and then evaluated its first step. Ridge was carried over from the prior experiment, whose input history and tuning protocol differ; this is a practical model comparison, not a controlled architecture study.

## Outputs and verification

`metrics.csv` includes MAE, RMSE, bias and sample sizes; `predictions.csv` provides matched forecasts; `protocol.json` records dates, software, hyperparameters and checkpoint information. All models were checked to use identical origins within each period/topic and all 42 MAE scores were independently recomputed. The saved LoRA adapter was reloaded with the cached base model and reproduced a saved prediction to within 1e-6.

Run `python sentiment/chronos_finetune_weather.py` using the isolated Chronos environment described in the earlier comparison, plus `peft` 0.22.0. The script expects the collected data, prior prediction files and cached model. The model and data are not committed to Git, and the adapter references the local base-model path. A genuinely later and longer untouched test is needed to assess whether the small changes generalize.
