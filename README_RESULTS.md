# Bluesky sentiment forecasting

**18 December 2026 · Three-day cloud study.** The [hourly collector and recovery runs](https://github.com/Atharvadesai512/Sentiment_Analysis_Bluesky-/actions) share a single inventory. The first scheduled run saved 36 topic-hour responses. Two extra checks per hour cover late starts. The public [collector](https://github.com/Atharvadesai512/Sentiment_Analysis_Bluesky-/actions/workflows/bluesky-72h.yml) passed its [encryption preflight](https://github.com/Atharvadesai512/Sentiment_Analysis_Bluesky-/actions/runs/50041373119). The scheduled dates are December 18–20 UTC. The previous 21-day run was canceled before it started. No new forecast results are available. Six topics × 72 hours = 432 requested topic-hours. Each topic can contribute at most 47 matched forecasts. All conclusions will be exploratory.

[December 21 recovery and completion checklist](research/paper/reproducibility.md#cloud-recovery) · [Three-day design](research/PROTOCOL.md). Keep the private decryption key on the original computer. Local health tables cover only imported snapshots.

The exploratory weather rerun matched all 704 predictions on 44 hours. Doubling historical inputs reduced last-value error by about 26% within both classifier series. For Twitter RoBERTa the Timestral change was small and sensitive to day omission, while ridge error rose slightly. Music supplied no matched windows. These targets are model-generated labels. Human sentiment accuracy and replication remain unresolved.

[Full results and open questions](research/README_RESULTS.md) · [Working manuscript](research/paper/draft.md) · [Reproduction and release gates](research/paper/reproducibility.md) · [Decision log](research/DECISIONS.md) · [CEO brief](research/paper/ceo_brief.md)
