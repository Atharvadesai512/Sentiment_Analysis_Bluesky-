# Literature review and candidate research gap

Prepared December 7, 2026. This is a focused, non-exhaustive review of primary papers, benchmark documentation and model cards found using searches around social-media sentiment forecasting, classifier choice, sparse coverage and time-series foundation models. It is a working dissertation review, not a systematic review or proof that an identical study does not exist. Preprints are identified as such.

## Sentiment measurement and generalization

Hutto and Gilbert's [VADER](https://eegilbert.org/papers/icwsm14.vader.hutto.pdf) (2014) introduced a lexicon- and rule-based tool tailored to social-media language. It provides an inexpensive, transparent classifier baseline, but a sentiment score is still an estimate that can be wrong or depend on context.

Barbieri et al.'s [TweetEval](https://aclanthology.org/2020.findings-emnlp.148/) (2020, Findings of EMNLP) standardized several Twitter classification tasks, including sentiment. It enables a common labeled comparison, but its Twitter results do not establish classifier accuracy on Bluesky. The project's chosen [Twitter RoBERTa model card](https://huggingface.co/cardiffnlp/twitter-roberta-base-sentiment-latest) says the checkpoint was fine-tuned for sentiment using TweetEval; the same benchmark is therefore not independent of its model-development setting.

[Temporal generalization of language models in social media](https://aclanthology.org/2024.wassa-1.5/) (2024) evaluates model performance under temporal shifts on several Twitter tasks. Its results differed by task: it reports significant temporal degradation for some entity-focused and hate-speech tasks, but not for the studied topic and sentiment classification tasks. This motivates checking shifts rather than assuming that either universal degradation or universal stability occurs on a new platform.

## Temporal sentiment and data coverage

Su et al.'s [SURGE](https://arxiv.org/abs/2605.21198) (2026 preprint) provides event-level sentiment and activity series with aligned text and interaction structure. The paper reports 67 events and over 800,000 posts, evaluates numerical and text-augmented forecasting, and finds that persistence baselines remain difficult to beat. This directly overlaps with the present project's general objective. Its [dataset documentation](https://synlp.github.io/SURGE/dataset.html) distinguishes the fixed 67-event benchmark from its larger evolving event explorer; those counts should not be combined.

Stan et al.'s [causal reconstruction of sparse news sentiment](https://arxiv.org/abs/2603.23568) (2026 preprint) explicitly addresses sparse and redundant news data, classifier uncertainty, causal gap treatment and smoothing. Carbó Casals' [Bayesian state-space model](https://arxiv.org/abs/2601.16769) (2026 preprint) scales observation uncertainty with available news information. Thus count-sensitive uncertainty and sparse-sentiment reconstruction are already studied; neither can honestly be described as an entirely new idea here. These papers address news indicators and reconstruction or monitoring, while our planned empirical comparison uses query-sampled social posts and forecasting; their scope differences motivate a specific comparison rather than prove exclusivity.

## Foundation models and forecasting

Ansari et al.'s [Chronos-2](https://arxiv.org/abs/2510.15821) (2025 preprint) provides zero-shot univariate, multivariate and covariate-informed forecasting. Petralia et al.'s [Timestral](https://arxiv.org/abs/2610.37585) (2026 preprint) describes a newer family with past and known-future covariates and probabilistic forecasts. General benchmark performance claimed by these papers does not establish performance on our sampled social-media sentiment target. The present experiment uses Timestral-28M and a specific Chronos-2 checkpoint, not every model in either family.

## Specific candidate gap and contribution

**Question:** On the same topic-hour observations, how sensitive are the relative one-hour forecast errors of Timestral, Chronos-2 and ridge to (a) the choice between VADER and RoBERTa target labels and (b) sampled-post availability or eligibility?

This is a **candidate empirical gap**, not a verified world-first claim. In the focused sources reviewed above, SURGE supplies closely related social-sentiment forecasting, sparse-news papers address coverage and uncertainty, and the foundation-model papers provide general forecasting methods. The review has not established that a matched comparison combining these exact classifier, coverage, topic, model and later-period conditions has already been reported, nor can this search prove that none exists.

The proposed contribution is an explicit, reproducible comparison of these factors: score the same six posts per usable topic-hour with both classifiers; compare forecasting methods on identical windows for each target; report request success, no-cursor flags, usable observations and excluded periods; and examine how errors vary with **past observed** sample availability. Compare model differences within each classifier-defined target. A model can forecast a biased classifier output well; forecast MAE alone cannot identify which classifier is correct or measure the accuracy of public sentiment.

The project currently has only music and weather query terms, a first-minute sample, a six-post cap, and strong eligibility filtering. Results apply to that sampling design and cannot represent all users, all posts, events or topics. The RoBERTa target is not ground truth and the Twitter-labeled evaluation is not Bluesky validation. Sampling and missingness can be related to topic and time, so any subgroup associations are descriptive rather than causal. The fine-tuned Chronos adapter was trained on weather/VADER full-sample targets, so using it on RoBERTa and six-post series is a transfer experiment.

## Further work before submission

Expand the search across relevant venues and citation chains, record selection and exclusion criteria if calling it systematic, and check direct competitors for the exact combination. Collect and evaluate a genuinely later period with a fixed protocol, report all model comparisons and uncertainty appropriate to the number of independent days, and test more varied topics or external datasets if feasible. Cite peer-reviewed versions where available. Align the final report with the university dissertation format and evaluation rubric; this focused review alone cannot guarantee IEEE acceptance.
