# Bluesky sentiment forecasting • 25 December 2026

Open the [live dashboard](https://atharvadesai512.github.io/Sentiment_Analysis_Bluesky-/) or open **Results.html** after cloning the repository or extracting the package. It runs locally in a browser. Use Forecasts to select a topic, sentiment model, forecast model, date and input size. The observed value is the mean classifier score for the target sample. Use Comparison to change weighting across topics, Coverage to inspect missing windows and Methods for metric definitions. Export the filtered data as CSV or save the time series as SVG. Six and twelve refer to posts per historical hour. Both forecasts face the same next-hour target.

## Files for review

- **Bluesky-Dissertation.docx** and its 23-page PDF follow the college chapter structure. Review Chapter 4 before the viva. The contents and page references are Word fields.
- **Bluesky-IEEE.pdf** is the anonymous six-page conference manuscript. **IEEE-LaTeX.zip** contains editable source and the two figures. A named venue still needs its own template and submission checks.
- **Bluesky-Viva.pptx** has ten slides with speaker notes. **REVIEW.md** gives questions, answers, the literature map and the university marking guide.
- **scorecard.csv** has eight case-weighted summaries. **by_topic_day.csv** has 48 matched topic, date, classifier and model combinations. **extension_audit.csv** also includes alternative targets and marginal averages. **coverage_audit.csv** lists every query, including the variants with no scores. Never sum subtotal rows together with their components.
- **paired_audit.csv** and **day_audit.csv** describe the earlier weather archive only. The two forecast periods have different sampling rules.

## What is complete

The December 18–20 evaluation closed with 432 responses and 84 test cases. All four models ran successfully. No additional collection or manual labels are needed to reproduce the descriptive results. No topic met the predeclared threshold for inference. The prior 44 weather cases remain separate. No submission has been made.

## Verify the package

From the repository or extracted package root with Python 3.12, run the following in order. The first four commands use only the standard library. Keep Python assertions enabled. Use a working copy because the commands rebuild outputs.

~~~text
python research/paper/support/pilot_feasibility.py
python research/paper/final/audit.py
python research/paper/final/verify_extension.py
python research/paper/final/dashboard.py
python research/paper/final/build.py
~~~

The last command requires python-docx, Pillow and Windows Arial fonts. It builds the Word and LaTeX manuscripts from study.txt and references.txt. Lines beginning with + supply additional dissertation material. Update Word fields before PDF export. Compile the LaTeX source in its own directory with Tectonic or IEEEtran and the packages listed in the preamble.

The audit verifies the stored prediction hashes, reconstructs the 72-hour calendars, checks common targets, recomputes errors and compares the topic-level MAE and RMSE against the pipeline. It uses 1,344 main prediction rows for 84 cases. The report package includes aggregate evidence and source code. Full GPU inference additionally requires the private snapshots, model files and original Git history. Preserve the local research folder. Avoid publishing the private material.

## Before handing in

Review every claim, explain the sampling example in your own words, and follow the college's originality and AI disclosure process. The acknowledgment identifies the assistance used. Confirm your name, enrollment details, guide and any required signed pages with the department. Certificate pages were excluded as requested. The manuscripts make no claim of acceptance or independent Bluesky annotation.
