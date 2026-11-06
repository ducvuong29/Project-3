# Rerank gate — 2026-11-06

Descriptive paired V3 rerank minus V3 no-rerank Dev comparison.
V3 bundles multiple components; no gain is attributed to any single component.

Rule: MRR delta >= 0; Recall@5 delta >= -0.01; degraded = 0; rerank p95 <= 4000 ms (amended 2026-11-06; original pre-registered: 3000 ms).
Latency or degraded failure only: run 0.6B under the same rule; quality failure: owner decides.

Paired n=484; degraded=0; rerank p50=2676 ms; p95=7788 ms.
Rule outcome (amended 2026-11-06, p95 <= 4000 ms): **try_0.6b**
Rule outcome (original pre-registered, p95 <= 3000 ms): **try_0.6b**

| Metric | Mean delta | Wins | Losses | Ties |
|---|---:|---:|---:|---:|
| recall | 0.06301652892561983 | 43 | 5 | 436 |
| mrr | 0.11676997245179063 | 90 | 12 | 382 |
