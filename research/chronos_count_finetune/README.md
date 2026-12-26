# Chronos-2 fine-tuning with past post counts

## Design

This exploratory experiment implements the [prior protocol](../chronos_count_finetune_plan.md). Three LoRA settings were trained on 336 weather observations from November 1–14, 2026 UTC. The model uses 24 past sampled-hour sentiment values and post counts to forecast one hour ahead. Validation comprises 336 rolling weather targets from November 15–28. Checkpoints within each run were chosen by Chronos validation loss at 20-step intervals; the configuration was then selected by validation MAE. The validation data have been used repeatedly, so this selection can be optimistic.

Only **past** counts are available to the model. Chronos's data loader masks counts at the target hour. We checked this explicitly by changing a target-hour count and verifying that the model's context and future input tensors remained identical. Weather is the only training topic; music is an out-of-topic transfer check.

## Training settings

Lower MAE is better. All validation results use the same 336 targets.

| Learning rate | Maximum training steps | Weather validation MAE | Prior four-day weather test MAE, n=96 |
| --- | ---: | ---: | ---: |
| 0.00001 | 40 | 0.162288 | 0.138103 |
| **0.00005** | **40** | **0.161838** | 0.138114 |
| 0.00001 | 80 | 0.162211 | 0.138077 |

The 0.00005, 40-step setting was selected **only by validation MAE**. Differences are very small and the lowest test MAE among candidates is not used to select a model.

## Comparison with earlier models

One-hour MAE on the same forecast origins:

| Period and topic | Forecasts | Original Chronos | Original Chronos + counts | Previous fine-tuned Chronos | Selected fine-tuned Chronos + counts | Ridge |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Prior four days: weather | 96 | 0.139439 | 0.138100 | 0.139252 | 0.138114 | **0.135658** |
| Prior four days: music transfer | 20 | 0.131087 | 0.130140 | 0.131246 | 0.131322 | 0.135332 |
| Later 12 hours: weather | 12 | 0.151759 | 0.153360 | 0.152047 | 0.153555 | 0.151738 |
| Later 12 hours: music transfer | 12 | 0.142133 | 0.141443 | 0.141977 | 0.141300 | 0.143073 |

Fine-tuning with counts improved on the previous sentiment-only fine-tuned model on the four-day weather test, but was essentially tied with and fractionally worse than original Chronos with counts; ridge remained better for weather. Music was not used for training, and its samples are too small to support strong conclusions. For example, tuned smoothing scored 0.127322 on the same 20 music forecasts, lower than the methods shown in that row. The 12-hour test is too short for a reliable ranking.

The historical tests have been inspected before this experiment. These are exploratory results, not a fresh independent test and not proof of improvement. Train/validation selection uses weather data only; earlier ridge settings and training history differ. The target is VADER-derived sentiment from the first minute of an hourly Bluesky search, not human-verified sentiment or the complete hourly population. Missing or low-volume hours restrict which windows are scored.

## Files and verification

`metrics.csv` includes all three settings and previous models; `predictions.csv` includes the paired forecasts; `protocol.json` records model revision, validation-selected setting and training details. All methods use identical origins within each period/topic; all 62 MAEs were independently recomputed. The selected adapter was reloaded and reproduced a saved prediction within 1e-6. We also verified that a perturbed target-hour count does not enter the Chronos training or validation inputs.

Reproduce with `python sentiment/chronos_count_finetune.py`, using the isolated environment, previously collected data, earlier outputs and cached base model documented in the [previous fine-tuning report](../chronos_finetune_weather/README.md). The local adapters and data are ignored by Git and must be preserved separately. A genuinely later, longer untouched test is needed to assess generalization.
