# How the Bluesky forecasting project works

This is a reading and maintenance guide for the December 2026 study. It describes the analysis behind dashboard revision `7d2d1c3`, then adds a separate diagnostic you can run yourself. The study data and its four original forecast methods remain unchanged.

## 01 · Start here

**The question.** If we label twelve posts every hour instead of six, do we get better forecasts of the next hour’s sentiment? The comparison keeps the future posts fixed. That is the central design choice you should be able to defend.

**The result.** In the three-day replay, doubling the input sample helped some model and topic combinations and hurt others. Timestral had the lowest pooled mean absolute error among the four original methods. For RoBERTa the gain from extra posts was small and sensitive to how we weighted topics. The new zero-forecast check in section 09 shows why the baseline matters too.

**The project in one sentence.** Python turns public search snapshots into numerical sentiment histories, runs four forecasters on identical test hours and saves their errors. A static browser dashboard reads those saved numbers and lets you explore the comparisons.

| If you have | Do this | You should be able to explain |
|---|---|---|
| 5 minutes | Open [Results.html](research/paper/final/Results.html), leave News, RoBERTa, Timestral and 12 selected. Read section 02. | What each line and one dot mean |
| 20 minutes | Read sections 03–08 with [predictions.csv](research/experiments/shared_target_short_exploratory/main/predictions.csv) beside you. | How a post becomes a forecast error |
| 45 minutes | Run the commands in sections 09 and 11. Try a change in section 12. | Which source to edit and how to catch mistakes |
| Before a viva | Read sections 13–14 and [REVIEW.md](research/paper/final/REVIEW.md). | What the evidence supports and what remains open |

All paths begin at the directory containing [README.md](README.md). Use **Ctrl+P** in VS Code to open a path, **Ctrl+Shift+F** to find a function across the repository and **F12** to follow a definition. The companion [offline reader](Project-Guide.html) includes a searchable file index.

## 02 · Follow one real forecast

Open **Forecasts** and inspect **20 December 2026 at 14:00 UTC** on News. The series uses RoBERTa to define sentiment. Timestral predicts that score one hour ahead. Here is how to trace the largest miss in this view.

1. In [hour_counts.csv](research/paper/final/hour_counts.csv), the 14:00 search returned 44 records. Two fell outside the requested minute, leaving 42 usable records. This response arrived late. At 13:00 there were 28 usable records.
2. The target uses the first twelve qualifying records from 14:00. Their signed labels sum to +3, so the observed score is +3 / 12 = **+0.25000**. Many combinations of label counts can give that same mean.
3. For this target, the input spans 19 December 14:00 through 20 December 13:00 UTC inclusive. Each input hour has a six-post mean and a twelve-post mean. Both versions predict the same +0.25. No model receives the 42 target-hour posts as an input.
4. In the [main forecast records](research/experiments/shared_target_short_exploratory/main/predictions.csv), filter `topic=news`, `hour=2026-12-20 14:00:00+00:00` and `classifier=roberta`. You should get eight rows.

| Model | Prediction with 6 | Prediction with 12 | Absolute error with 12 |
|---|---:|---:|---:|
| Timestral | −0.14814 | −0.17698 | 0.42698 |
| Chronos-2 | −0.13846 | −0.19120 | 0.44120 |
| Ridge | −0.11388 | −0.12704 | 0.37704 |
| Last value | −0.16667 | −0.08333 | 0.33333 |

Timestral’s signed error with twelve is −0.176983 − 0.250000 = **−0.426983**. The absolute error is 0.426983 and the squared error is about 0.182315. The teal forecast falls below the purple observation. The residual bar falls below zero. The absolute-error bar points upward because it measures size alone.

**Why this example matters.** Twelve inputs made Timestral worse at this hour even though its average error improved across news. The last-value row also reveals the previous hour’s two input means directly. You can check all eight rows with `python scripts/explain_results.py`.

## 03 · Find your way around the repository

There are three generations of code. A common mistake is changing the earliest collector and expecting a different chart.

| Area | Role | When to open it |
|---|---|---|
| [stream_monitor.py](stream_monitor.py), [config.py](config.py), [filters.py](filters.py), [db.py](db.py) | Original live monitor, filtering, runtime settings and SQLite writes | Maintaining the older application |
| [aggregate.py](aggregate.py), [backup.py](backup.py), [status.py](status.py), `label*.py`, [scripts](scripts/) | Earlier aggregation, local storage, labels and monitoring utilities. The two verification scripts in `scripts/` also serve the current release. | Investigating an old run or checking current results |
| [collections](collections/), [sentiment](sentiment/) | Historical download, cleaning, BiLSTM, benchmarks, sample-size studies, horizon tests, fine-tuning and model comparisons | Understanding experiments that led to the final design. Ridge still imports one helper here. |
| [research](research/) | Current study protocol, pipeline, model adapters, guards and analysis | Tracing the backend |
| [research/experiments](research/experiments/) | Saved pilot, model gate, old weather replay and three-day predictions | Looking up an observation or checking an exclusion |
| [research/results](research/results/) | Generated tables, figures and device comparison | Checking study outputs and sensitivity results |
| [research/paper/final](research/paper/final/) | Final paper sources, dissertation, slides, scorecards, dashboard builder and offline HTML | Editing the presentation or inspecting published numbers |
| [docs/index.html](docs/index.html) | Generated GitHub Pages dashboard | Previewing the public build |
| [research/publication](research/publication/), [research/submission](research/submission/), [research/paper/dec19](research/paper/dec19/) | Earlier writing, packaging and milestone versions | Comparing history, never assuming the newest numbers are here |

**Local storage.** Root `data/`, `models/`, `logs/` and virtual environments belong to the local workspace. The original `data/sentiment.db` and old model CSVs are outside the final dashboard’s read path. The current restricted research inputs live under `research/data/`. The ignored `.cache/` contains dependencies, model weights and local working files. A fresh clone cannot reconstruct these private resources.

**Three distinct samples.** The coverage pilot selected topics. The [earlier archive](research/experiments/shared_target_exploratory/) has 44 matched weather cases. The [three-day study](research/experiments/shared_target_short_exploratory/main/) has 84 cases on news, work and game. Different sampling rules make a combined headline of 128 cases misleading. Historical fine-tuning results are also separate. The [sample-size study](research/sample_size_6_vs_12/README.md), [shared-target revision](research/sample_size_shared_target/README.md), [Chronos count fine-tuning](research/chronos_count_finetune/README.md) and [Timestral evaluation](research/timestral_evaluation/README.md) document how the design evolved.

## 04 · Trace the backend

Read [research/run.py](research/run.py) first. Its `execute` function dispatches one stage at a time. The [root Makefile](Makefile) delegates to [research/Makefile](research/Makefile). [launch.ps1](research/launch.ps1) handles Windows Python, local ML paths and offline model settings. The diagram shows how outputs from one stage feed the next.

~~~text
Coverage pilot + classifier benchmark
                |
     protocol + decision record
                |
GitHub collection and recovery -> encrypted batches
                |                    |
                +--- private restore +
                           |
          raw snapshots -> clean -> coverage receipt
                           |
                labels.sqlite -> hourly.csv
                           |
             valid windows + earlier training cases
                           |
             four models x two historical budgets
                           |
          predictions.csv + eligibility + inclusion
             |                             |
       research tables              independent audits
             |                             |
        paper sources          scorecard + hourly counts
                                           |
    predictions + benchmark + coverage -> dashboard.py
                                           |
                          Results.html + docs/index.html
~~~

| Stage | Read these functions | Contract |
|---|---|---|
| Decisions | [guard.py](research/guard.py) `decisions`, `verify`, `close` and [checkpoints.py](research/checkpoints.py) | Confirm the pilot, classifier decision, protocol history, files and collection receipt before scoring |
| Collect | [cloud/worker.py](research/cloud/worker.py) `inventory`, `due`, `fetch`, `main` and [cloud/restore.py](research/cloud/restore.py) `restore` | Schedule requests, recover gaps and restore checked snapshots privately |
| Prepare | [sampling.py](research/sampling.py) `grid`, `clean`, `read_samples`, `coverage` | Preserve each UTC slot and account for exclusions |
| Score | [scoring.py](research/scoring.py) `cached_labels` and `aggregate`, [windows.py](research/windows.py) `ranked` and `scores` | Convert ordered posts into two histories and a common target per classifier |
| Predict | [forecast.py](research/forecast.py) `main` and `run_series`, [forecasters](research/forecasters/__init__.py) `predict` | Construct only earlier inputs. Save a complete matched forecast grid. |
| Analyze | [make_tables.py](research/analysis/make_tables.py) `aligned`, `calculate`, `build` and [extension.py](research/analysis/extension.py) | Check matching, compute metrics and decide whether inference is supported |
| Report | [make_figures.py](research/analysis/make_figures.py), [verify_extension.py](research/paper/final/verify_extension.py) and [dashboard.py](research/paper/final/dashboard.py) | Create research figures, recompute published summaries and package aggregate data for the browser |

[common.py](research/common.py) supplies shared paths, reproducibility settings, metadata, file digests and exports. The [protocol](research/PROTOCOL.md) explains the design, the [configuration](research/protocol_config.yaml) fixes its parameters and the [decision log](research/DECISIONS.md) records amendments. The configuration uses JSON syntax in a file ending in `.yaml`. Some values, including the history length, ridge penalty and model list, also appear in code. Changing one setting alone cannot produce a valid new study.

## 05 · From search requests to eligible hours

**Selection.** The [coverage pilot](research/experiments/pilot_coverage/coverage.csv) attempted 120 hours for each of twelve candidate terms. The gate required at least 84 hours with twelve usable posts. The rule kept weather and ranked other passing terms by complete windows, usable hours and then topic name. Six terms entered the short study. Search terms can overlap in meaning, so they do not define separate populations of people.

**Sampling.** From December 18 at 00:00 through December 20 at 23:00 UTC, each topic had 72 scheduled slots. A slot requests the first minute of the hour via Bluesky `app.bsky.feed.searchPosts` with the query, English language, latest sort and a limit of 100. The observed count represents this sampling rule. It cannot measure total platform traffic for the hour.

**Recovery.** [The primary workflow](.github/workflows/bluesky-72h.yml) and [recovery workflow](.github/workflows/bluesky-recovery.yml) share a concurrency group. Each pass checks earlier encrypted batch receipts, identifies missing slots and can collect several in one run. In the worker, slot `i` maps to hour `i // 6` and topic `i % 6`. Slots become due five minutes after the hour. A request fetched at or after the following hour is marked delayed. The fixed worker closes requests twelve hours after the study end. Green ticks count successful jobs. Coverage counts recovered slots.

The final [verification record](research/paper/final/VERIFICATION.md) identifies a GitHub archive. [research/independent](research/independent/) contains a separate Cloudflare alternative. Its presence alone does not establish which data were used. [build_workflow.py](research/cloud/build_workflow.py) packages the primary worker. Keep the private decryption key, restored records and receipt out of Git.

**Cleaning in order.** `read_samples` processes a topic chronologically. `clean` checks fields and timestamps, trims text, checks the actual creation minute, excludes reposts, rejects explicit non-English tags and removes text shorter than ten characters. Missing language tags can pass. The code removes repeated retained URIs within a topic across hours and identical stripped text within a topic-minute. It ranks the survivors by UTC creation time, then URI. A cursor or a full page can mark a response partial. Only complete responses supply usable counts.

**Eligibility.** The input needs 24 consecutive valid hours plus a valid target hour. Missing hours remain in the calendar. A gap can invalidate up to 25 windows. Each topic’s first complete example initializes ridge and is excluded from every method’s test set.

| Topic | Hours with at least 12 | Complete windows | Tested Dec 19 | Tested Dec 20 | Total tested |
|---|---:|---:|---:|---:|---:|
| News | 72 | 48 | 23 | 24 | 47 |
| Work | 71 | 30 | 23 | 6 | 29 |
| Game | 70 | 9 | 3 | 5 | 8 |
| Weather | 68 | 0 | 0 | 0 | 0 |
| Life | 63 | 0 | 0 | 0 | 0 |
| Art | 61 | 0 | 0 | 0 | 0 |
| Total | 405 | 87 | 49 | 35 | 84 |

The recovered archive covers all 432 slots after 11 failed attempts. Of 10,443 returned records, 162 failed the time check, 59 were too short and 104 were duplicates. That left 10,118 topic-post records. Of the 432 responses, 288 arrived late. Every evaluated 25-hour window includes a delay somewhere. A target with an on-time response can still have delayed history. Use [inclusion.csv](research/experiments/shared_target_short_exploratory/main/inclusion.csv) to diagnose each hour. Zero test cases means insufficient continuous coverage, never zero sentiment.

## 06 · From posts to numbers

A **classifier** reads a post. A **forecaster** reads an ordered sequence of scores. Swapping a classifier changes the quantity you are trying to predict. Swapping the forecaster changes the prediction method while keeping that quantity fixed.

| Classifier | What happens | Role |
|---|---|---|
| [VADER](research/classifiers/vader.py) | CPU lexicon rules produce a compound score. At least +0.05 becomes +1, at most −0.05 becomes −1, otherwise 0. | Main sentiment series |
| [Twitter RoBERTa](research/classifiers/roberta.py) | A pinned local model tokenizes batches of 32, truncates at 128 tokens and maps the highest finite class logit to −1, 0 or +1. | Main sentiment series on CUDA |
| [Qwen](research/classifiers/qwen.py) | The zero-shot setup ran on 12,284 human-labeled TweetEval examples. Macro F1 was 0.44141 at 36.02 posts/second. The gate required F1 at least 0.529 and speed at least 1. | Excluded by the [recorded decision](research/experiments/qwen_benchmark/decision.json) |
| Linear and saved BiLSTM | Additional entries in the [classifier benchmark](research/results/tables/short_exploratory/main/table2.csv) | Context for classification only |

TweetEval macro F1 was 0.72405 for RoBERTa and 0.52882 for VADER. RoBERTa had TweetEval fine-tuning. These figures cannot establish label quality on Bluesky. No independent human validation of the Bluesky outcomes was completed.

**How the cache works.** `research/data/processed/labels.sqlite` stores a label under a URI, text digest and classifier version. Missing keys are scored in batches. For the GPU classifiers the version also incorporates device and adapter code information. `aggregate` writes `research/data/processed/hourly.csv` with counts, status, ordered label arrays and sentiment means. Both files are private. The browser never opens them.

**How the two budgets work.** Imagine a qualifying minute with twelve ordered labels. This example is illustrative.

~~~text
First six    +1   0  +1  -1  +1   0     sum = +2
Next six     -1   0   0  -1  +1   0     sum = -1
Six-post mean      +2 / 6  = +0.3333
Twelve-post mean   +1 / 12 = +0.0833
~~~

At target hour `t`, the two historical series stop at `t−1`. Both predict the mean of the first twelve qualifying labels at `t` under the selected classifier. For a given classifier the six labels always form a subset of the twelve. Changing the target alongside the input would mix two effects. A larger sample could make the outcome itself less noisy and make prediction look easier.

**Cost interpretation.** The implementation caches all eligible labels to enable retrospective comparisons and noise checks. Six versus twelve describes the inputs used to form each historical mean. The experiment did not directly measure a doubling of wall-clock cost or API requests.

## 07 · How the four models predict

For every valid target, `history_matrix` slices `values[i-24:i]`. In Python the end index is excluded. For the pretrained models this becomes an array shaped `(number of windows, 1, 24)` with a matching array of past usable counts. Each input is a single topic, classifier and budget.

| Method | What the code computes | What it tests |
|---|---|---|
| Last value | Uses the previous hour’s six-post or twelve-post mean unchanged. No training. | Whether a model beats simply repeating the last observation |
| Ridge | Fits a regularized linear regression on earlier eligible examples for this topic, classifier and budget. | Whether learned linear combinations of lags help |
| Chronos-2 | Uses the original model, 24 prior scores and counts, one-step 0.5 quantile, batch size 16, cross-learning off. | Whether a pretrained forecaster transfers to short sentiment series |
| Timestral-28M | Uses 24 prior scores and counts and returns a one-step median with nonnegative clipping disabled. | Whether a second pretrained architecture behaves differently |

**Ridge in detail.** [feat and ridge](sentiment/forecast_sampled_28days.py) use lags 1, 2, 3, 6, 12 and 24 plus the previous three-hour and six-hour means. The solver standardizes using earlier training rows, applies penalty 10 to the coefficients, leaves the intercept unpenalized and clips the result to [−1, 1]. At each origin it refits on earlier complete examples using their shared outcomes. At the first test hour it has only one training example. That makes cold-start behavior important.

**Two fairness questions.** Within a method the budget comparison holds its architecture and availability rule fixed. Across methods the pretrained models also receive historical counts. A ranking cannot isolate architecture from the value of these extra inputs. And earlier timestamps alone cannot guarantee a live forecast when a search was recovered later.

**Hardware.** The recorded deep-model runs used an RTX 5050 Laptop GPU. [device.py](research/device.py) and the adapters check CUDA residency and local model files. VADER, ridge and last value run on CPU. Reading the dashboard, recalculating metrics and inspecting a forecast require no GPU. Earlier Chronos fine-tuning folders contain experiments outside this comparison.

## 08 · Read the files and reproduce the numbers

The main experiment directory is [research/experiments/shared_target_short_exploratory/main](research/experiments/shared_target_short_exploratory/main/).

| File | Row or field meaning |
|---|---|
| `eligibility.csv` | One topic’s valid hours, complete windows, tests and evaluated dates |
| `inclusion.csv` | One topic-hour and its status, such as warm-up, too few posts, incomplete history, ridge initialization or evaluated |
| `predictions.csv` | One forecast per `topic + hour + classifier + method + posts`. The `posts` field is the historical budget. |
| `actual`, `prediction`, `ae`, `se` | Target, forecast, absolute error and squared error. The target repeats across eight rows for a given topic, hour and classifier. |
| `window_id`, `backfilled` | Topic and target timestamp identifier, and whether any of the 25 slots was delayed |
| `manifest.json` and metadata columns | Input and output checksums, configuration, software and run provenance |

**Count the right unit.** There are 84 matched topic-hours × two classifiers × four models × two budgets = 1,344 rows. Adjacent hours share 23 historical inputs. Treating those rows as independent observations would substantially exaggerate the evidence.

| Metric | Calculation | Interpretation |
|---|---|---|
| Residual and bias | Forecast minus actual, then its average | Positive bias means overprediction. Errors of opposite signs can cancel. |
| MAE | Average of `ae` | Typical absolute miss in sentiment units. Lower is better. |
| RMSE | Square root of the mean of `se` | Penalizes large misses more heavily. |
| Skill vs last value | `100 × (1 − model MAE / last-value MAE)` | Compare identical cases, classifier and budget. Undefined with zero baseline MAE. |
| Benefit of extra posts | `MAE6 − MAE12`, optionally divided by MAE6 and multiplied by 100 | Positive favors twelve. Compute before rounding. |
| Wins, ties, losses | Compare the two absolute errors on the same hour with tolerance 10⁻¹² | The dashboard counts a win for twelve. Section 09 uses a different reference. |
| Spread, correlation, percentiles | Sample standard deviations, Pearson r and interpolated quantiles of absolute error | Check whether forecasts move with the outcome and how bad the largest misses are. |

[scorecard.csv](research/paper/final/scorecard.csv) has eight pooled rows. [by_topic_day.csv](research/paper/final/by_topic_day.csv) has 48 topic-day rows. [extension_audit.csv](research/paper/final/extension_audit.csv) includes both margins and alternative rules. Avoid adding totals to their components.

| Pooled MAE over 84 cases | VADER 6 | VADER 12 | RoBERTa 6 | RoBERTa 12 |
|---|---:|---:|---:|---:|
| Timestral | 0.22027 | 0.20489 | 0.17249 | 0.17068 |
| Chronos-2 | 0.22932 | 0.20748 | 0.17774 | 0.17641 |
| Ridge | 0.22727 | 0.23398 | 0.17420 | 0.17499 |
| Last value | 0.36806 | 0.28373 | 0.26587 | 0.25000 |

**Weighting matters.** For Timestral with RoBERTa, giving each case equal weight yields a benefit of +0.00180 MAE. Each of the three contributing topics getting equal weight yields −0.00631. News supplies 47 of 84 cases, so its improvement has more influence in the first calculation. The second calculation gives the eight game cases collectively the same influence as the 47 news cases. Report both and describe the latter as exploratory.

## 09 · Try one stronger baseline now

**Post hoc diagnostic.** A model that stays near zero might beat last value simply because the observed hourly scores are noisy. To investigate, always forecast zero, the midpoint of the signed label scale. This rule needs no fitting or hidden test mean. An average of zero can also mean evenly mixed positive and negative posts. It does not establish that everyone felt neutral.

Run [scripts/explain_results.py](scripts/explain_results.py) from the project root. It uses only Python’s standard library, reads the existing matched records, checks their manifest and writes nothing. It groups the eight predictions for each classifier and case before counting the zero baseline once. It also checks the pooled model MAE against the published scorecard for both dates together.

~~~powershell
python scripts/explain_results.py
python scripts/explain_results.py --list
python scripts/explain_results.py --topic news --hour "2026-12-20 14" --classifier vader
python scripts/explain_results.py --model ridge --posts 6 --day 19
~~~

The first three selection flags control the single-hour trace. The model, posts and day flags control a separate comparison across **both** classifiers and all contributing topics. Positive `zero MAE − model MAE` favors the model. A win in this script means a smaller error than zero’s error.

| All 84 cases, 12 inputs | Zero MAE | Timestral MAE | Zero minus model | Wins / ties / losses |
|---|---:|---:|---:|---:|
| RoBERTa targets | 0.16667 | 0.17068 | −0.00402 | 40 / 0 / 44 |
| VADER targets | 0.22917 | 0.20489 | +0.02428 | 42 / 0 / 42 |

**What changed in the interpretation?** Timestral beat the three other original methods on pooled MAE. Its advantage over a fixed zero forecast depends on how sentiment is measured. With RoBERTa it beat zero on news by 0.01917 MAE and lost on work by 0.02945 and game by 0.04800. With VADER it won exactly half of the cases and still achieved a lower average error because the sizes of wins and losses differ.

**Does the result hold on both dates?** For Timestral with twelve inputs, the pooled RoBERTa advantage over zero was −0.01910 on December 19 and +0.01711 on December 20. The VADER advantages were +0.03233 and +0.01301. The topic mix changed substantially between the two dates. These differences cannot be attributed to the date alone. Reproduce them with `python scripts/explain_results.py --day 19` and `--day 20`.

**A second clue.** On the 47 RoBERTa news cases with twelve posts, Timestral’s MAE was 29.27% below last value. Its forecast standard deviation was 0.0412 versus an observed 0.1448, and Pearson r was −0.270. A model can sit near a typical level while tracking individual spikes poorly. This motivates a new test of temporal information. It does not establish why the model behaved this way.

Keep this diagnostic separate from the original four-model scorecard. It was chosen after looking at the results. A future test should specify the baseline before collecting or inspecting outcomes.

## 10 · How the dashboard and the research files connect

The dashboard is a static HTML application. Python performs the offline build. JavaScript performs selection and aggregation in the browser. There is no always-running API, live database connection or automatic retraining behind a dropdown.

1. [dashboard.py](research/paper/final/dashboard.py) reads `hour_counts.csv`, `coverage_audit.csv`, the main `predictions.csv` and [table2.csv](research/results/tables/short_exploratory/main/table2.csv). It checks the grid and compresses 1,344 records into 168 topic-hour-classifier points.
2. `render` replaces `@@DATA@@`, `@@BASE@@` and `@@REPO@@` in [dashboard.html.in](research/paper/final/dashboard.html.in). The offline version uses relative document links. The Pages build uses remote document links.
3. A point starts with `[topic, classifier, hourOffset, actual]`. The remaining eight fields alternate six then twelve for Timestral, Chronos-2, ridge and last value. `pred` reads this order. The point offset starts at Dec 19 00:00. The coverage calendar starts a day earlier. To join them add 24 to the point offset.
4. `render` in JavaScript switches views by URL fragment. `selected` filters points, `stats` computes MAE, RMSE, bias and skill, and `pair` compares six versus twelve. `plot` draws the time series or residuals. `diagnose` makes the scatter plot and distribution summaries. `compare` handles the model, daily and topic comparisons. `coverage` draws the hourly grid. `methods` builds the glossary and benchmark.
5. The chart preserves gaps between nonconsecutive hours. A missing forecast produces an empty state. The CSV button exports the current view. **Save chart** exports the time-series or residual chart as SVG.

**Where the report numbers live.** In [the main tables](research/results/tables/short_exploratory/main/), `table1.csv` covers availability, `table2.csv` reports the separate TweetEval benchmark, `table3.csv` gives model errors by input size, and `table4.csv` gives paired comparisons. See `topic_status.csv` for inference eligibility, `split_half.csv` for agreement between the first and second six posts and `noise_comparison.csv` for a sampling-noise check.

**What the noise check does.** [extension.py](research/analysis/extension.py) compares the first six and next six target labels across hours. Separately it draws 1,000 nested samples with replacement from the preceding minute’s eligible labels, using matching indices across classifiers. It shifts the fixed twelve-input forecast by the centered sample deviations and measures how error changes. This assumes a one-for-one response to perturbing a single lag. It cannot establish the causal effect of sampling on a nonlinear 24-hour model.

**Where to edit writing.** [study.txt](research/paper/final/study.txt) contains shared manuscript text, with extra dissertation material on lines starting with `+`. [references.txt](research/paper/final/references.txt) holds the references. [build.py](research/paper/final/build.py) writes figures, the Word dissertation and IEEE LaTeX source. The PDF exports, [slides](research/paper/final/Bluesky-Viva.pptx) and LaTeX ZIP are separate deliverables. Updating the dashboard leaves them unchanged. Use [the final README](research/paper/final/README.md) for the document build sequence and review the rendered PDFs before submission.

## 11 · Run it and verify your changes

Open a PowerShell terminal at the repository root. If you are already there, skip the first line. Substitute your actual directory when moving the project.

~~~powershell
Set-Location -LiteralPath "C:\Users\Atharva\Downloads\sentiment-monitor (3)\sentiment-monitor"
git status --short --branch
python --version
node --version
python scripts/verify_results.py
node scripts/check_dashboard.cjs
python scripts/explain_results.py
~~~

The research environment used Python 3.12. I also verified the public audit with Python 3.14.10 and the dashboard checks with Node 26.13.1 on this laptop. Keep Python assertions enabled. The public audit uses the standard library. The dashboard test uses built-in Node modules. Neither downloads posts or runs the models. Opening `research/paper/final/Results.html` directly works without Python, Node, a server or a GPU.

| Check | What a pass means | What remains outside it |
|---|---|---|
| [verify_results.py](scripts/verify_results.py) | Rebuilds the pilot feasibility check, older 44-case audit, newer 84-case audit, five conditions and both HTML copies in a temporary directory. Checks document links and score text. | It cannot rerun private labeling or prove that a post was visible live. |
| [check_dashboard.cjs](scripts/check_dashboard.cjs) | Exercises 588 selections and 96 numerical audit rows in each dashboard, including empty cases and weighting. | Its minimal browser simulation cannot check layout or touch gestures. |
| [verify-results.yml](.github/workflows/verify-results.yml) | GitHub runs the first two checks on main pushes and pull requests. | The new post hoc script is a separate local exercise. |
| [research/tests](research/tests/) | Unit tests cover windows, guards, model handling, collection recovery and analysis in a suitable research environment. | They have different dependencies from the public audit. |

**Full inference is a different operation.** Read [reproducibility.md](research/paper/reproducibility.md) and [VERIFICATION.md](research/paper/final/VERIFICATION.md). The private path needs the original Git history, snapshot files, checkpoint D receipt, local model weights and compatible versions from [requirements.lock](research/requirements.lock). The Windows launcher searches for a runtime or accepts `STUDY_PYTHON`. In a prepared research environment `python -m research.run status` and `python -m research.run verify` inspect state and protocol checks. The archived `reproduce`, `pilot` and `benchmark` entry points deliberately raise errors. The original collection has closed.

The recorded full run used `score` → `forecast` → `analyze` → `report` after the collection gate. Those stages write files. Use a separate study workspace if you intend to run them again. The restricted files and decryption key cannot be recreated from the public clone. Do not replace missing records with fabricated rows, relax the checks or commit private inputs.

## 12 · Make your first manual edit

**A safe first exercise.** Change the chart title and confirm that every number stays identical. Start by checking the current branch and your existing edits. Keep the handover files in this folder.

~~~powershell
git status --short
git switch -c dashboard-title-practice
~~~

1. Open [dashboard.html.in](research/paper/final/dashboard.html.in). Search for `Actual vs predicted sentiment`. Change the initial heading and the non-residual title assigned in `plot`. A change only in the initial HTML is overwritten on the first render.
2. Save the template. Leave `Results.html` and `docs/index.html` alone. The builder regenerates both.
3. Run the following commands. The first writes two dashboard copies. The next two check them.

~~~powershell
python research/paper/final/dashboard.py --pages
python scripts/verify_results.py
node scripts/check_dashboard.cjs
git diff --stat
git diff -- research/paper/final/dashboard.html.in
~~~

4. Open `Results.html` locally. Verify the new title, toggle Residuals and return to Time series. RoBERTa news at twelve inputs should still give Timestral MAE **0.1191**. Switch to Game and check the gap between dates. Select Art and expect an empty state.
5. Review and commit just your intended files. A local commit saves a version. Publishing to the live site is a separate decision.

~~~powershell
git add -- research/paper/final/dashboard.html.in research/paper/final/Results.html docs/index.html
git diff --cached --stat
git commit -m "Clarify the observed sentiment chart title"
~~~

| Change you want | Edit first | Also check |
|---|---|---|
| Colors, spacing or phone layout | CSS variables and media queries in `dashboard.html.in` | Desktop, narrow screens, contrast and chart colors defined in JavaScript |
| New metric, such as median bias | Browser calculation functions, view renderer and `methods` in the template | Decide whether you mean median signed error or median absolute error. Add an independent value to `scripts/check_dashboard.cjs` and update the CSV export if needed. |
| Add a follow-up baseline | Start from `scripts/explain_results.py` and save separate outputs in a new experiment area | Preserve the original model order. The stored grid, checks, renderer and selectors all assume four methods. |
| New target size, date range, history, model, or classifier | Write a new versioned protocol and implementation in a separate project area | Check hard-coded 24/25-hour slices, minimum counts, topic lists, target indices, model cache versions, masks, training, tests and templates. |
| Edit the paper | `study.txt` and `references.txt`, or an explicitly separate editable copy | A rebuild can overwrite direct edits to generated DOCX or TeX. Preserve manual changes, update the slides and export PDFs again. |
| Update this guide | `PROJECT_GUIDE.md` | Rebuild `Project-Guide.html` with `node scripts/build_project_guide.cjs`. The builder uses Git and the `marked` package, tested with Node 24 and marked 17.0.5. Reading the HTML requires neither. |

**Rebuild this reader after editing the Markdown.** On this laptop a local copy of marked 17.0.5 is already present under the ignored folder `.cache/guide-tools/`. On a new checkout run the first command once if the package is missing. The second command rebuilds the reader and checks its local links. Keep the generated file in the repository root.

~~~powershell
npm.cmd install --prefix .cache/guide-tools --no-save --no-package-lock --ignore-scripts marked@17.0.5
node scripts/build_project_guide.cjs
~~~

**Protect the frozen study.** [guard.py](research/guard.py) checks Git history and a list called `FILES`. It covers the protocol, configuration, all top-level `research/*.py`, cloud code, model adapters, analysis, the ridge helper and other inputs. Switching branches alone will not make those changes compatible with the old freeze. Keep exploratory code in a separate folder or script, record the inputs and evaluation rules, and give new results their own path.

**Common failures**

| Symptom | What to check |
|---|---|
| Dashboard changes vanish | Edit the template, regenerate with `--pages` and open the correct copy. Check the current branch and file timestamp. |
| A checksum or research gate fails | Inspect `git status` and the source manifest. Compare with a clean copy of the recorded revision. Preserve originals and investigate before proceeding. |
| A model looks better in one view | Match topic, date, classifier, budget, metric, baseline and weighting. The opening view has 47 cases. The pooled comparison has 84. |
| A chart is blank | Check `inclusion.csv`, coverage and the selected dates before assuming a JavaScript error. |
| GPU, model file or checkpoint unavailable | Use the aggregate audit if the goal is checking results. For a full replay, restore the authorized research environment using its recorded versions. |
| Git shows many unrelated files | Review `git diff --stat` and stage named files only. Keep raw text, databases, caches, key material and respondent information private. |

## 13 · What would make the study stronger?

**Recommended next question.** Does a time-series model predict hourly changes beyond a simple estimate of the usual sentiment level, and does that answer depend on sample size and sentiment classifier?

| Priority | Work | Deliverable and decision rule |
|---|---|---|
| 1 · Available now | Repeat the zero comparison by day, budget and model with the new script. Inspect the largest misses. | Keep a separate exploratory table. If zero often wins, qualify any claim that the model learns useful changes. |
| 2 · Stronger controls | Compare zero, last value, a trailing mean and a trailing median using only past observations. Use the same historical budget and target hours for every method. | Use the approved hourly series for a full 24-hour history. The public predictions omit many history hours. Never silently fill them. Report matched MAE, bias, spread and per-topic changes. |
| 3 · Isolate the information source | Run each pretrained model with and without past counts while holding the other inputs fixed. Compare ordered histories with a prespecified shuffled-history control that keeps score-count pairs together. | Paired changes can show whether order and counts help. Shuffling also changes the input distribution, so interpret it as a diagnostic. |
| 4 · Test future performance | Predefine a later evaluation and a strict as-of rule. Save actual forecast issue times, the last available input time and immutable predictions before seeing the target. Include a separate replay analysis. | Track coverage alongside error. Keep every missed deadline visible. Only this design can directly measure performance under live availability. |

**Why more calendar time matters.** The study’s inference rule requires at least 100 windows per topic, ten UTC target dates and target standard deviation of at least 0.02 under both classifiers. Three days permit at most 47 tests per topic after history and initialization. Even flawless collection could not meet those thresholds. Even with ten dates the comparison may still lack statistical power. Plan duration from expected gap rates and the comparison you want to detect before a new run.

**Sensitivity already completed.** The [coverage audit](research/paper/final/coverage_audit.csv) shows 84 cases with the eight-post outcome and three with the sixteen-post outcome. Requiring twenty usable posts or excluding delayed responses leaves zero. Changing the outcome changes the question. The sixteen-post result also changes the case mix. Avoid treating empty cells as evidence of no difference.

**Governance before any new work.** The project’s [governance note](research/paper/data_governance.md) and decision log record a researcher-reported clarification about public-data collection and analysis. The earlier project instructions reported pending review. The note documents a researcher statement. I could not independently verify an institutional letter. Reconcile that record with the department’s written determination before claiming clearance, starting new collection or arranging human annotation. Treat human annotation as a separate activity. The current walkthrough uses published aggregate records only.

## 14 · Explain it in your own words

**A short presentation.** “I studied whether doubling the number of labeled posts used to build a sentiment history improves a one-hour forecast. I kept the future sample fixed so that both input sizes faced the same target. The four models were compared on 84 shared topic-hours. Timestral gave the lowest pooled error among those four, but the benefit of more posts varied by topic and classifier. The study used delayed data, so I describe it as a historical replay. My next test would ask whether a forecasting model can consistently outperform simple level estimates on genuinely later data.”

**Where is my contribution?** You designed and audited a matched comparison of input sample size. You can explain why the future target is common, why the same hours matter and how weighting changes the conclusion. The models are existing methods. A worldwide novelty claim or guaranteed venue acceptance would require evidence beyond this repository.

**What can I defend?** You can trace a prediction, reproduce the aggregate errors, explain exclusions, distinguish a classification benchmark from forecast performance and identify conditions where additional labels hurt. You cannot infer population opinion, independent human accuracy on Bluesky, live forecasting reliability or a statistically established winner from this run.

**Before you hand it in.** Check your name, institutional requirements, approvals, disclosure of AI assistance and any required signed pages. Review the [paper](research/paper/final/Bluesky-IEEE.pdf), [dissertation](research/paper/final/Bluesky-Dissertation.docx) and [slides](research/paper/final/Bluesky-Viva.pptx) against the same scorecard. If you add section 09 to a future manuscript, describe it explicitly as a post hoc baseline check. Practice explaining the worked example in your own words.
