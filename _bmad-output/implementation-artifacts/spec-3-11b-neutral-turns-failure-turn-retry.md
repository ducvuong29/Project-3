---
title: 'Story 3.11b: neutral turns — non-Vietnamese text turn, failure turn with cause line and in-slot retry'
type: 'feature'
created: '2026-11-13'
status: 'done'
baseline_commit: '11028cbe74b2e694e010b4df10d898aa6b4657e9'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/EXPERIENCE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** After 3.11a, `error` terminals, non-Vietnamese finals (`answer_status=null`), invalid-label finals and mid-stream drops still render the 3.10b `OutcomePlaceholder`: the non-Vietnamese turn shows the ℹ️ trust summary instead of `message_vi`, errors show raw backend `message_vi`, and nothing offers a retry.

**Approach:** Replace `OutcomePlaceholder` with two turn kinds: a plain assistant text turn (non-Vietnamese `message_vi`; also the pre-cut `clarify` text) and an inline neutral failure turn (`role="alert"`, `<h2>` "Chưa trả lời được, thử lại", at most one registry cause line mapped from `error.code`, "Thử lại" button) that re-asks the stored question+domain into the same slot without a second user bubble. Second half of Story 3.11 (owner split 2026-11-13).

**Decisions (orchestrator, owner delegated 2026-11-13):** (1) Failure turn sources: SSE `error`, non-null status with an unmatched label (contract log kept), null status with null `message_vi` (contract log), and a stream that opened then failed (drop, missing terminal, contract break). Pre-open failures (409 busy, HTTP 409 `corpus_mismatch`, 5xx, offline) keep the 3.10b status-line behaviour, including its envelope `message_vi` — no user bubble exists yet. (2) In the failure turn the cause line comes only from `error.code` via registry constants (unknown code → no line); backend `error.message_vi` and `retryable` are ignored there. Retry is offered for every failure source, including contract breaks, because the cause is invisible to the citizen. (3) "Thử lại" is rendered only while the failure turn is the last turn and goes through the same busy guard as the composer (while busy it stays enabled with `aria-disabled="true"` and only re-announces busy); once a newer question is asked the old failure turn keeps heading + cause line without a button (persistent-history retry belongs to 3.13). (4) Retry: `retry()` (no id) re-asks the question and domain stored on the last turn when it is a failure turn, through the same `submit` internals; the composer draft is untouched; the failure turn is removed inside the mounted-guarded open callback, so progress and the new outcome occupy its slot; a pre-open failure leaves the failure turn in place and shows the status-line message; a 401 saves the composer draft if non-empty, else the retried question, then redirects as 3.10b. (5) Because the pressed button unmounts at stream open, focus moves to the composer textarea then — only if `document.activeElement` is `body`/null (focus was on the removed button); terminals never move focus. (6) Plain text turn announces its text verbatim through the polite announcer (orchestrator choice, revertible); the failure turn keeps `role="alert"` and the polite announcer also says the heading, as EXPERIENCE.md "Analysis error" mandates. (7) `clarify` is pre-cut; its existing path is kept only as a defensive plain-text render, no new tests.

## Boundaries & Constraints

**Always:** New strings are `web/lib/strings.ts` constants (`failureHeading` "Chưa trả lời được, thử lại" with `announceFailure` referencing it, `retry` "Thử lại", three cause lines); no Vietnamese literal in `components/citizen/**` or `lib/citizen/**`. Backend text renders only as text nodes. Neutral surface (`surface-muted`/`border`), no ❌, no `destructive`/red, no `error-alert`. Retry button min 44×44 hit area. The 3.10b busy lock, abort and unmount semantics stay; a retry while busy only re-announces busy.

**Never:** No history persistence, no Version Note/clarify UI beyond plain text, no toast, no API/contract change, no backend change, no new runtime dependency, no change to the 3.11a answer card.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Non-Vietnamese | `final` status null, `message_vi` "Hệ thống hiện chỉ trả lời câu hỏi bằng tiếng Việt." | plain assistant text turn with that text; no label, chip, status line, card; announcer says the text | no log |
| Null status, no text | status null, `message_vi` null | failure turn, no cause line | `console.error` contract log |
| Invalid label | non-null status, label not one of three | failure turn, no cause line | `console.error` contract log |
| Error codes | `error.code` grounding_unavailable / generation_failed / corpus_mismatch | heading + "Chưa kiểm tra được căn cứ của câu trả lời." / "Không tạo được câu trả lời." / "Kho văn bản vừa thay đổi trong lúc trả lời." | backend `message_vi` not shown |
| No cause | `internal`, `layout_unavailable` | heading + button only | N/A |
| Mid-stream drop | stream opened, then network error / no terminal / contract error | failure turn, no cause line; status line unchanged | existing `[ask] stream contract error` log |
| Retry success | press "Thử lại" on last-turn failure | one user bubble total; failure turn replaced by progress then the outcome in the same slot; focus on composer | N/A |
| Retry pre-open fail | busy / 409 / offline on retry | failure turn stays with its button; status line message | as 3.10b |
| Older failure | a newer turn exists after it | no "Thử lại" button | N/A |
| Retry while busy | press between a new submit and its open | busy re-announced, failure turn stays | N/A |
| Retry 401 | 401 on retry | draft = composer text or retried question; redirect; failure turn untouched | as 3.10b |
| Unmount mid-retry | page unmounts before open | no state update, no console error | N/A |
| Unknown code | `error.code` outside the union | heading + button, no cause line | no throw |
| Clarify | `clarify{question_vi}` | plain text turn, no announcement (3.10b) | N/A |
| XSS | backend text `<img src=x onerror=alert(1)>` in `message_vi` | literal text, 0 `img` | N/A |

</frozen-after-approval>

## Code Map

- `web/lib/citizen/use-ask.ts` -- `AskTurn` union `:31-35` (`final`/`message` placeholder kinds → replace with `text{text}` and `failure{cause, question, domain}`); `final` handling `:135-176` (null status currently uses `trust_summary` — switch to `message_vi`); `error` `:177-186`; `clarify` `:187-195`; `submit(question, domain, onOpen)` `:202-281` appends the user turn in `onOpen` `:232-236` — add a retry entry (e.g. `retry(turnId)`) that skips the bubble and removes the failure turn at open; mid-stream catch `:251-264`; pre-open `setStatus` `:266-272`; `finishTurn` `:113-116`.
- `web/components/citizen/citizen-home.tsx:137-157` -- turn map (`UserBubble`/`AnswerCard`/`OutcomePlaceholder`) and `StepProgress` while busy; `handleSubmit` `:95-108` clears the composer at open (retry must not); expose a composer textarea ref for the retry focus move.
- `web/components/citizen/outcome-placeholder.tsx` -- delete; add `plain-turn.tsx` and `failure-turn.tsx`.
- `web/lib/strings.ts:221-234` -- `CITIZEN_ASK` (`announceFailure` = heading, `offline`, `busy`); add `retry` and `causes` keyed by `ErrorCode`.
- `web/lib/api-types.ts:265-288,309-312,753` -- `AskEventError{code,message_vi,retryable}`, `AskEventFinal.message_vi`, closed `ErrorCode` union.
- `web/lib/sse.ts:42-46,214-215` -- contract-error log and missing-terminal throw (reuse, do not change).
- `web/components/citizen/ask-announcer.tsx` -- single polite region (reuse).
- `web/tests/citizen/ask.test.tsx` -- rewrite `:407` (error verbatim → cause line), `:635`, `:704`, `:895`, `:907` placeholder assertions.
- `web/e2e/fake-backend.mjs:206,352-379` -- module-level `scenario`; add `ask-error-then-ok` (first ask `error grounding_unavailable`, next ask a valid final) and `ask-non-vi`. `web/e2e/citizen-ask.spec.ts:70` title still says "placeholder".
- Backend refs (read-only): `api/rag/pipeline.py:563-571`, `api/rag/messages_vi.py:79-84`.

## Tasks & Acceptance

**Execution:**
- [x] `web/lib/strings.ts` -- add `CITIZEN_ASK.retry` "Thử lại" and `CITIZEN_ASK.causes` {grounding_unavailable, generation_failed, corpus_mismatch} with the exact lines above.
- [x] `web/lib/citizen/use-ask.ts` -- new turn kinds, failure sources per Decision 1, `retry(turnId)` per Decisions 3-5, announcements per Decision 6.
- [x] `web/components/citizen/plain-turn.tsx`, `failure-turn.tsx` -- neutral components; delete `outcome-placeholder.tsx`.
- [x] `web/components/citizen/citizen-home.tsx` -- render new kinds, pass `canRetry` (last turn) and `onRetry`, move focus to the composer at retry open.
- [x] `web/tests/citizen/failure-turn.test.tsx`, `ask.test.tsx` -- every matrix row (clarify excepted); retry-after-retry; one bubble after retry; focus stays on terminals; no ❌, no `destructive` class; `role="alert"` only on the failure turn.
- [x] `web/e2e/fake-backend.mjs`, `web/e2e/citizen-ask.spec.ts` -- error→retry→card and non-VN scenarios at 320 px and 1280 px, axe clean.

**Acceptance Criteria:**
- Given the codebase, when searched, then no `OutcomePlaceholder` identifier, import or file remains and placeholder comments/test titles (`use-ask.ts:28-30`, `strings.ts:218-220`, `citizen-ask.spec.ts:12,70`, `ask.test.tsx:704,895,907`) are updated; and given any terminal, the conversation keeps exactly one `<h1>` 
- Given a failure turn, when "Thử lại" is pressed and the retry succeeds, then the DOM contains one user bubble for that question and the outcome sits where the failure turn was.

## Design Notes

- Spec review 2026-11-13 (subagent, 15 findings): accepted 2-12, 14 into Decisions/matrix; rejected 1 (double announcement is mandated by EXPERIENCE.md "Analysis error"), 13 (root pytest is cheap and guards layout), 15 kept as a marked orchestrator choice. Spec ≈2.7k tokens, kept whole: single user goal, split would be artificial.
- Only-last-turn retry keeps "same slot" and "chronological reading" both true without in-list progress placement; most failures are retried immediately.
- Skills: load `frontend-design` before `web/` work; Python/DB/Qdrant/Claude skills do not apply.

## Verification

**Commands:**
- `cd web && npx vitest run` -- all pass
- `cd web && npx tsc --noEmit && npx eslint . && node scripts/lint-tokens.mjs` -- clean
- `cd web && npx playwright test e2e/citizen-ask.spec.ts e2e/citizen-home.spec.ts` -- pass
- `python -m pytest -q tests` (repo root) -- pass

## Implementation Notes

- Implemented by subagent 2026-11-13; `retry(onOpen)` takes no id (Decision 4), internally `run(..., retryOf)`; 401 callback gained `isRetry`. E2E alert assertions are scoped to `main` because Next's route announcer also has `role="alert"`.
- Verification: vitest 584/584, tsc/eslint/lint-tokens clean, Playwright citizen-ask + citizen-home 13/13. Root pytest: 105 pass; the 11 failures are all `OSError: [WinError 6]` from `subprocess` handle inheritance in the agent shell (same with the change stashed) and `test_run_pending_ingest` needs `psycopg` — environment, not this web-only diff.

## Spec Change Log

## Review Triage Log

| # | Source | Finding | Verdict | Evidence | Route |
|---|--------|---------|---------|----------|-------|
| 1 | blind-hunter, edge-case | 401 on retry with a composer draft saves the draft under the retried turn's domain | medium | `citizen-home.tsx` onUnauthorized swaps only `question`, keeps `sentDomain` | patch |
| 2 | edge-case, blind-hunter | Whitespace-only `message_vi` renders a blank text turn | low | Truthiness check only; direct correction with `.trim()` | patch |
| 3 | blind-hunter | `/destructive\|red/` class assertion matches unrelated tokens | low | `failure-turn.test.tsx:215`; direct correction | patch |
| 4 | blind-hunter | No test that focus stays put when it was not on the retry button at open | low | Decision 5 guard untested; test-only addition | patch |
| 5 | blind-hunter, edge-case | `retryable` ignored, retry offered on permanent failures | false | Frozen Decision 2 ignores `retryable` deliberately; epic requires the button on every failure turn | reject |
| 6 | blind-hunter, edge-case | `role="alert"` + polite announcer double-announce; older alerts re-announce | false | EXPERIENCE.md "Analysis error" mandates both; turns keep stable keys so alerts are not re-inserted | reject |
| 7 | blind-hunter, edge-case | Clarify text turn not announced, unlike non-VN text | low | Pre-existing 3.10b behaviour, clarify pre-cut (Decision 7) | reject |
| 8 | blind-hunter | `aria-disabled` retry has no visual disabled state | low | Matches the composer send button (`question-composer.tsx:93`), per EXPERIENCE one-request rule | reject |
| 9 | blind-hunter, edge-case | Mid-stream network drop lost the offline hint | false | Frozen matrix row "Mid-stream drop": no cause line, status line unchanged; epic caps cause mapping at `error.code` | reject |
| 10 | blind-hunter | Superseded failure turns pile up with no action | false | Frozen Decision 3 | reject |
| 11 | blind-hunter, edge-case | `retry` reads `turns` from render closure (stale) | false | `handleRetry` is recreated each render and React flushes discrete events before the next one; `busyRef` guards in-flight | reject |
| 12 | edge-case | Focus moves on body focus that did not come from the retry button | low | Body focus means nothing is focused; moving to the composer is harmless; fix adds state | reject |
| 13 | edge-case | Retry failure/outcome appended at end, not "same slot" | false | Retry exists only on the last turn, so end == slot (Decision 3) | reject |
