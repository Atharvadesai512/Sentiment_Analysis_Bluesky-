# Chronos-2 input-history comparison

This exploratory experiment compares 24, 48, and 72 immediately preceding usable sampled-hour observations for Chronos-2, with and without past post counts. It follows [the protocol](../chronos_history_plan.md) written before the longer-history outputs were inspected. The same pretrained Chronos-2 revision and 24-step median forecasting setup were used throughout; no future sentiment or post counts were inputs, and no missing hours were imputed.

For weather, all history-length configurations and baselines use the same origins with 72 usable previous hours and a usable target. Hyperparameters were selected separately for each forecast horizon using MAE on November 15–28, 2026 UTC; targets were required to occur before November 29. Results below show the selected configuration on the previously inspected November 29–December 2 period. This is an exploratory historical comparison rather than an independent test: the earlier period's other model results had already been inspected when the new experiment was proposed. Existing baseline settings were not retuned here and baselines may use longer histories or different training data.

| Forecast horizon | Validation-selected Chronos configuration | Chronos test MAE | Ridge test MAE | Test origins |
| --- | --- | ---: | ---: | ---: |
| 1 hour | 24 hours, sentiment + counts | 0.13906 | 0.13566 | 96 |
| 3 hours | 72 hours, sentiment + counts | 0.15554 | 0.15348 | 94 |
| 6 hours | 48 hours, sentiment only | 0.18066 | 0.16181 | 91 |
| 24 hours | 72 hours, sentiment + counts | 0.19237 | 0.14447 | 73 |

Lower MAE is better. For one-hour weather forecasts with past counts, 24-, 48-, and 72-hour contexts obtained test MAEs of 0.13906, 0.14291, and 0.14046 on the same 96 origins. The 24-hour input was best on the earlier validation period and on this particular test; this is not proof it generalizes best. The selected Chronos models did not outperform ridge on these horizons.

The later 12-hour period is saved separately in the metrics. It supplies only 12, 10, and 7 weather origins for 1-, 3-, and 6-hour horizons respectively, and no 24-hour outcomes. Previous model results for this period were also already inspected. It is too short for a reliable model ranking.

For music, missing or low-count hours leave no 72-hour-eligible test origins and no 48-hour-eligible origins in the earlier validation interval. On just seven matched one-hour origins in the later period, Chronos using sentiment plus counts scored 0.15167 with 24 hours and 0.14567 with 48 hours; ridge scored 0.13494. This subset is selected for having 48 consecutive usable hours and does not represent all music periods. No music context length was selected from validation; no general improvement should be inferred from seven observations.

`metrics.csv` contains MAE, RMSE and sample sizes, `predictions.csv` contains all paired forecasts, `weather_validation_selection.csv` records the validation choices, and `protocol.json` records settings. All methods within each reported period/topic/horizon were checked to use identical origin-target pairs; all 158 MAEs were independently recomputed, and validation targets were checked to precede November 29.

The data are first-minute Bluesky search samples and VADER-derived labels, not full-hour coverage or human-verified Bluesky sentiment. A genuinely later, longer untouched test and additional usable music data are needed to assess generalization.

Reproduce after setting up the Chronos-2 environment and data described in the [earlier comparison](../chronos_comparison/README.md):

```powershell
.\.cache\chronos-env\Scripts\python.exe sentiment/chronos_history_comparison.py
```
