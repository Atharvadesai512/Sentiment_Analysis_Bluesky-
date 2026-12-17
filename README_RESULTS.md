# Bluesky sentiment forecasting

**17 December 2026 · Checkpoint E complete.** The [amended protocol](research/PROTOCOL.md) and analysis code are locked. The collector is configured for six queries from 18 December 2026 through 7 January 2027 UTC. Check the [local health report](research/data/coverage/daily_report.md) or run make health to generate it. No confirmatory outcome or independent Bluesky human-label result is available yet.

The exploratory weather rerun matched all 704 predictions on 44 hours. Doubling historical inputs reduced last-value error by about 26% within both classifier series. For Twitter RoBERTa the Timestral change was small and sensitive to day omission, while ridge error rose slightly. Music supplied no matched windows. These targets are model-generated labels. Human sentiment accuracy and replication remain unresolved.

[Full results and open questions](research/README_RESULTS.md) · [Working manuscript](research/paper/draft.md) · [Reproduction and release gates](research/paper/reproducibility.md) · [Decision log](research/DECISIONS.md) · [CEO brief](research/paper/ceo_brief.md)
