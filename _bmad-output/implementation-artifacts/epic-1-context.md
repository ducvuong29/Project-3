# Epic 1 Context: Accounts & Trusted Foundation

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Epic 1 creates the product's deployable, access-controlled foundation. A visitor can register, confirm email, sign in — returning to the exact question and domain they were composing, without auto-sending — reset a password and sign out. Roles (`user`, `editor`, `admin`) travel in the session token and are enforced by API guards and database row security. The epic also provisions every platform later epics deploy to and establishes one generated, type-safe data contract plus the design-token system with an automated WCAG contrast gate.

## Stories

- Story 1.1: Platform Provisioning & Environments
- Story 1.2: Repository Scaffold, Migrations Runner & CI
- Story 1.3: One Data Contract
- Story 1.4: Design Token Layer & Contrast Baseline
- Story 1.5: Sign-up & Email Verification (G1–G2)
- Story 1.6: Login, Password Reset & Lossless Return (G3–G5)
- Story 1.7: Roles, Guards & RLS

## Requirements & Constraints

- Authentication uses Supabase Auth email + password. Self sign-up always yields `user`; `editor`/`admin` are granted administratively. Email confirmation is on, passwords are at least 8 characters, resend is server-throttled to 60 seconds. SMTP is Supabase built-in email on both projects (owner decision 2026-10-22; the planning docs still name Mailtrap/Brevo/Resend — owner sync pending, recorded in deferred-work).
- Sign-in is mandatory to ask: `/v1/ask` and conversation routes accept any signed-in role; upload/delete require `admin` or `editor`; `/healthz`, `/v1/domains` and `/v1/articles/{chunk_id}` stay public. Access control is enforced in the backend (caller matrix over anonymous/user/editor/admin), in the database (RLS on every table, deny-by-default; per-user policies only on history tables in Epic 3) and at storage (private bucket, signed URLs). The service-role key never reaches the web app or `NEXT_PUBLIC_*`.
- Auth must not leak account existence: known and unknown emails produce identical status, DOM and redirects. Password minimum, confirmation, resend and expired-link outcomes use the locked Vietnamese strings.
- The API contract is defined once in Pydantic, exported to OpenAPI, and frontend TypeScript types are generated from it — never hand-written. The frontend renders backend content only; a breaking change without a schema-version bump fails CI.
- The token layer reproduces the palette, 15-level typography, spacing and radius scales, with self-hosted Vietnamese-subset fonts. All 26 contrast pairs are asserted at their exact documented ratios (not a blanket floor) in a required CI test; color literals outside `globals.css` and undefined token references fail lint.
- Platform constraints: light mode only; no PWA/service worker, push, native app, analytics, session replay or ad pixels; documented browser floor; `/` first-load JavaScript ≤ 170 KB gzipped, asserted in CI.
- The five CI jobs gate merges into `develop`/`main` (process-enforced; branch protection deferred until a Pro plan); `index-sync` and `retrieval-gate` are neutral printed skips until Epics 2/3, and the deploy jobs skip with a printed reason while prod secrets are absent; a broken migration aborts deploy without shifting traffic.

## Technical Decisions

- Pins: Next.js 16.4.2, TypeScript 5.9.3, Tailwind 4.3.3, shadcn/ui CLI 4.21.5, openapi-typescript 7.13.0; Python 3.12 for `api/`, `eval/` and `scripts/` (`work/` stays 3.14); FastAPI 0.159.1, Pydantic 2.14.1.
- Platforms: separate Supabase `dev`/`prod` projects; one Qdrant cluster with `dev__`/`test__` prefixes (a config-load test forbids dev code touching `live__`); one Vercel project; Cloud Run service `api` + Job `ingest` in `asia-southeast1`; Artifact Registry; a run-invoker service account; per-environment Secret Manager; private Storage bucket; a Cloud Scheduler `GET /healthz` ping every 5 minutes with OIDC. `min-instances=1` is reserved for the demo window.
- Migrations are ordered SQL files applied by an idempotent ledger runner (`schema_migrations`) before `gcloud run deploy`, never at container startup. A failing file exits non-zero and no new revision receives traffic.
- CI has five required jobs: unit, contract (placeholder until the contract models exist), data-gates (strip CR from `FREEZE.sha256`, then `verify_split.py` and `verify_dates.py`), index-sync (skip until Epic 2) and retrieval-gate (skip until Epic 3). Main deploys build one image tagged with `GIT_COMMIT`, deploy `--no-traffic`, and promote only after `/healthz` returns 200; Vercel deploys main independently and other branches create no Cloud Run revision. `scripts/wake_services.py` checks Supabase, Qdrant and `/healthz` and exits non-zero naming the failing dependency.
- Contract: models live in `api/rag/contracts.py`; the SSE stream is a discriminated union keyed by `type` (ten event types), and `AskRequest` carries at most three client-sent history turns, authoritative for Project 3. Every event carries `type`, `schema_version`, `request_id` and a global 1-based `seq`. Grammar: `meta` → `status`/`parts` → `retrieved` → `claim`/`gap` → exactly one terminal (`final` | `clarify` | `error`); `debug` precedes the terminal, no `error` follows the first claim, and `clarify` carries no answer status.
- Auth data: `profiles.role` is written by a SECURITY DEFINER signup trigger with a pinned `search_path`; RLS deny-by-default is enabled in the same migration. A custom access-token hook puts the role in the JWT at `app_metadata.user_role`; the top-level Supabase `role` claim is never read. `require_admin`/`require_user` verify JWTs asymmetrically via JWKS and return `{code, message_vi, retryable}` (`unauthorized` 401, `forbidden` 403). Role changes apply at the next token refresh. Fixtures are seeded idempotently and mint tokens at test time; no JWT is committed.
- Design tokens map onto shadcn CSS variables in `web/app/globals.css`. Be Vietnam Pro and Noto Serif are self-hosted woff2 subsets of the Vietnamese range, preloaded with `font-display: swap`; no request may reach Google Fonts.
- Conventions: snake_case JSON and DB columns, lowercase snake enums, NFC at every text boundary, ISO 8601 dates, "today" in Asia/Ho_Chi_Minh. Secrets only in environment/Secret Manager.

**Current status (2026-10-23):** Story 1.1 done — dev Supabase + Qdrant cluster live and verified; prod Supabase, Vercel and GCP/Secret Manager deferred to the demo phase. Story 1.2 done — part A (repository scaffold, migrations runner, API wiring) and part B (CI five jobs + secret-gated deploy jobs on main, develop/main branching model, canonical-LF data-gates re-freeze).

## UX & Interaction Patterns

- Five auth surfaces share one shell: G1 register, G2 verify-email, G3 login, G4 forgot-password, G5 reset-password (G6 account is Epic 3). The auth-card is max 420 px wide with 24 px padding, 2xl radius and one stable `<h1>`.
- Form fields have a visible label above (placeholder is an example), min-height 44 px, `border-strong` outline, primary focus ring, and inline errors bound with `aria-describedby`; focus moves to the first invalid field. Passwords use `new-password` on register/reset and `current-password` on login, with a labeled show/hide control.
- Anti-enumeration copy: sign-up and forgot-password never confirm whether an email exists; the generic sign-in error is attached to the form with `role="alert"`. Expired or used confirmation/reset links offer a "Gửi link mới" action leading to G4.
- Submitting shows a spinner and `aria-disabled="true"` while keeping focus and fields visible; no layout shift. Resend stays disabled for 60 seconds with a visible countdown and status-region milestones at 30 s and 10 s, then re-enables.
- Post-auth landing: `user` → `/`, `editor`/`admin` → `/admin`, focus on the surface `<h1>`. A draft `{question, domain, returnTo}` in sessionStorage returns the citizen to the composer, prefilled and focused but never auto-sent; it survives failed login and session expiry and clears only after a successful send. A confirmation link lands on G3 with a success message, then redirects by role.

## Cross-Story Dependencies

- 1.2 needs 1.1 (platforms, SMTP, scheduler). 1.3 and 1.4 need the 1.2 scaffold and CI. 1.5 needs 1.1 and 1.4 (auth-card/form-field). 1.6 needs 1.5 (role hook, resend throttle, auth shell). 1.7 needs 1.5 (profiles, trigger, token hook) and 1.2 (`deps/auth.py`, CI). The `integration` CI job is defined in 1.5 and extended in 1.7, then by Epics 2 and 3.
- Epic 2 depends on Epic 1's platforms, scaffold, migrations runner and guards; Epic 3 depends on the generated contract, auth screens, draft mechanism and design tokens.
