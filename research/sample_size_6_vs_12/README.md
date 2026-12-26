# Six versus twelve posts per sampled hour

The existing December 3 15:00 to December 7 09:00 UTC test period supplies 90 hourly windows per topic. Each observation uses search results from the first minute. The six posts with the lowest URI hashes are a subset of the twelve with the lowest hashes. VADER and RoBERTa label the same posts at each sample size.

The paired analysis requires at least 12 cleaned posts in the target hour and each of the preceding 24 hours, with successful uncapped requests. Both arms use this same eligibility rule, including for the expanding ridge training windows. The original Timestral-28M and Chronos-2 checkpoints use the same previous 24 sentiment observations and past cleaned post counts. Ridge retains alpha 10. Last value uses the most recent eligible sentiment observation.

The comparison changes both the input sentiment aggregates and the forecast target. Changes in error therefore include changes in target variability. These are classifier-derived sentiment targets, and results from this previously examined period describe sensitivity under this sampling design.

- `daily.csv` contains MAE, RMSE and sample counts for each UTC date, classifier, sample size and forecasting model.
- `overall.csv` pools the paired forecasts across dates.
- `predictions.csv` contains the forecast and observed target for each model and hour.
- `coverage.csv` records 44 eligible weather origins and zero eligible music origins. Music had 62 usable twelve-post target hours but none with an uninterrupted 24-hour twelve-post history during this test.
- `music_six_post_reference.csv` contains the earlier six-post music scores by UTC day on the original six-post eligibility rule.

Run `sentiment/sample_size_6_vs_12.py` with the existing Timestral and Chronos environment, pinned classifier and forecasting weights, and local topic database.
