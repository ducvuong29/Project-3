# Hybrid gate — 2026-11-04

V3 bundles article_bc chunking, breadcrumb, BM25 sparse leg, RRF, word segmentation and the date window; no gain is attributed to any single component. Segmentation is not isolated (V2_syl removed 2026-10-30); rerank is not measured at stop_after=retrieve. Paired deltas are descriptive only: no significance test and no SM-4 gate.

Article-mode retrieval_metrics, k=5, scope=all; stage_cache=false.

Registered defaults: k1=1.2, b=0.75, rrf_k=60; no tuning.

| Rung | Scored | Failed | Recall@5 | MRR | Points | Sparse non-zeros | Qdrant p50 ms | Qdrant p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| V0 | 484 | 0 | 0.7529 | 0.5268 | 2611 | 387215 | 776 | 1248 |
| V3 | 484 | 0 | 0.8783 | 0.8189 | 5176 | 464923 | 929 | 1484 |

final.usage.timings_ms.qdrant includes the Story 3.4 collection existence check; nearest-rank ceil(p*n).

Paired shared scored ids: 484; deltas are V3 minus V0.

| Metric | Mean delta | Wins | Losses | Ties |
|---|---:|---:|---:|---:|
| recall | 0.12534435261707988 | 90 | 24 | 370 |
| mrr | 0.29207988980716254 | 244 | 44 | 196 |

| Rung | git_commit | config_hash | Collection | corpus_as_of |
|---|---|---|---|---|
| V0 | 4f647735026d5518a84fb6c6b3fb0950f46fd235 | 76538a70afae7a01c2f5fe17ca4d7285ba0babb1db88cf8e26950a6b3a224452 | live__fixed__word | 2026-11-03T00:00:00+07:00 |
| V3 | 4f647735026d5518a84fb6c6b3fb0950f46fd235 | bc9c16d92bc275400b265f936133061e00ca37c4da805b17dfcb0c357934000e | live__article_bc__word | 2026-11-03T00:00:00+07:00 |

Unpaired V0 ids: []
Unpaired V3 ids: []
