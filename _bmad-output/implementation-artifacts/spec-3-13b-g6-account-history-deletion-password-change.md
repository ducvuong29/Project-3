---
title: 'Story 3.13b — G6 account panel, history deletion & password change (web)'
type: 'feature'
created: '2026-11-13'
status: 'done'
baseline_commit: '9052757955fd8f61dea70a1cf1a753ed695f22a0'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/wireframes/wireframes-text.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Story 3.13a shipped the conversations API (list/get/delete one/delete all), but a signed-in citizen has no web surface to see their account, change their password, or delete their history (FR-20, UX-DR9 G6, UX-DR10).

**Approach:** Add the signed-in `/account` page (G6) with a read-only email, an inline change-password form, sign-out, and a history section with the privacy line and delete-all; list the caller's conversations there with a per-row delete; reach it from a new "Tài khoản" item in the avatar menu; build one reusable confirm dialog used by every destructive action. The ask flow reuses the server-minted `conversation_id` for follow-ups so one page session is one conversation.

## Boundaries & Constraints

**Always:**
- `/account` is signed-in only: `proxy.ts` redirects a guest to `/auth/login` (with return path), and the page re-checks `getClaims()` server-side like `app/admin/layout.tsx:27-33`. Layout per wireframes G6: H1 "Tài khoản", `Card` account-panel, max 640px, link "Quay lại hỏi đáp" to `/`.
- Email is read from the session claims and rendered read-only; no email-change flow.
- Change password: fields "Mật khẩu hiện tại" (`current-password`), "Mật khẩu mới", "Nhập lại mật khẩu mới" (`new-password`), each with `PasswordToggle`. Client validation reuses `MIN_PASSWORD_LENGTH`/code-point counting from `lib/auth/validate.ts`: short → "Mật khẩu cần ít nhất 8 ký tự" on the new field; mismatch → existing "Mật khẩu nhập lại không khớp." on the confirm field. Server flow: re-authenticate with `signInWithPassword({email, password: current})`; `invalid_credentials` → "Mật khẩu hiện tại không đúng" bound to the current field (`aria-describedby`, `role="alert"`, focus moves there); then `updateUser({password})` mapping `same_password`/`weak_password`/network/429 like `reset-password-form.tsx`. Success → Sonner toast "Đã đổi mật khẩu." and the form resets and collapses.
- Delete-all: button "Xóa toàn bộ lịch sử trò chuyện" opens the confirm dialog; confirm → `DELETE /v1/conversations` via `apiFetch`; success toast; failure → inline error alert, dialog closes, data unchanged.
- Confirm dialog (`AlertDialog` semantics, Radix from `radix-ui`): title names the object, body ends with "Không thể hoàn tác.", buttons "Hủy" + destructive action; initial focus on "Hủy"; Esc cancels; focus returns to the trigger; confirm button disabled while the request is in flight.
- Owner decisions 2026-11-13: (1) the G6 history section lists the caller's conversations from `GET /v1/conversations` — title clamped to 2 lines with the full title as accessible text, `updated_at` as dd/mm/yyyy, a 44×44 delete button per row named "Xóa cuộc trò chuyện [title]"; rows are not links (no open/replay); empty state "Chưa có cuộc trò chuyện nào."; load failure → "Không tải được lịch sử. Thử lại." with a retry button. Delete-one confirm → `DELETE /v1/conversations/{id}`; success removes the row and toasts; 404 also removes the row. After delete-all the list shows the empty state. (2) `useAsk` keeps `meta.conversation_id` of the first turn in memory (never `localStorage`) and sends it as `conversation_id` on later asks and retries in the same mounted session; reload starts a new conversation. A pre-stream 404 `conversation_not_found` clears the kept id and shows the envelope `message_vi` in the status line; the next ask starts a new conversation. `history` stays `[]` (unchanged). (3) Copy batch approved verbatim (listed under Design Notes).
- Every string lives in `web/lib/strings.ts` (new `ACCOUNT` group) or reuses `lib/auth/strings.ts`; `app/account` and `components/account` are added to the copy-lint `SOURCE_DIRS`. Privacy line verbatim: "Lịch sử của bạn chỉ bạn xem được. Bạn có thể xóa bất cứ lúc nào."
- A `<Toaster />` is available on `/account` (Sonner, already an allowed dependency).

**Never:** No account-deletion control, route or Supabase Auth admin call (owner 2026-11-13). No history rail/drawer, no opening or replaying a stored conversation, no `GET .../messages` call, no message rendering. No API or contract changes. No service-role key in `web/`. No `localStorage` of conversations. No ☰ header control.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Guest opens `/account` | no session | redirect to login with return to `/account` | N/A |
| Short new password | 7 code points | field error "Mật khẩu cần ít nhất 8 ký tự", no network call | N/A |
| Wrong current password | `invalid_credentials` | field error on current, `role="alert"`, focus moved | `updateUser` not called |
| Password changed | valid input | toast "Đã đổi mật khẩu.", form reset | N/A |
| Same password | `same_password` | existing "Mật khẩu mới phải khác mật khẩu cũ." on new field | N/A |
| Network failure | fetch throws / 429 | page-level error alert, inputs kept | retry by resubmitting |
| Delete-all confirmed | 204 | success toast | N/A |
| Delete-all fails | 5xx / network | error alert, nothing claimed deleted | dialog closed, retry possible |
| Delete one | confirm on row X | `DELETE /v1/conversations/X`, row removed, toast "Đã xóa cuộc trò chuyện." | 404 → row removed; other error → alert, row kept |
| Empty history | `items: []` | "Chưa có cuộc trò chuyện nào.", delete-all hidden | N/A |
| History load fails | 5xx / network | "Không tải được lịch sử. Thử lại." + retry | retry refetches |
| Follow-up ask | second submit after a `meta` | request carries the first turn's `conversation_id` | N/A |
| Kept id deleted | ask → 404 `conversation_not_found` | status shows envelope text; id cleared; next ask has no id | N/A |
| Esc in dialog | dialog open | dialog closes, no request, focus back on trigger | N/A |

</frozen-after-approval>

## Code Map

- `web/proxy.ts:59-85` -- Next 16 proxy guard; add `/account` unauthenticated redirect next to `inAdmin`; keep matcher semantics.
- `web/app/admin/layout.tsx:27-38` -- server `getClaims()` guard + `<Toaster />` pattern to mirror for `app/account/page.tsx`.
- `web/components/citizen/avatar-menu.tsx:9,30-36` -- Radix `DropdownMenu`; add "Tài khoản" item linking `/account` before sign-out (`CITIZEN_HEADER.accountMenu` already "Tài khoản").
- `web/lib/auth/use-sign-out.ts:11` -- reuse for the G6 "Đăng xuất" button.
- `web/app/auth/reset-password/reset-password-form.tsx:90-115` -- `updateUser` call and error mapping to reuse/mirror.
- `web/components/auth/form-field.tsx`, `password-toggle.tsx` -- field + show/hide; `FormField` error `<p role="alert">` at :59.
- `web/lib/auth/validate.ts:7,38` -- `MIN_PASSWORD_LENGTH`, validation helpers; `web/lib/auth/strings.ts:18-22,84-94` -- existing password copy to reuse.
- `web/lib/supabase/client.ts:16` -- browser client; `web/lib/api.ts:82` `apiFetch` (Bearer, 204 handling, `ApiEnvelopeError`/`ApiNetworkError`).
- `web/lib/citizen/use-ask.ts:147-220,226-304` -- `handleEvent` ignores `meta` today (:219); `run` posts `{question, domain, history: []}` (:252); pre-stream `ApiEnvelopeError` → `setStatus(error.message_vi)` (:296-297). Add a `conversationIdRef`; extend `web/tests/citizen/` ask tests rather than adding a parallel suite.
- `web/lib/sse.ts:129` -- `ask()` body passthrough; `AskRequest.conversation_id` already in types (api-types:632), `AskEventMeta.conversation_id` (:522).
- `web/lib/api-types.ts:64-120,733-745` -- `ConversationList`/`ConversationSummary` types (generated; do not edit).
- `web/components/admin/confirm-dialog.tsx` -- existing native-`<dialog>` confirm; do not modify; new account dialog is Radix AlertDialog (admin migration is out of scope).
- `web/components/ui/` -- only alert/button/card/input/label exist; use `radix-ui` directly for AlertDialog.
- Tests to extend: `web/tests/admin/copy-lint.test.ts:14` (`SOURCE_DIRS`), `web/tests/auth/proxy.test.ts`, `web/tests/citizen/header.test.tsx`/`signed-in.test.tsx` (avatar item); patterns: `tests/auth/reset-password.test.tsx` (mocked `getSupabase`), `tests/admin/documents.test.tsx:35,448-590` (sonner mock, confirm flow).

## Tasks & Acceptance

**Execution:**
- [x] `web/lib/strings.ts` -- add `ACCOUNT` group with approved copy -- single registry (skill: frontend-design for all `web/` UI tasks).
- [x] `web/components/account/confirm-dialog.tsx` (new) -- Radix AlertDialog wrapper: title/body/cancel/action, pending state, focus on "Hủy".
- [x] `web/components/account/change-password-form.tsx` (new) -- inline form, validation, re-auth + `updateUser`, toast, reset.
- [x] `web/components/account/history-section.tsx` (new) -- privacy line, logs line, conversation list with per-row delete, empty/error states, delete-all.
- [x] `web/lib/citizen/use-ask.ts` -- keep and send `conversation_id`; clear on `conversation_not_found`.
- [x] `web/app/account/page.tsx` (new) -- server guard, email, panel, sign-out, back link, `<Toaster />`.
- [x] `web/proxy.ts` -- guest redirect for `/account`.
- [x] `web/components/citizen/avatar-menu.tsx` -- "Tài khoản" menu item.
- [x] Tests: `web/tests/account/*.test.tsx` covering every I/O matrix row; extend copy-lint dirs, proxy, avatar menu and ask-flow tests (skill: none for vitest; follow existing patterns).

**Acceptance Criteria:**
- Given G6 rendered, when inspected, then it shows email read-only, "Đổi mật khẩu", "Đăng xuất", the history section with the privacy line, and no "Xóa tài khoản".
- Given any destructive confirm dialog, when it opens, then focus is on "Hủy" and the body contains "Không thể hoàn tác".
- Given `web/` source, when copy-lint and `check_service_role.py` run, then both pass.

## Implementation Notes

- Implemented by a Sonnet subagent; verified by the orchestrator against the diff (vitest 660/660, typecheck, lint, lint:tokens). e2e not run.
- Return path: the login form had no server-redirect return path, so `?next=` was added to `app/auth/login/login-form.tsx` and `landingFor(role, draft, next)` in `lib/auth/landing.ts` (through `safeReturnTo`; a saved draft still wins).
- `MIN_PASSWORD_LENGTH` exported from `lib/auth/validate.ts`; `AskBody` in `lib/sse.ts` widened with `conversation_id`.
- Empty current password shows "Mật khẩu hiện tại không đúng" without a network call; non-envelope delete-one failure reuses "Chưa xóa được lịch sử. Thử lại.".
- Dialog scrim uses the `bg-scrim` token (palette guard rejects `bg-black`).

## Spec Change Log

## Review Triage Log

| # | Source | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|---|
| R1 | EC | `confirmDeleteAll` ignores `run()` returning false (already pending) and still clears list + toasts | low | `run` returns false on `pendingRef`; caller never checks it; a fast double-activate before rerender reaches it | patch — fixed |
| R2 | EC/BH/VG | `run()` treats 404 as success for delete-all too | low | `DELETE /v1/conversations` never 404s normally; a misrouted 404 would toast success; one-line fix | patch — fixed |
| R3 | EC/BH | Focus lost to body after delete-one (opener row unmounted) and after delete-all (dialog + trigger unmount) | medium | `returnFocus` targets the removed button; delete-all dialog only renders when `items.length > 0`; AC "focus returns" unmet in practice | patch — fixed |
| R4 | EC | Cancel clickable during an in-flight password change; late result writes errors into the collapsed form | low | Cancel button has no `pending` guard; `reset()` runs, then `fail`/`setAlert` fire after await | patch — fixed |
| R5 | VG | `?next=` login round trip untested end to end | medium | VG pre-verified: no `login.test.tsx` case passes `next` | patch — fixed |
| R6 | EC/VG | Non-envelope delete-one failure uses delete-all copy | low | only approved failure copy is "Chưa xóa được lịch sử. Thử lại."; a new string needs owner approval | reject |
| R7 | EC/BH | No 401 → login redirect on history requests | low | proxy guards the page; mid-page expiry is rare; fix adds a branch | reject |
| R8 | EC | Stale `fetchList` response can resurrect deleted rows | false | rows and delete controls only exist after load is `ready`; retry exists only in `error` | reject |
| R9 | EC/BH | History list unpaginated | false | `GET /v1/conversations` is unpaged by design (3.13a R12) | reject |
| R10 | EC/BH | Empty email claim breaks re-auth | low | Supabase email/password accounts always carry `email`; no OAuth in Project 3 | reject |
| R11 | EC/BH | 429 shown as network copy | false | spec mandates mirroring `reset-password-form.tsx` mapping, which does the same | reject |
| R12 | EC/BH | Re-auth issues a new session / auth events | low | same user, intended (Design Notes); no named breakage | reject |
| R13 | EC | No `next === current` precheck | low | server returns `same_password` after one extra round trip; cosmetic | reject |
| R14 | EC/BH/VG | Expired-cookie branch drops `next` for `/account` | low | pre-existing branch; only after session expiry; fix changes shared branch | reject |
| R15 | EC/BH | `?next=/auth/login` loop | false | `safeReturnTo` maps any `/auth/*` to `/` (`landing.ts:22`) | reject |
| R16 | EC/BH | Stale `conversation_id` after sign-out / in-stream not-found | false | foreign/missing id → pre-stream 404 clears the ref (frozen I/O row); server never emits not-found mid-stream | reject |
| R17 | EC | Late `meta` from a superseded turn pins wrong id | false | busy guard serializes asks; only the first meta is kept | reject |
| R18 | BH | Duplicate `<Toaster />` | false | root `app/layout.tsx` mounts none | reject |
| R19 | BH | `en-GB` locale for dd/mm/yyyy | low | works in Node ICU and browsers; cosmetic | reject |
| R20 | BH | `logsNote` promises backend behaviour | false | owner-approved copy; 3.13a anonymizes on delete | reject |
| R21 | BH | Missing tests (weak_password, 429, toggle, subpath) | low | paths mirror tested reset-form mapping; no named defect | reject |
| R22 | EC | Coverage claim vs untested edge paths | low | matrix rows are all covered; listed paths are outside the matrix | reject |

## Design Notes

Approved copy (owner 2026-11-13, verbatim): "Email dùng để đăng nhập.", "Đổi mật khẩu", "Lưu mật khẩu", "Đã đổi mật khẩu.", "Chưa đổi được mật khẩu. Thử lại.", "Lịch sử trò chuyện", "Xóa toàn bộ lịch sử trò chuyện", "Xóa toàn bộ lịch sử trò chuyện?", "Tất cả cuộc trò chuyện và câu trả lời sẽ bị xóa. Không thể hoàn tác.", "Xóa toàn bộ", "Đã xóa toàn bộ lịch sử trò chuyện.", "Chưa xóa được lịch sử. Thử lại.", "Quay lại hỏi đáp", "Khi bạn xóa lịch sử, nhật ký chấm điểm và gỡ lỗi liên quan cũng được xóa hoặc ẩn danh.", "Xóa cuộc trò chuyện này?", "Cuộc trò chuyện và các câu trả lời sẽ bị xóa. Không thể hoàn tác.", "Xóa cuộc trò chuyện", "Đã xóa cuộc trò chuyện.", "Chưa có cuộc trò chuyện nào.", "Không tải được lịch sử. Thử lại.", "Xóa cuộc trò chuyện [title]". Reuse existing: "Hủy", "Thử lại", "Mật khẩu hiện tại không đúng" (new key, AC text), "Mật khẩu cần ít nhất 8 ký tự", "Mật khẩu nhập lại không khớp.", "Mật khẩu mới phải khác mật khẩu cũ.", labels "Mật khẩu hiện tại"/"Mật khẩu mới"/"Nhập lại mật khẩu mới" (AC text).

Re-auth via `signInWithPassword` is the standard way to verify the current password with supabase-js (Supabase's "secure password change" nonce flow emails a code — heavier, and not configured). It refreshes the same user's session; no other side effect.

## Verification

**Commands:**
- `cd web && npm run typecheck && npm run lint && npm run lint:tokens && npm test` -- expected: all pass.
- `cd web && npm run build && cd .. && python scripts/check_service_role.py --build web/.next --source web` -- expected: pass.
- `cd web && npm run e2e` -- expected: existing suite passes.
