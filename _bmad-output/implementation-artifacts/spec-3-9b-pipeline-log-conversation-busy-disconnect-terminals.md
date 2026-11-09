---
title: 'Story 3.9b: pipeline log, conversation lock and disconnect terminals'
type: 'feature'
created: '2026-11-09'
status: 'done'
route: 'dispatch'
baseline_commit: 'a6296e01eda0155ee08a5c933417b0c7d9bda775'
review_loop_iteration: 1
context:
  - '{project-root}/_bmad-output/implementation-artifacts/spec-3-9a-ask-endpoint-product-path-contract-eval-switches.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Story 3.9's durability contract is missing: no `pipeline_log` row per ask, no `conversation_busy`, and no defined terminal for a disconnected client or a failed log write (3.9a deferred all three).

**Approach:** Add migration `0010_pipeline_log.sql` and a request-scoped log writer that buffers `claim`/`gap`/`debug`/terminal events; write the row from `PipelineResult` before flushing the terminal. Add optional `AskRequest.conversation_id` (server `uuid4` when absent) guarded by a `pg_try_advisory_lock` session lock on the per-request connection; a response finalizer records `client_disconnected` when the stream is abandoned. The resolved id is returned in `meta` (additive, `schema_version` stays 3).

## Boundaries & Constraints

**Always:**
- One row per ask, written before the terminal frame. A failed write ends the stream with `error{code:"internal", retryable:true}` and no `final`, never an error after a claim.
- The lock is held on the same psycopg connection that writes the row; closing it releases the lock. A second overlapping ask on one conversation returns 409 `conversation_busy` with "Đang xử lý câu trả lời trước".
- Row = the Story 3.9 column list without `question_date_ignored`, plus `ignored_fields`, `support_out_of_context`, `dropped_exceptions`, `gate_outcome`, `cited_effective_status`, `created_at`; `usage` is the full `Usage` JSONB (`generate_ttft`, tokens, `parse_failures`, `cache_hits`); `message_id` stays null; `conversation_id` is always present. `AskEventMeta` carries the resolved `conversation_id`.
- A disconnected row logs the claims/gaps already computed, not only delivered frames.
- Migration: idempotent DDL, RLS deny-by-default with `REVOKE` from `anon, authenticated`, `request_id` primary key (its index satisfies the request_id AC) and a `created_at` index, no FK.

**Never:**
- No `question_date_ignored`, no FK to or tables for conversations/messages (3.13), no `history_source` (5.2), no `eval_results`/`eval_mode` work (Epic 4).
- Do not change existing event shapes or `seq` order; no second grammar test; no error after a claim.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Happy path | completed ask | row written before the terminal; frames unchanged | N/A |
| Busy conversation | second ask while the first holds the lock | 409 `conversation_busy` | envelope `{code, message_vi, retryable:false}`; second connection closed |
| Absent / invalid `conversation_id` | missing / not a UUID | uuid4 generated / 422 | N/A / standard validation envelope |
| Different conversations | concurrent asks | both stream | N/A |
| Client disconnect | stream abandoned mid-flight | row with `error_code="client_disconnected"` and computed claims/gaps; no terminal fields | finalizer writes, closes conn |
| Log write fails | INSERT raises | buffered frames dropped; `error{internal,retryable:true}`; no final | no row; conn closed |
| Stopped / error run | `stop_after` / pipeline error | row has `answer_status=null`+`stopped_after` / `error_code` | N/A |
| Ignored fields | unprivileged request sent rung/date/etc. | `ignored_fields` names only, sorted | no raw values logged |

</frozen-after-approval>

## Code Map

- `api/db/migrations/0010_pipeline_log.sql` — new table; copy `0008_domains.sql` header/RLS style; never edit 0001–0009. Columns: `request_id uuid PK, user_id uuid NULL, conversation_id uuid NOT NULL, message_id uuid NULL, question text, rung text, config_hash text, git_commit text, corpus_version text, corpus_as_of timestamptz, question_date date, question_date_source text, domain text NULL, parts jsonb, claims jsonb, gaps jsonb, answer_status text NULL, degraded bool, observe_only bool, split_fallback bool, retrieval jsonb NULL, usage jsonb, error_code text NULL, stopped_after text NULL, schema_version int, ignored_fields text[], support_out_of_context int, dropped_exceptions int, gate_outcome text NULL, cited_effective_status jsonb, created_at timestamptz DEFAULT now()`; index on `created_at`.
- `api/rag/contracts.py` — `AskRequest.conversation_id` (:365), `ApiErrorCode.conversation_busy` (:159), `AskEventMeta.conversation_id` (:490); no `ErrorCode`/`SCHEMA_VERSION` change.
- `api/rag/messages_vi.py` — busy message "Đang xử lý câu trả lời trước"; `api/tests/test_upload.py:566` pins `set(MESSAGES_VI) == set(ApiErrorCode)`.
- `api/app/ask_gate.py` — `ResolvedAsk` (:78) gains `conversation_id: UUID`; `resolve_ask` (:148) resolves `request.conversation_id or uuid4()`; honoured for every privilege, never ignored.
- `api/app/deps/ask.py` — `build_ask_services` (:79) sets `conn.autocommit = True` after connect: each read commits, so a failed query cannot abort the later log INSERT, and the row commits without an explicit `commit()`. Session advisory locks are unaffected.
- `api/app/routes/ask.py` — after `services` is built and before `build_env`, run `SELECT pg_try_advisory_lock(hashtextextended(%s::text, 0))` with the conversation UUID; false → close conn and raise 409. Build `AskLogWriter` from `resolved`, `env`, `caller.user_id`; `sse_frames` (:66) stays the frame formatter and `logged_frames` wraps the event iterator (buffering, flush after the row); `sse_frames(..., close=writer.finalize)`. Return a `StreamingResponse` subclass whose `__call__` finally calls `writer.finalize()` via `run_in_threadpool` (Starlette 1.9.0's ASGI-2.3 path abandons the sync generator; `iterate_in_threadpool` never closes it). A synthetic `internal` error uses `env.request_id` and `seq = last_seq + 1`.
- New `api/app/ask_log.py` — writer: `observe(event)`, `write_completed(PipelineResult)`, idempotent `finalize()`. `finalize` writes at most one row for a stream that never completed: `error_code="client_disconnected"` when the stream was abandoned before its terminal, or `"internal"` when the event iterator raised after buffering (`logged_frames` calls `mark_internal()` before re-raising). A failed `write_completed` INSERT is terminal for the writer: `finalize` must not retry it and writes no row (the frozen matrix's "Log write fails → no row" rule), only closing the conn. INSERT via `psycopg.types.json.Jsonb` (UUID keys/enum values stringified). `parts`/`claims`/`gaps`/`retrieval` are the buffered event payloads (`model_dump(mode="json")`); request fields from resolved/env; run fields from `PipelineResult` (`usage`, `error_code`, `degraded`, `split_fallback`, `gate_outcome`, `support_out_of_context`, `dropped_exceptions`, `cited_effective_status`) plus the buffered terminal (`answer_status`, `stopped_after`), since error events omit `usage`.
- `api/rag/pipeline.py` — `AskInput` (:109) gains `conversation_id: UUID`; the `emitter.meta(...)` call (:544) passes it; `cache_hits: dict[str,int]` on `PipelineResult` (:155) filled in `finish()` (:473); `PipelineRun.result` (:403) raises only while `_result is None` (`finish()` assigns before yielding the terminal).
- Tests — `test_stream_contract.py` `_CorpusConn` (:461) must answer the lock query; add busy/disconnect/log-failure/row-before-terminal route tests (drive the response with a direct ASGI `receive` that emits `http.disconnect`); update `test_ask_gate.py:246`, `test_pipeline.py:224` (`make_ask`) and `:1287`; regenerate `api/openapi.json` + `web/lib/api-types.ts` (meta field).

## Tasks & Acceptance

**Execution:**
- [x] `api/db/migrations/0010_pipeline_log.sql` — table and indexes per the column list.
- [x] `api/rag/contracts.py`, `api/rag/messages_vi.py`, `api/app/ask_gate.py` — `conversation_id` (request, meta, resolved), busy code/message.
- [x] `api/app/ask_log.py` — idempotent writer, Jsonb payloads, `client_disconnected` and log-failure paths.
- [x] `api/app/deps/ask.py`, `api/app/routes/ask.py` — autocommit connection, lock + 409, buffered frames, synthetic `internal` error, disconnect finalizer.
- [x] `api/rag/pipeline.py` — `cache_hits` on the result; result available at the terminal.
- [x] tests — matrix rows plus the OpenAPI contract checks; regenerate OpenAPI and `web/lib/api-types.ts`.

**Acceptance Criteria:**
- Given a completed ask, when its terminal is produced, then the INSERT precedes the terminal frame.
- Given a disconnect mid-stream, when the finalizer runs, then exactly one row with `error_code=client_disconnected` and no final exists.
- Given a failing INSERT, when the terminal would be flushed, then the stream ends `error{internal,retryable:true}` with no final.
- Given two overlapping asks with one `conversation_id`, then the second gets 409 and the first still completes.
- Given the migration, then `pipeline_log` has every listed column, no `question_date_ignored`, no FKs, indexes on `request_id` and `created_at`, RLS enabled and client roles revoked.

## Implementation Notes

- `AskEventMeta.conversation_id` is declared `UUID | None = None` rather than required: `SCHEMA_VERSION` stays 3 and the contract gate (`scripts/check_contract.py`) only allows an additive change without a version bump when new fields are optional. The server always emits it.
- Migration columns `parts`, `claims`, `gaps`, `retrieval` are nullable and `usage` defaults to `'{}'` so a disconnect or failed-run row can be inserted with whatever was buffered.
- The advisory lock rides the same autocommit per-request connection that performs the INSERT; `close()` releases both.
- Deterministic disconnect coverage drives the ASGI response with a blocked `send` (no in-flight pipeline thread). If the client disconnects while the generator thread is blocked, anyio waits for the in-flight `next()`, so the completed terminal can still be observed and the completed row is written; that path is a completed row, not `client_disconnected`.
- The `pipeline_log` INSERT is not part of the route-inventory write-SQL audit (it only covers `documents`/`chunks`); the migration tests assert RLS + revoked client privileges instead.
- Fixtures regenerated with `eval/scripts/make_fixture.py`; the eval grammar-break helper now strips the new meta field before building its synthetic error event.

## Spec Change Log

- 2026-11-10 (review pass 1, bad_spec BH-4): the Code Map allowed `finalize()` to write an `"internal"` row after `write_completed`'s INSERT had already failed, contradicting the frozen matrix row "Log write fails → no row" and able to persist the buffered terminal's fields or replace a real pipeline `error_code` with `"internal"`. Amended the writer bullet and the Disconnected-rows note: a failed `write_completed` is final and writes no row; `finalize` writes only the `client_disconnected` row (abandoned stream) or the `internal` row for a raised event iterator. Known-bad state avoided: a retry INSERT that succeeds after a failed terminal INSERT, logging a contradictory row. KEEP: the migration column list, RLS/revoke, PK/indexes and no-FK; the optional `conversation_id`, meta echo and 409 busy message; the advisory lock on the autocommit ask connection; buffering and row-before-terminal ordering; the synthetic `internal` error with continued `seq`; the disconnect finalizer and computed claims; the `usage` JSONB with timings/tokens/parse_failures/cache_hits; `cache_hits` on `PipelineResult`; all currently passing tests and Verification commands.

## Review Triage Log

Pass 1 (2026-11-10) — blind-hunter (BH), edge-case-hunter (EC), verification-gap (VG). The blind-hunter preamble said 17 findings; its report contains 19 bullets, all triaged below.

- BH-1 `api/app/routes/ask.py:3-5` still says each `AskEvent` becomes exactly one frame, but `logged_frames` now buffers claim/gap/debug/terminal events and can replace the terminal with a synthetic error (`ask_log.py:211-235`). — low — verified; stale module contract, direct doc edit → patch.
- BH-2 `api/rag/pipeline.py:158` says `PipelineResult` is "available after the stream ends", but `finish()` assigns `_result` at :473 before yielding the terminal at :498 and `logged_frames` reads it at the terminal. — low — verified; direct doc edit → patch.
- BH-3 `api/app/ask_gate.py:8-15` AD-12 matrix omits `conversation_id`, which `resolve_ask` honours for every privilege (:225) and never adds to `ignored_fields`; the trust boundary (client-supplied, not owner-bound, ownership deferred to 3.13) is unstated. — low — verified; direct doc edit → patch.
- BH-4 `api/app/ask_log.py:118-125` sets `_failed` when `write_completed`'s INSERT fails, and `finalize` (:131-147) then runs a second `_insert(..., error_code="internal")`; if that retry succeeds, a row exists with the buffered terminal's `answer_status`/`stopped_after` although the frozen matrix row "Log write fails" says "no row", and a real pipeline `error_code` is overwritten with `"internal"`. The Code Map's finalize clause only authorises the internal row when `logged_frames` raised. — medium — verified → bad_spec (non-frozen Code Map ambiguity against the frozen matrix).
- BH-5 `api/app/ask_log.py:224-228` swallows the failed INSERT without logging; the only `logger.exception` is finalize's second attempt (:142), so the client's `error{internal}` has no server-side cause. — low — verified; direct logger call → patch.
- BH-6 The claimed contradiction (row says `client_disconnected` while the client saw `internal`) does not occur: `write_completed` sets `_failed=True` before re-raising (:122-124), so finalize writes `internal`; the `run.result` RuntimeError scenario is unreachable because every terminal is emitted through `finish()`, which assigns `_result` before yielding (`pipeline.py:473-498`), and no pipeline path constructs a `clarify` event. — false → reject.
- BH-7 No test executes `_INSERT_SQL` or `_LOCK_SQL` against Postgres: every writer test uses `_CorpusConn`, which matches both statements by prefix and records params (`test_stream_contract.py:520-532`); `test_migrations.py` runs the DDL but never the writer SQL; `api/integration_tests/` has no `/v1/ask`. A renamed column or a missing `%s` passes every test and fails every product ask at runtime. — medium — verified → patch.
- BH-8 The 30-column schema lives in `_INSERT_SQL`/the params tuple, `_PIPELINE_LOG_COLUMNS` in `test_stream_contract.py` (30 names, no `created_at`), `PIPELINE_LOG_COLUMNS` in `test_migrations.py` (31 names, with `created_at`) and the DDL; no test links them, and the fake never parses SQL. — low — verified → patch (grouped with BH-7).
- BH-9 `api/tests/test_migrations.py:441-450` asserts only column names/order; the types, nullability and defaults the writer depends on (`conversation_id` NOT NULL, `usage` default `{}`, `ignored_fields text[]`, `cited_effective_status` default `{}`, `schema_version` NOT NULL) are unasserted, and the trailing `question_date_ignored` assertion is redundant after the exact-list equality. — low — verified → patch (grouped with BH-7).
- BH-10 The migration indexes only `created_at`; no current code queries `pipeline_log` by `conversation_id` (history is 3.13), so no slow query exists today, and the frozen intent names request_id plus `created_at` only. — false → reject.
- BH-11 The new table stores `question`, full `parts`/`claims`/`retrieval` payloads and `user_id` with no retention or cleanup. The spine's policy is purge after the thesis defense and on request (`ARCHITECTURE-SPINE.md:393`); 3.13 anonymizes, and the mechanism is project/ops-level (already deferred for `ingest_jobs` and `upload_urls`). — low → defer.
- BH-12 No test re-asks on a conversation after the first stream ends or errors. `conn.closed` is asserted widely, but the real session-lock release semantics (close → unlock) are never exercised against Postgres. — medium — verified → patch (grouped with BH-7/VG-1's two-connection lock test).
- BH-13 `test_a_supplied_conversation_id_is_locked_row_logged_and_echoed` (`test_stream_contract.py:2102`) uses `_CorpusConn()` with `locks=None`, whose lock branch always returns true, and asserts only the echo/row id (the busy test covers the real lock key); `test_a_completed_stream_writes_one_row_with_the_terminal_fields` (:2076) omits `user_id`, `config_hash`, `git_commit`, `corpus_as_of`, `domain`, `gaps`, `message_id` and `gate_outcome`. — low — verified → patch (grouped with VG-3/VG-5).
- BH-14 The 409 path builds the ports before the lock (route :140-147), but the "leak" claim is refuted: constructing the Qdrant/httpx adapters opens no socket, the required per-request psycopg connection dominates the cost, and the ordering is mandated by the Code Map. The busy log lacking the conversation/user ids is cosmetic. — low — verified in part → reject (the fix restructures the route, not the claimed defect).
- BH-15 The missing full stop in "Đang xử lý câu trả lời trước" is real, but the exact string is pinned by the frozen Always clause and `test_messages`; changing it edits this build's frozen intent. — low → reject.
- BH-16 The docs route declares only 200 (plus FastAPI's automatic 422); the new 409 and the existing corpus 403/409 are undocumented. The docs route is a documentation-only surface (`/v1/ask` is `include_in_schema=False`), and no current caller needs the typing. — low → reject (the fix adds response schemas and regeneration).
- BH-17 `finalize` is reachable from `sse_frames`'s finally, the response `__call__` finally and possibly a GC close, but no overlapping entry is demonstrated; even a double entry fails the second INSERT on the primary key (logged) and closes an already-closed connection. — maybe-false; if true it would be low → reject with the note above.
- BH-18 `Usage` today has exactly `timings_ms`, `tokens`, `parse_failures`, `cache_hits`, and the frozen intent enumerates those; `_usage` reproduces every current field, so no field is dropped. The future-field scenario is unreachable. — false → reject.
- BH-19 `api/app/deps/ask.py:8-9` says the frame generator closes the connection (now `AskLogWriter.finalize` from two call sites), and :92-93 says a failed read "cannot poison that transaction" although autocommit removes the transaction. — low — verified; direct doc edit → patch.
- VG-1 The new INSERT and conversation-lock SQL are never executed against Postgres; the fakes match by prefix, and the migration tests only read catalogs. A SQL-level defect in the story's core write path ships green and breaks every ask. — medium (pre-verified) → patch.
- VG-2 `cache_hits=dict(cache.hits)` on `PipelineResult` (`pipeline.py:494`) is read only by `_usage`; the tests assert the separately built event `Usage` (:467-471) and the only row-usage assertion uses a stage-cache-off request, so deleting the result field keeps every test green while rows log `cache_hits: {}`. — medium (pre-verified) → patch.
- VG-3 A valid `user_id` is never asserted; only the malformed-id NULL case is (`test_stream_contract.py:2064`), so making `_user_uuid` return None unconditionally passes every test. — medium (pre-verified) → patch.
- VG-4 `mark_internal` has no test; a regression in the `internal`/`client_disconnected` selection logs crashed asks as client disconnects and skews the metrics. — medium (pre-verified) → patch.
- VG-5 `config_hash`/`git_commit` are never asserted; swapping the positional params passes every test and misreports the producing config/commit. — medium (pre-verified) → patch.
- EC-1 `_AskStreamingResponse.__call__` runs finalize in its finally without a shield; a second cancellation (server shutdown/timeout) can cancel the threadpool wait, leaving no row and the advisory lock until GC. The normal client-disconnect path is contained by the ASGI-2.3 collapsing task group. — low — verified → reject (rare shutdown path; the fix adds a cancellation guard).

Routing (survivors, by shared root cause):
- **bad_spec** — BH-4 (medium): the non-frozen finalize clause contradicts the frozen "no row" matrix row; amends the Code Map and Design Notes.
- **patch** — BH-7, BH-8, BH-9, BH-12, VG-1 (medium): the writer's SQL/schema is only verified through fakes and catalog names; one real-Postgres round trip plus a two-connection lock test links them.
- **patch** — BH-13, VG-3, VG-5 (medium): the row's positional mappings are asserted for only a subset; assert the full provenance/attribution set.
- **patch** — VG-2 (medium): `PipelineResult.cache_hits` is never read by a test.
- **patch** — VG-4 (medium): the `internal` finalize row for a raised event iterator is untested.
- **patch** — BH-1, BH-2, BH-3, BH-19 (low): docstrings not updated for 3.9b.
- **patch** — BH-5 (low): the swallowed failed INSERT is not logged.
- **defer** — BH-11 (low): retention/purge is the spine's project-level policy, not this story's mechanism.
- Rejected — BH-6, BH-10, BH-18 (false); BH-14, BH-15, BH-16, EC-1 (low); BH-17 (maybe-false, would be low).

Pass 2 (2026-11-10) — blind-hunter (BH2, 15 findings), edge-case-hunter (EC2), verification-gap (VG2, 3 findings plus 1 other).

- BH2-1 `api/rag/pipeline.py:381-406` — the `PipelineRun` docstring still says the result becomes readable "once it is exhausted", and `_exhausted` is assigned (:396, :406) but read nowhere after the diff made `result` readable as soon as `finish()` assigns it. — low — verified; direct doc edit and deletion of the write-only state → patch (grouped with VG2-Other, EC2-3).
- BH2-2 `api/app/ask_gate.py:21-25` — the trust-boundary paragraph says the id reaches "the pipeline, `meta` and the `pipeline_log` row only", but `routes/ask.py:149-151` also uses it as the advisory-lock key. — low — verified; direct doc edit → patch.
- BH2-3 `api/app/routes/ask.py:153` — the busy log line carries no request/conversation/user id, so a 409 cannot be correlated with its ask. — low — carried (BH-14 graded this cosmetic; its port-leak claim was refuted there); reject.
- BH2-4 `api/db/migrations/0010_pipeline_log.sql:3` — the header says every answered/stopped/errored/disconnected ask "leaves exactly one row", but a failed INSERT leaves none (the frozen rule), and finalize's INSERT can fail too. — low — verified; direct comment edit → patch.
- BH2-5 `api/db/migrations/0010_pipeline_log.sql:7-8` — "so a row for an aborted run can be written with whatever was computed" implies partial usage is stored, but `finalize` always passes `usage={}`. — low — verified; direct comment edit → patch.
- BH2-6 `api/db/migrations/0010_pipeline_log.sql` — enum-backed text columns (`rung`, `question_date_source`, `answer_status`, `stopped_after`, `gate_outcome`, `error_code`) have no CHECK constraints unlike migrations 0003/0005/0006/0007, and `client_disconnected` is not in any code enum. — false: the table's only writer (`ask_log._insert`) takes `rung.value`, `question_date_source.value`, a typed terminal dump, `result.error_code.value` and two intentional literals, and client roles are revoked, so no demonstrated path stores an out-of-domain value; adding CHECKs would also exceed the frozen column list. → reject.
- BH2-7 `api/app/ask_log.py:143-156` — `finalize`'s `_closed`/`_settled` are unsynchronized across the `sse_frames` close, the ASGI finally thread and a GC close, so two entries could both INSERT. — maybe-false — carried (BH-17: no overlapping entry is demonstrated; a double INSERT fails the primary key and is logged); reject.
- BH2-8 `api/app/ask_log.py:209-246` — `logged_frames` catches only `GeneratorExit`; a normal iterator end without a terminal would drop the buffer and finalize as `client_disconnected` while the client is still connected. — false: every `_run` path ends in `yield from finish(...)` (18 call sites, `pipeline.py:572-1058`) and `finish()` unconditionally yields exactly one terminal, so a terminal-less normal end is unreachable. → reject.
- BH2-9 `api/app/ask_log.py:149-156` — finalize rows hardcode `degraded=False`, `support_out_of_context=0`, `dropped_exceptions=0`, `gate_outcome=None`, so degraded/crashed runs look clean. — false: those fields exist only on `PipelineResult` (`pipeline.py:178-184`), which does not exist for an abandoned stream, and no buffered event carries them; the Design Notes define the aborted row as buffered payloads plus `usage={}`. → reject.
- BH2-10 `api/app/ask_log.py:59-65` — the non-UUID `_user_uuid` fallback has no test; the malformed-id test VG-3 cited at `test_stream_contract.py:2064` does not exist. — low — verified; `require_user` accepts any non-empty `sub` string, so the guard is on the API surface; one unit test covering both the UUID and non-UUID inputs → patch.
- BH2-11 `api/tests/test_migrations.py:573-590` — the lock test asserts the lock is free immediately after `first.close()`, but libpq sends Terminate and closes the socket without waiting for the backend to exit, so the session-lock release is asynchronous. — low — verified; poll the post-close assertion with a bounded deadline → patch (grouped with EC2-2).
- BH2-12 `api/tests/test_stream_contract.py:1492-1510` — the route-level `test_an_invalid_field_is_a_standard_422` is not extended with the new `conversation_id` input, so the matrix row's "422 / standard validation envelope" for an invalid id is only exercised at model level. — low — verified; add the `conversation_id` case to that parametrization → patch (grouped with BH2-13).
- BH2-13 `api/tests/test_stream_contract.py:135-140` — the invalid-`conversation_id` entry added to `test_bad_bodies_are_rejected` runs `AskRequest.model_validate` only, never the app. — low — verified; grouped with BH2-12 → patch.
- BH2-14 `api/app/ask_log.py:53` — `_TERMINALS` re-declares `rag.contracts._TERMINALS` (:602); a terminal type added to the contract would not be buffered by the writer. — low — verified; import the contract's set so the two cannot drift → patch.
- BH2-15 `api/db/migrations/0010_pipeline_log.sql` — the header has no PII/retention note although the table stores `question`, full `parts`/`claims`/`retrieval` JSONB and `user_id`. — low — carried (BH-11: the spine's purge policy is project/ops-level, already deferred for `ingest_jobs`/`upload_urls`); defer (one entry appended, covering BH-11 and BH2-15).
- EC2-1 `api/app/routes/ask.py:149-151` — the lock query can raise (dropped/failed connection); unlike `build_ask_services` and `build_env`, which normalize any exception to the `misconfigured()` 500 envelope, the route only closes the conn and re-raises, so the client gets a plain 500 outside the envelope. — medium — verified; wrap the lock call and raise `misconfigured()` with the cause logged → patch.
- EC2-2 `api/tests/test_migrations.py:589-590` — same lock-release timing claim as BH2-11. — low — verified; grouped with BH2-11 → patch.
- EC2-3 `api/rag/pipeline.py:396-406` — `_exhausted` is assigned but never read (dead state). — low — verified; grouped with BH2-1/VG2-Other → patch.
- VG2-1 `api/app/deps/ask.py:94` — `conn.autocommit = True` is never asserted; `_FakeDbConn` (`test_stream_contract.py:550-557`) accepts it silently and no test reads it, so deleting the line keeps the suite green while production would roll back every row (no `commit()` exists). — medium (pre-verified) → patch.
- VG2-2 `api/app/ask_log.py:248-250` — the `mark_internal()` call site in `logged_frames` is never exercised: the direct test calls the writer method and the route's failing-INSERT test takes the `write_completed` branch, so dropping the call site would log crashed asks as `client_disconnected`. — medium (pre-verified) → patch.
- VG2-3 `api/tests/test_route_inventory.py::_ask_probe` — `_AuditConn.execute` (:123-145) has no `_LOCK_SQL` branch, so the lock returns None → `_lock_conversation` false → the route 409s before `build_env`; the probe's `corpus_as_of` query never runs and the audit still passes (it only requires status not in (401,403) and one statement). — medium (pre-verified) → patch.
- VG2-Other `api/rag/pipeline.py:382` — the `PipelineRun` docstring contradicts the changed `result` property. — low — verified; grouped with BH2-1/EC2-3 → patch.

Routing (pass 2, survivors by shared root cause):
- **patch** — VG2-1 (medium): autocommit is unasserted; the log row would silently roll back.
- **patch** — VG2-2 (medium): the writer's `mark_internal` call site is unexercised.
- **patch** — VG2-3 (medium): the route audit no longer reaches the ask handler body.
- **patch** — EC2-1 (medium): a lock-query failure escapes the error envelope.
- **patch** — BH2-1, VG2-Other, EC2-3 (low): stale `PipelineRun` contract and dead `_exhausted`.
- **patch** — BH2-2 (low): trust-boundary doc omits the lock key.
- **patch** — BH2-4, BH2-5 (low): two wrong migration-header comments.
- **patch** — BH2-10 (low): the `_user_uuid` fallback is untested.
- **patch** — BH2-11, EC2-2 (low): the lock-release assertion is timing-dependent.
- **patch** — BH2-12, BH2-13 (low): an invalid `conversation_id` never reaches the app's 422 test.
- **patch** — BH2-14 (low): duplicated terminal set.
- **defer** — BH-11, BH2-15 (low): retention/PII for `pipeline_log`.
- Rejected — BH2-3, BH2-7 (carried); BH2-6, BH2-8, BH2-9 (false).

## Design Notes

- **Why buffer:** `validate_stream` forbids an error after a claim; the terminal is generated after all claims, so writing there and flushing afterwards lets a failed INSERT replace it with an allowed error.
- **Why an advisory lock:** Cloud Run runs several instances; an in-process lock misses cross-instance collisions. A session lock rides the per-request connection and dies with it. Autocommit is required because today the connection would otherwise leave the INSERT uncommitted (rolled back on close) and a failed read would poison the transaction.
- **Why a response subclass:** with uvicorn's ASGI 2.3, Starlette cancels `stream_response` on disconnect and returns normally; only an override `finally` is deterministic. `run_in_threadpool` is safe because anyio waits for the in-flight `next()` before cancellation propagates.
- **Disconnected rows:** partial data from buffered events; `usage={}`; a completed row already written is never overwritten. An internal exception in `logged_frames` sets `error_code="internal"` before re-raising; only an abandoned stream yields `client_disconnected`. A failed `write_completed` INSERT is a third case: the client already receives the synthetic `error{internal}`, and the writer is settled with no row — retrying there could persist the buffered terminal's fields or replace a real pipeline `error_code` with `"internal"`.
- **Skills:** load `supabase-postgres-best-practices` before the migration and `python-testing-patterns` before the tests; `claude-api`, `frontend-design`, `qdrant-search-quality` do not apply.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests` — pass
- `python -m pytest -q tests` (repo root) — pass
- `PYTHONPATH=api uv run --locked --project api python scripts/export_openapi.py --check` — no diff after regenerating `api/openapi.json`; `npm run gen:types` from `web/` — updated `web/lib/api-types.ts`
- `uv run --locked --project api python scripts/migrate.py --dir api/db/migrations` against dev — table and indexes present (the CI `integration` job also migrates and runs `api/integration_tests/`)
