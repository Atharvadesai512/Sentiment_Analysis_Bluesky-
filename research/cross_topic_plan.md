# Cross-topic forecasting protocol

Research question: Are simple forecasting methods competitive across distinct
search terms under the same sampled-minute protocol, and how much does the
result vary across topics? This is an applied empirical contribution, not a
new forecasting algorithm or a claim that no prior research exists.

The two additional query terms are `music` and `weather`. They were selected
after a small activity pilot at three minutes in November, not randomly chosen
from all topics. That choice limits how broadly findings can be generalized.
The original `AI` query remains the existing comparison. English posts are
requested during the first minute of each UTC hour, November 1 through December
2, 2026. This deliberately samples one minute, not an entire hour. A no-cursor
response does not guarantee complete search-index coverage.

Use per-topic separate series and VADER, the same as the previous full-sample
experiment. At least six cleaned posts, an API success and no continuation
cursor are required for a usable hour; for each forecast origin, all preceding
24 input hours and the target must be usable. Do not impute missing observations.
The primary test period is November 29–December 2, 2026. It is a later test
for the new topics but the original AI topic's results for these days have
already been inspected. The period is four days, so repeated long-term testing
remains a material limitation.

Carry forward the previously selected settings for each horizon: direct ridge
penalty 10 and simple exponential smoothing factor 0.01. These settings were
selected on the original AI validation period and are not optimized separately
for the new topics. The comparison is therefore a fixed-settings transfer test,
not a fully tuned contest. Compare them with persistence, previous-day,
24-hour trailing mean and historical mean for 1, 3, 6 and 24 hour horizons.
For later test origins, both ridge and the smoothing state may use earlier
observed test values, matching the earlier rolling evaluation. Report paired
test origins, MAE, RMSE, sample counts, coverage and skipped periods. No claims
of human-verified sentiment, complete hourly coverage or novelty are implied.

As an additional exploratory idea, compare a count-weighted smoother (whose
update is attenuated when fewer posts were collected) with an ordinary smoother
tuned on the same topic and validation dates. Select each method's parameters
using validation data only. This is a hypothesis to test, not an established
novel algorithm or a guaranteed improvement. Count at each update is available
only after its sampled minute has passed.
