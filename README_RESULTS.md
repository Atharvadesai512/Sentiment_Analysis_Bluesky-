# Bluesky sentiment forecasting

**Completed 25 December 2026.** [Open the dashboard](https://atharvadesai512.github.io/Sentiment_Analysis_Bluesky-/) · [IEEE manuscript](research/paper/final/Bluesky-IEEE.pdf) · [Dissertation](research/paper/final/Bluesky-Dissertation.docx) · [Viva](research/paper/final/Bluesky-Viva.pptx) · [Audit instructions](research/paper/final/README.md)

## December 18–20 experiment

The collector recovered all 432 scheduled responses. Cleaning retained 10,118 topic-post records. Of 405 usable topic-hours, 87 ended a complete 25-hour window. Each topic's first example initialized ridge. News supplied 47 cases, work 29 and game eight. Weather, art and life supplied none. On December 19 there were 49 cases and on December 20 there were 35. Every test window included delayed retrieval.

Mean absolute error below gives each of the 84 cases equal weight. Compare models within a column. Lower is better. Both historical samples forecast the same twelve-post target.

| Forecaster | VADER 6 | VADER 12 | RoBERTa 6 | RoBERTa 12 |
|---|---:|---:|---:|---:|
| Last value | 0.36806 | 0.28373 | 0.26587 | 0.25000 |
| Ridge | 0.22727 | 0.23398 | 0.17420 | 0.17499 |
| Chronos-2 | 0.22932 | 0.20748 | 0.17774 | 0.17641 |
| Timestral | 0.22027 | 0.20489 | 0.17249 | 0.17068 |

Timestral led by case-weighted MAE. Extra inputs helped persistence most proportionally. With equal topic weights, Timestral's RoBERTa MAE rose from 0.19068 to 0.19699. This additional check changes the answer for a typical topic. All four RoBERTa forecasts favored six inputs on December 19 and twelve on December 20. Changes in the topic mix complicate the comparison.

The eight-post target retained 84 cases, the sixteen-post target retained three news cases and the twenty-post threshold or removal of delayed data left none. The noise calculation approximated the improvement for last value on RoBERTa news but overestimated the Timestral gain. The main comparison is descriptive. No query met the inference thresholds. The paper forecasts classifier outputs without independently verifying Bluesky sentiment. No real-time or population claim follows.

[Cases by topic and date](research/paper/final/by_topic_day.csv) · [All variants](research/paper/final/coverage_audit.csv) · [Protocol](research/PROTOCOL.md) · [Reproduction](research/paper/reproducibility.md)
