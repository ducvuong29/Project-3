---
title: 'Story 3.4 — Layout Selection, Question-Date Window & Domain Filter'
type: 'feature'
created: '2026-11-03'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '82ca03893d92547ee2d358f435b24a0098ef506e'
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The pipeline searches with an empty `SearchFilter()`: no date window, no domain condition, and a missing collection surfaces as a generic `internal` error. The question date is resolved inline (`ask.question_date or env.today` plus gate logic), so Story 3.9 has no single function to reuse.

**Approach:** Add one pure `resolve_question_date()` and one `build_filter(ctx)` that turns the rung config, question date and domain into a `SearchFilter`; the Qdrant adapter translates its new date-window field. The pipeline uses both, maps a missing collection to terminal `layout_unavailable`, and computes `effective_status_at` for every Document V0 cites.

## Boundaries & Constraints

**Always:**
- Spine AD-5/AD-12/AD-13/AD-18 bind. In force at D iff `effective_date <= D` and (`expiry_date` is null or `D <= expiry_date`); reuse `rag.effective.effective_status_at` and `today_ict`; never read `role`.
- Collection is `collection_name(env.index_version, config.layout, config.tokenizer)`: V0 → `live__fixed__word`, V3 → `live__article_bc__word`. No rung name is branched on; only `RungConfig` fields.
- `version_select=true` adds the date window; `false` (V0) adds no date predicate. B0 (`layout="none"`) never builds a filter. `lifecycle=ready` stays on every search.
- `domain=None` ("Tất cả") adds no domain condition; any other value adds `domain = value`.
- `resolve_question_date(requested, *, privileged, now=None)` lives in a new `api/rag/question_date.py` (not `effective.py`: `contracts.py:55` imports `effective`, so `QuestionDateSource` there would be a cycle). It is pure and returns the date plus `source`: privileged with a date → that date, `source=request`; otherwise `today_ict(now)`, `source=today`. The gate passes `privileged = privilege is not Privilege.none` (AD-12: admin or eval); `_ignored_fields` is unchanged. The gate calls it; nothing else resolves dates.
- The route reads the clock once (`now`) and passes it to both `resolve_ask` and `build_env`, so the question date and `env.today` cannot straddle ICT midnight. `resolve_ask`'s `now` is an optional keyword (default: current clock).
- Before any LLM split, a retrieval-enabled request checks `SearchIndex.collection_exists(collection)` once; B0 skips this check. Its elapsed time is included in `timings_ms.qdrant`. A missing collection ends the stream with `error{code:"layout_unavailable", retryable:false}` before any `claim`; zero claims, no generator call. Only a real "collection not found" maps to `CollectionNotFound`: server `UnexpectedResponse.status_code == 404`; in local mode a `ValueError` only when `collection_exists(name)` is false (other `ValueError`s propagate). The pipeline catches `CollectionNotFound` before its generic `except Exception`.
- Date conditions are nested in `must` like the lifecycle condition: `must=[lifecycle, DatetimeRange(effective_date, lte=D), Filter(should=[IsNull(expiry_date), DatetimeRange(expiry_date, gte=D)]), domain?]`. Payload dates and the `date` bound are both date-only ISO, read by Qdrant as UTC midnight, so the comparison is a pure calendar comparison.
- Unit coverage uses `FakeSearchIndex` (in-process local mode) and fakes. Owner-requested integration coverage additionally uses disposable localhost PostgreSQL/pgvector and Qdrant servers; no remote application service or paid model call.

**Never:**
- No `detect_version_signal`, `version_note`, `clarify` or xref stage (pre-cut #3/#4); `features.xref` stays unread.
- No sparse leg, RRF or rerank (3.5/3.6): V3 runs dense-only over `article_bc` until then.
- No `pipeline_log` table or write (3.9). No DB migration, no edit to frozen eval artifacts, planning docs or `manifest.csv`.
- No change to chunking or embedding code; breadcrumb ACs are met by tests over the existing `chunk.py`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error handling |
|---|---|---|---|
| V3 window | `version_select=true`, D=2025-06-01 | filter = ready AND eff<=D AND (exp null OR exp>=D); serialized `models.Filter` equals fixture | — |
| V0 | `version_select=false` | ready (+ domain) only, no date key | — |
| Out-of-window top dense | doc with highest cosine but `effective_date > D` | never in hits | — |
| Domain | `domain="dan_su"` | other-domain doc never in top-k | — |
| Missing collection | Qdrant 404 / local missing collection | terminal `layout_unavailable`, retryable false, 0 claims, generator not called | adapter raises typed `CollectionNotFound` |
| Other local `ValueError` | collection exists, bad query | propagates → existing `internal` terminal | not mapped |
| Resolver, privileged | eval/admin, `question_date=2024-03-15` | `2024-03-15` (serializes `YYYY-MM-DD`), `source=request` | — |
| Resolver, unprivileged | no privilege, `question_date=2024-03-15` | today ICT, `source=today` | — |
| Resolver, no date | any privilege, no `question_date` | today ICT, `source=today` | — |
| ICT midnight | `now` = 23:59:59 and 00:00:00 ICT | ICT calendar date of each | naive `now` → `ValueError` (existing) |
| Cited status | V0 claim citing doc X; one claim dropped | `cited_effective_status` holds only the surviving claims' cited docs | `effective_status_at` `ValueError` → doc skipped, stream continues |

**Decisions (owner, 2026-11-03):**
- Cited effective status is internal: `PipelineResult.cited_effective_status: dict[UUID, EffectiveStatus]` (doc_id → status at the question date) for every Document V0 cites; Story 3.9 writes it to `pipeline_log`. No `contracts.py` change, no `Citation` field.
- Spec size (~2,300 tokens, ~3,400 after the review fixes) accepted; no split.

</frozen-after-approval>

## Code Map

- `api/rag/pipeline.py:666-681` -- retrieve loop builds `SearchQuery(filter=SearchFilter())`; replace with `build_filter(...)`. `:442` `question_date=ask.question_date or env.today` → use the resolved `ask.question_date`. `:245` `_citation` stays pure; compute `cited_effective_status` after `_resolve_claims` over the surviving claims' citations, keyed by `doc_id`. `PipelineResult` `:138`. `AskInput.question_date` `:103` → `date` (non-null). Keep `PipelineEnv.today` (`test_stream_contract.py:886` asserts it); it now comes from the same `now`.
- `api/rag/ports.py:173` `SearchFilter` -- add `window_date: date | None = None`. `:236` `SearchIndex` -- document that `search` raises `CollectionNotFound` (new, beside `SearchIndexUnavailable`).
- `api/adapters/search_index/qdrant.py:75` `build_filter(flt)` -- add `DatetimeRange(lte=D)` on `effective_date` and `should=[IsNull(expiry_date), DatetimeRange(gte=D)]`; payload dates are ISO strings with DATETIME indexes (`:39`). `search` maps 404 → `CollectionNotFound`. `fake.py` -- local mode raises `ValueError` for a missing collection; map it there.
- `api/rag/question_date.py` (new) -- `resolve_question_date` + a small frozen result type; imports `rag.effective.today_ict` and `rag.contracts.QuestionDateSource`.
- `api/app/ask_gate.py:191-205` -- `resolve_ask` sets `question_date_source` inline; call `resolve_question_date` instead (gate gains an optional `now` keyword, so the 21 existing call sites keep working); `ResolvedAsk.question_date` becomes a non-null `date` (internal model, not in openapi). `api/app/routes/ask.py:97` calls `resolve_ask` and `:107` calls `today_ict()` separately; read `now` once.
- `api/rag/chunks.py` `HydratedChunk` + `_HYDRATE_SQL` -- append `d.expiry_date` as the last column (row[11]) so existing indexes do not shift; update every constructor (`chunks.py:79`, `tests/test_pipeline.py:173`, `tests/test_chunks.py:37`).
- `api/rag/messages_vi.py:72` `PIPELINE_VI` -- add `layout_unavailable`: "Cấu hình tra cứu này chưa sẵn sàng." (eval-facing; prod always has `article_bc`).
- `api/rag/contracts.py:153` `ErrorCode.layout_unavailable` exists; reuse.
- `api/rag/ingest/chunk.py:123` `embed_text` -- breadcrumb only for `article_bc`; `api/tests/test_chunk.py:365,393` already cover the layouts — add explicit `embed_text` assertions there.
- `api/rag/ingest/stages.py:97` `SEED_LAYOUTS` (2 pairs) and `scripts/rebuild_index.py --layout {fixed,article_bc} --tokenizer word` -- read only.
- Tests: `api/tests/test_pipeline.py` (`SimpleNamespace(question_date=None)` at `:224` → a date), `test_search_index.py:161` (existing filter test style), `test_ask_gate.py`, `test_stream_contract.py`.

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/question_date.py` (new) -- `resolve_question_date` -- single shared resolver.
- [x] `api/rag/ports.py`, `api/adapters/search_index/qdrant.py`, `fake.py` -- `window_date`, nested date conditions, `CollectionNotFound` (narrow mapping).
- [x] `api/rag/retrieval_filter.py` (new) -- `build_filter(config, question_date, domain) -> SearchFilter`.
- [x] `api/rag/chunks.py` -- `expiry_date` on `HydratedChunk` and `_HYDRATE_SQL`.
- [x] `api/rag/pipeline.py`, `api/rag/messages_vi.py` -- use the filter, `layout_unavailable` terminal, `PipelineResult.cited_effective_status`, `AskInput.question_date: date`.
- [x] `api/app/ask_gate.py`, `api/app/routes/ask.py` -- gate delegates to the resolver; one clock read in the route.
- [x] `api/tests/fixtures/date-window-boundary.json` (new, 12 rows) + `api/tests/fixtures/date-window-filter.json` (serialized V3 filter) -- see Design Notes.
- [x] `api/tests/test_question_date.py`, `test_retrieval_filter.py` (new), `test_search_index.py`, `test_pipeline.py`, `test_ask_gate.py`, `test_chunk.py`, `test_chunks.py` -- every matrix row and AC below.

**Acceptance Criteria:**
- Given V0 and V3 runs over a `FakeSearchIndex` holding both `live__fixed__word` and `live__article_bc__word`, when each runs, then each `search` call names only its own collection.
- Given the 12 boundary rows, when each row's D goes through `build_filter` + a real local-mode search and through `effective_status_at`, then both agree in/out on all 12.
- Given the V3 config with D=2025-06-01 and no domain, when `build_filter` → adapter `build_filter` runs, then `model_dump(mode="json")` equals `date-window-filter.json`; with the V0 config, no `effective_date`/`expiry_date` key appears.
- Given a `FakeSearchIndex` where the highest-cosine point is out of window (V3) or out of domain (`domain="dan_su"`), when the pipeline retrieves, then that point is in no `search` result and no debug chunk.
- Given the requested collection is absent, when V0 or V3 runs, then the last frame is `error{code:"layout_unavailable", retryable:false}`, no `claim` frame exists and the fake generator recorded zero calls.
- Given the matrix's three resolver rows and the two ICT-midnight clocks, when `resolve_question_date` runs, then each returns the stated date and `source`.
- Given `chunk.py` output for one fixture Article, when `embed_text` is read, then `article_bc` starts with its breadcrumb line and `fixed` equals its token window with no breadcrumb.
- Given `SEED_LAYOUTS` and `rebuild_index.py`'s parser, when a test inspects them, then `SEED_LAYOUTS == (("fixed","word"),("article_bc","word"))` and `--layout` accepts `fixed` and `article_bc` with `--tokenizer word`.
- Given V0 cites a Document, when the run ends, then `result().cited_effective_status[doc_id]` equals `effective_status_at(effective_date, expiry_date, question_date)`; B0 leaves it empty.
- Given the api, eval and root suites, when run, then they pass and `openapi.json`/`api-types.ts` are unchanged.

## Design Notes

Load `qdrant-search-quality` and `python-testing-patterns` first (AGENTS.md). `build_filter` lives in `rag/` (pure, no Qdrant import); the adapter's existing `build_filter(flt)` keeps translating `SearchFilter` → `models.Filter`, so the serialized-filter AC composes both. Missing collection uses one `collection_exists` request before any LLM split, so an absent layout spends no generator calls (owner renegotiation, 2026-11-03). This costs one extra index round trip per retrieval-enabled request, included in `timings_ms.qdrant`, and none for B0. The typed port error remains on the actual search so a race-dropped collection is still caught.

Boundary rows (doc A eff 2025-01-01 / exp 2025-12-31; B eff 2025-01-01 / exp null; C eff=exp 2025-06-01): A at 2024-12-31 out, 01-01 in, 01-02 in, 12-30 in, 12-31 in, 2026-01-01 out; B at 2024-12-31 out, 2025-01-01 in, 2099-12-31 in; C at 05-31 out, 06-01 in, 06-02 out.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests eval/tests` -- all pass
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- all pass
- `git diff --stat -- api/openapi.json web/lib/api-types.ts` -- empty
- `cd work && python scripts/eval_v2/verify_freeze.py` -- OK

**Local server verification (owner request, 2026-11-03):**
- Disposable Docker services: `codex-rag-story34-postgres` (`pgvector/pgvector:0.8.7-pg16`, bound to `127.0.0.1:55434`) and `codex-rag-story34-qdrant` (`qdrant/qdrant:v1.19.2`, bound to `127.0.0.1:56334`). The images match the CI service versions.
- Set process-local `DATABASE_URL=postgresql://app:p@127.0.0.1:55434/app`, `QDRANT_URL=http://127.0.0.1:56334`, `APP_ENV=test`, `CI=true`; clear `QDRANT_API_KEY`. The password is a disposable local test credential, matching CI. Do not load the application's remote `.env` into these tests.
- Focused: `uv run --locked --project api pytest -q -rs api/tests/test_search_index.py api/tests/test_chunks.py --junitxml=work/data/story-3-4-local-focused.xml`.
- Full API/eval: `uv run --locked --project api pytest -q -rs api/tests eval/tests --junitxml=work/data/story-3-4-local-full.xml`.
- Server-specific retrieval coverage exercises all 12 date boundaries and all four V0/V3 × all-domain/specific-domain combinations while retaining the lifecycle restriction. The existing PostgreSQL round trip checks non-null and null expiry-date hydration.

## Implementation Notes

- Owner-requested localhost verification completed after the initial review: full API/eval `2039 passed, 2 skipped` (580.67 s); focused Qdrant/SQL hydration suite `149 passed, 0 skipped`. Both remaining skips are optional paid-provider smoke tests (`DEEPSEEK_API_KEY`/`OPENAI_API_KEY` unset), not database/search integration. See [local integration evidence and rerun commands](story-3-4-local-integration-2026-11-03.md).
- Shared question-date resolver and config-based retrieval filter are wired through the gate, route and pipeline. Hydration includes expiry dates; only surviving citations populate internal effective statuses.
- Owner-approved readiness check runs before split/embedding for retrieval-enabled layouts. B0 skips it; a collection deleted after the check still maps to `layout_unavailable` during search. The extra round trip is included in Qdrant timing.
- Initial verification after review fixes: API/eval `1668 passed, 357 skipped` (61.63 s); root `127 passed` (29.51 s); freeze verifier OK; OpenAPI and generated types unchanged. New in-process matrix tests ran; the database/server gates from this initial run were subsequently exercised by the localhost verification above.
- Windows sandbox execution: process-local writable TEMP/TMP and UV_CACHE_DIR resolved uv metadata access errors. TestClient tests required approved execution outside the sandbox because Windows asyncio socketpair creation hung before app execution. Full tests used normal external temp storage to avoid Git discovering the repository from a temp-directory test.

## Spec Change Log

- **2026-11-03 — owner-requested server validation:** expand verification beyond in-process Qdrant and fake SQL. Use isolated localhost services matching CI; add server date/domain/lifecycle regressions. The application's `.env` contains remote URLs and remains unchanged.

- **2026-11-03 — owner renegotiation:** check collection existence before the LLM split to satisfy zero generator calls for an already-missing layout. Accept one extra round trip per retrieval-enabled request; retain typed missing-collection handling at search for deletion races.

## Review Triage Log

### 2026-11-03 implementation review (three independent layers)

| ID | Finding | Verdict and evidence | Route |
| --- | --- | --- | --- |
| B1 | Readiness blocks the first status frame | **medium**: the new synchronous `collection_exists` precedes both status sites and the adapter timeout is 30 seconds, delaying visible progress. Emit the planned first status before readiness without duplicating successful status frames. | patch |
| B2 | Readiness failure is absent from stages | **medium**: both readiness error paths set `failed_stage="retrieve"` while only `lang_check` ran in the recorded list. Record retrieval on these failure paths. | patch |
| B3 | Server date-window integration coverage | **false**: no incorrect server outcome was demonstrated. The approved test boundary uses real local Qdrant, serialization is pinned, and ingestion already stores date-only ISO payloads. A missing optional live-server test does not establish a defect in this change. | reject |
| B4 | Missing-layout timing assertion is flaky | **false**: `run_case` supplies `_clock()` with deterministic 1 ms increments; this assertion never uses wall-clock time. | reject |
| B5 | Historical requested date lacks pipeline regression | **low**: resolver and filter unit tests pass, but existing pipeline dates equal `ENV.today`, so an accidental substitution would escape them. Add one distinct-date pipeline test. | patch |
| B6 | V0 domain/window combination lacks pipeline regression | **low**: the actual exclusion test uses V3; the V0 test inspects filter construction. Add a local V0 case retaining an out-of-window matching-domain document and excluding the other domain. | patch |
| B7 | Existing eval run has unknown Git provenance | **medium**, pre-existing: `dev527-v0-2026-11-03.json` was already committed before this build; it cannot establish reproducible source provenance. Do not rewrite its historical evidence in this story. | defer |
| B8 | Machine-specific MCP configuration | **false**: `.codex/config.toml` was an existing untracked local file, and this workflow stages no files or publishes configuration. Keeping it local is already the current state. | reject |
| B9 | Installer backup files would be published | **false**: backups existed before this run and remain untracked; no commit, staging or publication is performed. Their presence in the all-worktree review snapshot does not add them to the feature. | reject |
| B10 | Installer and prior eval changes obscure feature | **false**: the preserved spec baseline predates the already committed installer refresh and evaluation reports. Story changes are restricted to the API and implementation tracking; unrelated existing changes were preserved. | reject |
| V1 | Real DB hydration never asserts non-null expiry | **medium**: canned-row tests do not execute the changed SQL and the existing DB round trip only creates null expiry dates. Extend the existing DB-gated test with non-null and null assertions; report the environment gate explicitly. | patch |

The edge-case layer returned no findings. Root verification also corrected the pre-existing server-gated missing-collection test to expect the new typed error.

All patch entries (B1, B2, B5, B6, V1) were applied. Deterministic tests prove progress is yielded before readiness starts, successful status order is unchanged, retrieval failures have consistent stage records, historical dates differ from environment today, and V0 domain narrowing preserves expired/future documents. The DB integration assertion was extended but remains environment-skipped; canned hydration mapping and in-memory cited-status tests pass. Focused patch suite: `78 passed, 1 skipped`; final API/eval and root suites passed as recorded above.

### 2026-11-03 spec review (pre-approval, 1 adversarial reviewer)

- **F1** resolver in `effective.py` creates an import cycle with `contracts.py:55` — **high, fixed**: moved to `api/rag/question_date.py`.
- **F2** epic ACs only in Always/matrix (resolver 3 cases, breadcrumb, SEED_LAYOUTS/rebuild, out-of-window/domain, layout_unavailable) — **medium, fixed**: matrix rows + Given/When/Then ACs added.
- **F3** local-mode `ValueError` mapping too broad; server 4xx re-raised — **medium, fixed**: narrow mapping + catch order stated.
- **F4** non-null `question_date` ripple (AskInput, fixtures, HydratedChunk column order, two clock reads) — **medium, fixed**: Code Map + one-clock rule.
- **F5** cited-status location and drop/ValueError rules undefined — **medium, fixed**: after `_resolve_claims`, surviving claims only, ValueError skips.
- **F6** redundant `privileged` flag — **low, fixed**: derived as `privilege is not Privilege.none`.
- **F7** top-level vs nested `should` changes the serialized fixture — **low, fixed**: nested structure pinned; UTC-midnight note added.
- **F8** contract/openapi — **false**: `ResolvedAsk` is internal; `layout_unavailable` already in openapi.
- **F9** AGENTS.md conflicts — **false**: none.
