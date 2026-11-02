---
title: 'Story 3.3b — Eval-Only SSE Route & Stream Contract Test'
type: 'feature'
created: '2026-11-02'
status: 'done'
baseline_commit: 40e5f6f3a94c8cd3009ff286c999fe14d6a0bb06
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The 3.3a pipeline runs only in-process. The eval runner and the week-4 checkpoint (3.3c) need an HTTP stream, and the epic's grammar, auth and eval-switch ACs have no route to test.

**Approach:** Mount a signed-in `POST /v1/ask` that verifies `X-Eval-Key`, gates the raw body through `resolve_ask`, builds `PipelinePorts`/`PipelineEnv` from settings, and streams the pipeline's events as SSE. It rejects `prod` until 3.9 (which serves the product path on this same route). The epic-owned `api/tests/test_stream_contract.py` grows the grammar and transport tests.

## Boundaries & Constraints

**Always:**
- Spine AD-3 (contract), AD-12 (auth/privilege), AD-16/AD-17 bind. The route never re-words, re-orders or re-validates pipeline events.
- Every request needs a valid Supabase JWT (`require_user`); anonymous → 401, also when `X-Eval-Key` is sent.
- `X-Eval-Key` is compared with `hmac.compare_digest` against the new `Settings.eval_key` (`EVAL_KEY`, already wired in CI deploy). A sent key that does not match → 403 `forbidden`; with `EVAL_KEY` unset every sent key is a mismatch (fail-closed, 403). No header → no eval privilege. The key never appears in logs, events or errors.
- Privilege = `privilege_for(caller.role, eval_key=<verified>)`; the body goes raw into `resolve_ask` (unknown rung → 422 before privilege logic). A Pydantic `ValidationError` from the gate → 422 (standard FastAPI validation shape), never 500.
- A resolved `rung=prod` (incl. every unprivileged request) → HTTP 409 `rung_not_available` before any stream starts.
- Order: auth (401) → key (403) → body/gate (422/409) → build pipeline services (500 if misconfigured) → `corpus_as_of` (500 if none) → stream. Ports are built only after the gate passes, so an unconfigured env still answers 401/403/422/409 correctly.
- SSE frame per event: `event: <type>\ndata: <model_dump_json()>\n\n`, media type `text/event-stream`, `Cache-Control: no-cache`. `data` carries `type`, `schema_version`, `request_id`, `seq` (1-based, strictly increasing).
- Exactly one terminal per stream; a stream that the pipeline left without a terminal is a bug the tests must catch, not something the route patches over.
- `PipelineEnv`: `config_hash=config_hash(ask.config)`, `git_commit=GIT_COMMIT` env (default `"unknown"`), `today` in Asia/Ho_Chi_Minh, `index_version` = `live` for `APP_ENV=prod`, else `dev`/`test` matching `APP_ENV`.
- Missing pipeline configuration (DB, Qdrant, model keys) → 500 `internal` via `misconfigured()`, never an import-time crash (`app = create_app()` imports without secrets).
- Any `contracts.py` change regenerates `api/openapi.json` + `web/lib/api-types.ts`; the served route is `include_in_schema=False` so the documentation-only route stays the single OpenAPI entry.

**Never:**
- No `prod` serving, `pipeline_log`, conversations, `resolve_question_date()`, history handling or eval-matrix completion (3.4/3.9/3.13).
- No scorer, CLI, collection build/drop or paid model calls in tests (3.3c). All tests use fake ports.
- No change to pipeline behaviour, frozen eval artifacts or planning docs; no DB migration.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error handling |
|---|---|---|---|
| Anonymous | no `Authorization` | 401 `unauthorized` | — |
| Signed-in, no key | `{question, rung:"V0", debug:true}` | gate resolves `prod` → 409 `rung_not_available` | ignored fields not echoed |
| Eval key, V0 | valid JWT + key, `rung:"V0"` | 200 SSE; grammar passes `validate_stream` | — |
| Eval key, B0 | `rung:"B0"` | 200 SSE; no `retrieved` event; claims `citations=[]` | — |
| Wrong key | JWT + wrong `X-Eval-Key` | 403 `forbidden` | constant-time compare |
| Unknown rung | `rung:"X"` with key | 422 `unknown_rung` | — |
| stop_after + debug | key, V0, `stop_after:"retrieve"`, `debug:true` | one `debug` then `final{answer_status:null, stopped_after:"retrieve"}` | — |
| Port outage | fake embedder raises | stream ends `error{internal}`; HTTP status stays 200 | — |
| Admin B0 | admin JWT, no key, `rung:"B0"` | 409 `rung_not_available` | — |
| Admin V0 | admin JWT, no key, `rung:"V0"`, `debug:true`, `stop_after:"retrieve"` | 200 SSE; `debug` honoured; `stop_after` ignored (full stream, no `stopped_after`) | — |
| Key, EVAL_KEY unset | JWT + any `X-Eval-Key`, server has no `EVAL_KEY` | 403 `forbidden` | fail-closed |
| Invalid field | key, `question:"   "` | 422 | — |
| Unprivileged, unconfigured env | signed-in, no key, no DB/model settings | 409 (not 500) | gate before ports |
| No corpus version | `corpus_as_of` returns `None` | 500 `internal`, logged "no corpus version built", no stream | — |

**Decisions (owner, 2026-11-02):**
- B0 is eval-key-only: an admin JWT without the key asking for B0 gets 409 `rung_not_available` (same handling as `B_thr`/`B_prompt`); admin keeps V0/V3 per the 3.2b matrix. Change lives in `ask_gate.py`.
- No `corpus_versions` row (`corpus_as_of` is `None`) → HTTP 500 `internal` before streaming, logged "no corpus version built"; no fallback date. `corpus_as_of` is always the `live` build date (`domains.corpus_as_of` reads `name='live'`), also when `index_version` is `dev`/`test`; accepted for 3.3b.
- Spec size (~2,600 tokens) accepted; no split.

</frozen-after-approval>

## Code Map

- `api/app/ask_gate.py:55,59,131` -- `BASELINE_PRESETS` (frozenset `{B_thr, B_prompt}`; add `Rung.B0.value`, or a sibling `EVAL_ONLY_PRESETS`; `THESIS_PRESETS` at :56; fix the docstring at :17-19), `privilege_for`, `resolve_ask(body, privilege, registry)` (unknown rung → 422 at :144; prod → 409 at :158; `AskRequest.model_validate` at :147 raises Pydantic `ValidationError`). `ResolvedAsk` at :72-90 (extras incl. `history, domain, eval_mode, stage_cache, ignored, ignored_fields`). `api/tests/test_ask_gate.py:179,187` -- extend the `["B_thr","B_prompt"]` parametrizations with `B0` (thesis list `["V4","V5a_v4","V5b_v4"]` at :194 stays).
- `api/app/errors.py:66` -- `install_error_handlers` registers only `ApiErrorResponse` (:67); the route must map `ValidationError` to 422 itself (e.g. raise `RequestValidationError(exc.errors())`). Helpers at :43-56: `unauthorized`, `forbidden`, `unavailable`, `misconfigured`. `ApiErrorCode.unknown_rung`/`rung_not_available` exist in `rag/contracts.py:157-191`; Vietnamese messages for both in `rag/messages_vi.py:60-61` (`ApiErrorResponse` looks up `messages_vi.message(code)`).
- `api/app/deps/auth.py:112` `require_user` -> `Caller(user_id, role, email)` (frozen dataclass :30-34); `JwtVerifier(issuer, audience, signing_key_for: Callable)` at :44; `ADMIN_ROLES` at :26.
- `api/config/settings.py:22-47,120` -- frozen `Settings`; `load_settings` reads `os.environ`; `_optional` at :114. Add `eval_key: str | None` read via `_optional(source.get("EVAL_KEY"))`. `api/tests/test_config.py` passes explicit dicts to `load_settings({...})`, not `os.environ`.
- `api/app/deps/services.py` -- `Services` frozen dataclass :29; `build_services(settings)` :47 raises `misconfigured()` when DB/Qdrant settings missing; `psycopg.connect` :50, closed in `get_services` (:83-88, request-scoped). Add a separate `AskServicesFactory` dependency (`get_ask_services`) returning a factory, called by the handler only after the gate passes; it builds `PipelinePorts` plus the `conn` for `corpus_as_of`. Do not widen `Services`.
- `api/adapters/registry.py:50` `resolve(role, environ, *, path=DEFAULT_MODELS_PATH)` (roles: embedding/generator/checker/reranker); `adapters/search_index/qdrant.py` `connect(url, api_key)` :42, `QdrantIndex(client, *, url=None, api_key=None)` :94 (wired in services.py:59-61); `rag/chunks.py:66` `PostgresChunkStore(conn)`; `rag/tokens.py:40` `DeepSeekTokenCounter(path=TOKENIZER_PATH)` (no secrets).
- `api/rag/config.py:294,426` -- `load_rungs() -> RungRegistry` (:294-383, registry class :143); `config_hash()` :426-428 hashes `canonical_config()` (:409, RFC 8785 JCS); `RungConfig` already carries `prompt_set_hash`. Nothing loads rungs per-app today -- load once on `app.state` (new work).
- `api/rag/domains.py:32,40` -- `_ICT`, `corpus_as_of(conn) -> date | None` (`max(built_at)` where `name='live'`); convert to `datetime(d, 00:00, tzinfo=ICT)`.
- `api/rag/pipeline.py:96-133,799` -- `AskInput` Protocol (:96-106), `PipelineEnv` (:109-123, `corpus_as_of: datetime` must be tz-aware), `PipelinePorts` (:125-133: embedder, search_index, generator, chunks, counter -- generator also does rerank), `run_pipeline(ask, ports, env)` :799-807 returns a `PipelineRun` iterator with `.result: PipelineResult` (:136). `ResolvedAsk` is structurally compatible with `AskInput` at runtime (frozen model vs. mutable Protocol attrs; no mypy in CI). Non-Vietnamese questions → terminal `final` with `PIPELINE_VI["non_vietnamese"]` (:450-456, `rag/lang.is_vietnamese`).
- `api/rag/contracts.py` -- `validate_stream` :605-664 (oracle: seq 1..n, one request_id, meta first, exactly one terminal last, at most one retrieved/debug, etc.); `AskEvent` :573 (RootModel, discriminated union) -- parse `data:` with `model_validate_json`; `SCHEMA_VERSION = 2` :58; `Rung` :92 (11 values incl. `B0`; test_stream_contract.py:157 pins exactly 11); `StopAfter` :106-109 (retrieve/rerank/context). No SSE frame helpers exist in production code -- the route writes its own framing (see Boundaries).
- `api/app/routes/contract_docs.py` -- documentation-only `POST /v1/ask` :22-35 (never mounted); `hoist_event_schemas()` :38 feeds `scripts/export_openapi.py`. Served route must not duplicate the OpenAPI path.
- `api/app/main.py:37-39` -- includes healthz/domains/documents; `create_app(settings=None)` :19 (no secrets at import); `app.state.settings` :30, `app.state.verifier` :33-35; add the `ask` router + rung registry on `app.state`.
- `api/tests/test_stream_contract.py:359` `test_served_app_does_not_mount_v1_ask` -- replace with "served `/v1/ask` is hidden from OpenAPI and rejects anonymous with 401". No SSE streaming test exists anywhere yet; these route tests are the first (TestClient streaming over `iter_bytes`/`client.stream`).
- `api/tests/test_route_inventory.py:35-46,195-297` -- `EXPECTED_ROUTES` (set of 10) :35-46; `Probe` dataclass + `_probes()` :195-239, `_app()` :242-246 (`load_settings({"APP_ENV": "test", "SUPABASE_URL": SUPABASE_URL})` + `create_app` + `app.state.verifier = JwtVerifier(ISSUER, "authenticated", StubKeys())`), `audit` fixture :275-297. Add `("POST","/v1/ask")` and a probe (eval key + fakes) that reaches SQL (`corpus_as_of` SELECT) and writes no corpus table. Pinned-inventory test at :300 fails until `EXPECTED_ROUTES` is updated.
- `api/tests/test_auth_guards.py` -- `SUPABASE_URL` :19, `ISSUER` :20, `StubKeys` :54, `mint` :69, `with_role` :105. `api/testing/probe.py:build_probe_app(settings, verifier)` :12-15. Fakes: `FakeGenerator(results, *, fail=False)`/`FakeChecker(raws, *, fail=False)` (llm/fake.py), `FakeEmbedder(dimension, *, fail=False)` (embed/fake.py:10), `FakeSearchIndex()` (search_index/fake.py:18, in-memory QdrantClient), `InMemoryChunkStore()` (chunks.py:41).

## Tasks & Acceptance

**Execution:**
- [x] `api/config/settings.py` -- `eval_key` field -- key source.
- [x] `api/app/ask_gate.py`, `api/tests/test_ask_gate.py` -- admin JWT + B0 → 409 `rung_not_available`; update docstring -- decision 1.
- [x] `api/app/deps/ask.py` (new) -- `verify_eval_key(request, settings) -> bool` (403 on mismatch), `AskServicesFactory`, `get_ask_services`, `build_env(settings, ask, conn, today)` -- route wiring kept out of the handler.
- [x] `api/app/routes/ask.py` (new) -- `POST /v1/ask` (`include_in_schema=False`) in the Boundaries order: `await request.json()` (non-object → 422) → `resolve_ask` (`ValidationError` → 422) → prod 409 → factory → `corpus_as_of` → `StreamingResponse` over `sse_frames(run_pipeline(...))` -- the transport.
- [x] `api/app/main.py` -- load registry once, include router.
- [x] `api/tests/test_stream_contract.py` -- route tests: every matrix row, grammar via `validate_stream` on parsed frames for V0/B0/empty-retrieval/non-Vietnamese/outage/stop_after, frame format, `seq` monotonic, single terminal, unprivileged eval fields ignored (gate resolves `prod`).
- [x] `api/tests/test_route_inventory.py`, `api/tests/test_config.py` -- inventory + `EVAL_KEY` parsing.

**Acceptance Criteria:**
- Given the route with fake ports and a valid key, when V0, B0, empty-retrieval, non-Vietnamese, outage and stop_after asks stream, then every parsed stream passes `validate_stream` and has exactly one terminal as its last frame.
- Given any stream, then each frame's `event:` equals its `data.type`, and `seq` runs 1..n without gaps.
- Given the served app, then `/v1/ask` is absent from `app.openapi()` and the export/regen shows no diff.
- Given a log capture during a wrong-key request, then the key value appears in no log record or response body.
- Given a stream whose consumer stops after the first frame (the frame generator is closed), then the request's DB connection is closed.
- Given the root and api suites, then they pass.

## Design Notes

Skill to load first (AGENTS.md): `python-testing-patterns`.

Sync generator: `run_pipeline` is a sync iterator doing blocking I/O; pass a sync frame generator to `StreamingResponse`, which Starlette iterates in the threadpool. Auth, key check, gate and `corpus_as_of` run before the response starts, so their HTTP errors are real status codes. The DB connection must stay open until the stream ends: close it in the frame generator's `finally`, not in a `yield` dependency's teardown, whose timing relative to streaming responses has changed across FastAPI versions. On client disconnect, Starlette 1.9's `iterate_in_threadpool` does not reliably `close()` a sync generator, so cleanup there may wait for GC; the test closes the generator explicitly. Accepted for an eval-only route (pinned: FastAPI 0.159.1, Starlette 1.9.0).

Fake wiring in tests: override `get_ask_services` with fakes and a stub `corpus_as_of`; set `app.state.verifier = JwtVerifier(ISSUER, "authenticated", StubKeys())`.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests` -- all pass
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- all pass
- contract regen (`scripts/export_openapi.py` + api-types) -- no diff

## Implementation Notes

- Route implemented as `async def` with `Depends(require_user)` + `Depends(get_ask_services)`; auth/key/body/gate run before the streaming response starts so their HTTP errors are real status codes.
- `build_ask_services` mirrors `build_services`' `misconfigured()` pattern and closes the freshly opened connection when port construction fails; the frame generator's `finally` closes the connection at stream end.
- Route inventory probe sends a B0 stream with an eval key through the audited connection; the audit proves the route reaches SQL (corpus_as_of SELECT) and writes no corpus table.
- Post-review patches: pre-stream blocking work moved off the event loop, `connect_timeout`, corpus_as_of failure envelope, `ConfigError` guard for rungs, cached token counter/models config, `eval_key` `repr=False`, reused `rag.effective.today_ict`, `RecursionError` in body parse, request/outcome logging, EVAL_KEY documented in `.env.example`, and the corresponding route/env/privilege tests.

## Spec Change Log

## Review Triage Log

- low — verification-gap: `PipelineEnv.index_version` derived in `build_env` is never observed by any test — pre-verified: no test references `build_env`; route tests never assert `SearchQuery.collection`; changing the mapping to a constant leaves the suite green.
- medium — verification-gap: `build_ask_services` misconfiguration and connection-cleanup branches have no executing test — pre-verified: only the unconfigured guard executes; no test references `build_ask_services`; deleting the cleanup block leaves the suite green while the production path would leak the connection on missing model keys.
- low — verification-gap: eval-key check not proven to run before body validation — pre-verified: wrong-key tests use valid bodies and invalid-body tests use the correct key; a standard refactor to a body dependency would flip the order while the suite stays green.
- low — verification-gap: the route's ICT `today` is never asserted in a streamed response and `today_ict` duplicates `rag.effective.today_ict` — pre-verified: `meta.question_date` unasserted; the duplicate helper has no test of its own.
- medium — verification-gap (other, self-verified): the async handler calls `services_factory()` (psycopg.connect + adapter resolve) and `build_env` (corpus_as_of SELECT) directly on the event loop — confirmed at routes/ask.py:94-96 and deps/ask.py:72-98: blocking I/O runs on the loop; only the frame generator is threadpooled; a slow DB stalls every concurrent request on the worker.
- medium — blind-hunter: async handler performs blocking I/O on the event loop — same defect as the row above; shares its fix.
- low — blind-hunter: `DeepSeekTokenCounter()` parses the 7.5MB tokenizer JSON and `registry.resolve` re-reads models.yaml on every request — confirmed: tokens.py:43-46 `Tokenizer.from_file` in the constructor, `load_models_config` has no cache, both run per request in `build_ask_services`.
- low — blind-hunter: a psycopg error from `corpus_as_of` propagates unhandled and returns a plain-text 500 instead of the `internal` envelope — confirmed: `build_env` lets the query raise, the route's `except BaseException` only closes the connection and re-raises, and errors.py registers only `ApiErrorResponse`.
- medium — blind-hunter: `load_rungs()` in `create_app` runs at module import; a `ConfigError` then crashes the whole API import, `/healthz` included — confirmed: main.py `app.state.rungs = load_rungs()` under module-level `app = create_app()`; `load_rungs` raises `ConfigError` on malformed rung/prompt config.
- low — blind-hunter: `today_ict` reimplemented although `rag.effective.today_ict` exists — confirmed; same defect as the verification-gap today row; shares its fix.
- low — blind-hunter: `eval_key` is an ordinary frozen-dataclass field so `repr(settings)` includes the secret — confirmed: plain field on the frozen dataclass; no current log prints a settings repr, but the spec's "never appears in logs" is one debug repr away from broken.
- false — blind-hunter: the route has no early-abort cleanup proof or BackgroundTask fallback — refutation: the frozen Design Notes explicitly accept Starlette 1.9's unreliable generator close on disconnect and prescribe the explicit generator-close test, which exists (`test_closing_the_frame_generator_closes_the_connection`).
- medium — blind-hunter: `build_ask_services` real success path never exercised — same defect as the verification-gap row above; shares its fix.
- low — blind-hunter: no route test pins the 401→403→422/409 ordering; no route-level admin+key+B0 or key+V4 tests — the ordering part shares the verification-gap ordering row; the two privilege cases are real transport-level gaps (gate-level tests exist but no route-level coverage).
- false — blind-hunter: matrix/tests omit malformed JSON, `corpus_version != "live"` and `eval_mode`/`stage_cache` — refutation: malformed/non-object JSON is already implemented and tested; `eval_mode`/`stage_cache` are explicitly excluded by the frozen Never (3.4/3.9/3.13); `corpus_version` handling is frozen 3.3a pipeline behavior; fixing would edit the frozen block.
- low — blind-hunter: `meta.config_hash`, `meta.corpus_version`, the `index_version` mapping and the `GIT_COMMIT`-unset default `"unknown"` are never asserted — confirmed: the V0 route test asserts rung/git_commit/question_date_source only; the GIT_COMMIT default path is untested because the test monkeypatches it.
- low — blind-hunter: spec bookkeeping stale (Code Map says EXPECTED_ROUTES "set of 9", now 10; Implementation Notes empty) — confirmed against the spec file; corrected during triage.
- low — blind-hunter: the route logs nothing on a rejected `X-Eval-Key` or a stream's outcome — confirmed: no logging call on either path; sanitized logging is a direct addition and operators hit this during eval debugging.
- low — blind-hunter: `EVAL_KEY` not documented in `.env.example` — confirmed: file exists, no EVAL_KEY line.
- low — blind-hunter: no heartbeat/comment frames or `X-Accel-Buffering` header against proxy idle timeouts — rejected: speculative infra hardening for a route not yet product-served; the fix (keep-alive timer) adds complexity beyond a direct correction and no timeout failure is demonstrated.
- low — edge-case-hunter: deeply nested JSON raises `RecursionError` and returns 500 instead of the 422 envelope — confirmed: `_json_body` catches only `JSONDecodeError`/`UnicodeDecodeError`; `RecursionError` (a RuntimeError) escapes.
- low — edge-case-hunter: a failing `corpus_as_of` query returns a raw 500 without the envelope and goes unlogged — same defect as the blind-hunter corpus_as_of row; shares its fix.
- low — edge-case-hunter: `psycopg.connect` has no `connect_timeout`, so a blackholed DB hangs the worker until the OS TCP timeout — confirmed: `psycopg.connect(settings.database_url)` with no timeout.
- medium — edge-case-hunter: missing/malformed rung config at startup crashes app import — same defect as the blind-hunter `load_rungs` row; shares its fix.
