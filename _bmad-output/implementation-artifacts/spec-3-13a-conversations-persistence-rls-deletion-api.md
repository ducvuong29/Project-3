---
title: 'Story 3.13a — Conversations persistence, RLS & history deletion API'
type: 'feature'
created: '2026-11-13'
status: 'done'
baseline_commit: 'c9d374d782b29be713421ddc042c22e4a0acf510'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/api/db/migrations/README.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Asks are logged to `pipeline_log` but no conversation history exists: there are no `conversations`/`messages` tables, `conversation_id` ownership is never checked, and a citizen cannot list or delete their history (FR-19 persistence, FR-20, NFR-1).

**Approach:** One migration creates both tables with per-user RLS; `/v1/ask` appends each completed turn (user + assistant message) in one transaction and backfills `pipeline_log.message_id`; new signed-in routes list, read, page and delete conversations and delete all history. Account deletion is cut (owner decision 2026-11-13); planning docs are synced in this PR. Web UI (G6 panel, dialogs, change password) is Story 3.13b.

## Boundaries & Constraints

**Always:**
- Migration `0011_conversations_messages.sql` follows `api/db/migrations/README.md`: `conversations(conversation_id uuid PK, user_id uuid NOT NULL FK auth.users ON DELETE CASCADE, title text NOT NULL, created_at, updated_at)`; `messages(message_id uuid PK, conversation_id FK ON DELETE CASCADE, user_id uuid NOT NULL FK auth.users ON DELETE CASCADE, role CHECK in ('user','assistant'), content text NOT NULL, answer_status CHECK in (fully,partial,refused) NULL, error_code text NULL, citations jsonb NOT NULL default '[]', answer_payload jsonb NULL, corpus_as_of date NULL, created_at)`. RLS on both; one policy each `TO authenticated USING/WITH CHECK (auth.uid() = user_id)`; no `anon` access. Indexes: `conversations(user_id, updated_at desc)`, `messages(conversation_id, created_at, message_id)`, `pipeline_log(conversation_id)`, `pipeline_log(user_id)`. `pipeline_log.question` and `user_id` become nullable.
- The API keeps the direct `DATABASE_URL` connection and scopes every query by `Caller.user_id` explicitly; another user's conversation is indistinguishable from a missing one (404 `conversation_not_found`).
- `POST /v1/ask` with a `conversation_id` the caller does not own → 404 `conversation_not_found` before streaming. Without one, the server-minted id creates the conversation with `title` = full first question (never truncated server-side).
- Append happens after the terminal is produced and before it is yielded, in one transaction: insert/upsert conversation, user message, assistant message, bump `updated_at`, set `pipeline_log.message_id` = assistant `message_id`. If the conversation vanished mid-ask, skip the append, log `conversation_not_found`, and still yield the terminal (stream never fails for this). Any other append failure behaves like the existing log-write failure (synthetic `internal` error).
- Assistant row: `final` → `answer_status`, `citations` (union of claim-event citations, order kept), `corpus_as_of`, `answer_payload = {payload_version: 1, claims, gaps, trust_summary, suggestions, status_counts, interpretation, reminders[3]}`; `error`/`clarify`/non-Vietnamese `final` → `answer_status=null`, `error_code` when present, `content` = the shown `message_vi`/`question_vi`. Client-disconnected asks are not appended.
- Stored assistant replies are display-only: no pipeline stage reads `messages`; client-sent `history` stays authoritative (FR-19).
- `GET /v1/conversations` → caller's conversations newest `updated_at` first with `{conversation_id, title, created_at, updated_at, last_answer_status}`. `GET /v1/conversations/{id}` → one conversation or 404. `GET /v1/conversations/{id}/messages?cursor=&limit=` → oldest-first page, opaque base64url cursor of `{created_at, message_id}`, `has_more`; malformed cursor → 422.
- `DELETE /v1/conversations/{id}` → 204; deletes it and its messages and anonymizes `pipeline_log` rows of that conversation (`question=null, user_id=null`, keep `request_id`). `DELETE /v1/conversations` → 204, same for all of the caller's. Other conversations untouched.
- Owner decision 2026-11-13: self-service account deletion is cut from Project 3 (no route, no `deletion_in_progress`). Planning docs are updated to match in this PR (owner-approved): PRD FR-20 deletion bullet (`prd.md:410,657,677,680,837`) and a revision-log entry, addendum, `epics.md` Story 3.13 ACs + FR20 coverage line, ARCHITECTURE-SPINE contract/error list (`deletion_in_progress` removed; contract table gets `GET /conversations/{id}`, loses `POST /conversations`) + changelog, `EXPERIENCE.md` G6 rows (`:54,243,289,306,319`), and a compass log entry.
- New code copy (owner-approved 2026-11-13): `conversation_not_found` = "Không tìm thấy cuộc trò chuyện.". FR-15 reminders: the three strings of `web/lib/strings.ts:315-319` are added verbatim to `api/rag/messages_vi.py` (owner-approved batch) and stored verbatim in `answer_payload.reminders`.
- Every contract change is in `api/rag/contracts.py` with regenerated `api/openapi.json` + `web/lib/api-types.ts`; new codes get `MESSAGES_VI` copy.

**Never:** No web UI changes beyond regenerated types. No history rail/replay. No `POST /v1/conversations` (asks create conversations). No account-deletion route or Supabase Auth admin call. No Admin route reading conversations. No backfill of pre-existing `pipeline_log` rows (they have no messages). Service-role key never reaches `web/`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| First turn | ask, no `conversation_id`, `final` fully | new conversation titled with the question; 2 messages; log row has `message_id` | N/A |
| Follow-up | ask with own `conversation_id` | 2 messages appended, `updated_at` bumped | N/A |
| Foreign id | A asks with B's `conversation_id` | 404 `conversation_not_found`, no stream, no log row | HTTP error envelope |
| Deleted mid-ask | conversation deleted before append | terminal still streamed; no rows written | logged, not surfaced |
| Error turn | terminal `error{grounding_unavailable}` | assistant row `answer_status=null`, `error_code` set | N/A |
| Busy | two concurrent asks same conversation | second → 409 `conversation_busy` | existing 3.9b lock |
| Bad cursor | `cursor=garbage` | 422 | validation envelope |
| Isolation | B lists/reads/deletes A's conversation | not listed / 404 / 404 | N/A |

</frozen-after-approval>

## Code Map

- `api/db/migrations/0003_profiles.sql:5-17`, `0010_pipeline_log.sql:16-58` -- table/RLS/revoke patterns; pipeline_log has no FKs, no indexes on conversation/user/message.
- `api/app/routes/ask.py:47-53,125-171` -- advisory lock `conversation_busy`; add ownership check before stream.
- `api/app/ask_gate.py:21-26,231` -- mints `conversation_id` when absent; add `conversation_is_new` flag on `ResolvedAsk`.
- `api/app/ask_log.py:98-205,208-249` -- `AskLogWriter.observe/write_completed/finalize`; append hook right after `write_completed` (`:239`); `message_id=None` at `:177`.
- `api/app/deps/services.py:47-88`, `api/app/deps/ask.py:82-117` -- per-request sync psycopg connection (autocommit); use `conn.transaction()`.
- `api/app/deps/auth.py:30-34,112` -- `Caller`, `require_user`.
- `api/app/errors.py:17-40`, `api/rag/contracts.py:160-202,375,541,560-597` -- `ApiErrorResponse`, `ApiErrorCode`, `AskRequest.conversation_id`, claim/final events.
- `api/rag/messages_vi.py:12-72` -- code copy registry; `api/tests/test_messages.py` enforces coverage.
- `api/app/routes/articles.py:17-41`, `api/app/main.py:53-57` -- route pattern and registration.
- Tests to extend (not duplicate): `api/tests/test_migrations.py:398-408,469-560` (`:498` asserts no FK — update), `api/testing/rls_matrix.py` allowlist, `api/tests/test_route_inventory.py:54-67,254+`, `api/tests/test_stream_contract.py:492-552,2194-2398` (fakes, conversation_busy), `api/integration_tests/test_rls_matrix_dev.py:16` (`CLIENT_POLICY_TABLES` add both tables), `test_caller_matrix_dev.py`.
- `scripts/export_openapi.py`, `web` `npm run gen:types`, `scripts/check_contract.py`, `scripts/check_service_role.py` -- contract + web key guard.

## Tasks & Acceptance

**Execution:**
- [x] `api/db/migrations/0011_conversations_messages.sql` -- tables, FKs, RLS, policies, indexes, pipeline_log nullability -- data layer (skill: supabase-postgres-best-practices).
- [x] `api/rag/contracts.py` -- `ConversationSummary`, `ConversationList`, `MessageItem`, `MessagePage`, new code `conversation_not_found` -- one contract.
- [x] `api/rag/messages_vi.py` -- `conversation_not_found` copy + `FR15_REMINDERS` tuple -- registry.
- [x] `api/app/conversations.py` (new) -- store functions: ownership check, append turn + backfill, list, get, page with cursor codec, delete one/all with anonymize -- single DB module.
- [x] `api/app/ask_gate.py`, `api/app/routes/ask.py`, `api/app/ask_log.py` -- new-conversation flag, ownership 404, append after log write.
- [x] `api/app/routes/conversations.py` (new), `api/app/main.py` -- routes + registration.
- [x] Planning docs listed in Always (PRD, addendum, epics, spine, EXPERIENCE, compass) -- remove account deletion consistently -- owner decision 2026-11-13.
- [x] `api/openapi.json`, `web/lib/api-types.ts` -- regenerate.
- [x] Tests: unit (cursor codec, payload builder, append/skip paths, delete/anonymize SQL), `test_migrations.py`, `test_route_inventory.py`, `test_stream_contract.py`, integration `test_rls_matrix_dev.py` + new A/B API isolation test (skill: python-testing-patterns).

**Acceptance Criteria:**
- Given the migration applied, when the RLS matrix runs, then only `conversations`/`messages` have `authenticated` policies and every other table stays deny-by-default for `anon`/`authenticated`.
- Given users A and B on dev Supabase, when B calls list/get/messages/delete on A's data via the API, then nothing leaks and A's data survives.
- Given `check_service_role.py` in CI, when it scans `web/`, then it passes.
- Given a stored assistant message, when any pipeline stage runs, then `messages` is never read.

## Implementation Notes

## Spec Change Log

## Review Triage Log

| # | Source | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|---|
| R1 | VG | Ask-time append SQL only tested against recording stubs | medium | VG pre-verified; no repo test runs `append_turn` on Postgres | patch — fixed |
| R2 | VG | Cursor paging never checked on real rows | medium | VG pre-verified; stub returns rows regardless of cursor | patch — fixed |
| R3 | VG/EC | Conversation deleted mid-ask leaves the late `pipeline_log` row un-anonymized | medium | `write_completed` inserts question/user_id, append returns False, nothing nulls them | patch — fixed |
| R4 | EC | Non-string `message_id` in cursor raises AttributeError → 500 | low | `UUID(123)` raises AttributeError, not in except tuple; one-token fix | patch — fixed |
| R5 | BH/EC | `authenticated` DELETE grant lets direct PostgREST deletes skip anonymization | medium | 0011 grants DELETE with FOR ALL owner policy | patch — fixed (SELECT only) |
| R6 | EC | Anonymization leaves `parts`/`claims`/`gaps` text in `pipeline_log` | medium | `parts` holds sub-questions derived from the user question; frozen intent + epics AC define anonymization as question/user_id only | defer (owner decision) |
| R7 | BH/EC | Non-UUID caller with `conversation_id` gets 404 | false | `require_user` runs first; Supabase `sub` is always a UUID | reject |
| R8 | EC | JWT user missing from auth.users → FK violation fails ask | low | only a just-deleted user with a live token; guard adds a branch | reject |
| R9 | EC | `final` without `corpus_as_of` crashes builder | false | `AskEventFinal.corpus_as_of: AwareDatetime` is required (contracts.py:613) | reject |
| R10 | BH | Append failure rolls back log row and fails ask | false | frozen intent: other append failures behave like a failed log write (no row, synthetic internal) | reject |
| R11 | BH | Title unbounded | false | frozen intent stores the whole first question; question ≤2000 chars | reject |
| R12 | BH/EC | `GET /conversations` unpaged, correlated subquery | low | thesis-scale history; fix adds cursor surface | reject |
| R13 | BH/EC | No composite FK tying `messages.user_id` to conversation owner | low | only the API writes, always with the same user id; fix adds schema surface | reject |
| R14 | BH | Transient DB error reported as `misconfigured` | low | matches existing route pattern; rare | reject |
| R15 | BH | `ask.py` imports private `_user_uuid` | low | developer-only naming; no named breakage | reject |
| R16 | BH | `_without_null_defaults` weakens schema collision check | low | only ignores `default: null`, which FastAPI drops anyway | reject |
| R17 | BH/EC | Delete-all/delete-one race with in-flight ask | low | the vanished-conversation case is R3; a first ask re-creating a conversation after delete-all is a new turn | reject |
| R18 | BH | Cursor not bound to conversation; tz edge cases | false | query is scoped by conversation_id and user_id; decoder rejects naive timestamps | reject |
| R19 | BH/EC | 1 µs app-clock ordering / clock skew | low | turns of one conversation are serialized by the advisory lock and seconds apart | reject |
| R20 | EC | Aborted asks not appended | false | frozen intent: client-disconnected asks are not appended | reject |
| R21 | EC | `last_answer_status` null after an error turn | false | reports the latest turn's label, as the AC "last label" reads | reject |
| R22 | EC | Ownership TOCTOU before lock | false | append re-checks via scoped UPDATE/upsert and skips (+R3 anonymize) | reject |
| R23 | EC | Stale stored payload fails page validation | low | payload_version 1 is the only version; hypothetical | reject |
| R24 | VG | FR-19 guard is a source-text grep | low | convention guard; behavioral check would need pipeline instrumentation | reject |
| R25 | BH | Planning edits lack approval link; account APIs owner unclear | false | owner approved the cut and doc sync in this session (2026-11-13); change-password uses Supabase Auth client-side in 3.13b | reject |

## Verification

**Commands:**
- `PYTHONUTF8=1 python -m pytest -q api/tests` -- expected: all pass.
- `PYTHONUTF8=1 python -m pytest -q tests` -- expected: all pass.
- `PYTHONPATH=api python scripts/export_openapi.py && (cd web && npm run gen:types) && python scripts/check_contract.py --base develop` -- expected: no unexpected diff.
- `python scripts/check_service_role.py` -- expected: pass.
- With dev secrets present: `python scripts/migrate.py --dir api/db/migrations` on dev, then `python -m pytest -q api/integration_tests` -- expected: pass (report skip if secrets absent).
