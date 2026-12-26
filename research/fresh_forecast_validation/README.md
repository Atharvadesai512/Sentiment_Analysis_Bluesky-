# Fresh-period forecasting validation

The original forecasting comparison used posts from 1–28 November 2026. This
evaluation uses a later period, 29 November through 2 December 2026 UTC,
exclusive of 3 December. Search and cleaning use the same existing protocol:
the first minute of each UTC hour, query `AI`, English results, and text with
at least ten characters after trimming surrounding whitespace. All 96 hourly requests succeeded and
returned no continuation cursor; 3,333 collected posts passed the text filter.
No cursor does not establish complete search-index recall. The other 59 minutes
of each hour are not sampled.

All collected posts in each sampled minute are scored with VADER. The target is
the mean of negative=-1, neutral=0 and positive=+1. It is a model-generated
sentiment score, not independently verified public opinion. This test does not
evaluate RoBERTa, BiLSTM, full-hour coverage or other topics.

## Protocol

The ridge penalties and simple exponential smoothing parameters were selected
on earlier validation data; their values and hashes of the earlier protocol
files are preserved in `protocol.json`. No hyperparameter is selected on the
new test period. At each rolling origin, ridge is refitted with prior available
observations and smoothing updates its level with prior observations; neither
uses values from the target or future hours. Thus this is not a fixed-origin
96-hour prediction. The model and baselines are compared on identical targets,
with at least six cleaned posts, a successful no-cursor target request and a
complete 24-hour input history. Empty, failed or cursor-flagged hours are not
imputed. Target eligibility is retrospective and can select the evaluation
sample.

MAE and RMSE are on the -1 to +1 sentiment scale. At one hour (96 forecasts),
MAE is 0.118839 for the 24-hour average, 0.120658 for exponential smoothing,
0.124678 for the historical mean, 0.126883 for ridge and 0.151901 for repeating
the previous hour. At 24 hours there are 73 eligible targets; smoothing MAE is
0.122180, ridge MAE is 0.128191, and the 24-hour mean MAE is 0.127769. Fewer
targets are available at longer horizons, and adjacent forecasts overlap.

`paired_day_bootstrap.csv` reports paired MAE differences from 5,000 target-day
resamples. Only four test days are available, so these intervals are descriptive
and cannot support strong generalization or a definitive model ranking. The
fresh results were not used for model selection, but any subsequent tuning to
them would consume this test; reserve another later period for future claims.

## Artifacts and reproduction

- `metrics.csv` and `predictions.csv` contain the full comparison and errors.
- `hourly_series.csv` retains the derived series and coverage flags.
- `protocol.json` records the test range, coverage, model settings and source
  protocol hashes.
- `fresh_forecast_comparison.png` visualizes held-out MAE by horizon.
- `paired_day_bootstrap.csv` records exploratory paired uncertainty.

Run `python sentiment/fresh_forecast_validation.py` then
`python sentiment/summarize_fresh_forecast.py` from the project root. They need
NumPy, pandas, matplotlib, vaderSentiment and the local ignored database
`data/forecast_extension/hourly_sample.sqlite`. Original papers and data remain
preserved. More test days, additional topics, broader coverage and independent
sentiment labels would strengthen further claims.
