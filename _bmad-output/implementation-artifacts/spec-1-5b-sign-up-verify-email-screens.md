---
title: 'Sign-up & Verify-Email Screens G1–G2 (1.5b)'
type: 'feature'
created: '2026-10-23'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 1869584a38fa48a7fe67ac9671c09d955dc2dc3f
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 1.5a gives every new account a profile and a role, but there is no way to create an account yet: `/auth/register` (G1) and `/auth/verify-email` (G2) do not exist.

**Approach:** Build G1 and G2 as Next client forms on `@supabase/supabase-js` (`signUp`, `resend`). The primitives come from shadcn (`button`, `input`, `label`, `card`, `alert`), restyled with only the 1.4a tokens. Every behaviour is tested with jsdom and Testing Library against a mocked client and router.

## Decisions

**Copy:**
- **G1 (wireframe / registry):**
  - Brand line: `APP_NAME`, as a `<p>`, not the H1 `[ASSUMPTION]`.
  - H1 "Đăng ký".
  - Subline "Tạo tài khoản để lưu lịch sử và hỏi tiếp.".
  - Fields: Email; Mật khẩu (helper "Ít nhất 8 ký tự."); Nhập lại mật khẩu.
  - Button "Tạo tài khoản".
  - Link "Đã có tài khoản? Đăng nhập" → `/auth/login`.
  - Disclaimer "Thông tin pháp luật, không phải tư vấn pháp lý." as plain text (owner, 2026-10-23).
- **Errors:** "Mật khẩu cần ít nhất 8 ký tự", "Email không hợp lệ.", "Mật khẩu nhập lại không khớp.", "Không tạo được tài khoản. Kiểm tra email hoặc đăng nhập.", "Không kết nối được. Kiểm tra mạng và thử lại.".
- **Claude `[ASSUMPTION]`:**
  - Required marker " (bắt buộc)" as text inside the label.
  - One password toggle, "Hiện mật khẩu" / "Ẩn mật khẩu", with a swapping visible label. It reveals both password fields.
- **G2:**
  - H1 "Kiểm tra email của bạn".
  - "Chúng tôi đã gửi link xác nhận đến {email}." and "Mở link trong email để hoàn tất đăng ký.".
  - Button "Gửi lại link" / "Gửi lại sau {n}s".
  - Status text "Gửi lại sau 60s" (on each countdown start), "Gửi lại sau 30s", "Gửi lại sau 10s", "Có thể gửi lại".
  - Resend error "Chưa gửi lại được. Thử lại sau.".
  - Links "Đổi email" → `/auth/register` (clears the stored email) and "Về trang đăng nhập" → `/auth/login`.
- **Page titles:** `metadata.title` "Đăng ký" and "Kiểm tra email".

**Behaviour:**
- **Email handoff:** stored in `sessionStorage` under `auth.pendingEmail`, never in the URL. Every read and write is wrapped in try/catch. G2 reads the value after mount with server snapshot `null`; until then it shows only the H1 and the links. G1 does not prefill from it.
- **Validation:** run on submit; all errors are shown at once.
  - Email is trimmed and lowercased, then tested against `^[^\s@]+@[^\s@]+\.[^\s@]+$`.
  - Password needs ≥ 8 code points.
  - The confirmation is checked only when the password is valid.
  - Focus goes to the first invalid field in field order.
- **Sign-up outcome:**
  - Success → store the email and `router.push('/auth/verify-email')`. A 429 is treated like any other API error (owner, 2026-10-23): it may mean the project quota or the IP limit was hit, in which case no mail was sent.
  - `isAuthRetryableFetchError(error)`, a thrown exception, or a missing env var → the network alert.
  - Any other error → the generic alert.
  - Alerts use `role="alert"`, receive focus, and clear on the next submit.
- **Resend:**
  - The countdown is derived from a deadline (`Date.now() + 60_000`), so throttled background tabs do not drift.
  - Milestones are remaining time: 30 s, 10 s, 0.
  - While a resend is pending the button is `aria-disabled` with a spinner. When it settles, the countdown restarts and is announced, whether it succeeded or failed. An error also shows the resend alert.
- **G2 arrival:** the countdown starts and focus moves to the H1 (`tabIndex={-1}`).

**Client and links:**
- **Client:** `getSupabase()` in `lib/supabase/client.ts` is a module singleton built from statically referenced `process.env.NEXT_PUBLIC_SUPABASE_URL` / `NEXT_PUBLIC_SUPABASE_ANON_KEY`. It is called inside the submit `try`, and it throws a typed error when either var is missing. Options are `auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false }`. 1.6 replaces this file with `@supabase/ssr`.
- **Redirect:** `emailRedirectTo = ${window.location.origin}/auth/login`. That route 404s until 1.6. The redirect allow-list already has `http://localhost:3000/**` (1.1).

## Boundaries & Constraints

**Always:**
- **shadcn primitives (owner, 2026-10-23):** `npx shadcn@4.21.5 add button input label card alert`. Then apply these post-add fixes:
  - rewrite any `from "cn"` import to `@/lib/utils`, and drop the bogus `cn` package if the CLI added one;
  - pin every added dep exactly (e.g. `radix-ui`), and add it to the allowlist and `WEB_PINS`;
  - delete all `dark:` classes;
  - replace `text-white`/`bg-black` and other default-palette classes (the palette is reset by 1.4a) with token classes.
- `<form noValidate>`. The email input gets `type="email"`, `inputMode="email"`, `autoComplete="email"`, `autoCapitalize="none"` and `spellCheck={false}`. The password inputs get `autoComplete="new-password"`. There is no native `required` attribute; the marker is text.
- Field errors render in an element with `role="alert"` and `id` referenced by the input's `aria-describedby`, together with `aria-invalid="true"`.
- Pending submit or resend: spinner plus `aria-disabled="true"`, never `disabled`. Focus stays where it was, the fields stay visible, the button height does not change, and repeat activation is ignored.
- The status region (`role="status"`) is updated only with the Decisions strings.
- Conformance classes (DESIGN Components):
  - auth-card: `w-full max-w-[420px] rounded-2xl border border-border bg-surface p-6`.
  - field: `min-h-touch-target rounded-md border border-border-strong bg-surface` with a primary focus ring.
  - error text: `text-caption text-destructive` plus an icon.
  - error-alert: `rounded-lg border border-destructive/30 bg-destructive-tint text-destructive`.
  - primary button: `w-full min-h-12`.
  - Typography: H1 `text-display`, labels `text-label`.
- Known and unknown emails take the same path. Code never reads `data.user.identities`.

**Never:** G3–G6 or login logic (1.6); middleware or `@supabase/ssr`; reading roles in web; unreviewed shadcn output (the post-add fixes are mandatory); storing passwords; network access in vitest.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error Handling |
|---|---|---|---|
| Valid | ` Lan@Mail.VN `, `12345678` ×2 | one `signUp({email:'lan@mail.vn', password, options:{emailRedirectTo}})`; email stored; `push('/auth/verify-email')` | — |
| Existing email | client returns `user` with `identities: []` | `innerHTML` and the `push` call identical to Valid | no enumeration |
| 7 vs 8 | `1234567` ×2 / `12345678` ×2 | 7 → "Mật khẩu cần ít nhất 8 ký tự" on the password field, focus there, no call; 8 → call | — |
| Bad email | `lan@` + valid passwords | "Email không hợp lệ.", focus on email, no call | — |
| Mismatch | `12345678` / `12345679` | mismatch error on the confirmation field, no call | — |
| Pending | `signUp` unresolved | spinner, `aria-disabled="true"`, a second click makes no second call | — |
| Network | `signUp` returns `AuthRetryableFetchError`, or throws | network alert focused; values kept | — |
| Rate limited | `signUp` returns status 429 | generic alert; no push, no stored email | — |
| API error | `signUp` returns status 500 | generic alert | — |
| G2 arrival | stored email | email shown; H1 focused; button "Gửi lại sau 60s" `aria-disabled`; status "Gửi lại sau 60s" | — |
| Milestones | advance 30 s / 50 s / 60 s | status "Gửi lại sau 30s" / "Gửi lại sau 10s" / "Có thể gửi lại"; label "Gửi lại link" | — |
| Resend | click after 60 s | one `resend({type:'signup', email, options:{emailRedirectTo}})`; pending state; countdown restarts | error → "Chưa gửi lại được. Thử lại sau." |
| Early click | click during the countdown | no call; focus stays | — |
| No email | G2 with empty or throwing storage | no email line, no resend; links shown | — |

</frozen-after-approval>

## Code Map

- `web/lib/utils.ts` -- `cn`. `web/lib/app.ts` -- `APP_NAME`. `class-variance-authority` and `lucide-react` are already deps (spinner: `Loader2`; error icon: `CircleAlert`).
- `web/app/globals.css` -- tokens. Confirmed classes: `bg-surface`, `border-border`, `border-border-strong`, `rounded-md` (10 px), `rounded-2xl`, `rounded-lg`, `p-6`, `min-h-12`, `min-h-touch-target` (44 px), `bg-destructive-tint`, `text-destructive`, `text-display`, `text-label`, `text-caption`. `scripts/lint-tokens.mjs` must stay green.
- `web/vitest.config.mts` -- `include: tests/**`, node environment, no globals. Use a per-file `// @vitest-environment jsdom`. Add `setupFiles: ['./tests/setup.ts']`, which imports `@testing-library/jest-dom/vitest` and registers `afterEach(cleanup)`.
- Fake timers: `vi.useFakeTimers({ shouldAdvanceTime: false })`, `userEvent.setup({ advanceTimers: vi.advanceTimersByTime })`, `await act(() => vi.advanceTimersByTimeAsync(ms))`. Never `waitFor`/`findBy*` under fake timers.
- Mocks: `vi.mock('@/lib/supabase/client')` → `getSupabase()` returns `{ auth: { signUp, resend } }`; `vi.mock('next/navigation')` → `useRouter()` returns `{ push }`.
- `web/tests/deps.test.ts` -- add `@supabase/supabase-js` and the shadcn-added deps (`radix-ui`) to `ALLOWED_DEPENDENCIES`. `tests/test_repo_layout.py` -- `WEB_PINS` and `REQUIRED_FILES` (append-only). `web/components/.gitkeep` is required at `:113`; keep the file.
- `web/e2e/platform.spec.ts` -- currently `/` only. Run the same-origin and 360 px tests over `/`, `/auth/register` and `/auth/verify-email`.
- Versions (npm, 2026-10-23): `@supabase/supabase-js` 2.118.0, `jsdom` 30.1.3, `@testing-library/react` 16.3.3, `@testing-library/dom` 10.4.2, `@testing-library/user-event` 14.6.8, `@testing-library/jest-dom` 7.0.1.

## Tasks & Acceptance

**Execution:**
- [x] `web/package.json`, `web/tests/deps.test.ts`, `tests/test_repo_layout.py` -- `npm i --save-exact` for the dep and the five test devDeps; update the allowlist and `WEB_PINS` in the same task; `npm ci` must succeed. -- deps
- [x] `web/vitest.config.mts`, `web/tests/setup.ts` -- setupFiles per Code Map. -- test infra
- [x] `web/components/ui/{button,input,label,card,alert}.tsx` -- shadcn add plus post-add fixes per Boundaries. -- primitives
- [x] `web/lib/supabase/client.ts`, `web/lib/auth/validate.ts`, `web/lib/auth/strings.ts`, `web/lib/auth/pending-email.ts` -- the client, the validators (`normalizeEmail`, `validateSignUp` → ordered `{field, message}[]`), every string, and the safe storage helpers. -- logic
- [x] `web/components/auth/{auth-card,form-field,password-toggle,resend-button}.tsx` -- shell and controls. -- UI
- [x] `web/app/auth/register/{page,register-form}.tsx`, `web/app/auth/verify-email/{page,verify-email-panel}.tsx` -- server `page.tsx` (with metadata) renders the client part. -- screens
- [x] `web/tests/auth/{validate,register,verify-email,primitives}.test.ts(x)` -- one test per matrix row, plus the conformance classes, plus a scan of `components/**` asserting no `dark:`, `text-white` or `bg-black`. -- tests
- [x] `web/e2e/platform.spec.ts` -- extend per Code Map. -- e2e
- [x] `tests/test_repo_layout.py` (new required files), `web/.env.example`, `web/README.md` -- names only for `NEXT_PUBLIC_SUPABASE_URL`/`ANON_KEY`; local run; a note that the confirmation link 404s until 1.6. -- docs

**Acceptance Criteria:**
- Given `/auth/register`, when rendered, then the brand, the H1, three labelled fields with the required marker and the autocomplete values, the password toggle, the full-width primary button, the disclaimer and the "Đăng nhập" link appear with the conformance classes.
- Given each I/O matrix row, when its test runs under jsdom, then the expected column holds.
- Given no Supabase env vars, when `npm run build && npm run e2e` runs, then the build succeeds and all three routes pass the same-origin and 360 px checks.

## Verification

**Commands:**
- `cd web && npm ci && npm run typecheck && npm run lint && npm run lint:tokens && npm test -- --run` -- expected: all pass.
- `cd web && rm -rf .next && npm run build && npm run e2e` -- expected: pass.
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- expected: pass.

**Manual checks (owner, dev, after SMTP):**
- With `web/.env.local`, run `npm run dev` and register a real address. G2 shows the email, and one mail arrives with link `redirect_to=http://localhost:3000/auth/login`.
- Resend within 60 s → 429 "…after N seconds" text. After 60 s → accepted.

## Implementation Notes

- 2026-10-23, implementation (subagent): deps pinned (`@supabase/supabase-js` 2.118.0, `radix-ui` 1.8.1, jsdom/RTL/dom/user-event/jest-dom); shadcn `button,input,label,card,alert` via CLI plus the post-add fixes (bogus `cn` package removed, imports → `@/lib/utils`, `dark:` removed, default-palette classes → tokens, DESIGN conformance); G1/G2 screens, `lib/auth/*`, `lib/supabase/client.ts`, `components/auth/*`; four test files + `tests/setup.ts`; e2e over three routes; `.env.example` and README.
- Deviations: `cn` uses `extendTailwindMerge` with the custom `text-*` size tokens (plain twMerge dropped `text-caption` next to `text-destructive`, test added); `prefetch={false}` on `/auth/login` links (the 404 prefetch blocked `networkidle` in e2e); extra files `components/auth/alert-message.tsx`, `lib/auth/redirect.ts`; a `jest` global shim in `verify-email.test.tsx` so Testing Library advances vitest fake timers; G1 stays pending after success while navigating.
- Verification (orchestrator, local): `npm ci`; typecheck, lint, lint:tokens clean; vitest 226 passed (13 files); clean build prerenders `/auth/register` and `/auth/verify-email` statically without Supabase env; e2e 9 passed; root suite 93 passed. Matrix audit: every row has a passing test.

## Spec Change Log

- 2026-10-23 (owner, after approval): the primitives use the shadcn CLI instead of hand-written components. The review's CLI defects (bogus `cn` dep, `^radix-ui`, `dark:` and `text-white` classes) become mandatory post-add fixes. KEEP: every other Decision, Boundary and matrix row.
- 2026-10-23 (owner, review pass 1 intent gap): sign-up 429 → generic alert instead of G2, because a 429 can also come from the project quota or the IP limit. The code was patched in place rather than reverted; the change is one branch plus its test. KEEP: everything else.

## Review Triage Log

Spec review (pre-approval, 2026-10-23): 23 findings, all verified.
- **Applied:**
  - The shadcn CLI writes a bogus `cn` npm dep and `^radix-ui`, and adds `dark:`/`text-white`, so the primitives are hand-written with no Radix.
  - Test infra: `@testing-library/dom` peer, setup file with cleanup and jest-dom, fake-timer recipe.
  - Named mocks.
  - `sessionStorage` after mount with try/catch; static env refs; client inside `try`.
  - Validation order; confirmation checked only for a valid password.
  - Resend pending and settle restart; announcement on restart; deadline-based countdown; remaining-time milestones.
  - Redirect 404 until 1.6 noted; allow-list already present.
  - `noValidate` and input attributes.
  - Field `role="alert"` and alert focus.
  - "Focus stays where it was".
  - Brand rendered as `<p>`; H1 focus and titles.
  - Sign-up 429 → G2.
  - Single toggle.
  - Task order: the guards move with the deps.
  - e2e over the new routes.
  - G/W/T matrix AC and explicit conformance classes.
  - "Đổi email" clears the stored email.
  - Client options and singleton.
  - Typography tokens.
- **Kept:** the disclaimer period (the registry "Full disclaimer" row has it). The `epics.md:539` "generic string only on network path" is read as non-network API errors, per the epics' own network-alert clause.
- **Unchanged:** token classes, confirmed present.

Pass 1 (2026-10-23) — blind-hunter (BH), edge-case-hunter (EC), verification-gap (VG):

- BH-2 / EC-2 / EC-claim every 429 treated as "mail sent", but 429 also covers the project quota and the IP limit (no mail) — medium — verified (`register-form.tsx` `status !== 429` branch) → intent_gap (frozen Decision) → owner chose the generic alert → patched in place.
- VG-1 a throwing `setItem` after a successful sign-up is untested — medium (pre-verified gap) → patch (test).
- EC-10 the palette scan uses `process.cwd()` — low — verified → patch (`import.meta.url`).
- BH-9 Card `py-6` and `p-6` together — low — verified → patch.
- BH-9 `min-h-screen` on mobile dynamic toolbars — low — verified → patch (`min-h-dvh`).
- BH-5 / EC-7 `auth.pendingEmail` never cleared after login — low — real; belongs to 1.6 login → defer.
- EC-1 Back after a successful sign-up restores a stuck pending state — maybe-false low — App Router soft navigation remounts the form with fresh state; only a full-page bfcache restore would keep it → reject.
- BH-1 / EC-3 auto-confirm returns a session — low — dev has confirmation on (1.1 SB-06) → reject.
- EC-4 / BH-7 `weak_password` or the 72-byte limit maps to the generic alert — low — the server minimum equals the client's 8 → reject.
- EC-5 permissive email regex / no length caps — low — the server rejects them with the generic alert → reject.
- EC-6 a modifier-click on "Đổi email" clears storage while staying on the page — low — rare; the fix needs a navigation hook → reject.
- EC-8 a wall-clock change during the countdown — low — rare → reject.
- BH-4 / EC-9 a failed resend restarts the 60 s countdown — low — by spec Decision (restart on settle) → reject.
- EC-claim no announcement on restart — false — resend is only possible at 0 ("Có thể gửi lại"); a restart changes the text to "Gửi lại sau 60s", which is announced.
- BH-3 a direct visit to G2 without an email shows only the H1 and links — false — the spec's "No email" row is exactly this.
- BH-7 password error without a trailing period — false — the registry string "Mật khẩu cần ít nhất 8 ký tự" has none.
- BH-8 focused `role="alert"` may double-announce; several field alerts compete — low — the spec mandates both → reject.
- BH-8 the toggle has no `aria-pressed` — false — the spec chose a swapping label, not both.
- BH-9 `FormField` imports register strings; the twMerge size list is duplicated from globals.css — low — maintainability only → reject.
- BH-8 jest shim / `restoreAllMocks` / Enter-key submit / class-name assertions — low — the shim is documented; the conformance classes are the spec's assertion → reject.
- BH-1 / VG-other the existing-email test cannot prove the real Supabase response shape — low — the form never reads `data`, which is the guarantee → reject.
- BH-6 `persistSession: false` breaks 1.6; redirect allow-list note — false — 1.6 replaces the file by Decision; the allow-list already exists (1.1).
- VG-other the e2e does not exercise the Supabase call — false — by design (no network in CI).
