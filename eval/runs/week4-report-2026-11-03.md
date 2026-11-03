# Week-4 checkpoint — 2026-11-03

**Label:** `descriptive`.

No SM-4 gate at week 4 (checkpoint descriptive).

## Provenance

| Run | Rung | config_hash | git_commit | Collection | corpus_as_of | Backend | stage_cache | Items | Scored | Failed |
|---|---|---|---|---|---|---|---:|---:|---:|---:|
| dev527-v0 | V0 | 76538a70afae7a01c2f5fe17ca4d7285ba0babb1db88cf8e26950a6b3a224452 | 2cfe768008a7bb0fef759b12e6e6a10b71994fc2 | live__fixed__word | 2026-11-03T00:00:00+07:00 | http://127.0.0.1:8000 | False | 484 | 484 | 0 |
| dev-nodiacritics-v0 | V0 | 76538a70afae7a01c2f5fe17ca4d7285ba0babb1db88cf8e26950a6b3a224452 | 221b5df03693cae083098166d28b7231c901d0f3 | live__fixed__word | 2026-11-03T00:00:00+07:00 | http://127.0.0.1:8000 | False | 142 | 142 | 0 |
| dev20 | V0 | 76538a70afae7a01c2f5fe17ca4d7285ba0babb1db88cf8e26950a6b3a224452 | 221b5df03693cae083098166d28b7231c901d0f3 | live__fixed__word | 2026-11-03T00:00:00+07:00 | http://127.0.0.1:8000 | False | 20 | 20 | 0 |
| week4-latency | V0 | 76538a70afae7a01c2f5fe17ca4d7285ba0babb1db88cf8e26950a6b3a224452 | 2cfe768008a7bb0fef759b12e6e6a10b71994fc2 | live__fixed__word | 2026-11-03T00:00:00+07:00 | http://127.0.0.1:8000 | False | 30 | 30 | 0 |

## Dev-527 gate (article)

Mode `article` at k=5; 43 unanswerable items skipped; 0 failed.

| Split | n | recall | mrr | hit | ndcg |
|---|---:|---:|---:|---:|---:|
| overall | 484 | 0.7550 | 0.5366 | 0.7789 | 0.5753 |
| alqac | 343 | 0.7974 | 0.5423 | 0.7988 | 0.6049 |
| compare | 14 | 0.8333 | 0.5655 | 1.0000 | 0.4540 |
| everyday | 38 | 0.7895 | 0.6338 | 0.7895 | 0.6631 |
| exception | 19 | 0.6053 | 0.5368 | 0.7895 | 0.4757 |
| follow_up | 16 | 0.3750 | 0.2917 | 0.3750 | 0.2883 |
| partial | 25 | 0.5400 | 0.4580 | 0.6800 | 0.4260 |
| table | 5 | 0.4000 | 0.3000 | 0.4000 | 0.3262 |
| version | 24 | 0.7188 | 0.5792 | 0.7917 | 0.5612 |

Gate LLM tokens (split call on every item): `522156`.

## No-diacritics slice (article)

43 unanswerable items skipped; 0 failed.

| Split | n | recall | mrr | hit | ndcg |
|---|---:|---:|---:|---:|---:|
| overall | 142 | 0.5722 | 0.4482 | 0.6408 | 0.4328 |
| alqac | 1 | 1.0000 | 0.5000 | 1.0000 | 0.6309 |
| compare | 14 | 0.7619 | 0.5595 | 0.8571 | 0.4275 |
| everyday | 38 | 0.7105 | 0.5382 | 0.7105 | 0.5707 |
| exception | 19 | 0.4561 | 0.4140 | 0.5789 | 0.3643 |
| follow_up | 16 | 0.3125 | 0.1979 | 0.3125 | 0.2117 |
| partial | 25 | 0.5000 | 0.3893 | 0.6400 | 0.3763 |
| table | 5 | 0.4000 | 0.3000 | 0.4000 | 0.3262 |
| version | 24 | 0.6007 | 0.5250 | 0.7083 | 0.4917 |

## Dev-20 end-to-end (Civil-Family)

Items: 20; scored: 20; failed: 0; LLM tokens: `579408`.

| answer_status | count |
|---|---:|
| fully | 17 |
| partial | 3 |

| Split | n | recall | mrr | hit | ndcg |
|---|---:|---:|---:|---:|---:|
| overall | 20 | 0.5250 | 0.2475 | 0.5500 | 0.2746 |
| alqac | 3 | 0.3333 | 0.1111 | 0.3333 | 0.1667 |
| compare | 3 | 1.0000 | 0.6111 | 1.0000 | 0.5146 |
| everyday | 3 | 0.3333 | 0.1667 | 0.3333 | 0.2103 |
| exception | 3 | 0.3333 | 0.1667 | 0.3333 | 0.2103 |
| follow_up | 3 | 0.3333 | 0.1667 | 0.3333 | 0.2103 |
| partial | 3 | 0.5000 | 0.2333 | 0.6667 | 0.2080 |
| version | 2 | 1.0000 | 0.2917 | 1.0000 | 0.4653 |

## Latency (NFR-2)

30 sequential V0 requests; 1 warm-up excluded; usable: 30; failed: 0; degraded: 0.

Percentiles: nearest-rank ceil(p*n). Failed and degraded requests are excluded from the percentiles.

| Timing key | p50 (ms) | p95 (ms) | n |
|---|---:|---:|---:|
| compose | 2 | 8 | 30 |
| context | 229 | 389 | 30 |
| embed | 613 | 1162 | 30 |
| gate | 0 | 0 | 30 |
| generate | 62684 | 178752 | 30 |
| generate_ttft | 20834 | 96040 | 30 |
| ground | 0 | 0 | 30 |
| hydrate | 262 | 825 | 30 |
| lang_check | 0 | 0 | 30 |
| qdrant | 1095 | 1642 | 30 |
| rerank | 0 | 0 | 30 |
| split | 2521 | 14669 | 30 |
| time_to_first_status_ms | 1 | 1 | 30 |
| tokenize | 0 | 0 | 30 |
| total | 67068 | 188453 | 30 |
| xref | 0 | 0 | 30 |
| client first status | 457.9 | 1209.1 | 30 |

First-status threshold: `3000` ms; slow ids: none.

**Deviation:** owner-approved deviation: a local backend against the single cloud Supabase/Qdrant project, not the deployed service.

## Collection lifecycle

| Step | Command | Exit code |
|---|---|---:|
| Rebuild fixed | `uv run --locked --project api python scripts/rebuild_index.py --version live --layout fixed --tokenizer word` | 0 |
| Drop fixed | `uv run --locked --project api python scripts/drop_collection.py --version live --layout fixed --tokenizer word` | not recorded |

## Notes

- The gate makes V0's split call on every item; token totals are recorded per item and summed. 0-LLM retrieval-only runs arrive with Story 4.3's stage cache.
- Recall counts distinct gold `(law_id, article_id)` pairs; duplicate chunks covering the same Article count once.
- nDCG is chunk-level: one chunk that covers several gold Articles earns one gain, so it is not comparable across chunk granularities.
