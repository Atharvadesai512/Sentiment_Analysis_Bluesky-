# Reproduction check, December 25, 2026

Two offline runs on the same RTX 5050 Laptop GPU used identical verified snapshots and local dependencies. The second run started from a clean local clone of fb51405 with a fresh scoring cache. Both runs passed 30 tests. Collection and health reported the study already closed. The comparison below ignores provenance metadata and compares every forecast, target and prediction key.

| Condition | Prediction rows | Different predictions |
|---|---:|---:|
| main | 1344 | 0 |
| no_backfill | 0 | No complete cases |
| strict20 | 0 | No complete cases |
| target16 | 48 | 0 |
| target8 | 1344 | 0 |

The 2,736 rows are repeated model evaluations. The main comparison contains 84 matched topic-hours. Reproducing a prediction does not establish that its target was available live or that its label reflects a human judgment.

## Provenance

Frozen analysis commit 1bd131d84f0256dfbc3321f0b1ebf12008bc6603. Original scoring revision 2e118808d8930db5c3b44fc9f15f3a1597298c5a.

The encrypted [GitHub final bundle](https://github.com/Atharvadesai512/Sentiment_Analysis_Bluesky-/actions/runs/50736427767) matched the artifact checksum. The private local archive and the Checkpoint D receipt remain outside the deliverable.

- final.zip SHA-256 5d2f5461baee23f6f69dbe249920eb7894a22eac2c352e5fc16221f110935f15
- checkpoint_D.json SHA-256 2c316aa4b2c27c993efee0b4342d933863797da7d3363680ee4d20c9307315be
- protocol_config.yaml SHA-256 107eae7edb9e27caf4eabe1461f49b3bfba22f6084ebb5fc1de8ccde24b93726
- predictions.csv SHA-256 5bb1ca0e91745e9700ca65731f7049e905bdb0793b3533e086387ffa88067f9b
