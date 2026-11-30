# Four-week sampled-minute forecast experiment

The collection queries the first minute of each UTC hour for the literal search
term `AI`, in English, from 1 November through 28 November 2026. It does not
sample the remaining 59 minutes. In total, 21,582 distinct posts were returned;
21,477 passed the existing minimum-text-length rule. All 672 requests received
a response, and 671 reported no pagination cursor. One cursor-flagged hour is
excluded. No-cursor responses still do not establish complete search recall.

The model forecasts VADER-derived average sentiment for the sampled minute,
not sentiment across all posts in the hour. Training covers 1–14 November,
validation 15–22 November, and the later held-out test 23–28 November. The
regression uses earlier lagged values, and its regularization is chosen on the
validation period. All models are evaluated at identical rolling origins.

`metrics.csv` compares direct ridge regression against previous-hour,
previous-day, 24-hour trailing-mean and historical-mean baselines at 1-, 3-,
6- and 24-hour horizons. `predictions.csv` contains the forecast values, and
`protocol.json` records counts, settings and limitations. A target-day paired
bootstrap in `paired_day_bootstrap.csv` compares errors using 5,000 resamples
of six test days; intervals are descriptive because six blocks are few and
adjacent forecasts can overlap. Negative differences favor ridge.

The ridge model clearly beats previous-hour and previous-day forecasts on this
test, but its mean absolute errors are similar to the stronger mean baselines;
the small differences from those baselines do not establish superiority. The
experiment does not establish prediction of verified public opinion or results
for other topics, platforms, years or sampling schemes.

Reproduce from the project root using `python sentiment/forecast_vader_full_sample.py`
followed by `python sentiment/forecast_uncertainty.py research/forecast_sampled_vader_full`.
The local, excluded `data/forecast_extension/hourly_sample.sqlite` holds raw
posts and request metadata; the original datasets are unchanged.
