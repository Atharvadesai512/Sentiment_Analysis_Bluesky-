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

## Viva questions for the completed study

**What is original here?** I kept the same future posts in both comparisons, recorded which topics lacked a complete history and checked how topic weights affected the finding. This evaluates sampling choices with existing models. I did not invent a new forecasting architecture.

**Why does the target matter?** Take six neutral posts followed by six positive ones. A prediction of zero has no error against the first six, but an error of 0.5 against all twelve. Changing the target can make an unchanged forecast look worse.

**How many observations are there?** We recovered 432 responses containing 10,443 rows and retained 10,118 topic-post records. Of 405 usable topic-hours, 87 ended a sequence of 25 usable hours. Reserving the first complete example per contributing query gave 84 cases, producing 1,344 predictions. Adjacent forecasts share most of their history. The archive separately has 44 matched weather cases.

**Which model should I discuss?** Timestral had the lowest case-weighted MAE in the later study at both sample sizes for both classifiers. With twelve inputs, Chronos-2 led on news with VADER. Ridge led on work and game with RoBERTa. At twelve inputs, ridge also had the lowest overall RoBERTa RMSE.

**What did the project discover?** News supplied more than half the available cases. Timestral’s small RoBERTa gain reversed when I weighted the three topics equally. This was an extra descriptive check after seeing the results. A typical available forecast and a typical topic answer different questions.

**Why is there no live or statistical claim?** All 84 windows contained delayed data. No topic had 100 cases across ten dates. The three-day design allowed at most 47 cases per topic. Neither an absent estimate nor a small observed gain proves equivalence.

**Why exclude Qwen?** The tested zero-shot setup cleared the speed requirement but scored 0.441 macro F1 on TweetEval, below 0.529. This does not evaluate every prompt or checkpoint. TweetEval tests Twitter sentiment. No one manually verified the new Bluesky labels.

**What would I change next?** I would record each forecast when made, compare it later with the same target, and repeat across more dates and less active queries. This tests live availability directly. An approved human annotation study would answer a separate measurement question.

## Final review

Confirm the shift from live monitoring to a retrospective replay with your guide. Review the manuscript against the actual sources, verify your interpretation and keep the AI disclosure accurate. Retyping alone does not establish authorship. Complete the institutional originality process. Add only verified author and guide details, college front matter and signatures. Confirm venue scope, review mode, page limit and fees before submission.

## Marking guide for the M.Sc. thesis

The college rubric assigns 10 marks to introduction, 30 to literature, 30 to methods, 40 to results and discussion including conclusions, 5 to scope and limitations, 10 to bibliography and 15 to plagiarism assessment. These correspond to Chapter 1, Chapter 2, Chapter 3, Chapters 4 and 6, Chapter 5, the references and the institution's originality process. The separate presentation and viva each carry 20 marks.
