# Forecasting sentiment on Bluesky

**Does classifying twice as many posts improve the next hour’s forecast?** This M.Sc. Data Science and AI project compares six and twelve posts per historical hour. Both forecasts predict the mean sentiment score of the **same twelve future posts**.

[**Open the interactive dashboard**](https://atharvadesai512.github.io/Sentiment_Analysis_Bluesky-/) · [Research paper](research/paper/final/Bluesky-IEEE.pdf) · [Results](README_RESULTS.md) · [Presentation](research/paper/final/Bluesky-Viva.pptx)

[![Hourly sentiment, class composition and post counts for the study archive](research/paper/final/dashboard-preview.png)](https://atharvadesai512.github.io/Sentiment_Analysis_Bluesky-/)

### Explore hourly sentiment and forecasts

- **[Hourly sentiment](https://atharvadesai512.github.io/Sentiment_Analysis_Bluesky-/#hourly)** shows the measured sentiment, six-hour trailing average, class shares, eligible post counts and the six monitored topic trends. The [collector workflow](.github/workflows/bluesky-hourly.yml) runs on GitHub at minute 13 and 43 UTC, retries gaps across a ten-day window and retains aggregate data for ten days. Each workflow run processes at most 36 requests. The live VADER forecasts compare last value, a trailing mean and Ridge with and without historical post counts. Last-value and trailing-mean forecasts warm up after 24 contiguous complete hours; Ridge needs at least 36. Each forecast records the issue time, input cutoff, input availability and target availability, so the dashboard can show input age and target arrival latency. Scores are grouped by topic, date and model. Timestral and Chronos-2 remain in the completed GPU study and are not currently scheduled in live collection.
- **[Editable IEEE LaTeX bundle](research/paper/final/IEEE-LaTeX.zip)** contains the complete source, bibliography and both figures. Unzip it and compile the main file with PDFLaTeX or XeLaTeX. [Main source](research/paper/final/Bluesky-IEEE.tex)

- **[Forecasts](https://atharvadesai512.github.io/Sentiment_Analysis_Bluesky-/#forecast)** opens on news, the longest series. Select a model in the ranking, inspect individual hours and switch to residuals. Download the current plot as SVG or export the hourly values as CSV.
- **[Comparison](https://atharvadesai512.github.io/Sentiment_Analysis_Bluesky-/#compare)** shows the paired effect of doubling the input sample by model, topic and day.
- **[Coverage](https://atharvadesai512.github.io/Sentiment_Analysis_Bluesky-/#coverage)** shows which windows qualified and which requests arrived late. **[Methods](https://atharvadesai512.github.io/Sentiment_Analysis_Bluesky-/#methods)** explains the metrics and separates the TweetEval benchmark from the Bluesky forecasts.

On the 47 news targets with RoBERTa and twelve input posts, Timestral reduced MAE by 29.27% compared with repeating the previous value. Its forecasts had only 28.4% of the observed standard deviation. Low average error can coexist with missed sentiment swings. This is a descriptive diagnostic for one selection.

## What changed when we doubled the sample?

Timestral gave the lowest mean absolute error (MAE) at both input sizes for each classifier across **84 matched topic-hours**. The last-value baseline gained the most from extra posts. Ridge error increased slightly for both classifiers.

| Forecaster | VADER · 6 | VADER · 12 | RoBERTa · 6 | RoBERTa · 12 |
|:--|--:|--:|--:|--:|
| Last value | 0.36806 | 0.28373 | 0.26587 | 0.25000 |
| Ridge regression | 0.22727 | 0.23398 | 0.17420 | 0.17499 |
| Chronos-2 | 0.22932 | 0.20748 | 0.17774 | 0.17641 |
| **Timestral-28M** | **0.22027** | **0.20489** | **0.17249** | **0.17068** |

Lower MAE is better. At twelve inputs, the post hoc 24-hour median achieved 0.15675 MAE on RoBERTa and the trailing mean achieved 0.19172 on VADER. Both use strictly earlier scores and the same 84 targets. The dashboard reports them in Comparison. Compare forecasters within a column. Each classifier defines its own outcome. [Download the full scorecard](research/paper/final/scorecard.csv) for unrounded MAE, RMSE and paired changes.

**Try the weighting control in [Comparison](https://atharvadesai512.github.io/Sentiment_Analysis_Bluesky-/#compare).** Select RoBERTa and both dates. Giving every case equal weight favors twelve posts for Timestral by 0.00180 MAE. Giving every contributing topic equal weight favors six by 0.00631. News supplied 47 cases, work 29 and game eight. The extra labels helped on news but hurt on the other two queries. This weighting comparison was a post hoc check.

## Experiment design

1. **Collect.** The three-day study sampled the first minute of each UTC hour on December 18–20, 2026. We recovered all 432 scheduled responses from six queries and retained 10,118 topic-post records after filtering.
2. **Measure.** VADER and Twitter RoBERTa independently label each post as negative, neutral or positive. Each historical hour uses the first six or first twelve labels in creation-time order. The six posts form a subset of the twelve.
3. **Forecast.** Each method uses only earlier observations. The models share a 24-hour history requirement. Chronos-2 and Timestral also receive earlier post counts. Ridge refits at each forecast time. All four methods exclude the first complete example per query for ridge initialization.
4. **Compare.** A shared target and identical evaluation hours isolate the change in historical sample size. Each of the 84 cases appears under two classifiers, four forecasters and two input budgets, yielding 1,344 predictions.

### Where the evidence stops

Of 405 usable topic-hours, only 87 ended an uninterrupted 25-hour window. Weather, life and art contributed no complete test cases. Every evaluated window contained a delayed response. Removing those responses left no forecasts. The results describe a **retrospective replay** over two target dates and do not establish live performance or a statistically reliable winner.

The [human-labeled TweetEval benchmark](research/results/tables/short_exploratory/main/table2.csv) evaluates the classifiers separately. We had no independent human reference for the Bluesky labels. The [earlier weather experiment](research/README_RESULTS.md#exploratory-weather-results) used a different ordering rule and remains separate.

## Reproduce the results

For the public audit, use Python 3.12 with its standard library. The commands below run offline after cloning. No GPU, API key or raw posts are needed.

```sh
git clone https://github.com/Atharvadesai512/Sentiment_Analysis_Bluesky-.git
cd Sentiment_Analysis_Bluesky-
python scripts/verify_results.py
```

The check reconstructs case eligibility from hourly counts, verifies the archived checksums and matched outcomes, recomputes errors, and checks the dashboard against the saved results. Open [Results.html](research/paper/final/Results.html) from your local checkout to explore the data offline. To regenerate both dashboard copies, run `python research/paper/final/dashboard.py --pages`.

Full inference requires the restricted snapshots, original Git history, model weights and a compatible CUDA environment. The [reproduction guide](research/paper/reproducibility.md) describes the RTX 5050 run and the [verification record](research/paper/final/VERIFICATION.md) documents the repeat run. The December experiment closed after three days. The ongoing feed supplies a new monitoring period.

## Understand and maintain the project

Start with the [project guide](PROJECT_GUIDE.md) for a worked forecast, the backend flow, the file map and an editing exercise. Open `Project-Guide.html` locally for a searchable index. Run `python scripts/explain_results.py` to inspect the example and compare the saved forecasts with a fixed zero forecast. This additional descriptive check was developed after the main experiment and is separate from the four-method results above.

## Research materials

| Resource | Contents |
|:--|:--|
| [Study protocol](research/PROTOCOL.md) and [decision log](research/DECISIONS.md) | Frozen settings, amendments, exclusions and checkpoints |
| [Coverage audit](research/paper/final/coverage_audit.csv) and [daily scores](research/paper/final/by_topic_day.csv) | Results by query, date, classifier and model |
| [Forecast records](research/experiments/shared_target_short_exploratory/) and [sensitivity analyses](research/results/tables/sensitivity/) | Prediction-level checks, alternative targets and stricter eligibility rules |
| [Dissertation](research/paper/final/Bluesky-Dissertation.pdf) and [LaTeX source](research/paper/final/IEEE-LaTeX.zip) | University manuscript and anonymous conference-format paper |
| [Implementation](research/run.py) and [tests](research/tests/) | Scoring, rolling forecasts, diagnostics and safeguards |
| [Data governance](research/paper/data_governance.md) | Handling of private snapshots, identifiers and deletions |

The current study lives under `research/paper/final/`. Earlier work under `sentiment/`, `research/publication/` and dated experiment directories documents development. The conference paper is a manuscript for review. It includes an AI assistance disclosure.
