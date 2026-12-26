# Later-period comparison: Timestral, Chronos-2 and ridge

## Design and coverage

We fixed [the protocol](../timestral_fresh_period_plan.md) and verified the model and code hashes before retrieving the later observations. The test is December 3 15:00–December 7 09:00 UTC, 2026, end exclusive: 90 sampled hourly windows per topic. This period had already occurred when it was retrieved, so this is retrospective collection of previously unexamined data, not a real-time prospective experiment. Timestral and the other settings were selected after viewing earlier results; no parameters were selected using this later period.

For music and weather, all 90 hourly requests succeeded and returned no continuation cursor. Music had 87 usable target hours and weather 90 under the at-least-six-cleaned-post rule. A usable target alone was not sufficient: all 24 immediately preceding input hours had to be usable too. This left **37 eligible music origins** and **90 weather origins** per classifier. They span five calendar dates, including partial days. Gaps and low-volume exclusions disproportionately remove some music periods. A no-cursor response does not guarantee complete search-index coverage.

Both classifiers scored the same six cleaned posts per sampled minute, selected by lowest SHA-256 URI hash. The target is their mean label on a -1 to +1 scale, separately for VADER and Twitter RoBERTa. The post-count inputs represent all cleaned posts in each previous sampled minute. Chronos-2 and Timestral use only historical sentiment and counts; ridge keeps alpha 10 and is refit on an expanding past window. Last value is a persistence baseline. No forecast model was tuned using this test. The existing Chronos LoRA adapter was fine-tuned on a weather/VADER full-sample series, so its RoBERTa and six-post forecasts measure transfer.

## One-hour forecast results

Mean absolute error (MAE), lower is better, with exactly matched eligible origins per row:

| Topic and target | Forecasts | Timestral + counts | Timestral sentiment only | Chronos-2 + counts | Fine-tuned Chronos + counts | Ridge | Last value |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Music, VADER | 37 | 0.22259 | 0.22456 | 0.23060 | 0.23206 | 0.22608 | 0.31532 |
| Music, RoBERTa | 37 | 0.20677 | 0.20935 | 0.20702 | 0.20847 | 0.21011 | 0.29730 |
| Weather, VADER | 90 | 0.26654 | 0.26782 | 0.26955 | 0.27126 | 0.26001 | 0.36296 |
| Weather, RoBERTa | 90 | 0.05894 | 0.05983 | 0.06125 | 0.06143 | 0.06329 | 0.09815 |

In this period Timestral with counts had the lowest observed MAE among these models in three rows; ridge had the lowest in weather/VADER. The margins are small. Hourly forecasts overlap and come from only five partial or complete calendar dates, so these point estimates do not establish a statistically reliable general advantage. For example, Timestral-minus-ridge absolute-error differences vary in sign across days for music and weather/VADER. No claim of significance is made.

Do not compare absolute MAE across VADER and RoBERTa rows as classifier accuracy: these are different, model-derived target series, neither verified by human Bluesky labels. Only two queries and one-minute samples were used. This is not a representative estimate of all users or all posts.

## Research interpretation and artifacts

The [focused literature review](../literature_review_forecasting.md) identifies a candidate question: whether forecast comparisons are sensitive to classifier-defined targets and sample availability. The model ranking in this small test varies in the weather rows, consistent with the question being worth studying, but it does not establish a general effect or novel algorithm. SURGE and prior sparse-news sentiment work already cover related problems.

`metrics.csv` contains MAE and RMSE; `predictions.csv` contains matched forecasts; `coverage.csv` and `hourly_series.csv` provide usable-history information; `protocol.json` and `frozen_manifest.json` document the period and fixed files. Source posts and model weights are in ignored local storage. The original dual-sentiment script prints a legacy heading referring to a three-hour test; for this run, the authoritative 90-hour boundaries are those in `protocol.json`, the plan, and the predictions file.

Verification independently recomputed all 24 MAEs, checked all six methods and both classifiers use matching windows, confirmed six scored posts per eligible target, and checked test boundaries. The wrapper `sentiment/timestral_fresh_period.py` checks all frozen file hashes before and after evaluation and performs one-step Timestral inference with past-only covariates. Further independent time periods, additional varied topics, label validation and uncertainty analyses are needed before broader claims.
