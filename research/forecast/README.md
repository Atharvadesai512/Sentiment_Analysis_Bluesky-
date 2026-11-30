# Hourly sentiment forecasting experiment

The experiment forecasts the next hour of model-assigned net sentiment, using
the existing historical VADER, RoBERTa and BiLSTM hourly series. Net sentiment
is (positive count minus negative count) divided by total posts. Forecasts
describe classifier outputs for the sampled query, not validated public opinion.

## Evaluation

Each series has 336 hourly observations. The first 192 hours initialize the
training window, the next 72 select ridge regularization, and the final 72 form
the chronological test. At each hour, the ridge model refits using past values
and targets only. Inputs are sentiment lags of 1, 2, 3, 6, 12 and 24 hours and
trailing 3- and 6-hour means. Subsequent test forecasts use the observed value
from the preceding hour. This is a one-hour rolling forecast, not a multi-day
forecast made at a single origin.

Baselines use the previous hour, the same hour on the previous day, and the
previous three-hour average. The selected ridge penalty is chosen using the
validation period separately for each sentiment series. Validation metrics for
the selected penalty are used for selection and are therefore optimistic; the
final test period remains separate. MAE and RMSE are measured on the -1 to +1
sentiment scale. MAE of 0.035 means an average absolute difference of 0.035
between forecasts and the actual classifier-generated hourly series.

The optional uncapped-target sensitivity uses information observed after the
target hour; it is an evaluation subset, not a real-time filtering rule. Earlier
capped hours remain in model history. Even uncapped API requests do not prove
complete coverage. The 14-day corpus and three-day test are too short to support
claims about future periods or operational reliability.

## Reproduce

Run `python sentiment/forecast_sentiment.py` from the project root with Python,
NumPy and pandas installed. It reads `research/temporal/sentiment_h.csv` and
writes:

- `predictions.csv`: validation and test forecasts at every origin.
- `metrics.csv`: MAE, RMSE and signed bias, including sensitivity subsets.
- `protocol.json`: split, model selection, environment and source hash.
- `next_hour_forecasts.csv`: a forecast for the hour after the historical data
  ends. This is historical, not a current live forecast.

The original research papers and data files remain unchanged. Before making the
forecast the center of a publication, collect a longer time span, evaluate on a
new chronological period and consider model-generated-label and coverage bias.
