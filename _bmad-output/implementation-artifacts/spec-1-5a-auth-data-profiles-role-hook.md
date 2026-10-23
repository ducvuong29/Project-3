---
title: 'Auth Data: Profiles, Role Hook & Integration CI (1.5a)'
type: 'feature'
created: '2026-10-23'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 4ad75b3d2f864c837e07eae077865b9f3f5ee033
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Sign-up today creates a bare `auth.users` row. Nothing stores the role, nothing puts it into the JWT, and no CI job checks the dev project. Stories 1.5b, 1.6 and 1.7 have nothing to build on.

**Approach:** Add migration `0003_profiles.sql`. It creates `profiles` (`role='user'`, written by a SECURITY DEFINER signup trigger), enables RLS deny-by-default, and adds a custom-access-token hook that writes `app_metadata.user_role`. Enable the hook on dev. Add a required `integration` CI job that migrates dev and asserts the result.

## Decisions

- **SMTP (owner, 2026-10-23):** the owner configures Supabase SMTP with their own email. CI never asserts on email delivery or the inbox, and no SMTP secret is used. Integration tests create users only through the admin API (`email_confirm: true`) and never call `signUp`/`resend`.
- **Planning sync (owner-approved, 2026-10-23):** edit epics.md in three places and leave every other planning doc unchanged.
  - :404 — dev/prod SMTP is Supabase SMTP with the owner's email; drop Mailtrap/Brevo/Resend.
  - :535 — drop "observable qua sandbox SMTP API".
  - :561/:563 — drop the SMTP sandbox. The job asserts profile + RLS + JWT role on admin-created users; email delivery and resend become manual checks.
- **Secrets (owner, 2026-10-23):** Claude sets four repo secrets with `gh secret set`, piping each value through stdin and never printing it.
  - `SUPABASE_DEV_URL`, `SUPABASE_DEV_ANON_KEY` and `SUPABASE_DEV_SERVICE_ROLE_KEY` come from `story-1-1/.env.story-1-1.local`.
  - `DEV_DATABASE_URL` does not exist there; compose it. Use the session pooler `postgresql://postgres.hodpucawnuodqmcgjkta:<percent-encoded SUPABASE_DEV_DB_PASSWORD>@aws-<n>-ap-southeast-1.pooler.supabase.com:5432/postgres`.
  - Port 5432 is required: `migrate.py:78` takes a session advisory lock, and runners have no IPv6.
  - Find `<n>` (0 or 1) with a `select 1` probe.
- **Hook enablement (owner manual step):** the owner turns the hook on in the dashboard (Authentication → Hooks → Customize Access Token → `public.custom_access_token_hook`). The template's `config push` would also push the commented-out SMTP block, which could wipe the owner's SMTP. `config.toml` is updated as the record only and is never pushed.
- **Dev is the shared target:** `integration` migrates dev on every push/PR. For a single-dev project it is accepted that an unmerged PR migration can land on dev. A `concurrency` group serialises runs. Fork and Dependabot PRs have no secrets, so they fail by design.
- **Applied migrations are immutable:** `migrate.py` has no checksum, so never edit `0003` after it has run on dev; fix it with `0004+`. No later migration may drop the hook function while the hook is enabled.
- **Split:** Story 1.5b (in deferred-work) covers the G1/G2 web screens. Story key `1-5` stays open until 1.5b ships.

## Boundaries & Constraints

**Always:**
- `0003` is idempotent and fully schema-qualified (`public.`, `auth.`). Use `CREATE TABLE IF NOT EXISTS`, `CREATE OR REPLACE FUNCTION`, and `DROP TRIGGER/POLICY IF EXISTS` before each create. Function bodies are dollar-quoted, because `migrate.py:26-91` rejects top-level `BEGIN`/`END`. The file ends with the backfill `INSERT INTO public.profiles (id) SELECT id FROM auth.users ON CONFLICT DO NOTHING`.
- Both functions use `SET search_path = ''`. The trigger always writes `'user'` and never reads `raw_user_meta_data` or `raw_app_meta_data`.
- Grants:
  - `GRANT USAGE ON SCHEMA public TO supabase_auth_admin`.
  - `profiles`: `GRANT SELECT` to `supabase_auth_admin`; RLS enabled; `REVOKE ALL` from `anon` and `authenticated`. Exactly one policy: `FOR SELECT TO supabase_auth_admin USING (true)`.
  - `custom_access_token_hook`: `GRANT EXECUTE` to `supabase_auth_admin`; `REVOKE EXECUTE` from `authenticated`, `anon` and `public`.
  - `handle_new_user`: `REVOKE EXECUTE` from `public`, `anon` and `authenticated`.
- Hook behaviour: keep every other claim; create `app_metadata` when it is absent; a missing profile row yields `'user'`.
- Integration secrets are scoped to the steps that use them, never set at job level. `integration` fails rather than skipping when a secret or the test directory is missing. No `continue-on-error`, no `if: secrets`.

**Never:** web/UI code (1.5b); `require_user`/`require_admin` or JWKS verification (1.7); reading the top-level `role` claim; `supabase config push`; committing or printing secrets or tokens; touching prod.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error Handling |
|---|---|---|---|
| New user | insert into `auth.users` | one `profiles` row with `role='user'`, even when `raw_user_meta_data` says `{"role":"admin"}` | — |
| Re-apply | `0003` already applied, ledger reset | no error, one trigger/policy, no duplicate rows | — |
| Backfill | `auth.users` row created before `0003` | gets a `user` profile on apply | — |
| Hook, role row | event for a user with `role='editor'`, run as `supabase_auth_admin` | `claims.app_metadata.user_role='editor'`, other claims unchanged | — |
| Hook, no row | unknown `user_id` | `user_role='user'` | — |
| Hook, no app_metadata | `claims` lacks `app_metadata` | `app_metadata` created with `user_role` | — |
| Client roles | `SET ROLE anon` / `authenticated`: select `profiles`, execute the hook | permission denied (SQLSTATE 42501) | — |
| REST read | anon key / user JWT `GET /rest/v1/profiles` | 401 for anon, 403 for authenticated | — |
| Missing secret | an integration env var is unset | the run fails and names the variable | no skip |

</frozen-after-approval>

## Code Map

- `api/db/migrations/0001_bootstrap.sql`, `0002_alter_bootstrap.sql` -- ledger only. `scripts/migrate.py` applies files in order and holds an advisory lock (`:78`).
- `api/tests/test_migrations.py` -- applies all migrations into a throwaway schema via `PGOPTIONS=-csearch_path=<schema>` (`:50-55`) on plain `postgres:16-alpine`. The CI user `app` is a superuser (`ci.yml:17-23`). Lines `:78-92` and `:105-108` hard-code two migrations. `public.`/`auth.` objects outlive `DROP SCHEMA … CASCADE`, so they are shared across tests.
- `api/pyproject.toml:26` -- `testpaths = ["tests"]`. Integration tests therefore live outside `api/tests`, in `api/integration_tests/`.
- `.github/workflows/ci.yml` -- jobs `unit`, `contract`, `data-gates`, `index-sync`, `retrieval-gate`; deploy jobs `need` all five. Reuse `unit`'s uv/Python 3.12 setup.
- `tests/test_ci_workflow.py` -- `REQUIRED_JOBS` (`:15`); `NEVER_RETRIED` covers pytest/migrate (`:18-31`); retry guard (`:209`); `EXPECTED_TIMEOUTS` (`:152`); deploy-needs check (`:129-132`); every `uv run` must be `--locked` (`:271`). `tests/test_repo_layout.py` holds the required-file list, which is append-only.
- `_bmad-output/implementation-artifacts/story-1-1/supabase-config/supabase/config.toml:296-299` -- the commented hook block. Set it enabled with uri `pg-functions://postgres/public/custom_access_token_hook` as the record.
- `story-1-1/runbook.md` §2.3/§2.4/§7 and `checklist.md` SB-10/SB-12 -- update for SMTP, the hook, and the resend-check method.

## Tasks & Acceptance

**Execution:**
- [x] `api/db/migrations/0003_profiles.sql` -- creates:
  - `public.profiles`: `id uuid pk references auth.users on delete cascade`; `role text not null default 'user'` with a check that it is in user/editor/admin; `created_at timestamptz not null default now()`.
  - `public.handle_new_user()` plus the `AFTER INSERT` trigger `on_auth_user_created`.
  - `public.custom_access_token_hook(event jsonb) returns jsonb stable`.
  - The grants, RLS, policy and backfill from Boundaries.
- [x] `api/tests/test_migrations.py` -- coverage:
  - An autouse fixture that runs before every `_run_migrate`. Only when they are missing, it creates schema `auth`, `auth.users(id uuid primary key, raw_user_meta_data jsonb, raw_app_meta_data jsonb)`, and roles `anon`, `authenticated`, `supabase_auth_admin` (`DO $$ … EXCEPTION WHEN duplicate_object`). It never drops them.
  - Update the hard-coded two-migration assertions to three.
  - One test per matrix row through "Client roles", using `SET ROLE` for role checks.
  - Each test deletes the `auth.users` rows it created.
- [x] `api/integration_tests/conftest.py`, `api/integration_tests/test_auth_dev.py` -- against dev:
  - The conftest fails and names any missing env var. It deletes stale `it-%@example.com` users at session start.
  - Flow: admin-create `it-<uuid>@example.com`, then assert the profile row and `relrowsecurity`, then the REST 401/403. Then password-grant a token and base64-decode its payload: `app_metadata.user_role == 'user'` and top-level `role == 'authenticated'`.
  - Teardown deletes the user. Use `httpx` and `psycopg`.
- [x] `.github/workflows/ci.yml` -- job `integration`: `timeout-minutes: 15`, `concurrency: {group: integration-dev, cancel-in-progress: false}`.
  - `uv sync --locked --project api` runs inside the retry wrapper.
  - Step `uv run --locked --project api python scripts/migrate.py --dir api/db/migrations` with `DATABASE_URL: ${{ secrets.DEV_DATABASE_URL }}`.
  - Then step `uv run --locked --project api pytest -q api/integration_tests` with the four secrets.
  - Both deploy jobs `need` it.
- [x] `tests/test_ci_workflow.py`, `tests/test_repo_layout.py` -- six required jobs plus `integration: 15` timeout; integration runs migrate before pytest, with no job-level secrets and no skip guard. Register the new files.
- [x] Dev rollout, in this order, before the branch is pushed:
  1. Run `gh secret set` ×4 (Decisions).
  2. Run `migrate.py` on dev with the composed URL.
  3. Run the integration tests locally; the role assertion is expected to fail until the hook is on.
  4. Update the `config.toml` record.
  5. **HALT for the owner** to enable the hook in the dashboard.
  6. Re-run the integration tests until green.
- [x] `epics.md` (the Decisions lines), `runbook.md`, `checklist.md`, `AGENTS.md` (six CI jobs; integration tests path), `.env.example` (integration var names only) -- doc sync.

**Acceptance Criteria:**
- Given the stubbed plain Postgres, when `pytest api/tests` runs, then every matrix row from "New user" to "Client roles" passes, and the ledger lists three migrations.
- Given the four dev secrets and the hook enabled, when `integration` runs on push/PR, then dev is migrated. The profile row, `relrowsecurity`, the REST 401/403 and the JWT claims (`app_metadata.user_role='user'`, `role='authenticated'`) assertions pass, and the test user is deleted.
- Given an unset integration env var, when the integration tests start, then they fail and name the variable.

## Verification

**Commands:**
- `DATABASE_URL=<local pg> uv run --locked --project api pytest -q api/tests` -- expected: pass.
- With the four vars exported (`DEV_DATABASE_URL` composed as in Decisions): `uv run --locked --project api pytest -q api/integration_tests` -- expected: pass against dev.
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- expected: pass.
- After pushing: `gh run watch` -- expected: all six jobs green.

**Manual checks (owner, after SMTP is configured):**
- Register one real address on dev. Exactly one mail arrives; its link host is the dev project and it carries `redirect_to=http://localhost:3000/auth/login`.
- Resend within 60 s. Expect 429 with the "only request this after … seconds" text, not `over_email_send_rate_limit` (that is the quota).
- Resend again after 60 s; it is accepted. Delete the user.

## Implementation Notes

- 2026-10-23, implementation (subagent): `0003_profiles.sql`; `test_migrations.py` autouse Supabase stub + three-migration ledger + one test per matrix row through "Client roles" + backfill; `api/integration_tests/` (conftest fails naming missing vars, stale-user sweep, secret fields hidden from `DevEnv` repr); CI `integration` job; guards; docs (epics.md three places, runbook, checklist, AGENTS.md, `.env.example`, `config.toml` record only).
- Dev rollout: four secrets set via stdin; pooler host `aws-0-ap-southeast-1`; `0003` applied to dev; owner enabled the hook in the dashboard (2026-10-23); `api/integration_tests` then passed against dev (1 passed).
- Orchestrator (matrix audit): added `api/tests/test_integration_env_guard.py` (runs the integration suite with one var unset; asserts a non-zero exit naming it) and registered it in the layout guard.
- Verification (local): `api/tests` 117 passed, 0 skipped, on `postgres:16-alpine` (Docker, port 55432); root suite 93 passed; integration 1 passed against dev.
- Incident: the first failed integration run printed the dev service-role key in a pytest assertion repr inside the subagent transcript (not in git or CI); repr fixed; owner informed, rotation optional.
- Side fix on develop (`2772085`, 1.4b): CI Chromium install without `--with-deps` — apt hung on an Azure mirror past the 10 min retry timeout.

## Review Triage Log

Spec review (pre-approval, 2026-10-23): 10 findings, all verified and applied in this draft:
- two-migration assertions plus an autouse stub fixture;
- a schema-qualified, dollar-quoted, shared-object test plan;
- `GRANT USAGE ON SCHEMA public` plus `SET ROLE` tests;
- the `DEV_DATABASE_URL` composition;
- rollout order, with the hook enabled from the dashboard instead of `config push` (SMTP-wipe risk);
- step-scoped secrets, concurrency and the CI guard constraints;
- integration tests moved out of `testpaths`;
- hardening (trigger EXECUTE revoke, no metadata role, exact policy, `app_metadata` creation, backfill, immutable migrations);
- G/W/T ACs, deterministic 401/403, the top-level `role` assertion and a stale-user sweep;
- the manual 429 check distinguishing throttle from quota.

Pass 1 (2026-10-23) — blind-hunter (BH), edge-case-hunter (EC), verification-gap (VG):

- VG-1 dev integration only checks the default `'user'` role, so a hook silently falling back to `'user'` on real Supabase passes — medium (pre-verified gap) → patch (set `editor` over psycopg, re-login, assert `editor`).
- BH-6 / EC-16 client-role test covers SELECT only; DML denial (self-promotion) unasserted — low — verified (`test_client_roles_cannot_read_profiles_or_run_the_functions`) → patch (INSERT/UPDATE/DELETE → 42501).
- BH-8 / EC-4 / VG-other stale-user sweep deletes a concurrent run's live user — low — verified (`conftest.py:52`, no age filter; concurrency group covers CI only) → patch (`created_at < now() - 1 hour`).
- EC-8 / BH-3 hook-off failure surfaces as KeyError — low — verified → patch (explicit message).
- EC-15 `_reset_0003_ledger` does not assert a row was deleted — low — verified (`test_migrations.py:177-179`) → patch.
- BH-12a / EC-18 checklist "Update 2026-10-23" run-on text — low — verified → patch (`<br>`).
- BH-12e `AGENTS.md` gained an unrelated "Skills first" section — verified in the working tree; not in the subagent's report and outside 1.5a → excluded from this story's commit; owner asked about its origin.
- BH-2 / EC-12 / VG-other PRs migrate shared dev — rejected — owner-accepted decision (Decisions: dev is the shared target).
- BH-1 / EC-11 fork PRs have no secrets — rejected — owner-accepted decision (fail by design).
- BH-4 / EC-13 / VG-other uncommented hook block in `config.toml` invites a `config push` — false — the block now records the live state (hook enabled); the SMTP-wipe risk belongs to any push of this template and is documented in the runbook and spec Never.
- BH-5b `service_role` lacks a grant on `profiles` — false — only `anon`/`authenticated` are revoked; Supabase default privileges keep `service_role`'s grants.
- BH-5a / EC-3 backfill races or holds locks — false — `ON CONFLICT DO NOTHING`; dev has a handful of users.
- EC-1 null `claims` or a non-uuid `user_id` breaks every login — low — Supabase always sends both per the hook contract → reject.
- EC-2 a pre-existing `app_metadata.user_role` is overwritten — false — by design, the profile is the single source; `jsonb_set` overwrites.
- BH-7 stub test against a real Supabase DSN deletes `auth.users` rows — low — tests delete only ids they created; `DATABASE_URL` for unit tests is a throwaway DB → reject.
- EC-14 parallel (xdist) runs collide on shared objects — low — xdist is not used → reject.
- BH-9 / VG-other env-guard covers one variable; list duplicated three times — low — the conftest reports every missing name; drift fails loudly → reject.
- EC-17 nested pytest timeout unhandled — low — a timeout still fails the test → reject.
- BH-10a / EC-9 `from conftest import DevEnv` collides with another conftest — false — `api/tests` has no conftest.py, and CI runs the two dirs separately.
- BH-10b monolithic integration test; 403 depends on the PostgREST version — low — the matrix fixes 401/403; one test keeps a single dev user → reject.
- EC-5 / EC-6 / EC-7 teardown errors, create without `id`, 429 on the password grant — low — loud failures on a serialized job → reject.
- EC-10 concurrency cancels superseded pending runs — low — GitHub behaviour; the latest commit is always tested → reject.
- BH-11 permissions block / artifacts / `wake_services` / pooler + advisory lock — false or low — no other job sets `permissions`; the pooler on 5432 is a session pooler and `migrate.py` passed on it against dev; a paused dev project failing the gate is intended → reject.
- BH-11 deploy jobs blocked by a dev outage — rejected — the epics AC makes `integration` required.
- BH-13 no rollback, and shape drift is invisible to `CREATE TABLE IF NOT EXISTS` — low — the migrations are forward-only by Decisions → reject.
- BH-12b/c/d SB-12 wording, a 1.5 vs 1.5b reminder, import order — low — cosmetic → reject.
- EC-claim missing-test-file guarantee unverified — false — pytest exits 5 when it collects no tests, which fails the step.
