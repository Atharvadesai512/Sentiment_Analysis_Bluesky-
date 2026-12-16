# Checkpoint A · 16 December 2026 UTC

The original SQLite database has 873 hourly requests per topic and 10,345 cached dual-label records from RoBERTa revision 3216a57f2a0d9c45a2e6c20157c20c49fb4bf9c7. The local TweetEval test file SHA-256 matches both archived benchmark records. The focused review identifies a sensitivity experiment as the contribution and does not establish priority.

## Reproduction

Commit edfdfb7 reran the archived script in shared-target mode from raw data with the existing VADER/RoBERTa cache. It scored 3,300 additional posts in memory and ran both foundation models, expanding ridge and last value again. The [manifest](experiments/shared_target_exploratory/manifest.json) records input hashes and exact agreement for all 704 predictions, 64 day rows, 16 overall rows and both coverage rows. Maximum absolute discrepancy after CSV parsing was zero, below 0.0001. Weather yielded 44 windows on December 4–7, split 12, 4, 19, 9. Music yielded none. The 90-hour search interval began December 3 at 15:00 UTC. Only 62 music hours and 89 weather hours reached twelve usable posts. All 180 requests succeeded with no partial flag. Four tests cover missing-hour and classifier intersections, nested target construction, future perturbation and metrics.

## Gaps

- The original score series, inference code and much of the research were untracked. Preserved the minimum inputs in Git, leaving other ongoing work untouched. A clean checkout lacks raw text, test CSV and weights by design. No raw data or secrets are committed.
- Both old Python environments point to removed executables. Windows has no GNU Make on PATH. Used the current bundled Python 3.12.16 with project packages and the old environment's supplementary libraries. Timestral package access required local elevation. The lock records versions, without a fresh installation guarantee.
- The original script assumes contiguous rows, has no cross-classifier missingness gate beyond assertions and uses hardcoded paths. It cannot provide prospective evidence. The new pipeline explicitly checks the hourly calendar. The original collector lacks language fields, detailed retry logs and immutable samples.
- The old test is exploratory. Weather Timestral MAE changed from 0.18946 to 0.16732 with VADER and 0.05680 to 0.05631 with Twitter RoBERTa. Last value on RoBERTa changed from 0.10795 to 0.07955. Forecast targets are classifier outputs, not human labels. No independent Bluesky accuracy, general ranking, new period, Qwen score or statistical confirmation follows from this rerun.
