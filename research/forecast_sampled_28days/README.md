# Four-week classifier and forecasting comparison

## Data and collection

The source contains the first minute of each UTC hour from 1–28 November 2026,
for the English Bluesky search query `AI`. The 672 requests returned 21,582
unique posts; 671 requests returned without a continuation cursor and one
returned a cursor. The flagged hour is excluded from evaluation. A cursor-free
response is an API result, not proof that the search index contains all eligible
posts. The remaining 59 minutes of each hour are not sampled.

To make local RoBERTa inference feasible, the same six posts per sampled minute
were selected by the smallest SHA-256 hashes of their URIs, after excluding text
shorter than ten characters. The selection is deterministic, not a human review.
There are 4,032 selected posts over the four weeks. Both VADER and the cached
Cardiff NLP RoBERTa checkpoint scored those same posts; sentiment is the mean
of negative=-1, neutral=0 and positive=+1. A small sample of six posts makes
individual time steps noisy. Classifier outputs are not human ground truth.

## Chronological evaluation

Training uses 1–14 November; validation uses 15–22 November to select ridge
regularization; the held-out test covers 23–28 November. Direct forecasts at
1-, 3-, 6- and 24-hour horizons use only earlier observed scores. Test forecasts
are rolling: earlier test observations are available at subsequent origins.
The lagged ridge regression is compared on identical origins with previous-hour,
previous-day, trailing 24-hour mean and historical-mean baselines. Missing,
empty and cursor-flagged hours are excluded rather than imputed. This exclusion
changes the sample and may be related to high activity.

At one hour, the RoBERTa-score series has test MAE 0.203 for ridge, 0.266 for
the previous-hour baseline and 0.202 for the 24-hour mean. The VADER-score
series has MAE 0.257 for ridge, 0.361 for the previous-hour baseline and 0.255
for the historical mean. The classifier-specific targets differ, so differences
between their forecast MAEs do not establish which classifier is more correct.
MAE is on a -1 to +1 scale; it is not a percentage accuracy.

The paired target-day bootstrap uses 5,000 resamples of just six days and is
descriptive. One-hour ridge-minus-24-hour-mean MAE intervals include zero for
both classifiers. The evidence does not show a reliable ridge advantage over
these strong mean baselines, despite its advantage over previous-hour forecasts.

## Files and reproduction

- `metrics.csv`, `predictions.csv` and `protocol.json` preserve the evaluation.
- `paired_day_bootstrap.csv` contains paired day-level uncertainty estimates.
- `forecast_comparison.png` illustrates the held-out errors.
- The separate `research/forecast_sampled_vader_full` experiment scores all
  available posts per sampled minute with VADER; its target and noise level
  differ from the matched six-post comparison, so compare them with care.

Reproduce with `python sentiment/classify_hourly_sample.py`, then
`python sentiment/forecast_sampled_28days.py`, and finally
`python sentiment/forecast_uncertainty.py research/forecast_sampled_28days`.
The original data is untouched. Raw posts and predictions are retained in the
git-ignored `data/forecast_extension/hourly_sample.sqlite`.

These results support an empirical study about forecasting and sampling, not a
claim of verified public opinion, a new state-of-the-art method, or full-hour
coverage. Before submission, use multiple topics, more weeks, independent
evaluation periods and a fuller-coverage comparison where access permits.
