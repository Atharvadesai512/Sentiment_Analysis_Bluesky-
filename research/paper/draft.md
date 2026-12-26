# Current manuscript • 25 December 2026

The [complete editable study](final/study.txt), [IEEE conference manuscript](final/Bluesky-IEEE.pdf) and [college dissertation](final/Bluesky-Dissertation.docx) supersede the working notes below. See [the later results](../README_RESULTS.md) for the full comparison and caveats.

The final 84 cases support descriptive forecasts only. News carries more than half the weight. Under equal topic weights, the RoBERTa changes for both pretrained models reverse. No topic qualified for inference.

---

## Earlier working notes retained for version history

# Does Doubling the Input Sample Improve Hourly Sentiment Forecasts on Bluesky?

*Working manuscript · exploratory evidence only · 19 December 2026 UTC*

## Abstract

An hourly social-media sentiment score can become easier to predict simply because more posts are averaged into its target. To isolate the effect of input sampling, we compare six and twelve posts per historical hour while holding the twelve-post outcome fixed. We use the first minute of each UTC hour, two sentiment classifiers and four one-step forecasters. In a previously examined weather sample, 44 forecast hours met the coverage requirement. The corresponding music query yielded none. Timestral's mean absolute error fell by 11.69% for VADER labels and 0.87% for Twitter RoBERTa labels. Last-value forecasts improved by 25.85% and 26.32%, respectively. The RoBERTa result for Timestral changed direction under some single-day omissions. Four observed dates cannot establish stable effects. The results identify a measurement choice that may alter the apparent benefit of additional input posts. All Bluesky targets are model-generated. A separate three-day descriptive evaluation is pending.

## 1. Introduction

Suppose a monitoring system can classify either six or twelve posts from each hourly sample. Will doubling its input budget improve its forecast for the next hour? A comparison between a six-post series and a twelve-post series typically changes both the information supplied to the model and the noisiness of the outcome used to score it. A lower error then has at least two explanations.

We hold the outcome fixed within each classifier. Every pair of forecasts refers to one topic, one target minute, one ordered set of target posts and one sentiment model. The input histories are nested. This design supports three questions. Does more historical information reduce absolute error? Does the reduction depend on the classifier? Does it depend on the forecaster? We examine variation by day as well as average changes, because eligibility depends on sustained activity.

The contribution is an empirical comparison with explicit controls for target construction and coverage. We do not claim priority for sentiment forecasting, introduce a new forecasting architecture or estimate the public's attitudes.

## 2. Related work

Hutto and Gilbert developed VADER for sentiment analysis of social-media text [1]. TweetEval provides a common framework for assessing Twitter classifiers [2]. The selected Twitter RoBERTa checkpoint was fine-tuned using TweetEval [3]. Its performance on that benchmark is relevant for characterization but cannot establish its accuracy on a different platform. Qwen3.5-0.8B supplies a possible zero-shot comparator [4]. Its forecast eligibility was assessed under a separate fixed decision rule.

SURGE organizes event-centered social data for sentiment time-series forecasting and reports competitive persistence baselines [5]. Its event setting motivates including last value in comparisons even when larger models are available. Work on sparse news sentiment also addresses observation density, redundancy and reconstruction without future information [6]. Our question is narrower. When the target posts and forecast times remain identical, does the number of posts used for historical observations alter the measured forecast error? Chronos-2 [7] and Timestral [8] support comparisons with pretrained forecasters. Their general benchmarks do not answer this sampling question. The [focused literature review](../literature_review_forecasting.md) provides broader context. It is not an exhaustive novelty search.

## 3. Data and sampling

The historical data consist of Bluesky search results for the exact English-filtered terms *weather* and *music*. A request covered the first minute of a UTC hour. Posts were assigned by creation timestamp. The historical collector retained distinct post URIs by topic and filtered out stripped texts shorter than ten characters. The database lacks original language metadata and explicit repost annotations. The extension retains those fields and applies separately documented filters. Historical and future cohorts will be reported separately.

The exploratory comparison examined the 90 sampled hours beginning 3 December 2026 at 15:00 UTC and ending before 7 December at 09:00 UTC. Earlier observations from November onward supplied histories and ridge training examples. Both terms returned successful requests without a continuation flag throughout the test interval. This flag does not establish full search coverage. A qualifying window required twelve retained posts in the target minute and in each of the immediately preceding 24 sampled minutes. No missing value was interpolated.

[Table 1](../results/tables/exploratory/main/table1.csv) shows the difference between sufficient target minutes and usable forecasts. Weather yielded 89 sufficient hours and 44 forecasts. Music yielded 62 sufficient hours and zero forecasts. Gaps break the history for subsequent targets. The absence of a music estimate is a sampling result.

## 4. Methods

### 4.1 Sentiment measurement

Each classifier maps a post to −1, 0 or +1. VADER uses compound thresholds −0.05 and +0.05, inclusive at the extremes. Twitter RoBERTa takes the highest-scoring class using the recorded checkpoint and 128-token maximum. The mean of these labels is the minute-level score. A score near zero can reflect neutral posts or offsetting positive and negative posts. We cannot distinguish those explanations from the mean alone.

We also evaluate saved classifier outputs on 12,284 human-labeled TweetEval sentiment test examples. Class-specific measures and macro F1 assess label quality on that dataset. The Qwen benchmark used the same rows, a fixed zero-shot prompt and constrained single-token answers. The inclusion rule requires macro F1 of at least 0.529 and at least one post per second. The previously interrupted CPU run was replaced by a full synchronized float32 CUDA pass on an RTX 5050 Laptop GPU. This hardware change preceded the forecast freeze. The Qwen throughput criterion applies to GPU execution.

### 4.2 Shared-target experiment

In the archived experiment we ordered posts by SHA-256 of the URI within each topic and sampled hour t. The prospective experiment uses ascending UTC creation time with ties broken by URI, following deduplication. This amendment changes which posts enter the nested histories. Let s(c,t,k) denote the mean of the first k labels from classifier c. The two histories contain s(c,t−j,k) for j from 1 through 24 and k equal to 6 or 12. Both are scored against y(c,t) = s(c,t,12). No forecaster receives target-hour counts or labels. Only membership in the evaluation cohort depends on target-hour availability.

![Figure 1. Historical inputs and the common outcome.](../results/figures/exploratory/main/fig1_pipeline.png)

### 4.3 Forecasts

Last value uses the previous observed score. Ridge regression uses standardized lagged scores at 1, 2, 3, 6, 12 and 24 hours and trailing means over three and six hours. It refits at each origin using earlier twelve-post outcomes, an unpenalized intercept and penalty 10. Foundation models produce one-step median forecasts with the same historical post counts in both arms. Timestral-28M uses no nonnegative clipping. Original Chronos-2 uses independent input series. Earlier Chronos adaptation did not show a consistent advantage across the historical comparisons, so the planned study excludes that adapter. Comparisons across methods concern these complete configurations. Differences cannot be attributed solely to architecture, because feature sets and effective training histories differ.

### 4.4 Analysis

For each hour the paired difference is the six-post absolute error minus the twelve-post absolute error. Positive differences favor twelve inputs. We divide the mean difference by six-post MAE to express a percent reduction. RMSE gives larger errors more weight. We report target variance, MAE divided by target standard deviation and MAE relative to the same arm's persistence baseline to help interpret different target scales. We omit inference for the four-day exploratory sample. The prospective [protocol](../PROTOCOL.md) specifies UTC-day resampling, multiplicity adjustment and secondary checks before collection.

### 4.5 Three-day extension

Before the first sample we shortened the observation period from 21 days to three because of the project deadline. We retained the original minimum of 100 paired forecasts across ten UTC dates per query. With 72 sampled hours, the first 24 used as history and one complete origin reserved for ridge initialization, at most 47 target hours on two dates remain. No topic can meet the inference rule. We therefore report only descriptive evidence and leave the planned pooled test unevaluated. Any reversal or negligible effect remains part of the results.

For each topic and method we compare the daily and overall paired change in absolute error. We normalize by the matched target sample SD before comparing classifiers and flag an undefined scale or an SD below 0.02. As sensitivity checks, we repeat the comparison with at least 20 usable posts, common targets of eight or sixteen posts, and no delayed retrievals. Each run rebuilds its histories and ridge training examples. We also report day omissions, 10% trimmed means and the share of observed days favoring twelve inputs. These summaries cannot establish statistical significance.

### 4.6 How much improvement could averaging explain?

At evaluated target minutes, we compare the two disjoint groups of six labels using correlation and mean absolute difference. For each preceding minute we resample valid labels with replacement 1,000 times, retaining the same post indexes across classifiers. The first six draws are nested within twelve. We compare each sample mean with the full observed mean and add the resulting deviations separately to each forecaster’s fixed twelve-input prediction. The difference in simulated absolute errors measures the change expected under an additive unit response. A close match to the observed reduction would be compatible with sampling noise alone under this assumption. We report the gap descriptively. This diagnostic cannot establish how a model internally combines its lags.

## 5. Benchmark, exploratory results and prospective status

### 5.1 Classifier benchmark

[Table 2](../results/tables/exploratory/main/table2.csv) reports macro F1 of 0.529 for VADER, 0.560 for logistic regression, 0.558 for the archived BiLSTM and 0.724 for Twitter RoBERTa. RoBERTa benefited from task-specific training. Zero-shot Qwen3.5-0.8B scored 0.441 macro F1 with accuracy 0.486 and no invalid outputs. Its neutral recall was only 5.15% (306 of 5,937), against 97.00% for negative and 76.04% for positive tweets. Inference took 341.02 timed seconds for 12,284 tweets (36.02 posts per second). The classifier passed the throughput requirement but missed the macro F1 minimum. We excluded Qwen from the forecasting study as specified. [Matched CPU and GPU predictions](../results/device_comparison/summary.json) agreed on all 10,656 overlapping rows.

We separately measured [pairwise agreement](../experiments/qwen_benchmark/agreement.csv) on 300 archived Bluesky posts sampled equally from music and weather. Cohen’s κ was 0.252 for VADER versus RoBERTa, 0.261 for VADER versus Qwen and 0.237 for RoBERTa versus Qwen. On the weather stratum, RoBERTa assigned 140 of 150 posts to the neutral class, compared with 41 for VADER and 42 for Qwen. This [distributional difference](../experiments/qwen_benchmark/label_counts.csv) illustrates why classifier-specific targets may differ in spread. No independent human-labeled Bluesky accuracy estimate is available.

### 5.2 Exploratory weather forecasts

The rerun reproduced all 704 model-by-arm predictions on 44 distinct forecast hours. Repeated rows for different configurations are paired observations. They do not increase the number of independent hours. [Table 3](../results/tables/exploratory/main/table3.csv) gives both error metrics and normalized scores. [Table 4](../results/tables/exploratory/main/table4.csv) gives changes and robustness summaries.

| Classifier | Forecaster | MAE, 6 | MAE, 12 | Reduction | Days favoring 12 |
|---|---|---:|---:|---:|---:|
| VADER | Timestral | 0.18946 | 0.16732 | 11.69% | 3/4 |
| VADER | Chronos-2 | 0.19192 | 0.16861 | 12.15% | 3/4 |
| VADER | Ridge | 0.19356 | 0.18121 | 6.38% | 4/4 |
| VADER | Last value | 0.27841 | 0.20644 | 25.85% | 4/4 |
| RoBERTa | Timestral | 0.05680 | 0.05631 | 0.87% | 2/4 |
| RoBERTa | Chronos-2 | 0.06009 | 0.06008 | 0.01% | 3/4 |
| RoBERTa | Ridge | 0.06052 | 0.06057 | −0.07% | 2/4 |
| RoBERTa | Last value | 0.10795 | 0.07955 | 26.32% | 4/4 |

Percentages use unrounded estimates. The largest proportional reductions were for last value under both classifiers. For RoBERTa, the ridge error rose slightly. Timestral had the lowest observed MAE in both arms for both classifier series. Differences between the two pretrained models were small. For example, twelve-post VADER MAEs differed by about 0.00129.

![Figure 2. Paired daily changes in absolute error.](../results/figures/exploratory/main/fig2_weather.png)

December 4, 5, 6 and 7 contributed 12, 4, 19 and 9 matched hours, respectively. Thus December 6 supplied almost half the comparison. On this day, Timestral error increased with twelve inputs for both targets. [Omitting one date at a time](../results/tables/exploratory/main/leave_day_out.csv) yielded Timestral reductions of 0.00827 to 0.04203 for VADER and −0.00091 to 0.00190 for RoBERTa. The latter range crosses zero. Day counts are too small to support stable population inference.

![Figure 3. Weather MAE by model and sample size.](../results/figures/exploratory/main/fig3_weather.png)

### 5.3 Coverage pilot

A retrospective [coverage pilot](../experiments/pilot_coverage/coverage.csv) sampled twelve search terms for the five complete UTC dates December 11–15, 2026. The 1,440 requests returned 24,497 records before cleaning, including three partial game responses. A language-check correction accepted regional English tags consistently across all terms. The original diagnostic is archived separately. No pilot forecasts were evaluated.

News, game, work, weather, life and art met the 70% hourly threshold. They respectively supplied 96, 92, 31, 18, 0 and 0 complete windows out of 96 possible. For example, work and weather differed by only one qualifying hour overall, yet work supplied 13 more usable windows. The distribution of gaps matters as well as their frequency. Music reached 76 of 120 hours, and never met the volume threshold at 03, 07, 10 or 11 UTC during the pilot. These data support a low-volume explanation within the returned samples. They cannot establish the size of the underlying conversation.

![Figure 4. Pilot coverage by UTC hour for every candidate term.](../results/figures/exploratory/main/fig4_coverage.png)

#### Feasibility over three days

We examined all three overlapping 72-hour periods beginning at midnight UTC in the five-day pilot. For each period we retained the pilot's hourly cleaning decisions and restarted the 24-hour history. A comparison required 25 consecutive complete hours with at least twelve usable posts per hour. We reserved the first qualifying example for ridge initialization. This left at most 47 comparisons per topic before checking classifier outputs.

| Topic | Dec 11–13 | Dec 12–14 | Dec 13–15 |
|---|---:|---:|---:|
| Weather | 0 | 16 | 16 |
| News | 47 | 47 | 47 |
| Game | 43 | 47 | 47 |
| Work | 30 | 6 | 0 |
| Life | 0 | 0 | 0 |
| Art | 0 | 0 | 0 |

The entries count [potential comparison hours](support/pilot_feasibility.csv). No model was fitted for this check. Weather met the volume threshold in 68 of 72 hours in each of the first two periods. The first period yielded no comparisons and the second yielded 16. A small number of gaps can therefore change which topics contribute to a model comparison even when hourly coverage is identical. These periods overlap and reuse the pilot that informed topic selection. They provide a feasibility check only. We retained all six topics for the December 18–20 study.

### 5.4 Three-day exploratory results pending

The initial freeze (ca9c1f5), first amendment (e112193), implementation (964440f) and shortened [pre-scoring design](../PROTOCOL.md) (1bd131d) precede the first scheduled observation. The six terms are weather, news, game, work, life and art. Each query covers the first minute of 72 consecutive UTC hours from December 18 through 20, 2026. Incomplete responses, gaps and missing required labels interrupt the shared history. We retain the first eligible URI occurrence within a query and remove exact stripped-text duplicates within each minute. Retrieval at least an hour after the sampled hour begins is flagged as backfilled. Data collection is scheduled separately from local classification.

No result from this interval is available at drafting. We will report missing responses and zero-window terms alongside the estimates. The new period supplies a short out-of-period comparison only.

### 5.5 Scope of human validation

The human reference labels used here come from TweetEval. We have no independent human judgments for the new Bluesky samples. A forecast error therefore measures how closely the model predicts a classifier's next hourly score. It cannot establish whether that classifier correctly interpreted the posts. The proposed [two-rater audit](annotation_guidelines.md) has not been performed.

## 6. Discussion

Additional posts helped the naive forecast considerably under both classifiers. Last value copies the most recent score directly, so variation in that single estimate enters the forecast unchanged. Models that combine multiple observations may depend less on one noisy estimate. This is a possible explanation for the pattern. We did not isolate an internal smoothing mechanism.

The sample variance of the weather target was 0.05187 for VADER and 0.00806 for RoBERTa. Smaller absolute errors on a narrower target do not demonstrate more accurate sentiment recognition. With twelve inputs, Timestral's MAE divided by target standard deviation was 0.735 for VADER and 0.627 for RoBERTa. Relative to last value, its error ratio increased from 0.681 to 0.811 for VADER and from 0.526 to 0.708 for RoBERTa. Thus the measured advantage over persistence narrowed even where absolute error fell. A collection budget should be evaluated against the baseline available at the same budget.

## 7. Limitations and future work

A single query contributes all matched forecast hours. Search ranking, delayed indexing, automated reporting, English filtering, the sampled minute and the sustained-activity requirement all affect inclusion. Repeated analysis of these dates makes the results exploratory. Multiple hours share most of their input histories. The targets encode classifier behavior, and simple post counts need not represent independent authors. The extension spans only three dates immediately before the holiday period. The six terms, platform changes, first-minute selection and differences in classifier scale limit generalization. The low historical agreement and a single Qwen setup limit classifier conclusions. The [limitations register](limitations.md) and [reproduction guide](reproducibility.md) specify the remaining checks.

## 8. Conclusion

In this small weather sample the gain from increasing the historical sample depended on both the target and the forecaster. The most consistent proportional gain was for last value. A common outcome makes that comparison interpretable. Whether the same pattern survives a new period and more queries remains open.

## References

1. C. J. Hutto and E. Gilbert, [VADER: A Parsimonious Rule-based Model for Sentiment Analysis of Social Media Text](https://eegilbert.org/papers/icwsm14.vader.hutto.pdf), ICWSM, 2014.
2. F. Barbieri, J. Camacho-Collados, L. Espinosa Anke and L. Neves, [TweetEval: Unified Benchmark and Comparative Evaluation for Tweet Classification](https://aclanthology.org/2020.findings-emnlp.148/), Findings of EMNLP, 2020.
3. Cardiff NLP, [Twitter RoBERTa sentiment model card](https://huggingface.co/cardiffnlp/twitter-roberta-base-sentiment-latest).
4. Qwen Team, [Qwen3.5-0.8B model card](https://huggingface.co/Qwen/Qwen3.5-0.8B).
5. C. Su, P. Cheng, Y. Tian and Y. Song, [SURGE](https://arxiv.org/abs/2605.21198), arXiv preprint, 2026.
6. S. Stan et al., [Causal Reconstruction of Sentiment Signals from Sparse News Data](https://arxiv.org/abs/2603.23568), arXiv preprint, 2026.
7. A. F. Ansari et al., [Chronos-2: From Univariate to Universal Forecasting](https://arxiv.org/abs/2510.15821), arXiv preprint, 2025.
8. A. Petralia et al., [Timestral](https://arxiv.org/abs/2610.37585), arXiv preprint, 2026.
