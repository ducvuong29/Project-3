---
title: 'Story 3.5a — Query-side BM25 IDF from Supabase statistics'
type: 'bugfix'
created: '2026-11-04'
status: 'done'
baseline_commit: 'bb080be1914ab204bc219faa4defffc6b6380c7e'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/spec-3-5-hybrid-retrieval-bm25-validation.md'
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Qdrant's `Modifier.IDF` computes N and df from segment-level indexed vectors that still include soft-deleted point versions, so every rebuild, re-upsert, replace or delete inflates IDF until a segment rebuild that Qdrant neither guarantees nor exposes (upstream qdrant#6735, open). Live evidence 2026-11-04: `live__article_bc__word` 5176 points, implied N ≈ 5744 from single-term scores vs stored weights (`indexed_vectors_count` counts dense + sparse vectors and is not evidence; corrected 2026-11-04), BM25 rank agreement 0.922 vs the registered 0.95; rescoring the same stored weights with true N/df gives ≈ 0.998. Production BM25 drifts the same way.

**Approach:** Move IDF to the query side: the collection's `sparse_bm25` is created with no modifier, and each unique query term id is sent with weight `ln(1 + (N − df + 0.5)/(df + 0.5))`, where N and df come from Supabase for the searched collection's ready chunks. Document weights (`bm25_weight`) and the BM25 formula are unchanged; only the statistics source moves from Qdrant's index to the source of truth.

## Boundaries & Constraints

**Always:**
- Population for N and df = exactly `validate_bm25.py`'s `CHUNKS_SQL` population: chunks of the collection's layout joined to `chunk_terms` of its tokenizer, `documents.status='ready' AND deleted_at IS NULL`; for a frozen version, restricted to its `corpus_version_docs` members. Staging and tombstoned chunks never count. Domain/date filters never change IDF (AD-9 unchanged).
- One stats round trip per request, batched with (or right after) the existing vocab lookup; its time stays inside `timings_ms.tokenize`. Failure → existing `internal` terminal, `failed_stage="retrieve"`. OOV handling unchanged.
- Query weights are the only place IDF is applied. Before the first sparse search on a collection in a process, the adapter verifies the collection's sparse modifier is none (cached per collection); a collection still on `Modifier.IDF` raises `CollectionConfigMismatch` → `internal` terminal, never a silent IDF² score.
- `ensure_collection` creates `sparse_bm25` with no modifier and `_check_config` expects none.
- `validate_bm25.py` sends the same weighted query vector the pipeline sends; the bm25s reference, the criterion text and the 0.95 threshold are unchanged.
- Regression proof runs against a real Qdrant server (local mode does not reproduce the bug): with `QDRANT_URL` set, re-upserting all points ×3 and deleting some leaves sparse scores equal to the manual BM25 over the live points within 1e-5 relative.

**Never:**
- No change to `bm25_weight`, `k1`/`b`/`avgdl` handling, tokenizer, `rrf_k`, fusion, dense leg, rerank, `contracts.py`/`openapi.json`/`api-types.ts`, frozen eval artifacts or `manifest.csv`.
- No reliance on optimizer thresholds, vacuum timing or collection status as a correctness mechanism.
- No Phase B 3.5 paid runs in this story.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error handling |
|---|---|---|---|
| Weighted query | N=20, term a df=4, b df=1 | `SparseVector((a,b), (ln(1+16.5/4.5), ln(1+19.5/1.5)))`, ids sorted | — |
| Stale versions | real server, all points re-upserted ×3 | scores unchanged, equal manual BM25 | — |
| Deleted doc | its chunks deleted in DB + index | N and df exclude them on the next request | — |
| Staging doc | doc `processing`, points `staging` | not in N/df | — |
| df = N | term in every chunk | weight `ln(1 + 0.5/(N+0.5))` > 0 | — |
| Old collection | `sparse_bm25` still `Modifier.IDF` | `internal`, `failed_stage="retrieve"`, 0 claims | `CollectionConfigMismatch` logged |
| Stats failure | stats SELECT raises | `internal`, retryable | `failed_stage="retrieve"` |
| V0 | `sparse="off"` | no vocab or stats call | — |

**Decisions (owner, 2026-11-04):**
- **Query-side IDF approved; planning docs updated together.** AD-8 and its echoes change in the same story: `ARCHITECTURE-SPINE.md:112,390,444,447,479`, `epics.md:186,2357`, `prd-RAG-2026-10-14/addendum.md:20,88,96,165`, `prd.md:154,176`, `project-compass.md:210` — new rule: "`sparse_bm25` has no modifier; the client sends unique query term ids weighted by Lucene IDF computed from Supabase ready-chunk statistics of the searched collection; document weights are unchanged." Edit only the IDF statements; record the change reason (qdrant#6735 stale-version IDF, 2026-11-04 evidence) once in the spine.
- **df source = per-request SQL** over `chunk_terms.counts` jsonb keys filtered to the query's term ids, plus N for the same population, in one round trip. No migration, no index, no cache.
- **Recreate via `rebuild_index.py --recreate`**: drops then rebuilds the named collection from Supabase (no embedding calls), refuses unless `--version/--layout/--tokenizer` resolve to one collection; exit codes as the existing script. Owner runs it for both live collections.
- Spec size (~2,300 tokens) accepted; no split.
- **Frozen population amended (owner, 2026-11-04, review finding Edge 1):** for a frozen version, N and df count every `corpus_version_docs` member's chunks of the layout/tokenizer with no `status`/`deleted_at` filter — exactly the points the frozen collection serves as `lifecycle="ready"` (`index_sync.py:465`). Live/dev/test keep the ready-and-not-deleted population. This supersedes the frozen clause of the first Always bullet. Fixed as a patch (SQL + real-Postgres subset-freeze and tombstoned-member test), not a story revert.

</frozen-after-approval>

## Code Map

- `api/adapters/search_index/qdrant.py:121` -- `SparseVectorParams(modifier=Modifier.IDF)` → no modifier; `:158-178` `_check_config` expects none; add cached per-collection modifier check before sparse search; `:347` `update_collection` metadata only (unchanged).
- `api/rag/ports.py:108` `CollectionConfigMismatch`; `:241-289` `SearchIndex` port (add the check only if it must cross the port).
- `api/rag/query_terms.py:14-44` -- `TermLookup.lookup` returns ids only; add a stats call (N, df per id) for a collection scope; `sparse_query` builds IDF weights. `PostgresTermLookup` SQL stays SELECT-only.
- `api/rag/ingest/sparse.py:66-71` `query_vector` (weight 1.0) → weighted variant; `:5-6` comment states Qdrant applies IDF — update. `bm25_weight` untouched.
- `api/rag/pipeline.py:693-707` stats call inside the `tokenize` mark; `:745-752` `SearchQuery.sparse_vec`; `:489` `collection_exists`.
- `api/rag/index_sync.py:316-319` `_member_scope` (live vs frozen membership; live also counts tombstones — do NOT reuse that clause for N/df); `:405-473` rebuild.
- `scripts/validate_bm25.py:41-47` `CHUNKS_SQL` (population to mirror), `:127` `sparse_query` caller, `:182` note string.
- `scripts/rebuild_index.py` -- add `--recreate`; `scripts/drop_collection.py` stays fixed-only.
- `api/app/deps/ask.py:36` constructs the lookup.
- Tests: `api/tests/test_query_terms.py`, `test_pipeline.py`, `test_search_index.py:403,415-419` (pin IDF → pin none; add server-only stale-version regression), `test_index_sync.py:441`, `test_validate_bm25.py`, `test_sparse.py`. CI's `qdrant/qdrant:v1.19.2` service (`.github/workflows/ci.yml:32-34`) runs the server-only tests.

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/query_terms.py`, `api/rag/ingest/sparse.py` -- stats lookup and IDF-weighted query vector -- single source of query IDF.
- [x] `api/adapters/search_index/qdrant.py` (+ `ports.py` if needed) -- no modifier on create/check; cached pre-search modifier guard.
- [x] `api/rag/pipeline.py`, `api/app/deps/ask.py` -- wire stats into retrieve, failure terminal.
- [x] `scripts/validate_bm25.py` -- weighted Qdrant query; note text.
- [x] `scripts/rebuild_index.py` -- `--recreate` flag + tests.
- [x] Planning docs listed in Decisions -- IDF statements only, updated together.
- [x] Tests -- every matrix row; server-only stale-version regression in `test_search_index.py`.
- [x] Owner-run: recreate both live collections, rerun `validate_bm25.py validate --date <date>` (expect ≥ 0.95), then resume Story 3.5 Phase B.

**Acceptance Criteria:**
- Given a real Qdrant server and a toy corpus, when all points are re-upserted three times and two are deleted, then every top-10 score equals manual BM25 over the remaining points (1e-5 relative) and the order equals bm25s.
- Given an existing collection with `Modifier.IDF`, when a V3 request runs, then the stream ends with `internal` and no search is sent.
- Given V0, when it runs, then neither vocab nor stats lookup is called.
- Given the api, eval and root suites, when run, then they pass and `openapi.json`/`api-types.ts` are unchanged.

## Implementation Notes

- Implemented 2026-11-04 (238e0f0): query-side Lucene IDF from one Supabase stats round trip; no sparse modifier; cached pre-search modifier guard; `rebuild_index.py --recreate`; AD-8 echoes updated.
- Review patches (owner-approved, no revert): frozen N/df count every `corpus_version_docs` member (no status/deleted filter) with real-Postgres subset-freeze and tombstoned-member tests; spine condition 5 and addendum A2 reworded; evidence corrected (`indexed_vectors_count` counts dense + sparse vectors, so it is not stale-version evidence; implied N ≈ 5744 is).
- Verification (local Docker Qdrant 1.19.2 + Postgres 16, CI=true): api+eval 2104 passed, 2 skipped (live model smokes, keys unset); root 127 passed; openapi/api-types unchanged; verify_freeze and verify_split OK. Server stale-version regression ran and passed.
- Owner-run recreate 2026-11-04 (all exit 0, sync diff empty, modifier none): `live__article_bc__word` 5176, `live__fixed__word` 2611, `test__article_bc__word` 5182→5176 (6 orphan points without `chunks` rows dropped). No `dev__*` collections exist.
- Live re-validation 2026-11-04 at ce8205f: `validate_bm25.py validate --collection live__article_bc__word` exit 0, agreement 1.0 (100/100 scored, 0 diff rows), counts 5176/5176/5176; Qdrant/bm25s rank-1 score ratio exactly k1+1 = 2.2 on three spot-checked queries. Artifact `eval/runs/bm25-validate-2026-11-04.json`.

## Spec Change Log

## Review Triage Log

| Finding | Verdict | Evidence and route |
|---|---|---|
| Edge 1 / Blind 1: frozen N/df exclude tombstoned or replaced members | medium | `index_sync.py:465` marks every frozen member point `lifecycle="ready"` ("tombstones must not erase its member points"), but `_STATS_HEAD` filters `status='ready' AND deleted_at IS NULL` for frozen too, so a member deleted/replaced after the freeze leaves the searchable frozen collection yet drops out of N/df. Root cause is the frozen-block population sentence → intent_gap; owner asked. |
| VG 1 / Blind 2: frozen-members test cannot detect a dropped restriction | medium | Pre-verified gap: every ready doc in the world is a member, assertion `stats.n <= len(ready)` passes without `_STATS_MEMBERS`. Grouped with Edge 1 (same fix: subset-freeze + tombstoned-member test). |
| Blind 3a: existing cloud `test__`/`dev__` collections keep `Modifier.IDF` | medium | `api/integration_tests/test_index_sync_dev.py:59` runs `rebuild_index --version test` on the cloud dev cluster; `ensure_collection` now raises on the old modifier → CI `integration` job exits 2 after push. Operational fix: owner-run step recreates `test__*`/`dev__*` collections before pushing. |
| Blind 3b: old frozen snapshots restore with IDF | false | `corpus_versions.frozen_at` is null for every row (live 2026-11-04 SELECT); no frozen snapshot exists. Future restores of a pre-change snapshot are refused loudly by the guard, not mis-scored. |
| Blind 7: spine condition 5 still calls modifier-off "excluded"; addendum A2 sentence awkward | low | Direct text contradiction created by this diff (`ARCHITECTURE-SPINE.md:447`, `addendum.md:88`). Patch: reword both. |
| Edge 2: unknown version gives n=0 | low | Pipeline addresses live/dev/test only; non-live `corpus_version` is validated upstream (AD-10 409). Reject: guard for an unreachable path. |
| Edge 3 / Blind: df > n race raises | false | N and df come from one SQL statement (one MVCC snapshot); `count(*)` of the CTE bounds every df. |
| Edge 4 / Blind: n=0 yields ln2 weights | low | Requires vocab hits over an empty ready population; the collection would also be empty. Reject: extra branch for an unmet state. |
| Edge 5 / VG other: per-process modifier cache goes stale | low | Only our code creates collections and it never sets the modifier; no IDF snapshot exists. Reject. |
| Edge 6: collection without `sparse_bm25` passes the guard | low | All collections come from `ensure_collection`, which `_check_config` pins. Reject. |
| Edge 7/8 / Blind 4: `--recreate` downtime window | low | Owner decision 3a accepted drop-then-rebuild; owner-run, idempotent rerun recovers from Supabase. Reject alias/swap machinery. |
| Edge 9 / Blind: Protocol implementers without `stats` | false | All implementers updated; full suites pass (2103/127). |
| Edge 10 / Blind 6: server regression test may silently skip or be vacuous | false | Server-only tests fail (not skip) under `CI=true`; CI unit job sets `QDRANT_URL` (`ci.yml:49-52`). Vacuity under compaction is moot: the guarantee is that Qdrant no longer computes IDF. |
| Edge 11: jsonb key type mismatch | false | `test_query_term_statistics_count_only_ready_undeleted_chunks_of_the_layout` runs the SQL on real Postgres. |
| Blind 5: per-request stats latency unmeasured | false | Owner decision 2a (no cache/index); cost lands in `timings_ms.tokenize`, measured in 3.5 Phase B latency. |
| Blind 8: planning-doc edits lack approval | false | Owner decision 2026-11-04 recorded in the frozen block. |
| Blind 9: evidence not tied to run files | low | `bm25-validate-2026-11-04*.json` are committed with Story 3.5 Phase B. Reject here. |
| Blind 10: thread safety of `_sparse_checked` | false | Idempotent set add under the GIL; worst case one extra `get_collection`. |
| Blind 11: hardcoded `"prod"` app_env, magic `== 5`, recreate not in runbook | low | `"prod"` is the most permissive parse (`ports.py:60`), intended; others cosmetic. Reject. |

## Design Notes

Qdrant's IDF formula is `ln((N−df+0.5)/(df+0.5)+1)` — identical to bm25s `lucene`, so moving it to the query changes no ranking when stats are clean; with modifier none Qdrant's sparse score is the plain dot product Σ q_t·w_t. Putting IDF on the query (not the stored weight) keeps ingest independent of corpus-wide df: adding a document never forces re-weighting other points.

## Verification

Server-only tests run against the local Docker Qdrant/Postgres from `story-3-4-local-integration-2026-11-03.md` (start Docker Desktop, `docker start codex-rag-story34-postgres codex-rag-story34-qdrant`, `QDRANT_URL=http://127.0.0.1:56334`, `DATABASE_URL` as in that file) — never the cloud `QDRANT_URL`/`DATABASE_URL` from `.env`. If Docker cannot start, report the stale-version regression as not run. No live collection recreate in implementation; that is the owner-run task.

**Commands:**
- `uv run --locked --project api pytest -q api/tests eval/tests` -- all pass (server-only tests run when `QDRANT_URL` is set)
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- all pass
- `git diff --stat -- api/openapi.json web/lib/api-types.ts` -- empty
- `cd work && python scripts/eval_v2/verify_freeze.py` -- OK
