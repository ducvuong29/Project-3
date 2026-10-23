---
title: 'Auth Data: Profiles, Role Hook & Integration CI (1.5a)'
type: 'feature'
created: '2026-10-23'
status: 'draft'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A sign-up today creates a bare `auth.users` row. Nothing stores the role and nothing puts it in the JWT, and no CI job checks the dev project, so Stories 1.5b, 1.6 and 1.7 have nothing to build on.

**Approach:** Migration `0003_profiles.sql` adds `profiles` with `role='user'`, written by a SECURITY DEFINER signup trigger. It enables RLS deny-by-default and adds a custom-access-token hook that writes `app_metadata.user_role`. The hook is enabled on dev, and a required `integration` CI job migrates dev and checks the result.

## Decisions

- **SMTP (owner 2026-10-23):** the owner configures Supabase SMTP with their own email. CI never asserts email delivery or inbox contents, and no SMTP secret is used. Integration tests create users through the admin API (`email_confirm: true`) and never call `signUp`/`resend`, so the owner's mailbox never takes bounces.
- **Planning sync (owner approved 2026-10-23):** edit epics.md:404 (dev/prod SMTP = Supabase SMTP with the owner's email; no Mailtrap/Brevo/Resend), :535 (drop "observable qua sandbox SMTP API") and :561/:563 (no SMTP sandbox; assert profile + RLS + JWT role via admin-created users; email delivery and resend are manual checks). Nothing else in the planning docs mentions the sandbox.
- **Secrets (owner 2026-10-23):** Claude sets `SUPABASE_DEV_URL`, `SUPABASE_DEV_ANON_KEY`, `SUPABASE_DEV_SERVICE_ROLE_KEY` and `DEV_DATABASE_URL` (the session-pooler URI, since runners lack IPv6) with `gh secret set`, from the gitignored `story-1-1/.env.story-1-1.local`. No value is printed or committed.
- **Dev is the shared target:** `integration` runs `migrate.py` on dev for every push/PR before testing. Accepted for a single-developer project: an unmerged PR migration can land on dev.
- **Split:** G1/G2 web screens are Story 1.5b (deferred-work); the story key `1-5` stays open until 1.5b ships.

## Boundaries & Constraints

**Always:**
- `0003` is idempotent: `CREATE TABLE IF NOT EXISTS`, `CREATE OR REPLACE FUNCTION`, `DROP TRIGGER/POLICY IF EXISTS`, then create.
- Both functions use `SET search_path = ''` and schema-qualify every name.
- `profiles`: RLS enabled; `REVOKE ALL` from `anon`/`authenticated`; exactly one policy, `SELECT` for `supabase_auth_admin`; `GRANT SELECT` to `supabase_auth_admin` only.
- Hook: `GRANT EXECUTE` to `supabase_auth_admin`; `REVOKE EXECUTE` from `authenticated`, `anon` and `public`. It keeps every other claim, and a missing profile yields `'user'`.
- Enable the hook only after `0003` is on dev; a hook pointing at a missing function breaks every login.
- `integration` fails (never skips) when a secret or the test directory is missing; no `continue-on-error`, no `if: secrets`.

**Never:** web/UI code (1.5b); `require_user`/`require_admin` or JWKS verification (1.7); reading the top-level `role` claim; a `supabase config push` whose diff touches SMTP; committing secrets or tokens; touching prod.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error Handling |
|---|---|---|---|
| New user | insert into `auth.users` | one `profiles` row, `role='user'` | — |
| Re-apply | `0003` already applied, ledger reset | no error, no duplicate objects | — |
| Hook, role row | event for a user with `role='editor'` | `claims.app_metadata.user_role='editor'`, other claims unchanged | — |
| Hook, no row | event for an unknown `user_id` | `user_role='user'` | — |
| Hook, no app_metadata | `claims` lacks `app_metadata` | key created holding `user_role` | — |
| Client read | anon key or user JWT `GET /rest/v1/profiles` | 0 rows or 401/403, never data | — |
| Missing secret | an integration env var unset in CI | job fails, naming the variable | no skip |

</frozen-after-approval>

## Code Map

- `api/db/migrations/0001_bootstrap.sql`, `0002_alter_bootstrap.sql` -- ledger only; `scripts/migrate.py` applies files in order with a `schema_migrations` ledger.
- `api/tests/test_migrations.py` -- applies all migrations into a throwaway schema (`PGOPTIONS=-csearch_path=<schema>`) on plain `postgres:16-alpine` (`ci.yml:17-47`). Plain Postgres lacks `auth.users` and the Supabase roles, so a fixture must create a stub when missing: schema `auth`, `auth.users(id uuid primary key)`, roles `anon`, `authenticated`, `supabase_auth_admin`. `public.` objects are shared across test schemas, which is why the DDL must be idempotent.
- `_bmad-output/implementation-artifacts/story-1-1/supabase-config/supabase/config.toml:296-299` -- the commented `[auth.hook.custom_access_token]`. Set `enabled = true` and `uri = "pg-functions://postgres/public/custom_access_token_hook"`. CLI 2.111.0 is logged in; runbook §2 has the push command.
- `.github/workflows/ci.yml` -- jobs `unit`, `contract`, `data-gates`, `index-sync`, `retrieval-gate`; the deploy jobs `needs` all five. Reuse the uv/Python 3.12 setup steps from `unit`.
- `tests/test_ci_workflow.py:15,124-132` -- `REQUIRED_JOBS` (five) and the deploy-needs assertion; `tests/test_repo_layout.py` holds the required-file list (append-only).
- `_bmad-output/implementation-artifacts/story-1-1/runbook.md §2.4, §7` and `checklist.md SB-10/SB-12` -- record the SMTP change and the hook.

## Tasks & Acceptance

**Execution:**
- [ ] `api/db/migrations/0003_profiles.sql` -- profiles table (`id` uuid pk → `auth.users` on delete cascade; `role` text not null default `'user'` check in user/editor/admin; `created_at` timestamptz default now()), `public.handle_new_user()` + `AFTER INSERT` trigger `on_auth_user_created`, RLS/grants/policy, `public.custom_access_token_hook(event jsonb) returns jsonb stable` -- auth data
- [ ] `api/tests/test_migrations.py` -- stub fixture; tests for every I/O matrix row up to "Hook, no app_metadata", plus `relrowsecurity` and no anon/authenticated policy (`pg_policies`) -- unit coverage
- [ ] `api/tests/integration/conftest.py`, `api/tests/integration/test_auth_dev.py` -- the conftest fails when an env var is missing. Use `httpx` against Auth/REST and `psycopg` on `DEV_DATABASE_URL`. Steps: admin-create `it-<uuid>@example.com`; assert the profile row and RLS; password-grant a token and base64-decode its payload for `app_metadata.user_role == 'user'`; check anon and user-token REST reads; delete the user in teardown. Exclude `integration/` from the unit job's `api/tests` run. -- integration
- [ ] `.github/workflows/ci.yml` -- job `integration` (runs-on ubuntu, timeout 15, env from the four secrets): checkout, uv + Python 3.12, `migrate.py --dir api/db/migrations` with `DATABASE_URL=$DEV_DATABASE_URL`, then `pytest -q api/tests/integration`; both deploy jobs also `need` it -- required gate
- [ ] `tests/test_ci_workflow.py`, `tests/test_repo_layout.py` -- six required jobs; integration order migrate → pytest, no skip guard; new files registered -- guards
- [ ] GitHub secrets -- `gh secret set` ×4 from the local secrets file (Decisions) -- CI access
- [ ] Dev rollout -- `migrate.py` on dev, then `config.toml` hook block plus `supabase config push` (confirm the diff is hook-only) -- live hook
- [ ] `epics.md` (Decisions lines), `runbook.md`, `checklist.md`, `AGENTS.md` (six CI jobs), `.env.example` (integration vars, names only) -- doc sync

**Acceptance Criteria:**
- Given a Supabase-stubbed Postgres, when the unit job runs, then the trigger, RLS, hook and re-apply tests pass.
- Given the four dev secrets, when `integration` runs on push/PR, then dev is migrated and the profile, RLS, anon/user-read and JWT `app_metadata.user_role` assertions pass, and the test user is deleted.
- Given the hook is enabled on dev, when a confirmed user signs in, then the access token carries `app_metadata.user_role='user'` and the top-level `role` is still `authenticated`.

## Verification

**Commands:**
- `DATABASE_URL=<local pg> uv run --locked --project api pytest -q api/tests --ignore=api/tests/integration` -- expected: pass
- `set -a; . <secrets file>; set +a; uv run --locked --project api pytest -q api/tests/integration` -- expected: pass against dev
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- expected: pass
- `gh run watch` on the pushed branch -- expected: all six jobs green

**Manual checks:**
- Owner, after configuring SMTP: register one real address on dev. One mail arrives, with link host = the dev project and `redirect_to=http://localhost:3000/auth/login`. Resend within 60 s → 429; after 60 s → accepted. Delete the user.
