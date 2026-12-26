# Longer Chronos-2 history experiment

Written before inspecting longer-history model outputs. Compare 24, 48 and 72 immediately preceding usable hourly observations, separately for sentiment-only and sentiment plus past observed post counts. Do not impute missing sentiment or counts. No future covariates. Use the same zero-shot Chronos-2 revision, CPU, median and prediction horizons as the preceding comparison.

For weather, assess all six configurations on matching origins with 72 consecutive usable hours, and use November 15–28 UTC as a pre-test validation interval. Target observations must also be usable and lie before November 29. Select the validation-lowest MAE configuration separately for each horizon and report it on November 29–December 2, along with all other configurations and the existing baselines on the same origins. Report December 3 00:00–12:00 UTC separately. Both previously evaluated periods have already been inspected for other model results; the comparisons are exploratory, not a pristine test.

Music has no eligible 72-hour test origins and no 48-hour origins in the earlier validation interval. Report the 48-hour versus 24-hour and baseline comparison only on matched 48-hour-eligible test origins, with sample sizes. Do not select a music history length using the test results. Report eligibility separately by horizon; no target at or after the period boundary is admitted. Context-length filtering selects higher-coverage periods and may change the difficulty of the evaluation.

Forecast target is VADER-derived first-minute sample sentiment, not human-verified sentiment. Any comparison against existing methods inherits their previous training and tuning choices and potentially longer histories.
