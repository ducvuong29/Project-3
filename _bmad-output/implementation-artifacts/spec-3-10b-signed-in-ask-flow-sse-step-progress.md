---
title: 'Story 3.10b: signed-in ask flow — sse.ts, submit, user bubble, step progress, announcer'
type: 'feature'
created: '2026-11-12'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'cd763d93f016acbe955aeb28edc80b5bdef9e5f8'
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/EXPERIENCE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** After 3.10a a signed-in citizen can type a question but cannot send it: there is no send control, no `web/lib/sse.ts`, no user bubble, no two-phase progress and no handling for busy, offline or expired-session submits.

**Approach:** Flip `ASK_ENABLED`, add `web/lib/sse.ts` (POST `/v1/ask` via `fetch` + stream reader, parse and validate each `AskEvent`, dispatch to the shell), and render an in-memory thread on screen A: user bubble → `step-progress` wait block → terminal outcome, with one persistent hidden polite announcer. Remainder of Story 3.10 after the owner split (2026-11-10); the answer card is Story 3.11.

**Owner decisions (2026-11-12):** (1) Until 3.11, a terminal replaces the wait block with a minimal neutral placeholder turn: `final` shows `trust_summary.emoji` + `label` and `trust_summary.text` verbatim, nothing else (`answer_status`, `message_vi` and other fields ignored until 3.11); `error` shows `message_vi` verbatim. 3.11 replaces it with the answer card / failure turn. (2) Every ask sends `history: []` (independent questions); 3.13 adds last-3-turns history with persistence and the refused-follow-up rule. (3) Spec kept whole above the 1600-token target (≈2600).

## Boundaries & Constraints

**Always:** All copy in `web/lib/strings.ts` (copy-lint dirs already cover `app/page.tsx` and `components/citizen`); contract types only from `@/lib/api-types`. Request body: `{question: trimmed NFC, domain, history: []}` only — `rung`, `eval_mode`, `question_date`, `debug` are never sent. Domain is read at submit time, validated against loaded options (unknown → `null` and "Tất cả" re-pressed), and applies to that question only; changing it never re-runs a shown turn. No claim/gap text is rendered (buffered for 3.11). Focus never leaves the textarea on submit or terminal. Abort the stream on unmount.

**Never:** No answer card, trust label header, citation chips, gap block or full failure-turn UI (3.11/3.12); no conversation persistence or `conversation_id` (3.13); no new runtime dependency (no EventSource polyfill, no zod); no optimistic answer or typing prose; no edit to planning docs or API code.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Send | text "  Ly hôn…  ", Ctrl/Cmd+Enter or send button | busy at once; on the 2xx response (stream open) the composer clears only if it still holds the sent text, the user bubble with the trimmed text appears and the wait block shows "Đang tra cứu" | pre-response failure: no bubble, composer untouched |
| Empty / whitespace | "   " | nothing sent, no bubble | N/A |
| IME Enter | `isComposing` / keyCode 229 with Ctrl | not a submit | N/A |
| Phases | `status{split\|retrieve\|rerank\|generate}` then `status{check}` | "Đang tra cứu" active → "Đang kiểm tra căn cứ" active, first marked done | N/A |
| Retrieved | `retrieved{articles}` | chips (title) under "Điều luật đang được xem xét", `aria-live="off"` | N/A |
| Final | `final{trust_summary.label}` | wait block replaced by placeholder turn (emoji + label + text verbatim); announcer "Đã có câu trả lời. Nhãn: {label}." | N/A |
| Stream error | `error{message_vi}` terminal | wait block replaced by placeholder turn with `message_vi` verbatim; announcer "Chưa trả lời được, thử lại" | N/A |
| Clarify | `clarify{question_vi}` terminal (pre-cut, never emitted; defensive) | placeholder turn with `question_vi` verbatim; busy ends; no announcement beyond the turn | N/A |
| Other events | `meta`, `parts`, `claim`, `gap`, `debug` | validated, then ignored (claim/gap not rendered until 3.11) | unknown `type` → contract break |
| Busy | turn in flight, user types / presses send | textarea editable; send stays enabled with `aria-disabled="true"`; each press re-announces "Đang xử lý câu trả lời trước" via the persistent announcer (clear then set); no request | N/A |
| Server busy (mock-only backstop) | HTTP 409 `conversation_busy` | no bubble, composer untouched, envelope `message_vi` in `role="status"` | N/A |
| Other HTTP error | 403/422/500/503, envelope or FastAPI `{detail}` | no bubble, composer untouched, envelope `message_vi` if present else new "Chưa gửi được câu hỏi. Thử lại." in `role="status"` | never the upload copy |
| Offline | `fetch` throws before response | composer untouched, "Không có kết nối mạng. Câu hỏi của bạn vẫn được giữ." in `role="status"` | N/A |
| Mid-stream drop | `reader.read()` rejects (not `AbortError`) | failure placeholder turn with the offline copy; announcer "Chưa trả lời được, thử lại" | N/A |
| Unmount | component unmounts mid-stream | stream aborted; no state set, nothing announced | N/A |
| Expired | HTTP 401 | no bubble; `writeDraft({question, domain, returnTo: ROUTES.home})`, `router.push(\`${ROUTES.login}?reason=expired\`)` | login shows the existing expired alert |
| Contract break | malformed JSON, wrong `schema_version`, non-increasing `seq`, unknown `type`, stream ends without terminal | same as stream error with the registry failure text; `console.error` contract log | N/A |

</frozen-after-approval>

## Code Map

- `web/lib/citizen/limits.ts:8` -- `ASK_ENABLED = false` → `true`; update `web/tests/citizen/limits.test.ts:35` and `web/tests/citizen/signed-in.test.tsx:78` (asserts no send button — invert); its `vi.mock("@/lib/api", () => ({ apiFetch }))` at `:23` must also provide whatever `sse.ts` imports (or mock `@/lib/sse`). Reuse `clampQuestion`, `isImeEnter`, `questionLength`.
- `api/rag/contracts.py:602` -- terminals are `final`, `clarify`, `error`; `debug` precedes the terminal.
- `web/components/citizen/question-composer.tsx` -- `handleKeyDown` already detects Ctrl/Cmd+Enter (only `preventDefault`s); add `onSubmit` + `busy` props, wire send button `onClick`, `aria-disabled` when busy (never `disabled`).
- `web/components/citizen/citizen-home.tsx` -- owns `question`/`domain` state and draft restore; add the thread (`turns[]`), busy flag, status message and announcer; `EmptyState` only when no turns.
- `web/lib/api.ts:44,57` -- reuse `apiBase()`; export the private `accessToken()` and `envelopeError()`; `apiFetch` is JSON-only so `sse.ts` does its own `fetch`. `envelopeError` falls back to `UPLOAD_ALERTS.generic` (upload copy) — `sse.ts` must substitute the citizen fallback when `code` is null.
- `api/app/routes/ask.py:136-145` -- body validation errors return FastAPI `{detail}` 422 (no `message_vi`); `api/app/errors.py:34-44` envelopes for 401/403/500/503.
- `web/lib/api-types.ts:1092-1102` -- `AskEvent` union and per-type aliases; `Step` = `split|retrieve|rerank|generate|check`; `schema_version` const 4; `AskRequest` (`history` max 3, `conversation_id` nullable).
- `api/app/routes/ask.py:158` -- pre-stream 409 `conversation_busy`; `api/app/errors.py:43` 401 `unauthorized` with JSON envelope.
- `web/lib/auth/draft.ts`, `web/lib/auth/strings.ts:64,101` -- `writeDraft`, `LOGIN_ALERTS.expired`, `ROUTES`; `web/app/auth/login/login-form.tsx:96` already reads `reason=expired`.
- `web/lib/strings.ts:161-216` -- `UPLOAD_ALERTS.network` holds the offline string; add `CITIZEN_ASK` (phases, retrieved heading, busy — same text as `api/rag/messages_vi.py:69`, announce-ready template, announce-failure "Chưa trả lời được, thử lại", send-failed fallback, user-bubble label) — reference the network string rather than duplicating it.
- `web/e2e/fake-backend.mjs` -- add a `POST /v1/ask` handler beside the `/v1/domains` one (`:200`) streaming a scripted SSE sequence, with a 401 switch.
- `web/tests/deps.test.ts` -- unchanged; it is the guard for the no-new-dependency rule.
- DESIGN.md:537 / EXPERIENCE.md:232,255-260 -- `step-progress` and `user-bubble` component rows.

## Tasks & Acceptance

**Execution:**
- [x] `web/lib/strings.ts` -- add `CITIZEN_ASK` registry -- single copy source.
- [x] `web/lib/sse.ts` -- `ask(request, {signal, onEvent})`: POST JSON with bearer token, map non-2xx to typed errors (401 → `AskUnauthorizedError`, other → `ApiEnvelopeError`), `fetch` throw → `ApiNetworkError`; read `text/event-stream`, split frames on blank line, join `data:` lines, `JSON.parse`, validate envelope (`type` in union, `schema_version===4`, string `request_id`, strictly increasing integer `seq`), dispatch; missing terminal → contract error -- named deliverable.
- [x] `web/lib/citizen/use-ask.ts` -- hook holding turns, phase, retrieved, busy, announcement; one in-flight request; maps steps to two phases -- keeps `citizen-home` thin.
- [x] `web/components/citizen/user-bubble.tsx`, `step-progress.tsx`, `ask-announcer.tsx`, `outcome-placeholder.tsx` (neutral turn, replaced in 3.11) -- component rows from DESIGN/EXPERIENCE; spinner `motion-reduce:hidden` with static glyph fallback; neutral skeleton.
- [x] `web/components/citizen/question-composer.tsx`, `citizen-home.tsx`, `web/lib/citizen/limits.ts`, `web/lib/api.ts` -- wire submit/busy/domain validation; export token + envelope helpers.
- [x] `web/tests/citizen/limits.test.ts`, `signed-in.test.tsx` -- flip the `ASK_ENABLED`/no-send-button assertions; fix the `@/lib/api` mock.
- [x] `web/tests/citizen/sse.test.ts`, `ask.test.tsx` (jsdom, mocked `fetch` with `ReadableStream`) -- every I/O matrix row, chunk boundaries splitting a frame, CRLF frames.
- [x] `web/e2e/fake-backend.mjs`, `web/e2e/citizen-ask.spec.ts` -- signed-in ask at 320 px and 1280 px, axe clean, no horizontal scroll.

**Acceptance Criteria:**
- Given a wait block, when rendered, then only the two phase strings sit inside `role="status" aria-live="polite"`, and the announcer is a separate persistent visually hidden polite region outside it.
- Given any terminal, when it arrives, then `document.activeElement` is still the textarea.
- Given `prefers-reduced-motion`, when waiting, then no animated spinner is visible and a static glyph shows.
- Given a shown turn, when the domain chip changes, then no request fires and the shown turn is unchanged; the next send carries the new domain.
- Given the component conformance check, when tests run, then `user-bubble` and `step-progress` match their DESIGN.md/EXPERIENCE.md rows (right-aligned bubble, two steps, chips `primary-tint`).

## Design Notes

- `EventSource` cannot POST or set headers, hence `fetch` + `body.getReader()` + `TextDecoder({stream:true})`; a frame may span chunks and use `\r\n`.
- Refresh with an expired session already renders the guest home (server `getClaims` fails); the typed question lives only in React state, so the "refresh" half of the epic AC is covered by the existing draft flow — 3.10b handles the submit-time 401.
- Busy is client-side (one in-flight turn); server 409 is the backstop.
- Skills: load `frontend-design` before `web/` UI work. `python-testing-patterns`, `supabase-postgres-best-practices`, `qdrant-search-quality`, `claude-api` do not apply (no API/Python change).

## Verification

**Commands:**
- `cd web && npx vitest run` -- all pass
- `cd web && npx tsc --noEmit && npx eslint . && node scripts/lint-tokens.mjs` -- clean
- `cd web && npx playwright test e2e/citizen-ask.spec.ts e2e/citizen-home.spec.ts` -- pass
- `python -m pytest -q tests` (repo root) -- pass

## Implementation Notes

## Spec Change Log

## Review Triage Log

| ID | Finding | Verdict | Evidence |
|---|---|---|---|
| BH-1 | Post-terminal stream is not fenced: a fast re-submit overwrites `abortRef` and late events/errors from the old stream can append to the new turn | medium — patch | Verified: `sse.ts` keeps reading after `final`, `use-ask` has no controller fence; a reset right after the terminal reaches the `opened` catch and appends a failure turn (same root cause as VG-3). Grouped with BH-4/EC-7/VG-3. |
| BH-2 | `nextId()` mutates a ref inside `setTurns` updaters, which React may double-invoke in StrictMode | low — patch | Verified: ids can skip in dev StrictMode but stay unique, so no user-visible harm; the fix is a direct allocation move, no surface change. |
| BH-3 | No idle timeout or user cancel; a stalled stream leaves `busy` true forever | maybe-false — defer | The reader does stay pending on a live-but-silent connection, but the API always terminates the stream (generation/check timeouts raise an `error` terminal), so reachability requires a stalling middlebox; a client timeout is not defined by this story. Deferred with what would settle it. |
| BH-4 | Frames after `final`/`clarify`/`error` are still validated and dispatched; two terminals produce two outcome turns | medium — patch | Verified in `sse.ts` dispatch loop. Grouped with BH-1/EC-7/VG-3 under post-terminal handling. |
| BH-5 | Envelope-only validation lets malformed payloads crash render or be misreported as a network error | false | Verified: `RetrievedEvent.articles` and `FinalEvent.trust_summary` are required Pydantic fields, so the API cannot emit them missing; the spec's Code Map pins validation to the envelope fields. |
| BH-6 | Citizen fallback keyed on `code === null`, so an envelope with `code` but no `message_vi` would show the upload copy | false | Verified: `ApiError.message_vi: str` is required and every envelope is built from it (`api/app/errors.py`); the only no-`message_vi` body is FastAPI `{detail}`, whose `code` is null and is substituted. No reachable body can hit the upload copy. |
| BH-7 | A 2xx response is trusted as SSE without a Content-Type check and a BOM is not stripped | false | Verified: `ask.py` always emits `text/event-stream` with LF frames; any non-SSE 2xx ends without a terminal and already becomes the specified contract-break failure text. |
| BH-8 | `EVENT_TYPES` re-lists the union by hand with no compile-time exhaustiveness check | false | The schema pin (`SCHEMA_VERSION` typed as `AskEvent["schema_version"]`) makes any contract change that adds an event type break the build or the pinned version; a same-schema unknown type is a contract break by definition. |
| BH-9 | Frames dispatch on `data.type`; the SSE `event:` name is ignored and `request_id` is not checked for constancy | false | Verified: the API writes `event: {event.type}` with matching `data.type`; the frozen matrix pins validation to type/schema_version/request_id/seq only. A spliced stream is not a reachable product state. |
| BH-10 | Mid-stream failures reuse the offline copy that promises the question is kept, though the composer was cleared | false | The frozen I/O matrix mandates exactly that copy for a mid-stream drop; changing it would edit the spec. The sent question remains visible in the user bubble. |
| BH-11 | `CITIZEN_ASK.busy` duplicates the server's `conversation_busy` literal with only a comment tying them | low — reject | Developer-only drift risk; a fix needs a cross-language contract check, which is more than a direct correction and beyond this story. |
| BH-12 | Busy is only `aria-disabled`; a sighted user sees no change until the stream opens | false | The frozen matrix deliberately keeps the send control enabled with `aria-disabled="true"` and shows the wait block only on stream open; no visual busy state is specified. |
| BH-13 | No scroll management; appended turns can render behind the sticky composer at 320 px | maybe-false — reject | Whether a turn falls outside the viewport needs a runtime bounding-box measurement at 320 px; if true the impact is low (the user scrolls) and the fix adds scroll/focus behavior the spec does not define. |
| BH-14 | The `final` variant of the placeholder lacks `break-words whitespace-pre-wrap`, unlike the message variant | low — patch | Verified: long unbroken backend text can overflow the card; direct utility-class correction. |
| BH-15 | `aria-live="off"` on the retrieved wrapper is a no-op because it has no live ancestor | false | The chips deliberately sit outside the `role="status"` region, so they announce nothing, which is the intent; the attribute itself is mandated by the frozen matrix. |
| BH-16 | The fake-backend `ask-unauthorized` switch is never exercised by e2e | false | The Expired matrix row is covered by the unit test (draft write plus login redirect); the task only required the fake-backend switch, which exists. |
| BH-17 | The meta fixture pairs `question_date: 2025-06-01` with `question_date_source: "today"` | false | `meta` is validated then ignored by the shell; no behavior or test reads `question_date`, so the fixture inaccuracy masks nothing. |
| BH-18 | axe and horizontal-scroll checks run only after the terminal, never on the wait block | low — reject | No violation is demonstrated; auditing a ~480 ms transient block adds the same timing fragility as EC-9, and the wait block uses the same audited tokens/components. |
| BH-19 | The Other-events matrix row lacks `parts`/`debug` frames and 403/500/503 responses are untested | low — patch | Verified coverage hole versus the spec's own "every I/O matrix row" claim; direct test additions. Multibyte UTF-8 chunk splitting is a robustness extra, not a matrix row. |
| BH-20 | The frozen text says claim/gap are "buffered for 3.11" but they are discarded, and "validated" means envelope-only | false | The frozen matrix's operative row says claim/gap are "validated, then ignored"; the parenthetical defers their UI to 3.11, and the Code Map pins envelope-level validation. |
| BH-21 | The Acceptance Criteria cover only 5 of the 17 matrix rows | reject | The fix would edit this build's spec; matrix rows are verified by tests as required by step-03. |
| BH-22 | The Design Note's "refresh is covered" claim is asserted rather than shown | reject | The fix would edit this build's spec; the draft flow is the pre-existing mechanism the note describes. |
| BH-23 | `eval/runs/bm25-validate-2026-11-09.json` is unrelated to this story and lacks provenance | defer | Pre-existing untracked artifact (dated 2026-11-09, present before this story's baseline); owner should commit it with a run command or drop it. |
| BH-24 | A test pairs the "Lao động" domain with a divorce question | low — patch | Test-clarity only; direct fixture-text correction. |
| BH-25 | The "never the upload copy" assertion hardcodes the upload string | low — patch | Direct correction: import `UPLOAD_ALERTS.generic` so the boundary assertion tracks the registry. |
| EC-1 | A CR-only blank line at EOF drops the terminal and produces a false contract failure | false | Verified: `ask.py` writes LF-only frames and CRLF streams are handled; a CR-terminated blank line at EOF is not reachable from the API. |
| EC-2 | A `retrieved` event without an `articles` array throws while rendering | false | `RetrievedEvent.articles` is a required Pydantic list; the API cannot emit it missing. |
| EC-3 | A `final` event without `trust_summary` throws or is misreported as offline | false | `FinalEvent.trust_summary` is a required Pydantic model; unreachable. |
| EC-4 | A consumer `onEvent` throw is rewrapped as `ApiNetworkError` | false | The only consumer path dereferences fields the server contract guarantees, so no throw is reachable; the contract-error path is covered for malformed frames. |
| EC-5 | Envelope `message_vi` presence disagrees with `code` presence | false | Same defect as BH-6; verified unreachable because `ApiError.message_vi` is required and `{detail}` carries no code. |
| EC-6 | Submitting while `/v1/domains` is loading (restored draft domain) sends null and resets the chip | low — reject | This is the frozen rule applied literally: a value not in the loaded options is unknown and becomes null; the window is the initial fetch and a fix needs a readiness branch the spec does not define. |
| EC-7 | Frames after the terminal are dispatched, duplicating outcome turns | medium — patch | Same root cause as BH-1/BH-4/VG-3; grouped into the post-terminal handling patch. |
| EC-8 | A send press while busy with an emptied composer is silently ignored; the busy message is not re-announced | medium — patch | Verified: `citizen-home.handleSubmit` returns on empty text before reaching `ask.submit`, so after the stream opens a busy press produces no announcement, contrary to the Busy matrix row that says every press re-announces. Direct reorder fix. |
| EC-9 | The e2e asserts transient wait UI while the fake final can arrive first | low — patch | Timing-dependent only; a wider per-event delay or a release gate removes the race with a one-value change. |
| VG-1 | Start-of-submit resets (`status`, `phase`, `retrieved`) are untested, so deleting them stays green | low — patch | Pre-verified by the verification-gap layer; test-only addition. The code itself has the resets. |
| VG-2 | Busy re-announcement is only asserted as text presence, not as a clear-then-set live update | low — patch | Pre-verified: the text is already `CITIZEN_ASK.busy` from the first press, so a mutation-observer assertion is needed to prove the repeat announcement. |
| VG-3 | A stream failure after a terminal is reported as a failure turn and announcement on top of the shown answer | medium — patch | Verified: `sse.ts` maps the read rejection to `ApiNetworkError` without consulting `terminal`, and `use-ask` appends a failure turn because `opened` is true. Grouped with BH-1/BH-4/EC-7; stopping the read at the terminal fixes it. |
| VG-4 | The ask fallback is keyed on `code === null`, not on `message_vi` presence | false | Same defect as BH-6; verified unreachable from the API's required `message_vi`. |
