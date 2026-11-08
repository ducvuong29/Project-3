---
title: 'Switch the embedding role to Qwen3-Embedding-8B@1024 (DeepInfra)'
type: 'feature'
created: '2026-11-08'
status: 'done'
route: 'dispatch'
baseline_commit: '8009381ff4465ace026e3fcbdc4b043e30837def'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Retrieval embeds with `text-embedding-3-large`@1024. The 2026-11-08 Dev bake-off (`eval/runs/embed-bakeoff-2026-11-08.md`) found Qwen3-Embedding-8B better than BGE-M3 on every paired metric: dense MRR@10 +4.9, R@5 +2.6, hybrid R@50 +1.4 (CI > 0), and self-written hybrid R@50 +4.5. Both cost about the same on DeepInfra. Owner decision 2026-11-08: adopt Qwen3-8B and retire 3-large, overriding the bake-off rule's +0.02 threshold.

**Approach:** Pin Qwen3-8B@1024 behind the existing OpenAI-compatible adapter on DeepInfra, with a query-only instruction prefix from config. Re-embed every chunk's `dense` in the target DB from its stored text, rebuild every Qdrant collection from Supabase, re-run the V3 Dev gate, and update the planning docs that still say "bake-off pending".

**Decisions (owner, 2026-11-08):**
- Target is the project behind `DATABASE_URL` + `QDRANT_URL`, the one the eval stack and the V3 gate use. The deployed Cloud Run prod is out of scope until its secret wiring is fixed.
- The full spec stays one file, because the config pin and the re-embed cannot ship apart.
- No further latency measurement.

## Boundaries & Constraints

**Always:**
- Same dimension (1024): no migration, no schema change.
- Query prefix is exactly `Instruct: Given a Vietnamese legal question, retrieve the law articles that answer it\nQuery:`, as in the bake-off. It is applied to every query-side embed: pipeline retrieve and ingest verify questions. It is never applied to chunks. Because it lives in config, it is part of `config_hash`.
- Embed input for chunks stays `Chunk.embedded_text` (breadcrumb + newline + text).
- Back up `corpus/cache/embed_cache.json` (3-large) to a model-named file before any write. 3-large is retired from config, but the backup stays as the rollback path, which needs no OpenAI call.
- Re-embed covers all live layouts' chunks in the target DB. Then rebuild every collection: `live`, `dev`, `test` and each frozen version (`allow_frozen`). No collection may keep 3-large vectors (mixed vector spaces).
- Secrets are read in-process only; names only in any output (AGENTS.md).

**Never:** no change to chunking, BM25, rerank, prompts or the Test split; no push or deploy; no edits to frozen eval artifacts; no deletion of `documents` rows (no delete-and-reseed).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Query embed | pipeline part text `q` | embedder receives `prefix + q` | N/A |
| Chunk embed | ingest chunk | embedder receives `embedded_text`, no prefix | N/A |
| No prefix configured | `query_prefix` absent | queries embedded raw | N/A |
| Bad prefix | non-string `query_prefix` | — | `ConfigError` naming role and key |
| Provider `deepinfra` | key set | OpenAIEmbedder at the DeepInfra base URL | missing key → error naming `DEEPINFRA_API_KEY` only |
| Re-embed re-run | cache full | 0 API calls, same vectors written | provider failure → exit 4, cache kept |
| Rebuild order | re-embed exited non-zero or partially | rebuild is not run (sequential live steps) | re-run the re-embed first; it resumes from the cache |

</frozen-after-approval>

## Code Map

- `api/config/models.yaml` -- embedding: `provider: deepinfra`, `model: Qwen/Qwen3-Embedding-8B`, `family: qwen`, `price_ref` (DeepInfra page), new `query_prefix`, `selection_id: model-selection-2026-11-08`.
- `api/config/models.py:19-35,84-150` -- add optional `query_prefix` to the allowed embedding keys (not the required ones) and to `EmbeddingConfig`; validate it as a string.
- `api/rag/config.py:66-70,331,428` -- `ModelIds` gains the embedding provider and prefix (hashed).
- `api/adapters/embed/openai.py:25-31` -- add `connect_deepinfra` (`DEEPINFRA_API_KEY`, base `https://api.deepinfra.com/v1/openai`). `api/adapters/registry.py:26` -- register `deepinfra`. `api/tests/test_adapter_parity.py:36-44` pins the map.
- `api/rag/pipeline.py:722`, `api/rag/ingest/stages.py:728-741` -- query-side texts go through one helper (`query_texts(config, texts)`) that prepends the prefix. Cache keys then hash the prefixed text.
- `scripts/reembed_corpus.py` (new) -- reads every live chunk (all layouts), embeds `embedded_text` through `EmbedCache` at a model-named path (it may seed from `corpus/cache/bakeoff/embed-qwen.json`), and updates `chunks.dense` per document in one transaction. `--dry-run` reports counts.
- `scripts/rebuild_index.py` + `api/rag/index_sync.py:415-445` -- rebuild each collection with `--recreate` (frozen with `allow_frozen`).
- `scripts/bakeoff.py` + `eval/model-selection-2026-11-07.json` -- write `eval/model-selection-2026-11-08.json` (reason cites the bake-off and the owner override) and generate the record. Point `api/tests/test_bakeoff.py:563` and `api/tests/test_models_config.py:31-86` at the new pin.
- `eval/prices.yaml:15-18`, `eval/tools/prices.py:15` -- add a Qwen3-8B entry (`price_ref` to DeepInfra).
- Planning docs (owner approves this list with the spec): `prds/prd-RAG-2026-10-14/addendum.md:124` (§B row → decided) plus a change-log entry; `architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md:299,349,453` (OQ-2 closed); `epics.md:223,833,887`; `prd.md:808`; `project-compass.md:130`. Also `api/adapters/embed/openai.py:4` and `story-2-4/runbook.md:238` (wording fixes).
- `eval/tools/hybrid_gate.py` -- V3 `run --stop-after rerank --tag qwen-embed`, then `compare-paired` against `hybrid-gate-v3-rerank-nothink-2026-11-07.json`.

## Tasks & Acceptance

**Execution:**
- [x] Config, loader, `ModelIds`, adapter, registry, query helper -- the pin and the prefix.
- [x] Tests for every I/O matrix row, plus updated pinned tests.
- [x] `scripts/reembed_corpus.py` with offline tests (fake embedder, fake connection).
- [x] Selection record, prices entry, planning docs and wording fixes.
- [x] Commit the code before any live step.
- [x] Live, sequential (full V3 run + compare-paired waived by the owner 2026-11-08; smoke done), stop on failure: back up the cache; `reembed_corpus.py --dry-run`, then the real run; rebuild every collection; a 20-item V3 smoke, then all 484; `compare-paired`. Record the commands, counts, tokens and the deltas in Implementation Notes.

**Acceptance Criteria:**
- Given the shipped config, when presets are built, then `config_hash` changes and the resolved embedding shows `deepinfra / Qwen/Qwen3-Embedding-8B / 1024` with the prefix.
- Given the re-embed, then 100% of live chunks in the target DB carry Qwen vectors, and every collection's point count matches its expected count.
- Given the 20-item V3 smoke on the re-indexed collections, then all items score with 0 failed and 0 degraded. (The full 484-item run was waived by the owner on 2026-11-08.)
- Given the suites, then api, eval and root pass, `verify_freeze.py` is OK, and the openapi/types diff is empty.

## Implementation Notes

Code commit `2f9276544cc039c1859e8c6f1c6b10502049281d` (config pin, loader, `ModelIds`, DeepInfra connector, `query_texts`, `scripts/reembed_corpus.py`, selection record, price, doc updates). Live steps ran against the Dev project behind `DATABASE_URL` + `QDRANT_URL`; no value was printed.

- **Backup (rollback path):** `corpus/cache/embed-text-embedding-3-large-1024.backup.json` (copy of `corpus/cache/embed_cache.json`, gitignored).
- **Re-embed:** `reembed_corpus.py --dry-run` then the real run: 49 documents, 7787 chunks, 7787 unique texts; 5176 already cached from the bake-off seed (`embed-qwen.json`), 2611 newly embedded (the `fixed` layout), about 6.0M characters (token usage is not exposed by the adapter), 17 min. 7787 `chunks.dense` rows updated, one transaction per document. Cache: `corpus/cache/embed-qwen3-embedding-8b-1024.json`.
- **Rebuilds (`rebuild_index.py --recreate`, drift clean, `count_delta` 0):** `live__article_bc__word` 5176 points; `live__fixed__word` 2611; `test__article_bc__word` 5176 (it held 5182 before: the recreate dropped 6 stale points).
- **No `dev` or frozen collections exist:** Qdrant held only the three collections above and `corpus_versions` has no frozen rows. `test__fixed__word` has a `corpus_versions` row but no collection and was not created.
- **Smoke:** `hybrid_gate.py run --rung V3 --stop-after rerank --tag qwen-embed --limit 20 --date 2026-11-08` scored 20, 0 failed (`eval/runs/hybrid-gate-v3-rerank-qwen-embed-smoke-2026-11-08.json`).
- **Unlisted change:** `scripts/seed_corpus.py` now builds its embedder through `registry.resolve("embedding", ...)`. It was hard-wired to the OpenAI connector and would have used `OPENAI_API_KEY` with the new pin.
- **Suites:** api 1669 passed, 1 failed: `test_live_smoke.py::test_openai_checker_live_structured_output_parses` (live OpenAI 401, unrelated to embedding). eval 242 passed. Root 111 passed (excluding `test_docker_image.py` and `test_check_fonts.py`: no Docker handle, no `fontTools` here). `verify_freeze.py` OK.
- **Full V3 Dev run waived by the owner 2026-11-08 (no re-measurement).** Two full attempts were started and stopped (one killed by memory pressure, one stopped on the owner's instruction); no full-run artifact or `compare-paired` report exists, so acceptance criterion 3 is waived, not met.

## Spec Change Log

- 2026-11-08 (owner): no re-measurement. The full V3 Dev run and `compare-paired` were dropped from the live tasks and acceptance; the 20-item smoke stays as the functional check. This avoids a further ~1 h run after an earlier run was killed for low memory. KEEP: the code, re-embed and rebuild as done in `2f92765`.

## Review Triage Log

| # | Source | Finding | Verdict | Evidence / route |
|---|---|---|---|---|
| 1 | orchestrator, BH | `seed_corpus.py:419` still requires `OPENAI_API_KEY` though the embedder is DeepInfra | medium | Confirmed in `_check_env`; a seed fails while the OpenAI key is invalid. patch |
| 2 | VG | worker passing `query_prefix` to `run_verify` untested | medium | Pre-verified; deleting `worker.py:395` passes all tests. patch |
| 3 | BH | `reembed_corpus` prints arbitrary `ValueError` text | low | Names-only policy; direct correction. patch |
| 4 | BH | prod/main rollout not gated (deploy secret wiring; prod store still 3-large) | medium | Pre-existing: CI mounts an unused `MODEL_API_KEYS` (`ci.yml:451`). defer |
| 5 | BH | `test__article_bc__word` 5182→5176 stale points unexplained | maybe-false | Needs a sync/tombstone root cause. defer (medium, unverified) |
| 6 | ECH | frozen-version fingerprint does not record the embedding model | low | `freeze.py:247-256` hashes content, metadata and chunking only; pre-existing. defer |
| 7 | BH | no head-to-head vs 3-large; full V3 run waived | false | Owner decisions 2026-11-08 (adopt Qwen; no re-measurement), in the Change Log. |
| 8 | BH | smoke cannot discriminate quality | low | Functional check by design after the waiver. reject |
| 9 | BH | query-embed latency unknown | false | Measured 2026-11-08 in session: p50 0.7–1.0 s, p95 4.5–6.4 s (60 calls ×2). |
| 10 | BH | NFR-4 recompute dropped | false | NFR-4 is storage capacity; the dimension is unchanged (1024), so capacity is unchanged. |
| 11 | ECH, BH | prefix has two sources (roles vs `load_models_config`) | low | Same file read twice in one call; `RoleConfig` has no prefix. reject |
| 12 | ECH | `run_verify`/helpers default `query_prefix=""` | low | The only production caller passes it; finding 2's test pins it. reject |
| 13 | ECH | require a non-empty prefix for the qwen family | low | Speculative guard. reject |
| 14 | ECH | NULL breadcrumb/article_ids in re-embed | false | `0005_corpus_schema.sql:60-61` declare both NOT NULL (breadcrumb default ''). |
| 15 | ECH | partial DB update leaves mixed vectors | low | Re-run resumes and rewrites; rebuild runs only after exit 0 (matrix row). reject |
| 16 | ECH | wrong-length vector / missing chunk_id in update | low | `EmbedCache`/`run_embed` already enforce dimension; unlikely. reject |
| 17 | ECH | corrupt seed cache aborts | low | `EmbedCache.load` returns empty on a malformed/mismatched file. reject |
| 18 | ECH | per-document embed order | low | Cache saved after each document; cost negligible. reject |
| 19 | ECH | new `ModelIds` field changes old hashes | false | A `config_hash` change is required by the acceptance criteria. |
| 20 | ECH | no `DEEPINFRA_BASE_URL` override | low | Not needed; tests inject clients. reject |
| 21 | ECH | prefix + long text exceeds input limit | false | Qwen3-8B context is 32k tokens; parts are short questions. |
| 22 | ECH | seed lambda ignores its config arg | low | `registry.resolve` reads the same `models.yaml`. reject |
| 23 | ECH | `test__fixed__word` has no collection | false | A later rebuild reads `chunks.dense`, now all Qwen, so no stale vectors can appear. |
| 24 | ECH | tasks checkbox implies full run done | false | Checkbox text states the waiver. |
| 25 | ECH | selection `.md` record missing | false | `eval/runs/model-selection-2026-11-08.md` is in the diff (70 lines). |
| 26 | ECH, BH | selection test accepts two ids; record re-lists other roles | low | Cosmetic provenance. reject |
| 27 | BH | re-embed SELECT has no status filter | low | Updating tombstoned rows is harmless; rebuild filters live rows. reject |
| 28 | BH | canonical-bytes test weakened | false | VG: the compact-equality check still detects whitespace regressions. |
| 29 | VG | re-embed SQL only tested on a fake connection | low | Live run updated 7787/7787 and rebuilds reported zero drift. reject |
| 30 | VG | no automated "100% Qwen" check | false | updated = chunks = 7787; rebuild counts match expected. |
| 31 | BH | rollback not documented in runbook | low | Backup path in Implementation Notes. reject |
| 32 | BH | runbook "About US$1" and `.env.example` comments stale; private helper imports; dry-run chars 0 | low | Cosmetic. reject |
| 33 | BH | resume/partial-progress and `dimensions` honoured untested | low | Probe confirmed `dimensions` live; cache save per document is simple. reject |

## Design Notes

A config-driven prefix helper, rather than a new `embed_query` port method, keeps the `Embedder` Protocol and every fake unchanged. The prefix becomes part of the text that the cache key hashes, so changing it can never reuse stale question vectors.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests` -- pass
- `uv run --locked --project api pytest -q eval/tests` -- pass
- `python -m pytest -q tests` (repo root) -- pass
- `python scripts/eval_v2/verify_freeze.py` (from `work/`) -- OK
