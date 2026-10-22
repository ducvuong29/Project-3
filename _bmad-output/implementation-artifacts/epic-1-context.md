# Epic 1 Context: Accounts & Trusted Foundation

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Epic 1 turns the existing repository (corpus tooling, eval and planning docs) into a deployable, access-controlled foundation: a visitor can register, confirm email, sign in (returning to their exact question and domain without auto-sending), reset a password, and sign out. Roles (`user`, `editor`, `admin`) travel in the session token and gate routes and APIs, backed by database row security. It also provisions every platform later epics deploy to and establishes the shared contract (Pydantic → OpenAPI → generated TypeScript) and design-token system with an automated WCAG contrast baseline.

## Stories

- Story 1.1: Platform Provisioning & Environments
- Story 1.2: Repository Scaffold, Migrations Runner & CI
- Story 1.3: One Data Contract
- Story 1.4: Design Token Layer & Contrast Baseline
- Story 1.5: Sign-up & Email Verification (G1–G2)
- Story 1.6: Login, Password Reset & Lossless Return (G3–G5)
- Story 1.7: Roles, Guards & RLS

## Requirements & Constraints

- Authentication is mandatory to ask: Supabase Auth email + password; self sign-up always yields `user`; `editor`/`admin` are granted administratively. Sign-in returns the user to their intended question prefilled but never auto-sent; the selected domain survives the round trip.
- Access control has three layers: backend JWT/role checks (anonymous/user/editor/admin matrix), database RLS (deny-by-default; per-user policies only on history tables, added in Epic 3), and private Storage with signed URLs. The service-role key never reaches the web app or `NEXT_PUBLIC_*` variables. Only health, domains, and article text are public.
- The contract is defined once in Pydantic, exported as OpenAPI, and generates frontend TypeScript types; the frontend renders backend content only. Breaking changes require a schema-version bump and fail CI.
- Auth must not leak account existence: sign-up and password-recovery outcomes are indistinguishable for known and unknown emails. Passwords are at least 8 characters; email confirmation is on; resend is server-throttled to 60 seconds and mirrored by a visible countdown.
- All required checks are blocking: unit, contract diff/breaking, frozen-data gates, index-sync and retrieval-gate placeholders, and an integration job (defined here) that uses real dev secrets and fails rather than skips.
- Platform constraints: light mode only; no PWA, push, native app, analytics, or ad pixels; `/` first-load JavaScript is at most 170 KB gzipped, asserted in CI.
- The token layer reproduces the palette, 15-level typography, spacing, and radius tokens; all 26 contrast pairs are asserted as exact ratios (not a blanket floor); typography floors hold at 360px; Vietnamese-subset fonts are self-hosted. Literal colors outside the token file and undefined token references fail lint.

## Technical Decisions

- Stack is fixed: Next.js 16.4.1 + TypeScript + Tailwind 4.3.3 + shadcn/ui; Python 3.12 for `api/`, `eval/`, `scripts/` (`work/` stays 3.14). Backend pins include FastAPI 0.143.2 and Pydantic 2.14.1; types use openapi-typescript 7.13.0.
- Environments: separate Supabase `dev`/`prod` projects with Supabase built-in email on both (owner decision 2026-10-22, replacing the Mailtrap/Brevo/Resend plan); one Qdrant cluster with `dev__`/`test__` prefixes (a config-load test forbids dev code touching `live__`); one Vercel project; Cloud Run service `api` + job `ingest` in `asia-southeast1`; Artifact Registry; per-environment Secret Manager; private Storage bucket; scheduler health ping.
- Migrations are ordered SQL files applied by a ledger-based idempotent runner before deploy — not at container startup; a broken file aborts the deploy without shifting traffic.
- CI has five required jobs: unit, contract (placeholder until Story 1.3), data-gates (strip CR from `FREEZE.sha256`, then split and date verification), index-sync (skip until Epic 2), retrieval-gate (skip until Epic 3). Main deploys build one image tagged with the commit, deploy `--no-traffic`, and promote only after `/healthz` returns 200.
- Contract rules: all models in `api/rag/contracts.py`; the SSE stream is a discriminated union keyed by `type`; every event carries `type`, `schema_version`, `request_id`, and a global 1-based `seq`; grammar is `meta` → `status`/`parts` → `retrieved` → `claim`/`gap` → exactly one terminal (`final` | `clarify` | `error`), with no `error` after the first claim.
- Access model: `/v1/ask` and conversation routes require any valid Supabase JWT; admin routes check `app_metadata.user_role` (`admin`|`editor`) in one `require_admin` dependency and never read Supabase's top-level `role` claim. Eval-only fields require the eval key or an admin JWT.
- Auth data: a `profiles` row is created by a SECURITY DEFINER signup trigger with a pinned search path; a custom-access-token hook puts the role into the JWT. RLS is enabled in the same migration, and the signup trigger must still work afterwards. Errors use `{code, message_vi, retryable}`; JWT verification uses asymmetric JWKS (HS256 only for a legacy secret).
- Conventions: snake_case JSON/DB, lowercase snake enums, NFC, ISO 8601. Secrets live only in environment/Secret Manager; `.key`/`.pem` files need a gitignore entry first.

**Current status (2026-10-22):** Supabase `dev` and the Qdrant cluster are provisioned and verified. SMTP is Supabase built-in email on both projects (owner decision 2026-10-22). Production provisioning (Supabase `prod`, Vercel, GCP/Secret Manager) is deferred to the demo phase.

## UX & Interaction Patterns

- Six auth surfaces share one shell: G1 register, G2 verify-email, G3 login, G4 forgot-password, G5 reset-password (this epic), and G6 account (Epic 3). The auth-card is at most 420px wide with 24px padding, 2xl radius, and one `<h1>`.
- Fields have visible labels (placeholder is an example, not a label), 44px minimum height, a `border-strong` outline, inline errors bound with `aria-describedby`, and focus moved to the first invalid field. Passwords use `new-password` on register/reset and `current-password` on login, with labeled show/hide.
- Error copy is fixed and anti-enumerating: identical outcomes for existing and non-existing emails; generic sign-in failure at form level with `role="alert"`; unconfirmed email offers resend; expired reset links offer a new-link action to the forgot-password screen.
- Submit states keep focus (`aria-disabled`, never true `disabled`), show a spinner, and keep fields visible. Resend uses a 60-second disabled countdown with status-region milestones, then re-enables.
- Post-auth: a held question returns to the composer, caret at the end and text scrolled into view (never auto-sent); otherwise `user` lands on `/` and `editor`/`admin` on `/admin`, focus on the surface `<h1>`. A draft `{question, domain, returnTo}` lives in sessionStorage, survives failed login and session expiry, and clears only after a successful send (hook in Epic 3). The confirmation link lands on G3 with a success message, then the role landing.

## Cross-Story Dependencies

- 1.2 depends on 1.1 (platforms, SMTP, scheduler). 1.3 and 1.4 depend on the 1.2 scaffold and CI. 1.5 depends on 1.1 (Supabase/SMTP) and 1.4 (auth-card/form-field visuals). 1.6 depends on 1.5 (role hook, resend throttle, auth shell). 1.7 depends on 1.5 (profiles table, trigger, token hook) and 1.2 (`api/app/deps/auth.py`, CI).
- Story 1.7 extends the `integration` CI job first defined in Story 1.5; later Epic 2/3 stories extend it again.
- Epic 2 depends on Epic 1's platforms, scaffold, migrations runner, and role guards. Epic 3 depends on the generated contract, auth screens, draft mechanism, and design tokens. Contract history fields are provisional in Story 1.3 and finalized in Epic 3.
