# Sample size and exponential smoothing experiment

This exploratory experiment uses the existing four-week Bluesky collection,
which contains search results for the first minute of each UTC hour only.
Sentiment is assigned by VADER, with negative=-1, neutral=0, positive=+1.
The collected all-post average for a minute is a reference for the sampling
experiment; it is neither a human-verified sentiment label nor the sentiment
of the full hour.

For each minute, five deterministic hash orderings produce nested samples of
2, 4, 6, up to 12, and all eligible posts. All sizes are evaluated on the same
eligible hours: successful, no-cursor requests with at least six cleaned posts.
The 12-post condition uses fewer than 12 where necessary. The five orderings
overlap, use the same hours and are not five independent datasets. Ranges across
them describe sensitivity, not statistical confidence intervals.

The test period covers 23–28 November 2026. Across its 144 eligible target
hours, the mean absolute difference from the all-post sampled-minute score was
0.455, 0.301, 0.233 and 0.145 for sample sizes 2, 4, 6 and up to 12. The
all-post reference has difference zero by definition. These are differences on
the -1 to +1 net sentiment scale, not percentage errors or correctness scores.

The time-series model is simple exponential smoothing (SES). Its level is
updated sequentially, reset after an invalid hour, and its smoothing parameter
is chosen on 15–22 November using a fixed grid. Training starts 1 November and
test forecasts cover 23–28 November; forecasts are rolling and use earlier
observed test values at later origins. Results are reported at horizons 1, 3,
6 and 24 hours. Previous value, previous-day value, trailing 24-hour mean and
historical mean use the same eligible origins. No missing values are imputed.

For one-hour forecasts of the all-post sampled-minute series, SES MAE was
0.123252, the earlier lagged ridge model was 0.123300, and previous-hour
persistence was 0.186604 (144 matching origins). A separate SES experiment's
historical-mean baseline was 0.123773; its definition includes all earlier valid
targets, while the earlier ridge experiment's historical mean uses only eligible
training rows. These numbers are not percentage accuracy. SES and ridge are
nearly tied at one hour; no reliable superiority is established.

`smoothing_vs_ridge.csv` compares both models on exactly matching forecasts,
and gives a paired 5,000-resample target-day bootstrap interval. It uses only
six test days, and overlapping multi-hour forecasts are dependent; intervals
are descriptive and comparisons across horizons are exploratory. The test
period had already been inspected in the prior research iteration, so it is not
an untouched fresh holdout for this new experiment.

Run `python sentiment/sample_size_smoothing.py` then
`python sentiment/smoothing_results.py`. The scripts require NumPy, pandas,
matplotlib and vaderSentiment and the project's local, ignored
`data/forecast_extension/hourly_sample.sqlite`. All scoring uses existing data;
no new manual labels or data collection are required.
