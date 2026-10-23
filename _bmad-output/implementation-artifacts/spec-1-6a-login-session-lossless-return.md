---
title: 'Login, Session & Lossless Return G3 (1.6a)'
type: 'feature'
created: '2026-10-23'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: edeabfe6035a8de778cdb0fd4e9d34b1c7602541
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-1-5b-sign-up-verify-email-screens.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Accounts can be created (1.5b), but the web app has no session. Nobody can sign in or sign out, and the confirmation link lands on a 404.

**Approach:** Move the web client to `@supabase/ssr`, keeping the session in cookies. Add a Next 16 `proxy.ts` that refreshes the session and guards `/admin`, and a `/auth/confirm` route that verifies `token_hash` links. On top of these, build G3 login with the role landing, the sessionStorage draft for the lossless return, the session-expired banner, a placeholder `/admin` page, and sign-out. G4/G5 password reset is story 1.6b.

## Decisions

- **Email links (owner, 2026-10-23):**
  - The owner edits the dev "Confirm signup" template to `{{ .RedirectTo }}?token_hash={{ .TokenHash }}&type=email`. This is manual; never run a config push.
  - `emailRedirectTo()` returns `${origin}/auth/confirm`.
  - `GET /auth/confirm`: when `type=email` and `verifyOtp` succeeds → `/auth/login?notice=confirmed`. Anything else → `/auth/login?error=confirm_link`.
- **G3 copy** (epics/wireframe; `[A]` = Claude assumption):
  - H1 "Đăng nhập".
  - Fields: Email (`email`), Mật khẩu (`current-password`), with the 1.5b toggle.
  - Button "Đăng nhập".
  - Links: "Quên mật khẩu?" → `/auth/forgot-password` (404 until 1.6b, so `prefetch={false}`) and "Chưa có tài khoản? Đăng ký" → G1.
  - Alerts:
    - "Email hoặc mật khẩu không đúng"
    - "Email chưa được xác nhận, gửi lại link?"
    - "Link xác nhận đã hết hạn hoặc đã được dùng. Gửi lại link?"
    - "Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục."
    - the 1.5b network alert
  - Status messages: "Email đã được xác nhận." and "Đăng nhập để tiếp tục câu hỏi của bạn." (shown while a draft is held).
- **Signed-in placeholders:**
  - `/admin`: H1 "Quản trị" `[A]`, "Vai trò: {role}" `[A]`, and a button "Đăng xuất".
  - `/`: gains "Đăng xuất" while a session exists.
- **Role:** read only from `getClaims()` → `app_metadata.user_role`. A missing or unknown value counts as `user`.
- **Landing:**
  - With a held draft, every role goes to its `returnTo`. `safeReturnTo` keeps the value only when it is a string that starts with `/` and contains no `\`, whitespace or control characters, `new URL(v, 'http://x')` keeps origin `http://x`, and the path is not under `/auth/`. Otherwise it returns `/`.
  - Without a draft, `user` goes to `/` and `editor`/`admin` go to `/admin`.
  - A successful login also runs `clearPendingEmail()`.
- **Draft:** `lib/auth/draft.ts`, key `auth.draft`, shape `{question: string, domain: string | null, returnTo: string}`.
  - Every access is wrapped in try/catch. Reads validate the shape, and corrupt JSON or a wrong shape reads as `null` without being deleted.
  - Only `clearDraft()` removes the draft; Epic 3 calls it after a successful send.
- **Login validation:** the email must match the 1.5b pattern and the password must be non-empty. Focus goes to the first invalid field.
- **Login outcome (`signInWithPassword`):**
  - Success → `replace(landing)`.
  - `email_not_confirmed` → the unconfirmed alert with a `ResendButton`, active at first, and focus moves to that button. Clicking it calls `resend({type:'signup', email, options:{emailRedirectTo}})`, then runs the G2 countdown and milestones through a shared hook. A failed resend shows `VERIFY.resendError`.
  - Retryable or thrown error, or status 429 → the network alert.
  - Any other error → the credentials alert, and focus moves to Email.
- **Arrival:**
  - The page reads `getClaims()` once after mount. Until then, and as the Suspense fallback, the AuthCard shows only the H1.
  - **Session present:**
    - With `notice=confirmed`: the status reads "Email đã được xác nhận.", then `replace(landing)` after 2 s `[A]`.
    - With no notice: `replace(landing)` at once.
    - The return-to status is never shown while a session is present.
  - **No session**, in order of precedence:
    - `reason=expired` → the banner, focused (the epics win over the wireframe's H1 focus).
    - `error=confirm_link` → the alert with the same resend control, which receives focus. It works on the typed email; an invalid email gives a field error and no call.
    - `notice=confirmed` → the confirmed status, plus the normal form.
    - The return-to status appears whenever a draft is held.
  - One `navigatedRef` allows at most one `replace`, whether from the timer, the arrival or a login. The timer is cleared on unmount and on submit.
  - GET `verifyOtp` links can be consumed by mail scanners. The resend control is the recovery path; the spec accepts this.
- **Proxy:**
  - Refreshes cookies on every non-asset route. Every response, redirects included, carries both the `setAll` cookies and its `headers` argument (cache headers).
  - A session cookie matches `^sb-.+-auth-token(\.\d+)?$`, which covers chunked cookies and excludes `*-code-verifier`. When one is present, `getClaims()` returns no claims, the error is not retryable, and the route is not under `/auth/*` → redirect to `/auth/login?reason=expired`, carrying the cookie deletions.
  - A retryable error passes through.
  - `/admin*` without a session → `/auth/login`.
  - Role `user` on `/admin*` → `/` `[A]`. The permission-denied notice is deferred to 1.7.
  - Without env, it passes the request through.
- **`/admin` page:** re-checks claims through `server.ts`. No env or no session → `redirect('/auth/login')`; role `user` → `redirect('/')`.
- **`/auth/confirm`:** cookies set by `verifyOtp` are attached to the returned `NextResponse.redirect`.
- **Sign-out (owner, 2026-10-23):** `signOut({scope:'local'})` (this device only), then `replace('/')` and `refresh()`.

## Boundaries & Constraints

**Always:**
- Reuse the 1.5b auth components and conformance classes, `aria-disabled` pending, `noValidate`, field/alert ARIA and alert focus.
- Every string lives in `lib/auth/strings.ts`.
- Pin `@supabase/ssr` exactly and add it to the allowlist and `WEB_PINS`.
- Reference env statically; missing env never crashes.
- Known and unknown emails produce identical DOM, calls and URL.
- Failed login, success and expiry never touch the draft.

**Never:**
- G4/G5 or a recovery branch (1.6b).
- Reading `profiles` or the top-level `role` claim from web.
- The service-role key.
- Auto-sending or clearing the draft outside `clearDraft()`.
- The Epic 3 composer, G6, API guards or RLS (1.7).
- Network access in vitest.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected |
|---|---|---|
| User login | valid creds, role `user`, no draft | one `signInWithPassword({email: normalized, password})`; `replace('/')`; pendingEmail cleared |
| Admin login | role `admin` / `editor` | `replace('/admin')` |
| Draft login | draft `returnTo:'/'`, role `editor` | `replace('/')`; draft unchanged |
| Bad returnTo | `'//evil.com'`, `'/\evil.com'`, `'/auth/login'`, non-string, corrupt JSON | `replace('/')` |
| Wrong creds | known vs unknown email → `invalid_credentials` | identical `innerHTML`, no navigation, credentials alert, focus Email, draft unchanged |
| Unconfirmed | `email_not_confirmed` | alert + "Gửi lại link"; click → one `resend`; "Gửi lại sau 60s"; 30 s/10 s/"Có thể gửi lại" |
| Network | `AuthRetryableFetchError` / throw | network alert focused |
| Invalid input | `lan@` / empty password | field errors, focus first, no call |
| Confirmed | `?notice=confirmed`, session `user` | status "Email đã được xác nhận."; at 2 s `replace('/')` |
| Bad link | `?error=confirm_link` | confirmation-expired alert + resend for typed email |
| Expired | `?reason=expired`, draft held | banner focused; return-to status; draft unchanged |
| Confirm route | `type=email` ok / bad token / other type / no params | `/auth/login?notice=confirmed` / `?error=confirm_link` ×3 |
| Proxy | stale `sb-x-auth-token.0` on `/`; verifier cookie only on `/`; retryable error; none on `/admin`; `user` on `/admin`; `admin` on `/admin`; no env | `?reason=expired` (with cookie deletions); pass; pass; `/auth/login`; `/`; pass; pass |
| Arrival race | `?notice=confirmed` + session, user submits or unmounts within 2 s | at most one `replace`; timer cleared |
| Expired + bad link | `?reason=expired&error=confirm_link`, no session | expired banner only, focused |
| Sign-out | click on `/admin` or `/` | `signOut({scope:'local'})`; `replace('/')` |

</frozen-after-approval>

## Code Map

- **Supabase clients and proxy:**
  - `web/lib/supabase/client.ts`: switch to `createBrowserClient`. Keep the exported `getSupabase()` and `MissingSupabaseEnvError` so G1/G2 and their mocks stay intact.
  - New `web/lib/supabase/server.ts`: `createServerClient` with `cookies()` `getAll`/`setAll`; returns `null` without env.
  - `web/proxy.ts`: use the Next 16 proxy, not `middleware.ts` (docs in `node_modules/next/dist/docs/01-app`). Follow the Supabase SSR cookie-copy pattern on redirects. The matcher excludes `_next/*`, fonts and `favicon.ico`.
- **Link redirect:** `web/lib/auth/redirect.ts` → `/auth/confirm`. Update any 1.5b test that asserts the old value.
- **Shared auth logic:**
  - `web/lib/auth/{strings,validate}.ts`: add `LOGIN`, `ADMIN` and new `ROUTES` entries, plus `validateLogin` reusing `EMAIL_PATTERN`.
  - New `web/lib/auth/{draft,landing}.ts`: `roleFromClaims`, `safeReturnTo`, `landingFor`.
  - New `web/lib/auth/use-resend-countdown.ts`: extracted from `verify-email-panel.tsx`. G2 tests must pass unchanged.
- **Signed-in pages:**
  - `web/app/page.tsx`: add a client `SessionControls` that calls `getClaims` in an effect, so `/` stays static.
  - `web/app/admin/page.tsx`: server component, so it is dynamic.
- **Login links:** in `register-form.tsx` and `verify-email-panel.tsx`, drop `prefetch={false}` and the "404 until 1.6" comments on `/auth/login`.
- **Tests:** follow the `tests/auth/*.test.tsx` pattern: jsdom pragma, the mocked `@/lib/supabase/client`, `next/navigation` (`useRouter` → `{push, replace, refresh}`, plus `useSearchParams`), the fake-timer recipe and the `jest` shim. The proxy and route tests run in the node environment with `vi.mock('@supabase/ssr')` and `vi.mock('next/headers')`, because `cookies()` throws outside a request scope.
- **Guards:** `web/tests/deps.test.ts`, and in `tests/test_repo_layout.py` the `WEB_PINS` and `REQUIRED_FILES` (append-only). In `web/e2e/platform.spec.ts`, add `/auth/login` to `ROUTES`.

## Tasks & Acceptance

**Execution:**
- [x] `web/package.json`, `web/tests/deps.test.ts`, `tests/test_repo_layout.py` -- `npm i --save-exact @supabase/ssr@0.12.7`; update the allowlist and pins.
- [x] `web/lib/supabase/{client,server}.ts`, `web/proxy.ts`, `web/app/auth/confirm/route.ts`, `web/lib/auth/redirect.ts` -- session plumbing.
- [x] `web/lib/auth/{strings,validate,draft,landing,use-resend-countdown}.ts` -- logic; move G2 onto the hook.
- [x] `web/app/auth/login/{page,login-form}.tsx` (`useSearchParams` inside `<Suspense>`), `web/app/admin/page.tsx`, `web/components/auth/sign-out-button.tsx`, `web/app/page.tsx` -- screens.
- [x] `web/tests/auth/{login,draft,landing,proxy,confirm-route,sign-out}.test.ts(x)` -- one test per matrix row.
- [x] `web/e2e/platform.spec.ts`, `tests/test_repo_layout.py`, `web/README.md` -- the route, required files, the template step and the manual checks.

**Acceptance Criteria:**
- Given `/auth/login`, when rendered, then it uses the shared auth-card, labelled fields with `email`/`current-password` autocomplete, the toggle, a full-width primary button and the conformance classes.
- Given each I/O matrix row, when its test runs, then the Expected column holds.
- Given no Supabase env, when `npm run build && npm run e2e` runs, then the build succeeds and every route passes the same-origin and 360 px checks.

## Verification

**Commands:**
- `cd web && npm ci && npm run typecheck && npm run lint && npm run lint:tokens && npm test -- --run` -- expected: all pass.
- `cd web && rm -rf .next && npm run build && npm run e2e` -- expected: pass.
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- expected: pass.

**Manual checks (owner, dev, with the template edited, `http://localhost:3000/auth/confirm` covered by the Redirect URLs allow-list — `localhost:3000/**` from 1.1; prod origin at demo — and `web/.env.local` set):**
- Register, open the link (also on another device) → "Email đã được xác nhận." → `/`. Log in as the dashboard-granted editor and admin → `/admin` with the role shown. Sign out → `/`. An old link → the confirmation-expired alert.

## Implementation Notes

- 2026-10-23, implementation (subagent): `@supabase/ssr` 0.12.7 pinned; `createBrowserClient` behind the unchanged `getSupabase()`; `lib/supabase/server.ts`, `proxy.ts`, `/auth/confirm`; `draft`, `landing`, `use-resend-countdown` (G2 moved onto it, its tests unchanged); G3 `login-form.tsx` in Suspense; `/admin` placeholder, `SignOutButton`, `SessionControls` on `/`; e2e adds `/auth/login`; README owner step.
- Deviations: `/admin` has `dynamic = "force-dynamic"` (a no-env build otherwise prerendered a static redirect); the proxy also deletes the request's session cookies itself on the expired redirect; empty-password text "Nhập mật khẩu." `[A]`; the G3 H1 takes focus on arrival when no alert is shown; a failed `signOut` still navigates to `/`; `ResendButton` gained an optional `ref`.
- Orchestrator fixes after the diff audit: the wrong-credentials test now compares a known and an unknown address (address-normalised `innerHTML` and URL); added `writeDraft()` (Epic 3 needs it) with tests; added `tests/auth/admin-page.test.tsx` for the `/admin` re-check (no env, no session, `user`, `admin`/`editor`).
- Verification (orchestrator, local): typecheck, lint, lint:tokens clean; vitest 324 passed (20 files); clean build (`/admin` and `/auth/confirm` dynamic, `/auth/login` static, Proxy present) without Supabase env; e2e 11 passed; root suite 93 passed. Matrix audit: every row has a passing test.

## Spec Change Log

## Review Triage Log

Spec review (pre-approval, 2026-10-23, one subagent): 13 findings; the high/medium ones were spot-checked (ssr cookie names, `getClaims` refresh path, `signOut` default scope).
- **Applied:**
  - The session-cookie regex now excludes code-verifier cookies.
  - Arrival precedence and the single `navigatedRef`, with the timer cleared on unmount and on submit.
  - A retryable `getClaims` error passes through the proxy.
  - Hardened `safeReturnTo` and draft-parse rows.
  - `/admin` re-checks claims and handles missing env.
  - Focus rules for the unconfirmed and bad-link alerts.
  - Return-to status only without a session.
  - `next/headers` mock.
  - `setAll` headers and the confirm-route cookies on the redirect.
  - Redirect allow-list in the manual checks.
  - The H1-only Suspense fallback; 429 → network alert; `VERIFY.resendError` for resend failures.
  - The mail-scanner risk is accepted, with resend as the recovery path.
- **Deferred to 1.7:** the wireframe permission-denied notice for `user` on `/admin`.
- **Owner decision:** `signOut({scope:'local'})`, recorded in Decisions.

Pass 1 (2026-10-23): blind-hunter (BH), edge-case-hunter (EC), verification-gap (VG).

- EC-2: "Đăng xuất" stays visible on `/` after sign-out, because `replace('/')` + `refresh()` do not remount the client `SessionControls`. Verdict medium, verified in `session-controls.tsx` (state is set only once on mount). Route: patch (`onAuthStateChange` subscription + test).
- VG-1: the real `lib/supabase/client.ts` is never exercised; every test mocks it. Verdict medium (pre-verified gap). Route: patch for the missing-env / singleton / `createBrowserClient(url, key)` unit test. The browser-cookie → proxy round-trip e2e is deferred: it needs a stubbed Supabase.
- BH-1: a held draft redirects every later login to its `returnTo`. Verdict false: this is the frozen Decision (the draft wins for every role, and only `clearDraft()` removes it, per epics).
- BH-2 / EC-4: a 5xx or unknown sign-in error shows the credentials alert. Verdict low. Rejected because the frozen Decision maps "any other error" to the credentials alert, and the fix would edit this spec. Noted for the owner.
- BH-3: the expired redirect also fires on public `/`. Verdict false: frozen Decision (any non-`/auth/*` route), matching EXPERIENCE "Session expired: any signed-in surface".
- BH-4: the "Quên mật khẩu?" link 404s until 1.6b. Verdict false: frozen Decision (`prefetch={false}`, 1.6b deferred).
- BH-5: GET `verifyOtp` is exposed to mail scanners. Verdict false: accepted by Decision, with resend as recovery.
- BH-6: `request.url` may carry the wrong host behind a proxy. Verdict maybe-false, low. Next sets `request.url` from the forwarded host on Vercel; settled by a prod check at demo. Rejected (low).
- BH-7: `createBrowserClient` silently changes the session defaults. Verdict false: this is the Intent (cookie session); the code comment states it.
- BH-8: a failed `signOut` looks like success. Verdict false: `scope:'local'` clears the local session even on API errors (auth-js), so the cookie does not persist. Layout shift of the late button: low, rejected.
- BH-9: raw role string, no `noindex`, no forbidden notice on `/admin`. Verdict low: role text is a Decision `[A]`; the notice is deferred to 1.7. Rejected.
- BH-10: login does not prefill the pending email. Verdict low, not in intent. Rejected.
- BH-11: no tests for `useResendCountdown`, the 2 s timer or the single `go()`. Verdict false: covered by the G2 tests, the G3 unconfirmed-milestones test and the two race tests in `login.test.tsx`.
- BH-12: punctuation, hard-coded `/admin`, cookie deletion without domain. Verdict low/false: Supabase cookies carry no domain and use path `/`. Rejected.
- EC-1: a non-retryable `getClaims` error deletes valid cookies. Verdict false: auth-js `_callRefreshToken` removes the session itself on a non-retryable refresh error once the access token has expired (`GoTrueClient.js:4296-4314`), so the user is already signed out.
- EC-3: a failed submit clears the confirmed timer while a session exists. Verdict low: frozen Decision ("cleared on submit"); the user stays signed in on G3. Rejected.
- EC-5: `go()` early return leaves the form pending. Verdict false: `navigatedRef` is set only once `replace` has been called, so a navigation is in flight.
- EC-6: a transient server `getClaims` error on `/admin` redirects to login. Verdict low: rare, and the fix adds a branch. Rejected.
- EC-7 / VG-other: percent-encoded `returnTo`. Verdict low: WHATWG URL normalises `%2e%2e`, which the pathname check catches; `/auth%2Flogin` only 404s, not an open redirect. Rejected.
- EC-8: a failed resend still starts the 60 s countdown. Verdict false: this is the 1.5b G2 Decision (restart on settle), reused.
- EC-9: combined arrival params. Verdict false: the precedence is implemented and tested ("expired plus a bad link").
- EC-10: other `type` values fail as "confirmation expired". Verdict false: frozen Decision.
- VG-other: matcher tested with `new RegExp`, not path-to-regexp. Verdict low: e2e passes `/auth/login` through the real proxy. Rejected.
