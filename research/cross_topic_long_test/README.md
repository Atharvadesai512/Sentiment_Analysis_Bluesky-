# Longer historical test: exploratory robustness check

This repeats the methods and eligibility rules in [the four-day experiment](../cross_topic_forecast/README.md), moving the test start to November 22, 2026 UTC. The 11-day test ends December 3 exclusive. Smoother settings were selected on November 8–21, and fixed ridge and smoothing settings were transferred from the earlier AI experiment. Refit models and update smoothers using observations available before each rolling origin.

The dates November 22–28 were already inspected as validation data during the preceding analysis. This is therefore a retrospective robustness check, not an independent fresh test; the earlier AI model selection may also have used data from this period. Selection decisions informed by previously viewed results can bias the comparison.

The collection has 264 test hours per topic. Weather supplies all 264 eligible one-hour forecast origins; music supplies only 20 eligible origins, with a 24-hour usable-input rule and sufficient training history also required. The music result is unchanged from the four-day test and must not be presented as additional evidence from 11 days.

For weather one-hour forecasts, MAE is 0.18641 for last observed value, 0.17347 for the 24-hour trailing mean, 0.15265 for ridge, 0.15391 for tuned ordinary smoothing, and 0.15520 for count-weighted smoothing. The count-weighted approach does not improve on its tuned ordinary comparator in this exploratory split. Metrics for other horizons and the complete paired predictions are in the CSV files in this directory. VADER supplies the proxy target; no human-verified sentiment accuracy is established.

Run `python sentiment/cross_topic_long_test.py` with project dependencies and the locally collected, ignored SQLite database present. A genuinely later, independent period and additional eligible music observations remain needed for confirmation.
