# How Sentiment Models and Post Sampling Affect Short-Term Forecasts on Bluesky

**Interim results · 17 December 2026 UTC**  
[Manuscript](paper/draft.md) · [Audit](AUDIT.md) · [Decisions](DECISIONS.md) · [Frozen protocol](PROTOCOL.md) · [Reproduction guide](paper/reproducibility.md)

## Three-day extension · scheduled, no results yet

The [second amendment](PROTOCOL.md) at 1bd131d replaces the earlier period with 18–20 December 2026 UTC. The [GitHub workflow](https://github.com/Atharvadesai512/Sentiment_Analysis_Bluesky-/actions/workflows/bluesky-72h.yml) can run while the laptop is off. Only the workflow and its embedded public key were published from this update. Encrypted batches stay separate from the code. The [local health report](data/coverage/daily_report.md) reflects imported data and is not a cloud status feed.

The six-query extension deliberately keeps the same history, warm-up and evidence thresholds. At most 47 matched hours on two target dates are possible per query, so the original joint test is unavailable. Retain all topics, including failures. Compare each forecaster's paired errors with the sampling-noise simulation, report changes of sign and highlight missing data. Human-label validation stays pending. Follow the [recovery steps](paper/reproducibility.md#cloud-recovery) before analysis.

## Exploratory weather results

Holding the outcome fixed changed the interpretation of sample size. On 44 matched weather forecasts, last value benefited most in relative terms under both sentiment models. The Timestral estimate for Twitter RoBERTa was sensitive to the choice of date. The observed pattern comes from just four dates, and its direction sometimes changes when a date is removed. **All Bluesky targets are model-generated.** A smaller forecasting error cannot establish more accurate human sentiment measurement.

| Weather forecaster | VADER MAE, 6 → 12 | Reduction | RoBERTa MAE, 6 → 12 | Reduction |
|---|---:|---:|---:|---:|
| Timestral-28M | 0.18946 → 0.16732 | 11.69% | 0.05680 → 0.05631 | 0.87% |
| Chronos-2 | 0.19192 → 0.16861 | 12.15% | 0.06009 → 0.06008 | 0.01% |
| Ridge | 0.19356 → 0.18122 | 6.38% | 0.06052 → 0.06057 | −0.07% |
| Last value | 0.27841 → 0.20644 | 25.85% | 0.10795 → 0.07955 | 26.32% |

Percentages use unrounded errors. Negative means an increase in MAE. The archived experiment was rerun in full at edfdfb7. All 704 predictions and every daily and overall metric matched exactly. Each arm estimates a target built from the same twelve posts within a classifier. Model rows are dependent. December 4–7 is exploratory. No confidence or significance claim is made from these few dates.

[Daily results](results/tables/exploratory/main/daily.csv) · [Every date and exclusion count](results/tables/exploratory/main/daily_eligibility.csv) · [Normalized scores](results/tables/exploratory/main/table3.csv) · [Paired changes](results/tables/exploratory/main/table4.csv) · [Leave-one-day-out](results/tables/exploratory/main/leave_day_out.csv)

![Daily changes in matched weather forecasts](results/figures/exploratory/main/fig2_weather.png)

## Coverage pilot

The 11–15 December 2026 pilot returned 24,497 records before filtering across 1,440 topic-hours. Two failed requests succeeded on retry. Three game responses were partial and excluded. A window comprises 24 input hours plus its target hour. Every candidate had 120 attempted hours and 96 possible windows. English regional tags were accepted after correcting the initial filter. No forecasting took place on this pilot.

| Exact query | Hours ≥6 | Hours ≥12 | Share ≥12 | Valid windows | Duplicates | Decision |
|---|---:|---:|---:|---:|---:|---|
| news | 120 | 120 | 100.0% | 96 | 48 | Keep |
| game | 117 | 117 | 97.5% | 92 | 7 | Keep |
| work | 120 | 116 | 96.7% | 31 | 27 | Keep |
| weather | 120 | 115 | 95.8% | 18 | 6 | Keep |
| life | 119 | 102 | 85.0% | 0 | 9 | Keep, no pilot windows |
| art | 118 | 93 | 77.5% | 0 | 73 | Keep, no pilot windows |
| music | 117 | 76 | 63.3% | 0 | 9 | Below 70% |
| book | 118 | 56 | 46.7% | 0 | 7 | Below 70% |
| family | 105 | 47 | 39.2% | 0 | 7 | Below 70% |
| food | 83 | 17 | 14.2% | 0 | 8 | Below 70% |
| politics | 28 | 1 | 0.8% | 0 | 7 | Below 70% |
| sports | 20 | 0 | 0.0% | 0 | 1 | Below 70% |

The location of gaps matters. Work and weather differed by one qualifying hour but by 13 valid windows. Music failed to reach twelve posts on any of the five dates at 03, 07, 10 and 11 UTC. The evidence points to insufficient returned activity at those times. The duplicate count is a limited spam proxy and no measure of the true bot rate.

[Coverage and duplicate rates](experiments/pilot_coverage/coverage.csv) · [Daily health](experiments/pilot_coverage/daily.csv) · [UTC breakdown](experiments/pilot_coverage/time_of_day.csv) · [Original exact-tag diagnostic](experiments/pilot_exact_tag_diagnostic/coverage.csv)

![Five-day pilot](results/figures/exploratory/main/fig4_coverage.png)

## Classifier benchmark and remaining work

[Recomputed TweetEval scores](results/tables/exploratory/main/table2.csv) use 12,284 labeled examples. VADER macro F1 is 0.529 and Twitter RoBERTa is 0.724. RoBERTa was fine-tuned on TweetEval. [Per-class metrics](results/tables/exploratory/main/per_class.csv) and [confusion matrices](results/tables/exploratory/main/confusion.csv) include both archived training baselines. Qwen3.5-0.8B produced **0.441 macro F1** (48.56% accuracy, zero invalid answers). It recovered 306 of 5,937 neutral tweets. The frozen 0.529 minimum was missed, so Qwen is excluded from forecasting. The fixed protocol uses VADER and Twitter RoBERTa. This is a finding about this particular zero-shot setup, not a general judgment of all Qwen models.

[CUDA verification](results/gpu_check/manifest.json) confirmed all four neural models on an NVIDIA RTX 5050 Laptop GPU. The [full benchmark](experiments/qwen_benchmark/metrics.json) took 341.02 timed seconds at 36.02 posts/s. The [paired timing comparison](results/device_comparison/summary.json) found median times of 4.045 seconds on CPU and 0.221 seconds on GPU for eight posts. This is an 18.34-fold ratio across 1,332 matched batches. All 10,656 overlapping predictions agreed. The original CPU run was interrupted and used a different PyTorch build. Only CUDA measurements enter the new decision.

[Bluesky agreement](experiments/qwen_benchmark/agreement.csv) on 150 weather and 150 music posts yielded Cohen’s κ of 0.252 for VADER and RoBERTa, 0.261 for VADER and Qwen and 0.237 for RoBERTa and Qwen. [Label counts](experiments/qwen_benchmark/label_counts.csv) show striking differences on weather. Agreement does not establish which model is correct. The archived sample is separate from the planned blinded audit.

The original 21-day protocol at ca9c1f5 was superseded before sampling by the three-day exploratory plan at 1bd131d. The six queries are weather, news, game, work, life and art. No confirmatory hours were used at registration. The coverage checkpoint must be reported before scoring or forecasting. No CEO performance numbers, statistical confirmation, publication guarantee or classifier accuracy claim for Bluesky is warranted.

[Limitations](paper/limitations.md) · [University outline](paper/outline.md) · [IEEE options](paper/venues.md) · [Executive brief status](paper/ceo_brief.md)
