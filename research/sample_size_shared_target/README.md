# Forecasting with six versus twelve input posts and a shared target

The test reuses the 44 weather forecast windows from December 4–7, 2026 UTC. For each classifier separately, both input sizes predict the mean label of the same twelve posts in the target hour. Each set of six input posts is nested within the twelve input posts for that hour. Posts are drawn from the first minute of each hour.

Timestral and original Chronos-2 receive the preceding 24 sentiment observations and the same historical cleaned post counts in both arms. Ridge uses the same penalty and expanding training windows in both arms, with six- or twelve-post lag features and twelve-post training outcomes strictly before each forecast. The last-value baseline uses the preceding sentiment observation from the corresponding input series.

Music had no eligible origin because all 24 history hours and the target hour must each have at least twelve cleaned posts. The weather comparison describes a previously examined period and relatively well-covered windows. The labels are classifier outputs, and VADER and RoBERTa define separate common targets.

Daily and overall files report MAE, RMSE and forecast counts. Reproduce with `python sentiment/sample_size_6_vs_12.py --shared-target` using the project's cached checkpoints and topic database.
