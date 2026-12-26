# Cross-topic sentiment forecasting: exploratory extension

## Research question and potential contribution

How do simple sentiment forecasting methods behave across Bluesky search topics, and does reducing a smoothing update when fewer posts were sampled improve forecasts? The contribution is the controlled comparison, transparent sampling and coverage reporting, and the proposed count-weighted smoothing experiment. This is an empirical question, not proof that the algorithm or the broader idea is novel. A systematic literature review and independent replication are required before claiming novelty.

Related work already includes [the SURGE social-media sentiment forecasting benchmark](https://arxiv.org/abs/2605.21198) and [prior work on topic/aspect sentiment time series](https://doi.org/10.3390/info16080670). The combination of this sampling design and research question may be useful, but a literature search must establish what, if anything, is new.

## Data and method

- Search terms: `music` and `weather`, chosen after a three-window activity pilot, so they are not a random sample of topics. The earlier AI experiment is reported separately.
- Observation period: November 1 through December 2, 2026 UTC. English search results from the first UTC minute of each hour form the observation; they do not represent all posts from the full hour. All 1,536 topic-hour requests succeeded without a continuation cursor, but this does not establish complete search-index coverage.
- After the cleaning filter, 9,468 music and 13,234 weather topic records were retained. A usable hour requires at least six cleaned posts. There were 708 usable music hours and 768 usable weather hours out of 768 per topic.
- Target: mean VADER label per sampled minute, where negative, neutral, and positive are coded -1, 0, and 1. This is a model-derived proxy, not human-validated sentiment.
- Training and validation data precede November 29. The test interval is November 29 to December 2 inclusive (four days). This is a later test for the two additional topics, but the earlier AI experiment already used this interval. It is not the longer independent test originally requested.
- Compare 1-, 3-, 6- and 24-hour horizons at matching eligible origins. All previous 24 input hours and the target must be usable; gaps are not imputed. This rule can disproportionately remove lower-activity periods. Ridge and smoothing can use earlier observed test values at later origins, as in a rolling forecast.
- Fixed ridge and exponential smoothing parameters were transferred from the earlier AI study. Ordinary and count-weighted smoothing were additionally tuned per topic and horizon on earlier validation data. For the weighted method, the smoothing update is multiplied by `count / (count + scale)`; count is only used after its sampled minute has passed.

## One-hour forecast results

Lower mean absolute error (MAE) is better. These methods are compared on the same eligible origins within each topic. Cross-topic MAE should not be interpreted as a controlled ranking of topic difficulty.

| Method | Music MAE, n=20 | Weather MAE, n=96 |
| --- | ---: | ---: |
| Last observed value | 0.19486 | 0.17123 |
| 24-hour trailing mean | 0.13160 | 0.15933 |
| Ridge, settings transferred from AI | 0.13533 | 0.13566 |
| Tuned ordinary smoothing | 0.12732 | 0.14417 |
| Tuned count-weighted smoothing | 0.12894 | 0.14397 |

The count-weighting idea does not show a convincing improvement here: it is slightly worse for music and nearly tied for weather. Ridge has the lowest one-hour weather MAE among these methods. Music has only 20 eligible one-hour origins spread across two test days; its 24-hour horizon has only two origins, so conclusions for that horizon are not reliable. Forecast counts differ across horizons because future targets and preceding inputs must be eligible.

## Files and checks

- `metrics.csv`: MAE, RMSE, bias and sample size for every topic, horizon and method.
- `predictions.csv`: paired forecasts, targets and sampled post counts.
- `coverage.csv` and `hourly_series.csv`: requested and usable observations.
- `protocol.json`: dates, settings, tuning choices and validation counts.
- `cross_topic_forecasts.png`: descriptive horizon comparison; the music 24-hour result has only two observations.
- `paired_day_bootstrap.csv`: exploratory paired day resampling; only two to four test days are available, so these intervals are not reliable evidence of statistical significance.

The test date boundaries, matching origins across methods within each topic/horizon, and all reported MAEs were independently checked against the predictions file. Collection data are stored locally in the ignored SQLite database `data/forecast_extension/topic_samples.sqlite` and are needed to rerun the analysis. Scripts: `collections/collect_topic_samples.py`, `sentiment/cross_topic_forecast.py`, and `sentiment/cross_topic_summary.py`.

## Next evidence needed

Collect a genuinely later and longer held-out period with the same frozen protocol; retain multiple topics and report missingness. Evaluate a public human-labeled sentiment benchmark or use another clearly identified external evaluation without pretending automated labels are ground truth. Then check relevant literature carefully, report negative as well as positive results, and align the dissertation with the institution's marking criteria.
