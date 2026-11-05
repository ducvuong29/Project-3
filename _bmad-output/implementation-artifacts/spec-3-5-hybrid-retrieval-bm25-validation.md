---
title: 'Story 3.5 — Hybrid Retrieval & BM25 Validation'
type: 'feature'
created: '2026-11-03'
status: 'done'
baseline_commit: 'b82a67a43ed203f03800b7d4375f9fc911b76619'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** V3 retrieves dense-only: the pipeline always sends `sparse_vec=None, fusion="none"` (`pipeline.py:728`), although ingest already writes client-side BM25 weights into `sparse_bm25` (IDF modifier) and the Qdrant adapter already builds a two-leg `prefetch` + `RrfQuery`. There is no evidence yet that Qdrant's BM25 ranking matches `bm25s`, and no V3-vs-V0 retrieval record.

**Approach:** Build the query-side sparse vector (same `tokenize()` as ingest, read-only vocab lookup, unique ids at weight 1) and send one hybrid Query API call when the config asks for it; add `scripts/validate_bm25.py` (read-only rank-agreement check against `bm25s` 0.3.13, `method="lucene"`) and a Dev retrieval-gate tool that records V3 and V0 side by side.

## Boundaries & Constraints

**Always:**
- Spine AD-8 binds. Query vector = `rag.ingest.sparse.query_vector(ids)` over the unique term ids of `rag.text.tokenize(part.text, config.tokenizer)`; the client never multiplies IDF. Document weights stay as ingest writes them (`bm25_weight`, existing tests); this story adds no second weight formula.
- Legs come from `RungConfig` fields only, never the rung name: dense leg iff `config.dense`; sparse leg iff `config.sparse == "bm25"` and at least one query term is in vocab; `fusion="rrf"` with `rrf_k=config.rrf_k` iff both legs exist, else `"none"`. `filter=build_filter(...)` (3.4) applies to both legs (the adapter already does this).
- Vocab lookup at query time is SELECT-only (same `_SELECT` as `rag/ingest/vocab.py`); it never inserts. OOV terms are dropped silently. All-OOV with a dense leg → dense-only, no error, no extra frame.
- One batched vocab lookup per request (all Parts' terms together). Its elapsed time plus tokenization is recorded in `timings_ms.tokenize`. A lookup exception → existing `internal` terminal with `failed_stage="retrieve"`.
- `validate_bm25.py` makes 0 index or DB mutations: it only calls `count`, `search` and SELECT queries. Same tokens on both sides: the bm25s corpus is the `chunk_terms` counts of the collection's chunks expanded to term-id lists; the query is the same unique id set the pipeline would send; same `k1`/`b` read from `corpus_versions`; stopwords/stemming off; top-10; no domain/date filter (the mandatory `lifecycle=ready` stays, so the script refuses to run unless `count(collection) == count(collection, ready)` and equals the number of chunk rows it loaded).
- The gate's V3 and V0 runs go through `POST /v1/ask` with `stop_after=retrieve`, `debug=true`, `stage_cache=false`, scope `all`, scored by the existing article-mode `retrieval_metrics` (k=5). Paired deltas are descriptive only (mean ΔRecall@5, ΔMRR, win/loss/tie counts); no significance test, no SM-4 gate.
- The gate report states that V3 bundles article_bc chunking, breadcrumb, BM25 sparse leg, RRF, word segmentation and the date window; no gain is attributed to any single component; segmentation is not isolated (`V2_syl` removed 2026-10-30); rerank is not measured at `stop_after=retrieve`.
- Tests use `FakeSearchIndex` (Qdrant local mode), in-memory fakes and the real `bm25s`; no network or paid call.

**Never:**
- No rerank, refusal gate or `status.compute` (3.6). No `k1`/`b` or `rrf_k` tuning (Epic 4; defaults 1.2/0.75/60 are recorded). No stage cache. No `pipeline_log` write (3.9).
- No change to ingest tokenize/weights, `rebuild_index.py` flags, `contracts.py` (so `openapi.json`/`api-types.ts` stay unchanged), DB migrations, frozen eval artifacts, planning docs or `manifest.csv`.
- No new tokenizer flag; no `syllable` collection is built.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error handling |
|---|---|---|---|
| V3 hybrid | V3, terms in vocab | one `search` per Part on `live__article_bc__word`: dense + sparse, `fusion="rrf"`, `rrf_k=60` | — |
| Query vector | part tokens `[a, b, a]`, ids a=7, b=3 | `SparseVector((3, 7), (1.0, 1.0))` | — |
| Partial OOV | one term unknown | sparse leg holds only known ids | — |
| All OOV | no term in vocab | dense-only (`sparse_vec=None`, `fusion="none"`), stream ends normally | no `error` frame |
| V0 | `sparse="off"` | `sparse_vec=None`, `fusion="none"`; vocab lookup never called | — |
| Vocab failure | lookup raises | `error{code:"internal", retryable:true}`, 0 claims | `failed_stage="retrieve"` |
| `rrf_k` | `rrf_k: 0` in rungs.yaml | `ConfigError` at load | — |
| Validate, agreeing | Qdrant and bm25s same top-10 | per-query agreement 1.0, no diff row | — |
| Validate, diverging | one position differs | agreement < 1.0 + one diff row (both id lists and scores) | — |
| Validate, all-OOV query | no known term | counted in `n_skipped_oov`, excluded from the mean | — |
| Validate, staging points | `count(all) != count(ready)` or != loaded rows | exit 2 before any search | no write |

**Decisions (owner, 2026-11-03):**
- **Two phases, one story.** Phase A = code, tests, generated `bm25-queries.json` fixture and the runbook (no network, no paid call). Phase B = the owner-run live runbook, as in 3.3c: `validate_bm25.py validate`, gate `run --rung V3`, gate `run --rung V0`, `compare`, with owner pauses before the paid runs. The story is `done` only when `eval/runs/bm25-validate-<date>.json` and `hybrid-gate-<date>.{json,md}` are committed; Phase A alone ends at `review`.
- **V0 is re-run** through `hybrid_gate.py` in the same Phase B session as V3 (paired per-query deltas; ~470k extra DeepSeek split tokens). `live__fixed__word` must still exist, so Phase B runs before the week-4 runbook's "drop fixed" step; the drop happens only after both 3.3c and 3.5 runs are done.
- **Registered criterion (strict):** per query = share of positions 1–10 holding the same chunk id in Qdrant and bm25s; overall = mean over scored queries; pass iff overall ≥ 0.95. Diff rows flag positions whose bm25s scores tie within 1e-6 relative, but ties still count as disagreement. The criterion text is written into the artifact verbatim.
- Spec size (~3,300 tokens) accepted; no split.

**Decisions (owner, 2026-11-04, renegotiated in Phase B):**
- **V0 stays re-run (2026-11-03 decision kept).** Reusing the 3.3c artifact was considered and rejected: `dev527-v0-2026-11-03.json` stores no per-query rankings, so paired deltas cannot be computed from it.
- **Rebuild `live__article_bc__word` before validation.** Live validation 1 (agreement 0.414) showed stored sparse weights were built with avgdl ≈ 122.19 while `corpus_versions.avgdl` = 211.86; the collection was rebuilt from Supabase (`rebuild_index.py`, no embedding calls). The first failing artifact is kept as `eval/runs/bm25-validate-2026-11-04-pre-rebuild.json` (diagnostic record).
- **Phase B blocked on the IDF-staleness fix.** After the rebuild, agreement was 0.922: Qdrant's IDF statistics count stale point versions (implied N ≈ 5744 vs 5176 points, from single-term scores vs stored weights); rescoring with true N/n gives ≈ 0.998. The owner ordered a separate spec to fix this product bug first; Phase B resumes (re-validate, then V3 and V0 paid runs) only after that fix lands. The criterion (≥ 0.95) is not changed. The 0.922 artifact is kept as `eval/runs/bm25-validate-2026-11-04-stale-idf.json`; the post-fix re-run writes `bm25-validate-<date>.json`.

</frozen-after-approval>

## Code Map

- `api/rag/pipeline.py:722-735` -- retrieve loop builds `SearchQuery(sparse_vec=None, fusion="none")`; build legs per Always. `:77` `"tokenize"` timing key exists but is never set; set it. `PipelinePorts` `:125` gains a required `terms: TermLookup` (constructors: `app/deps/ask.py:87`, `tests/test_pipeline.py` ×6, `test_route_inventory.py`, `test_stream_contract.py`).
- `api/rag/query_terms.py` (new) -- `TermLookup` Protocol `lookup(tokenizer, terms) -> dict[str, int]`, `PostgresTermLookup(conn)` (SELECT only), `InMemoryTermLookup`, and `sparse_query(texts, tokenizer, lookup) -> list[SparseVector | None]` (one lookup for all texts; `None` when all OOV). Reuse `rag.ingest.sparse.query_vector`, `rag.text.tokenize`.
- `api/rag/ingest/vocab.py` -- `_SELECT` reused (import or move to a shared constant); `term_ids` unchanged.
- `api/rag/ingest/sparse.py` -- read only; already covers the weight formula, `avgdl=0`, OOV (tf=0) → 0.0, NaN/negative → `ValueError` (`tests/test_sparse.py`). Add only missing AC assertions there.
- `api/adapters/search_index/qdrant.py:180-220` -- hybrid `prefetch` + `RrfQuery(rrf=Rrf(k=rrf_k))` exists; read only. `:265` `count(collection, filter=None)` gives the total; `fake.py` is local mode.
- `api/rag/ports.py:187` `SearchQuery` -- validation already rejects hybrid without RRF; read only.
- `api/rag/config.py:98` `rrf_k: PositiveInt`, wrapped as `ConfigError` (`:271`); `tests/test_config_hash.py:113` covers hash. Add only the `rrf_k: 0` load test in `tests/test_rung_config.py`.
- `api/app/deps/ask.py:87` -- pass `PostgresTermLookup(conn)`.
- `eval/tools/week4_checkpoint.py:258` `_body` hardcodes `rung="V0"`; `:398` `run_retrieval` -- add a `rung` keyword (default `"V0"`, existing behavior and tests unchanged) and an opt-in per-query block; reuse `nearest_rank`, `_provenance`, `selection_order`'s round-robin idea.
- `eval/tools/hybrid_gate.py` (new) -- `run --rung {V0,V3} --date` (collection `live__fixed__word` / `live__article_bc__word`) and `compare --date` → `eval/runs/hybrid-gate-<date>.{json,md}`: Recall@5/MRR per rung, paired deltas, index size (`count(collection)` points and total sparse non-zeros from `chunk_terms`), query latency p50/p95 of `final.usage.timings_ms.qdrant` (nearest rank; includes the 3.4 existence check, stated).
- `scripts/validate_bm25.py` (new) -- `make-fixture` writes `eval/fixtures/bm25-queries.json` (exactly 100 Dev ids: all Dev items id-sorted, round-robin across `question_type`, first 100; source blob SHA recorded like `dev20.json`); `validate --collection live__article_bc__word --date` writes `eval/runs/bm25-validate-<date>.json` (per-query agreement, overall, pass flag, criterion text, `k1`/`b`/stored `avgdl` and recomputed `avgdl`, diff rows). Exit 0 pass, 1 below criterion (artifact still written), 2 precondition, 4 unavailable.
- `api/pyproject.toml` -- `bm25s==0.3.13` in a new `validation` dependency group (also in `dev` so tests run); `uv.lock` regenerated.

## Tasks & Acceptance

**Execution — Phase A (code, offline):**
- [x] `api/rag/query_terms.py` (new) -- lookup port, Postgres/in-memory impls, `sparse_query`.
- [x] `api/rag/pipeline.py`, `api/app/deps/ask.py` -- `terms` port, config-driven legs, `tokenize` timing, lookup-failure terminal.
- [x] `api/pyproject.toml`, `uv.lock` -- `bm25s` group.
- [x] `scripts/validate_bm25.py` (new) + `eval/fixtures/bm25-queries.json` (generated) -- fixture + read-only validation.
- [x] `eval/tools/week4_checkpoint.py`, `eval/tools/hybrid_gate.py` (new) -- rung parameter, gate runs, compare report.
- [x] `eval/README.md` -- "Hybrid gate & BM25 validation runbook" section (preconditions, commands, exit codes, owner pauses).
- [x] Tests: `api/tests/test_query_terms.py`, `test_validate_bm25.py` (new), `test_pipeline.py`, `test_rung_config.py`, `test_sparse.py`; `eval/tests/test_hybrid_gate.py` (new), `test_week4_checkpoint.py` -- every matrix row and AC.

**Execution — Phase B (owner-run runbook; pause before each paid/live step):**
- [x] Preconditions as in the week-4 runbook (`.env` exported, local backend `APP_ENV=prod`, `live__article_bc__word` and `live__fixed__word` present) -- record collection point counts.
- [x] `scripts/validate_bm25.py validate --collection live__article_bc__word --date $DATE` -- exit 0/1 both write the artifact; record the exit code.
- [x] `eval/tools/hybrid_gate.py run --rung V3` then `run --rung V0` (paid split pass each) -- `GIT_COMMIT` set so provenance is not `unknown`.
- [x] `eval/tools/hybrid_gate.py compare --date $DATE` -- commit the three artifacts; only then the week-4 "drop fixed" step may run.

**Acceptance Criteria:**
- Given V0 and V3 over a `FakeSearchIndex` holding both collections, when each runs, then every V3 `search` names `live__article_bc__word` and every V0 `search` names `live__fixed__word`.
- Given a V3 run against the local-mode Qdrant client, when the adapter is spied, then each Part issues exactly one `query_points` call with two `prefetch` legs (`dense`, `sparse_bm25`) and `RrfQuery(k=60)`.
- Given the 100-id fixture, when loaded, then it holds exactly 100 distinct ids, all with `split == "dev"` in `dev.json`.
- Given a toy corpus of ≥20 chunks indexed through `run_index`'s weight path into local Qdrant, when `validate_bm25.py validate` runs, then agreement is reported per query and overall, and the index/DB spies record zero upsert/delete/insert/update calls.
- Given an injected divergence, when the report is written, then `bm25-validate-<date>.json` has one diff row per diverging query.
- Given two canned gate artifacts, when `hybrid_gate.py compare` runs, then the JSON/MD holds both rungs' Recall@5/MRR/index size/latency, the paired deltas over the shared item ids, and the bundle disclaimer text.
- Given `run_retrieval` called without `rung`, when run, then the body still sends `rung="V0"` (week-4 tests unchanged).
- Given the api, eval and root suites, when run, then they pass and `openapi.json`/`api-types.ts` are unchanged.
- (Phase B) Given the live runbook finished, when `eval/runs/` is inspected, then `bm25-validate-<date>.json` (100 fixture ids, overall agreement, pass flag, criterion text) and `hybrid-gate-<date>.{json,md}` (V3 and V0 with a real `git_commit`, same `<date>`) exist and are committed.

## Implementation Notes

- Phase A implemented 2026-11-04: SELECT-only batched query term lookup; config-driven dense/BM25/RRF legs; OOV fallback and retrieval failure terminal; read-only bm25s validator and generated 100-Dev-id fixture; paired V3/V0 gate and owner-paused runbook.
- Final verification after review fixes: API/eval 1713 passed, 373 skipped (database/external prerequisites), 2 expected local-fixture warnings; root 127 passed. Frozen-data verifier passed; OpenAPI/generated TypeScript unchanged; diff whitespace check clean.
- Orchestrator matrix audit: 22 selected tests passed. Query vector/partial OOV: test_unique_sorted_ids_partial_and_all_oov_use_one_lookup; V0/V3/one hybrid call: test_hybrid_config_uses_one_query_api_call_per_part_on_its_collection; all OOV: test_all_oov_falls_back_to_dense_without_an_error_or_extra_frame; vocab error: test_sparse_lookup_failure_is_internal_retrieve_before_any_search; rrf_k=0: test_load_rejects_an_inconsistent_preset; validator agreement/divergence/OOV/staging: test_local_qdrant_agrees_with_real_bm25s_and_validation_never_writes, test_divergence_writes_one_diff_row_with_ids_scores_and_tie_flags, test_all_oov_is_excluded_and_cannot_pass, test_point_row_mismatch_refuses_before_any_search. Exact 0.95 and tied ranks also passed.
- Phase B is pending under the approved two-phase decision. No live validation or paid V3/V0 runs were executed. The story cannot be marked done until the owner-paused runbook produces and commits the required live artifacts.
- Review patches completed: fallback merge scores now use the same RRF contribution units while V0/raw search behavior stays unchanged; gate rejects within-run provenance drift and cross-rung commit/corpus-date mismatches. Distinct per-Part sparse evidence and varied-length/multi-term BM25 regressions added. Targeted 111 tests passed; deliberately reusing the first sparse vector and forcing b=0 each failed the new regressions as expected.

- Phase B live log 2026-11-04/05 (V3 owner-approved 2026-11-04; V0 + compare owner-approved 2026-11-05):
  - BM25 validation at ce8205f: exit 0, agreement 1.0 (`eval/runs/bm25-validate-2026-11-04.json`), after Story 3.5a.
  - V3 run 1 at d4e3c4d: exit 0 but 346/484 failed (1 `generation_failed`, then 345 `http 500: internal` = "ask pipeline is not configured", cause not logged); 138 alqac items scored (~100k DeepSeek tokens). Not reproducible offline (200 pooler connects, 400 service builds OK); likely a transient outage. Artifact kept outside the repo; not usable. Fix 75e552d: the cause is now logged and `hybrid_gate run` aborts after 10 consecutive failures (exit 4).
  - V3 run 2 at 75e552d: no failures in the backend log (~333 requests, all 200) but the orchestrator launched it under a 30-minute background-task limit, which killed it before the artifact was written. No artifact, no exit code; tokens for ~333 items spent. Next run must use a background timeout of at least 2 h and a fresh JWT (~1 h lifetime), and the run took ~5.4 s/item (vs ~2.2 s in run 1), so watch the JWT expiry.
  - V3 run 3 at 4f64773 (resume support): exit 0, 484 scored, 0 failed; Recall@5 0.8783, MRR 0.8189; Qdrant p50/p95 929/1484 ms; 508,854 split tokens (`eval/runs/hybrid-gate-v3-2026-11-04.json`, 449bd53).
  - V0 re-run 2026-11-05 with backend `GIT_COMMIT=4f64773` (HEAD 449bd53 differs only by the V3 artifact, so `compare`'s commit check pairs the rungs), `--date 2026-11-04`: one sitting (21:36–22:25), fresh JWT, exit 0, 484 scored, 0 failed, not aborted; Recall@5 0.7529, MRR 0.5268; Qdrant p50/p95 776/1248 ms; 499,610 split tokens (`eval/runs/hybrid-gate-v0-2026-11-04.json`).
  - `compare --date 2026-11-04`: 484 paired ids, none unpaired; V3−V0 mean ΔRecall@5 +0.1253 (90 win / 24 loss / 370 tie), ΔMRR +0.2921 (244 / 44 / 196); points 5176 vs 2611, sparse non-zeros 464,923 vs 387,215. Descriptive only (`eval/runs/hybrid-gate-2026-11-04.{json,md}`). Phase B complete; the week-4 "drop fixed" step is now unblocked (owner pause before it).

## Spec Change Log

## Review Triage Log

| Finding | Verdict | Evidence and route |
|---|---|---|
| Blind 1: mixed raw dense/RRF Part scores | medium | Pipeline unions by maximum raw score; a V3 all-OOV Part can dominate a hybrid Part solely through scale. Patch: express a single-leg fallback's merge score as its RRF contribution using configured k, preserving the required dense-only search call. |
| Blind 2: provenance changes within one paid run | medium | checked_call checks only rung while week4._provenance records the first metadata/final response. Patch: reject changes in available commit, config, corpus version or corpus date within a rung run. |
| Blind 3: different commits/corpus dates across paired runs | medium | compare checks valid commit shape but not equality; corpus dates are already available. Patch with direct equality checks before computing deltas. |
| Blind 4: registered defaults presented as actual settings | false | The JSON field is explicitly named registered_defaults and the Markdown calls them registered defaults. Neither claims these constants are observed backend configuration. Config hashes and the separate BM25 parameter artifact retain the experiment's recorded settings. |
| Blind 5: point/nonzero populations differ | low | Total Qdrant points measure retained index occupancy; DB sparse nonzeros describe ready undeleted chunk_terms. Live runbook requires a stable ready seed, and validator separately rejects staging/row-count mismatches. Reject additional population machinery for unsupported mutation during this measurement session. |
| Blind 6: validator artifact lacks additional provenance | low | Fixture source SHA is checked before execution and preserved in the committed fixture alongside the dated collection/parameters/query ids in the result. Extra standalone provenance would aid later reuse, but no incorrect result is demonstrated in this frozen, committed workflow; reject added artifact surface. |
| Blind 7: missing IDF configuration precheck | false | IDF is an ingest/collection invariant; validator is intentionally a rank-agreement check. A misconfigured IDF correctly produces a failed rank-agreement artifact for investigation rather than an invalid success. |
| Blind 8: allocation proportional to maximum term id | low | The allocation is real, but no large-gap corpus in this project's session was shown. Current generated vocabulary is bounded by corpus tooling; reject an additional reference-id mapping for a hypothetical outsize corpus. |
| Blind 9: constant-length/frequency validator toy corpus | medium | Equal dl makes b ineffective and the agreement query has one unique term. Verification reviewer independently demonstrated a b=0 mutation survives all validator tests. Patch: varied lengths/frequencies and a multi-term query with ranking sensitive to b. |
| Blind 10: empty shared sample produces descriptive report | false | compare records paired.n=0 and null mean deltas, not a pass or a significance verdict. Per-rung failures and unpaired ids remain visible; README explicitly requires inspecting failures even on exit 0. The stated misleading completed/pass result is not emitted. |
| Edge 1: paired provenance mismatch | medium | Same verified defect as Blind 3; group with that patch, preserving both outcomes. |
| Edge 2: large-gap vocabulary memory | low | Same bounded-session assessment as Blind 8; reject extra mapping complexity without an observed outsize corpus. |
| Edge 3: frozen collection compared with live rows | low | Generic name parser accepts frozen versions while DB rows are current; runbook and this experiment target live collections only. Reject a new branch for unrequested frozen-version validation; frozen snapshot validation would need its own corpus membership design. |
| Verification 1: per-Part sparse result wiring untested | medium | Pre-verified: replacing all pipeline sparse vectors with the first Part's vector still passed 81 existing pipeline/helper tests. Patch with distinct per-Part sparse evidence and a returned-hit assertion. |
| Verification 2: disabled length normalization survives tests | medium | Pre-verified: forcing bm25s b=0 still passed all 12 validator tests. Group with Blind 9 and add a normalization-sensitive offline ranking test. |

## Design Notes

Load `qdrant-search-quality` and `python-testing-patterns` first (AGENTS.md). Qdrant IDF = `ln(1 + (N − n + 0.5)/(n + 0.5))` over all points in the collection, which equals bm25s `lucene`; the `(k1+1)` factor in the stored weight is a constant scale and does not change order. bm25s sums once per query token, so pass the unique id list (Qdrant's query weights are unique ids at 1.0). `corpus_versions.avgdl` is never overwritten once positive (AD-8), so it can drift from the live chunk set; bm25s computes avgdl itself — the artifact records both so a mismatch is explained rather than hidden. Feed bm25s integer ids via its `Tokenized(ids, vocab)` input so no bm25s tokenizer runs.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests eval/tests` -- all pass
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- all pass
- `git diff --stat -- api/openapi.json web/lib/api-types.ts` -- empty
- `cd work && python scripts/eval_v2/verify_freeze.py` -- OK
