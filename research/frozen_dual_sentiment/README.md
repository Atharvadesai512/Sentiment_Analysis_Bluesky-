# Frozen forecasting comparison: VADER and RoBERTa

## Scope and frozen settings

Before collecting the later period, we wrote [the protocol](../frozen_dual_sentiment_plan.md) and recorded hashes of the model weights, adapter, model configurations, ridge code and collector in `frozen_manifest.json` at 15:42 UTC on December 3, 2026. The three test hours had already occurred but had not been collected in this extension; they were queried retrospectively after the protocol was fixed. The files are hash-checked before and after forecasting. The manifest records hashes rather than making the local files immutable or backing them up.

The test covers December 3, 12:00–15:00 UTC (end exclusive), the first available hours after the prior experiment. For both music and weather, three requests succeeded without a continuation cursor and all three hours met the eligibility rule. They contained 43 and 59 cleaned topic-post records respectively before sampling. A no-cursor success is not evidence that the search index returned all matching posts.

For each topic and hour, the six cleaned posts with lowest SHA-256 URI hashes were scored by both VADER and pinned Twitter RoBERTa. Their labels were coded -1, 0, +1 and averaged. This six-post target differs from earlier full-sample target series, so earlier MAE values are not directly comparable. The two classifiers share exactly the same sampled posts. RoBERTa outputs do not constitute human-verified Bluesky sentiment, and raw MAE values across the two different target series do not establish which sentiment classifier is more accurate.

Ridge uses the existing one-hour features, alpha 10, and a frozen expanding-window rule; coefficients are refitted separately using only prior observations for each topic and sentiment series. Both Chronos-2 versions use 24 past observations and past **full cleaned post counts**: the original pretrained model and the selected weather/VADER fine-tuned adapter. The adapter was not fine-tuned on RoBERTa scores or these six-post targets; its RoBERTa result is transfer. Prior test outcomes may update ridge inputs as a rolling evaluation, not parameter tuning. All methods are scored on identical eligible origins within each topic/classifier.

## Results

One-hour mean absolute error (MAE), lower is better. Every cell has only **three forecasts** and is descriptive.

| Topic and target | Ridge | Original Chronos + counts | Fine-tuned Chronos + counts | Last value |
| --- | ---: | ---: | ---: | ---: |
| Music, VADER | 0.36868 | 0.42379 | 0.42748 | 0.72222 |
| Music, RoBERTa | 0.16193 | 0.09353 | 0.09582 | 0.11111 |
| Weather, VADER | 0.39436 | 0.40993 | 0.40144 | 0.16667 |
| Weather, RoBERTa | 0.05906 | 0.05806 | 0.05810 | 0.05556 |

The observed ranking changes with topic and target, and the last-value baseline is strongest in both weather rows. Three outcomes per row cannot support a robust claim that any model or classifier is better. These are exploratory tests; the models and adapter were selected after earlier related results were viewed. The six-post selection and strict 24-hour usable-history rule may bias which periods are assessed.

## Artifacts and checks

`coverage.csv` reports test coverage; `hourly_series.csv` has the two derived target series and coverage flags; `predictions.csv` contains paired forecasts; `metrics.csv` includes MAE, RMSE and counts. The untracked local SQLite database contains source posts and classifier labels. The frozen RoBERTa checkpoint revision is `3216a57f2a0d9c45a2e6c20157c20c49fb4bf9c7`; Chronos-2 revision is `29ec3766d36d6f73f0696f85560a422f50e8498c`, with the `lr5e-5_steps40` weather adapter. Reproduction requires those local cached model files, the Chronos environment and the collected SQLite database, all excluded from Git.

The script `sentiment/frozen_dual_sentiment.py` verifies the frozen hashes and saves classifier predictions in resumable batches. We verified identical model forecast windows, recomputed all 16 MAEs from individual predictions, and perturbed the target/future sentiment values to check ridge training and features use past values only. A longer genuinely later test across topics remains necessary; extending the experiment requires documenting a new time boundary without tuning on its scores.
