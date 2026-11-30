# Research direction: coverage and classifier sensitivity in sentiment forecasting

## Working research question

How do sentiment-classifier choice and incomplete collection affect the accuracy
and stability of short-horizon forecasts of social-media sentiment scores?

The contribution would be a careful empirical comparison, not a claim that
sentiment forecasting itself is new. Forecast the same underlying posts scored
by different classifiers, compare 1-, 3-, 6- and 24-hour forecasts to persistence
and seasonal baselines, and evaluate across separate time periods. Explicitly
document collection coverage, capped or unpaginated requests, model uncertainty,
and the limited meaning of automatically assigned sentiment.

## Closest work and positioning

- Sattar et al. (2025) already forecast sentiment using topic and aspect
  signals with SARIMAX, so adding a time-series model alone is not novel:
  https://doi.org/10.3390/info16080670
- Su et al. (2026), SURGE preprint, studies event-level sentiment forecasting
  and reports strong persistence baselines. Our provisional angle is a narrower
  study of classifier choice and collection coverage in a fixed Bluesky search,
  not an assertion that nobody has studied robustness:
  https://arxiv.org/abs/2605.21198
- Aldous et al. (2026) study AI-sustainability discourse across LinkedIn, X,
  and Bluesky using sentiment and topic models. The current study differs in
  focusing on forecasting errors and measurement sensitivity:
  https://doi.org/10.18653/2026.findings-aacl.152

These sources establish related work, not a comprehensive novelty search. The
claim of a publishable gap must be reviewed against additional recent work.

## Existing experiments

`metrics.csv` compares direct lagged ridge and simple baselines at four horizons
on the original three-day test. That period was previously inspected, so these
are exploratory results. `predictions.csv` preserves individual forecast origins
and `protocol.json` records the information boundary and selection procedure.
Adjacent forecast targets overlap and are not independent. The 24-hour seasonal
baseline is the last observed value at horizon 24, as expected.

The separate `data/forecast_extension/collection.sqlite` collects later posts.
The server rejected pagination on the tested endpoint, so first-page-only
windows are flagged as potentially incomplete. Do not claim full coverage. The
later period is separated by a gap from the original collection; do not join
the two periods as though they were consecutive. The later sample is intended
for an independent chronological stress test, not model selection.

The initial extension covers 21–22 November 2026: 18,246 unique collected posts,
of which 18,016 remained after the existing text-length cleaning. All 192
15-minute windows received a first-page response, and all are flagged as
potentially incomplete. No URI overlaps the earlier cleaned corpus. The
one-hour VADER forecasting test uses the first 24 hours of the later sample as
warm-up and evaluates the next 24 hours. Its expanding ridge model updates with
previously observed later-period hours and yields MAE 0.0381, versus 0.0561
for last-hour persistence and 0.0483 for the previous-day baseline. These are
VADER-generated targets. RoBERTa and BiLSTM have not yet been run on this later
sample. The very short test and possible search truncation limit the result.
See `research/forecast_extension/` for counts, predictions and protocol.

## Evidence needed before submission

1. Collect multiple weeks or months across multiple queries and genuinely
   separate future test periods. Measure missing and capped windows.
2. Freeze model choices on training/validation data; evaluate untouched later
   periods and report horizon-specific MAE/RMSE against strong baselines.
3. Compare at least two sentiment classifiers on exactly the same posts. Report
   sensitivity to classifier choice and collection exclusions; never call this
   target-domain accuracy without independent labels.
4. Evaluate forecast uncertainty and day- or block-level uncertainty, avoiding
   claims that overlapping forecast errors are independent.
5. Verify sources, dataset permissions, author information, venue-specific
   formatting, and the disclosure of AI-assisted content before submission.

No observed result establishes novelty, IEEE acceptance, or an unbiased measure
of population opinion. More data can reduce sampling uncertainty but does not
replace independent labels for a claim of classification correctness.
