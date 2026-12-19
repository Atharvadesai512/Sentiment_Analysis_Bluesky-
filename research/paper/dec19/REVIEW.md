# Research brief and evidence map

## The question to defend

Does using twelve historical labels per hour instead of six reduce the next hour's forecast error when every model must predict the same twelve labels? We distinguish the contribution of the input sample from a change in the definition of the target. We also show how requiring complete histories can exclude an entire topic even when many of its target hours contain enough posts.

## Focused literature review

The search took place on December 19, 2026. Primary records, papers and model cards were prioritized over summaries. The search was selective, without a formal screening denominator or risk-of-bias protocol. It supports a specific open comparison in the studies reviewed. It cannot establish a world-first claim. Reference numbers correspond to both manuscripts.

| Evidence | Role in the argument | Boundary |
|---|---|---|
| [1] Algaba et al., aggregation | Choice of documents, weights and temporal unit shapes a series. | The overview does not supply this budget comparison. |
| [2] Moreo and Sebastiani, quantification | Classification quality and aggregate prevalence estimation are distinct. | Here the outcome is a signed mean of predicted labels. |
| [3] Pellert et al., survey comparison | A survey provides external evidence for an aggregate mood indicator. | The present data lack such a reference. |
| [4] Failla and Rossetti, Bluesky | A large platform corpus offers extensive history and interaction context. | Search results cover a much narrower population. |
| [5] Hutto and Gilbert, VADER | A rule-based reference for informal language. | Rules may miss contextual meanings. |
| [6] Barbieri et al., TweetEval | A common human-labeled task for testing sentiment models. | No direct assessment of Bluesky labels. |
| [7] Cardiff NLP model card | Establishes the fine-tuning setting of Twitter RoBERTa. | A task-specific model has a different training history from zero-shot Qwen. |
| [8] Ushio and Camacho-Collados | Time-shift effects vary by classification task. | A Twitter time-shift result is insufficient for cross-platform transfer. |
| [9] Sattar et al. | Aspects and topics enter a sentiment forecast as predictors. | We vary the number of historical labels with the predictor definitions fixed. |
| [10] Man et al. | Event context and agent roles inform sentiment forecasts. | We study an hourly query rather than event-response simulation. |
| [11] Su et al., SURGE preprint | Persistence can be hard to beat, especially under absolute error. | Use persistence separately at each budget. |
| [12] Stan et al., preprint | Sparse and redundant items affect signal reconstruction. | Preserve missing slots to quantify the loss of usable histories. |
| [13] Ansari et al. and [14] Petralia et al., preprints | Identify the pretrained forecasting families used in the project. | General forecast benchmarks cannot establish results on these queries. |
| [15] Hewamalage et al. | Motivates chronological evaluation, leakage checks and baseline comparisons. | Rolling origins overlap, limiting formal inference. |
| [16] Hyndman and Koehler | Accuracy measures respond differently to scale and large errors. | Relative performance must use the same outcome and budget. |
| [17] Bluesky API specification | Identifies the search endpoint. | Operational parameters are documented by the local frozen protocol. |
| [18] Qwen model card | Identifies the candidate model. | The measured F1 and throughput are specific to this project. |

## Five points for the viva

- **Why keep the target fixed?** Changing the number of labels used in the outcome changes its variability. Matching target posts lets us attribute the observed contrast to the two historical input constructions within the eligible sample.
- **Why is 704 not the sample size?** Each of 44 target hours appears under two classifiers, four methods and two budgets. The histories overlap.
- **Which method won?** Timestral had the smallest observed weather MAE in all four classifier-budget settings. With six VADER inputs, ridge had the lowest RMSE. Persistence gained the most proportionally from extra labels.
- **Why could music fail despite 62 sufficient targets?** A target also needs 24 preceding complete hours. A failed hour can disrupt up to 25 windows. Report the zero and its cause.
- **Why no significance claim?** Four archived evaluation dates and at most two later evaluation dates per topic cannot meet the minimum ten-date criterion. Reporting day sensitivity is useful even when formal inference is unavailable.

## Completing the study

1. The planned sampling dates end December 21 at 05:30 India time. Recovery for those dates closes at 17:30 India time that day. Confirm the aggregate inventory and use the earliest verified snapshot for each topic-hour. Do not add overlapping archive counts.
2. Restore locally and report Checkpoint D, including missing slots, delays, partial records, filtered counts and complete histories per topic. Record its verified receipt before any scoring. An empty comparison belongs in the report as unavailable.
3. Run the frozen GPU and CPU stages, preserving complete target matches. Add the separate extension table, date-level results, the no-delay sensitivity and changes in eligibility. Report reversals and missing cells. Retain the historical tables unchanged.
4. Revise the abstract, conclusion and title only as warranted by those data. Confirm institutional requirements for the change from the original real-time proposal. Obtain approval for the final interpretation and all authorship details. The college version omits certificate pages as requested. The student, guide, department, SAP number, emblem and signed institutional declarations require confirmed details.
5. Select the venue, check its current page limit, review mode and template, check the citations and originality, and review the AI acknowledgment against actual use. No similarity score or human validation is claimed. See the [IEEE author guidelines on generated content](https://open.ieee.org/author-guidelines-for-artificial-intelligence-ai-generated-text/) and [IEEE conference authoring tools](https://conferences.ieeeauthorcenter.ieee.org/write-your-paper/authoring-tools-and-templates/). Do not submit before the authors approve all claims.

## Marking guide for the M.Sc. thesis

The college rubric assigns 10 marks to introduction, 30 to literature, 30 to methods, 40 to results and discussion including conclusions, 5 to scope and limitations, 10 to bibliography and 15 to plagiarism assessment. These correspond to Chapter 1, Chapter 2, Chapter 3, Chapters 4 and 6, Chapter 5, the references and the institution's originality process. The separate presentation and viva each carry 20 marks.
