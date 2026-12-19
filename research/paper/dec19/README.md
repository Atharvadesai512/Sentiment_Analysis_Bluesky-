# Bluesky sentiment forecasting | 19 December 2026

## Reading order

1. Bluesky-IEEE.pdf is the five-page anonymous conference-style manuscript. The editable LaTeX file uses IEEEtran in conference mode and two local PNG figures. Open the separate LaTeX ZIP as a project to edit just this paper.
2. Bluesky-Dissertation.docx is the editable university manuscript. The corresponding PDF has the same 20-page layout. Chapter 2 gives the literature and gap, Chapter 3 the method and Chapter 4 the completed results.
3. The CSV files contain the paired and date-level checks on the earlier weather sample. In both files a positive difference favors twelve posts. The pilot table is a coverage calculation only.
4. REVIEW.md maps the sources and provides a short defense and completion checklist.

## Status of the evidence

The historical comparison is exploratory. It has 44 eligible weather hours, no eligible music hour and 704 prediction rows. The December 11–15 pilot was used for sample feasibility. The new collection has a different ranking rule and an independent time boundary. No observations from December 18–20 were used to produce the reported forecast results. Only TweetEval carries a human reference here. The new study does not depend on manual post labeling.

## Reproduction

The package retains the repository paths. From the extracted root, run these commands with Python 3.12. The first two use only the Python standard library and recreate the aggregate CSVs. Run in a working copy if you need to preserve the distributed outputs.

~~~text
python research/paper/support/pilot_feasibility.py
python research/paper/dec19/audit.py
~~~

The pilot audit verifies the source file hashes and the original five-day window totals. The historical audit verifies the archived file hashes, unique prediction keys, matched targets, 44 identical forecast hours per configuration, and the stored MAE and RMSE to an absolute tolerance of 1e-12. It produces equal-date means, leave-one-date-out ranges and hour-level wins, ties and losses. Only the archived experiment is read. The hourly pilot data contain counts and timestamps.

For manuscript regeneration on Windows, use Python with python-docx, Pillow and the Arial font family in the Windows Fonts directory. Run python research/paper/dec19/build.py to regenerate the Word and LaTeX sources and figures. The script reads study.txt and references.txt. Lines beginning with a plus sign add dissertation detail. Make a copy before regenerating if you edited the manuscript files directly. Open Word, update all fields to refresh the contents and page references, and export PDF. Compile Bluesky-IEEE.tex in its own directory with Tectonic or a LaTeX installation with IEEEtran, amsmath, amssymb, graphicx, url and booktabs. The XeLaTeX route uses TeX Gyre Termes. No training or network request is needed to reproduce the numerical analysis.

The exported evidence allows verification from predictions and counts. Recreating raw search snapshots, model artifacts and classifications from scratch requires the restricted project environment. Archived manifests name files from that environment which are intentionally omitted here. Do not combine the archived weather results and the later extension in a single estimate.
