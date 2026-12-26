# Fresh later test and labeled sentiment benchmark

## Fresh forecasting observations

The prior cross-topic test ended at 00:00 UTC on December 3, 2026. This first fresh collection covers December 3, 00:00–12:00 UTC, end exclusive: only 12 elapsed hours. For each of music and weather, 12 first-minute search requests succeeded with no continuation cursor, and all 12 resulting hours had at least six cleaned posts. They contain 157 and 187 cleaned posts respectively. A successful request with no cursor does not guarantee complete search-index coverage, and a first-minute sample does not represent the full hour.

The original cross-topic hyperparameters and tuning choices were checked against the earlier saved protocol and match exactly. The model is updated in a rolling manner using observations available before each forecast; fresh test outcomes are not used to tune settings. The forecast target remains VADER-derived mean sentiment, not human-rated sentiment.

One-hour mean absolute error (lower is better), 12 matched origins per topic:

| Method | Music | Weather |
| --- | ---: | ---: |
| Last observed value | 0.2042 | 0.1471 |
| 24-hour trailing mean | 0.1376 | 0.1599 |
| Ridge | 0.1431 | 0.1517 |
| Tuned ordinary smoothing | 0.1400 | 0.1702 |
| Count-weighted smoothing | 0.1384 | 0.1729 |

These numbers are descriptive, not enough to declare a winner. Three- and six-hour horizons have 10 and 7 matched origins per topic; no 24-hour forecast can yet be evaluated in this period. `fresh_coverage.csv`, `predictions.csv` and `metrics.csv` are the fresh-period files. `hourly_series.csv` and `coverage.csv` also include the preceding historical observations required for model history. The expanded period is reported in `protocol.json`; the earlier selection cutoff is preserved. Reproduce using `python sentiment/cross_topic_fresh_dec3.py` after collecting the required database records and installing project dependencies.

This 12-hour test is not the requested longer test. Additional days must actually pass before they can be collected. Repeated examination of the growing test period can affect later decisions; record future changes and reserve another unseen period for confirmatory claims.

## Existing human-labeled test data

The project already contained the [official TweetEval sentiment test set](https://github.com/cardiffnlp/tweeteval) and model predictions; this is a re-evaluation of existing outputs, not a newly collected benchmark. The official test contains 12,284 human-labeled Twitter examples, with negative, neutral and positive labels. We compared local data with the official test files: all labels matched in order, and all text rows matched after removing surrounding whitespace. All prediction files matched the same local test labels and order. The VADER classifier was rerun on all examples and reproduced all 12,284 saved predictions. The other three model metrics were recalculated from existing saved predictions; BiLSTM inference could not be rerun from its saved model here.

| Model | Accuracy | Macro F1 | Macro recall |
| --- | ---: | ---: | ---: |
| VADER | 0.530 | 0.529 | 0.570 |
| TF-IDF + logistic regression | 0.592 | 0.560 | 0.567 |
| BiLSTM, saved predictions | 0.595 | 0.558 | 0.558 |
| Twitter RoBERTa | 0.722 | 0.724 | 0.735 |

Macro recall is the official TweetEval sentiment metric. The [RoBERTa model card](https://huggingface.co/cardiffnlp/twitter-roberta-base-sentiment-latest) states that the checkpoint was fine-tuned for sentiment with TweetEval. The benchmark is therefore not an independent dataset for this model, although the training/test split distinction still matters; test-set exposure through model development cannot be ruled out here. Local linear training used the local training split; the BiLSTM's provenance depends on the saved project artifacts. Differences in training and pretraining make this a practical model comparison rather than a controlled architecture experiment.

These are Twitter results, not validation on Bluesky posts. They do not establish the accuracy of the VADER-derived forecasting target on Bluesky, and they do not compare forecasting accuracy against human-labeled aggregate sentiment. See `research/benchmark/` for per-class reports, predictions and earlier bootstrap output.
