---
title: 'Password Reset G4/G5 (1.6b)'
type: 'feature'
created: '2026-10-23'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: de26d96da9c70eb70e55507b7fda979609a0d4be
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-1-6a-login-session-lossless-return.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** G3's "Quên mật khẩu?" link 404s; a user who forgets their password cannot get back in.

**Approach:** Build G4 `/auth/forgot-password` (request a reset link, never revealing existence) and G5 `/auth/reset-password` (set a new password from the link), reusing the 1.6a `/auth/confirm` route for `type=recovery` and the 1.5b/1.6a auth components.

## Decisions

- **Email link (owner, manual):** edit the dev "Reset Password" template to `{{ .RedirectTo }}?token_hash={{ .TokenHash }}&type=recovery`; never a config push. G4 calls `resetPasswordForEmail(normalized, {redirectTo: emailRedirectTo()})`.
- **`/auth/confirm`:** the guard is per type. `type=email` unchanged. `type=recovery` + `verifyOtp({type:'recovery'})` ok → `/auth/reset-password`, carrying the `setAll` cookies and headers; **any** recovery failure (no `token_hash`, no env, error, throw) → `/auth/login?error=reset_link`. Any other or missing type → `?error=confirm_link` (unchanged).
- **G4 copy (wireframe):** H1 "Quên mật khẩu"; body "Nhập email đã đăng ký. Chúng tôi sẽ gửi link đặt lại mật khẩu."; Email (`email`); button "Gửi link đặt lại"; link "Về trang đăng nhập" → G3. Empty → "Nhập email." `[A]`; bad format → "Email không hợp lệ."; focus the field, no call.
- **G4 outcome:** any HTTP response — success, 4xx incl. 429, **and 5xx** — → status "Nếu email tồn tại, chúng tôi đã gửi link đặt lại mật khẩu." in a polite region rendered at mount; the form stays, the email keeps its value, focus stays on the button. Only a no-response failure (`AuthRetryableFetchError` with `status === 0`, or a throw) → alert "Chưa gửi được link. Thử lại." focused. Rationale: auth-js turns 5xx into retryable errors (`fetch.js:22-43`), and Supabase rate-limits and sends mail only for real users, so any distinct HTTP outcome leaks existence. Accepted cost: an outage or exhausted project email quota still says "sent".
- **G4 cooldown (owner, 2026-10-23):** after any outcome that shows the sent status, the button runs `useResendCountdown` (label `VERIFY.resendIn(n)`, `aria-disabled`, the 30 s/10 s/"Có thể gửi lại" milestones), then returns to "Gửi link đặt lại". It applies to every address, so it stays enumeration-safe. A no-response failure starts no countdown.
- **Reset-link alert (G3 and G5):** "Link đã hết hạn, yêu cầu link mới" in the `role="alert"` wrapper, followed inside it by a `Link` "Gửi link mới" → G4; focus goes to the link (a ref), per the epics. Add an optional `action` slot to `AlertMessage` rather than a second component.
- **G3 additions:** `error=reset_link` → the reset-link alert; alert precedence `expired` > `confirm_link` > `reset_link`. `notice=password_reset` → status "Đã đặt mật khẩu mới. Đăng nhập để tiếp tục." (its own flag, not `showConfirmed`). Any alert suppresses both notices; if `password_reset` and `confirmed` are both present, `password_reset` wins. With a session present, G3 keeps the 1.6a behaviour (immediate `replace(landing)`, the new notice and alert are dropped) — accepted, since `signOut` always clears the local session. Drop `prefetch={false}` on the forgot link.
- **G5 arrival:** `getClaims()` once after mount; H1-only until then. Claims → form, focus the H1 (`tabIndex=-1`). No claims and no error, or a non-retryable error, or missing env → the reset-link alert, no form. Retryable error or throw → the network alert (the link may be unused), no form.
- **G5 form:** one field "Mật khẩu mới" (`new-password`, helper "Ít nhất 8 ký tự.", the toggle), **no confirm field** (epics override the wireframe); button "Đặt mật khẩu mới". <8 → "Mật khẩu cần ít nhất 8 ký tự" on the field, focused, no call.
- **G5 access (owner, 2026-10-23):** any session may use G5 (Supabase's documented pattern); G6 (Epic 3) is where the current password is asked.
- **G5 outcome (`updateUser({password})`), checked in this order:**
  - ok → `signOut({scope:'global'})` (owner, 2026-10-23), then `replace('/auth/login?notice=password_reset')`. A returned error or a throw from `signOut` is caught and still navigates; auth-js clears the local session either way (`GoTrueClient.js:3427-3453`), and revoking the other devices is best-effort.
  - `isAuthSessionMissingError(error)` (`code` is undefined for it), status 401/403, or `reauthentication_needed` → the reset-link alert.
  - `same_password` → field "Mật khẩu mới phải khác mật khẩu cũ." `[A]`.
  - `weak_password` → field "Mật khẩu chưa đủ mạnh. Thử mật khẩu khác." `[A]`.
  - retryable, throw or 429 → network alert.
  - other → alert "Chưa đặt được mật khẩu mới. Thử lại." `[A]`.
- **PKCE:** the browser client is PKCE, so `resetPasswordForEmail` also sends a code challenge and leaves a `*-code-verifier` cookie; the `token_hash` link ignores it and the proxy regex excludes it. Tests assert only the email and `redirectTo`.

## Boundaries & Constraints

**Always:** reuse AuthCard, FormField, PasswordToggle, AlertMessage, conformance classes, `aria-disabled` pending, `noValidate`; every string in `lib/auth/strings.ts`; missing env never crashes; known and unknown emails give identical DOM, calls and URL on G4; the draft is never read-modified or cleared.

**Never:** a confirm-password field on G5; G6 change-password; other planning-doc edits than the approved wireframe task; reading `profiles` or the top-level `role` claim; the service-role key; changing `proxy.ts`; network in vitest.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected |
|---|---|---|
| G4 sent | valid email, known vs unknown | one call, identical `innerHTML`/URL, sent status |
| G4 cooldown | after sent, click within 60 s | no second call; "Gửi lại sau Ns"; milestones; re-enables |
| G4 HTTP errors | 429 / 500 (`AuthRetryableFetchError` status 500) | sent status (same DOM as success) |
| G4 no response | retryable status 0 / throw | error alert focused |
| G4 invalid | empty / `lan@` | field error, focus, no call |
| Confirm recovery | `type=recovery` ok / bad token / no `token_hash` / no env / throw | `/auth/reset-password` with cookies / `/auth/login?error=reset_link` ×4 |
| G3 bad reset link | `?error=reset_link` | alert; focus on "Gửi link mới" → G4 |
| G3 after reset | `?notice=password_reset`, no session | status shown, normal form |
| G3 combos | `password_reset`+`reason=expired`; `password_reset`+`error=reset_link`; `password_reset`+`confirmed` | expired banner only; reset-link alert only; password-reset status only |
| G5 arrival | claims / none / missing env / retryable | form, H1 focused / reset-link alert, link focused ×2 / network alert |
| G5 short | 7 chars | field error, no call |
| G5 success | valid, session, draft held | `updateUser`, `signOut({scope:'global'})`, `replace('/auth/login?notice=password_reset')`, draft unchanged |
| G5 signOut fails | error returned / throw | still `replace` to the notice URL |
| G5 errors | `AuthSessionMissingError` / `reauthentication_needed` / `same_password` / `weak_password` / retryable / other | reset-link alert ×2 / field / field / network / generic |

</frozen-after-approval>

## Code Map

- `web/app/auth/confirm/route.ts` -- add the `recovery` branch; keep the `email` branch and its cookie-copy pattern.
- `web/app/auth/login/login-form.tsx` -- `LOGIN_ALERTS.resetLink` (renders a `Link`, not `ResendButton`) + `password_reset` notice in the existing arrival effect and focus effect.
- `web/app/auth/verify-email/{page,verify-email-panel}.tsx`, `web/app/auth/register/register-form.tsx` -- patterns to copy (Suspense page + client form, validation focus, pending refs).
- `web/lib/auth/{strings,validate,redirect}.ts` -- add `FORGOT`, `RESET`, `ROUTES.resetPassword`, `validateForgot`/`validateReset` reusing `EMAIL_PATTERN` and the 8-char rule; `emailRedirectTo()` reused as is.
- `web/components/auth/alert-message.tsx` -- add an optional `action` node rendered inside the alert; existing callers unchanged.
- `web/lib/auth/draft.ts` -- do not touch.
- Tests: `web/tests/auth/{login,confirm-route}.test.ts(x)` show the mocks (`@/lib/supabase/client`, `next/navigation`, `@supabase/ssr` in node env).
- Guards: `tests/test_repo_layout.py` `REQUIRED_FILES` (append-only); `web/e2e/platform.spec.ts` `ROUTES`; `web/README.md` line 24.

## Tasks & Acceptance

**Execution:**
- [x] `web/lib/auth/{strings,validate}.ts` -- strings, routes, validators.
- [x] `web/app/auth/confirm/route.ts` -- recovery branch.
- [x] `web/app/auth/forgot-password/{page,forgot-password-form}.tsx` -- G4.
- [x] `web/app/auth/reset-password/{page,reset-password-form}.tsx` -- G5.
- [x] `web/app/auth/login/login-form.tsx` -- reset-link alert, notice, link prefetch.
- [x] `web/tests/auth/{forgot-password,reset-password}.test.tsx`, extend `login`, `confirm-route`, `validate` -- one test per matrix row.
- [x] `web/e2e/platform.spec.ts`, `tests/test_repo_layout.py`, `web/README.md` -- routes, files, template step, manual checks.
- [x] `_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/wireframes/wireframes-text.md` G5 -- (owner-approved 2026-10-23) drop the "Nhập lại mật khẩu mới" field and the mismatch line; note that the epics allow no confirm field on G5.

**Acceptance Criteria:**
- Given G4/G5, when rendered, then they use the shared auth-card, labelled fields with `email`/`new-password`, the toggle on G5, a full-width primary button and the conformance classes.
- Given each matrix row, when its test runs, then Expected holds.
- Given no Supabase env, when `npm run build && npm run e2e` runs, then every route passes the same-origin and 360 px checks.

## Verification

**Commands:**
- `cd web && npm ci && npm run typecheck && npm run lint && npm run lint:tokens && npm test -- --run` -- all pass.
- `cd web && rm -rf .next && npm run build && npm run e2e` -- pass.
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- pass.

**Manual checks (owner, dev, template edited; dashboard minimum password length is 8, and note whether "Secure password change" is on):** G4 with a known and an unknown email → same message; open the link → G5 → set a password → G3 notice → log in with it; reuse the link → G3 reset-link alert → G4.

## Implementation Notes

- 2026-10-23, implementation (subagent): G4 `forgot-password-form.tsx`, G5 `reset-password-form.tsx` (phases checking/form/link/network), `/auth/confirm` per-type `flow`, `AlertMessage` `action` slot, `FORGOT`/`RESET`/`RESET_ERRORS`/`RESET_LINK` strings, `validateForgot`/`validateReset`; G3 reset-link alert + `password_reset` notice; wireframe G5 edited (owner-approved).
- Deviations: G3 reads `params.getAll("notice")` so the `password_reset`+`confirmed` row is detectable; G5 maps a thrown `MissingSupabaseEnvError` to the link phase (other throws → network).
- Review patches: G4 clears `sent` on a no-response failure (+ test); G3 test title narrowed; README cooldown wording and recovery mail-scanner note.
- Verification (orchestrator, local): typecheck, lint, lint:tokens clean; vitest 380 passed (23 files); clean build without Supabase env (`/auth/forgot-password`, `/auth/reset-password` static); e2e 15 passed; root suite 93 passed. Matrix audit: every row has a passing test.

## Spec Change Log

## Review Triage Log

Spec review (pre-approval, 2026-10-23, one subagent, 15 findings; R1/R2 spot-checked in `auth-js/dist/module/lib/fetch.js:22-43,72`):
- **Applied:** R1 session-missing via `isAuthSessionMissingError`; R2 5xx → sent status (only no-response errors alert); R3/R4 G3 session-present and notice/alert precedence; R5 focus on the "Gửi link mới" link via an `AlertMessage` action slot; R6 G5 arrival distinguishes retryable errors; R7 distinct weak-password string; R8 `reauthentication_needed` → reset-link alert; R9 signOut failure still navigates (best-effort revoke); R10 per-type confirm guard; R12 G5 H1 focus, G4 focus stays on button; R13 PKCE note; R14 quota tradeoff stated.
- **Owner decisions:** R11 → G4 cooldown via `useResendCountdown`; R15 → wireframe G5 edit approved (task added).

Pass 1 (2026-10-23): blind-hunter (BH), edge-case-hunter (EC), verification-gap (VG: no gaps; one other finding).
- BH-4 / EC-1: G4 shows the sent status and the no-response alert together after a later failed send. Verdict medium, verified (`forgot-password-form.tsx` never clears `sent` on the failure branch). Route: patch (`setSent(false)` + test).
- EC-9 / VG-other: the G3 test title claims `confirm_link` beats `reset_link`, but only `expired` is asserted (a single `error` param makes that pair unreachable). Verdict low. Route: patch (rename).
- EC-10 / BH-3 / BH-5: the README says a cooldown "follows every answer" (it does not follow a no-response failure), calls it a cooldown without saying it is client-side, and has no mail-scanner note for recovery links. Verdict low. Route: patch (README wording).
- BH-1: the G5 alert state collides with the link phase. Verdict false: the link phase renders no form, `alertRef` is unattached there, and `onSubmit` clears `alert` first.
- BH-2: the recovery session stays alive after a link error. Verdict false: owner decision (any session may use G5).
- BH-6: assorted test gaps (Enter during the cooldown, casing in the DOM comparison). Verdict low: `countdown.counting` guards submit by any means; the address is normalised before comparison by design. Rejected.
- BH-7: `validateForgot` rejects a padded email. Verdict false: `isValidEmail` normalises (`validate.ts:13-14`).
- BH-8: `LOGIN_ALERTS.network` is dead. Verdict false: it predates this diff and is set by the 1.6a login outcome.
- BH-9 / EC-8: duplicate notices or `reset_link` with a session are dropped. Verdict false: frozen Decision (a session keeps the 1.6a behaviour).
- BH-10: Implementation Notes empty; line refs into `node_modules`; G5 decision not propagated to the PRD. Verdict low: notes are filled at the end of the step; the PRD does not specify the G5 fields. Rejected.
- BH-11 / EC-3: sent text re-announced with countdown milestones; `col-start-2` assumes a grid; auto-focus skips the alert text. Verdict false/low: the polite region is not `aria-atomic`, so only the changed node is read; `Alert` is a grid (`ui/alert.tsx:6`); focusing the action is the epics' rule.
- EC-2: the sent status stays after the email is edited. Verdict low, rare; the fix adds behaviour. Rejected.
- EC-4: a password over 72 bytes shows the generic alert. Verdict low, rare. Rejected.
- EC-5: GoTrue 400 `session_not_found` lands on the generic alert. Verdict false: auth-js converts it to `AuthSessionMissingError` (`fetch.js:72`), which `isLinkError` matches.
- EC-6: unmounting between `updateUser` and `signOut` skips the global revoke. Verdict low: needs a navigation within one request; revoke is best-effort by Decision. Rejected.
- EC-7: a recovery link replaces an existing session. Verdict false: the link owner's session is the intended outcome of opening a reset link.
