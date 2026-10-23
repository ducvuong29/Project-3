---
title: 'DB & Web Isolation: Hook Fail-Closed, RLS Matrix, Service-Role Scan (1.7b)'
type: 'feature'
created: '2026-10-23'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 10af92c03f0e0448a3b007235d3971ece3dd6ab9
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-1-7a-api-guards-caller-matrix-fixtures.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Story 1.7's database and web half is unproven. An error inside `custom_access_token_hook` fails the login instead of falling back to `user`. No executable check shows that RLS covers every table. `public.schema_migrations` (0001) has no RLS, and Supabase's default grants expose it to `anon`/`authenticated` through PostgREST. Nothing stops service-role material from reaching the web bundle.

**Approach:** Forward migration `0004` makes the hook fail closed and locks the ledger. A dev integration suite runs the RLS matrix over `pg_tables`/`pg_policies`, an A/B two-JWT test, self-escalation and signup-trigger regressions. A stdlib scanner runs on the web build, on `NEXT_PUBLIC_*` values and on web source, in CI `unit` and `deploy-web`.

## Decisions

- **Hook (`0004`):** `CREATE OR REPLACE` the hook with the same signature and grants, never dropping it. Only the profile lookup sits in a `BEGIN … EXCEPTION WHEN OTHERS` block. On error the hook logs `RAISE WARNING` with SQLSTATE and `user_id` (no claims), and the role becomes `user`. `claims` is coalesced to `{}`. 0003 stays untouched.
- **Ledger (`0004`):** `ALTER TABLE schema_migrations ENABLE ROW LEVEL SECURITY` (unqualified, like 0001) and `REVOKE ALL … FROM anon, authenticated`. The runner owns the table, so owner bypass keeps `migrate.py` working.
- **RLS matrix scope:** the `public` schema, the only schema PostgREST exposes for tables. Supabase manages `storage`/`auth`. Assertions on dev:
  - every `pg_tables` row has `rowsecurity`;
  - no policy whose roles include `anon`, `authenticated` or `public` exists outside `CLIENT_POLICY_TABLES = {}`; Epic 3 adds `conversations`/`messages`, so the test is the executable template;
  - `profiles` has exactly one policy: `profiles_auth_admin_select`, SELECT, `{supabase_auth_admin}`;
  - `public` has no views;
  - no `SECURITY DEFINER` function in `public` is executable by `anon`/`authenticated`.
- **Client paths tried for escalation:**
  - `PUT /auth/v1/user` with `data` and `app_metadata` set to `user_role: admin`;
  - PostgREST PATCH and POST on `profiles`;
  - RPC calls to `custom_access_token_hook` and `handle_new_user`.
  None may grant a role. After a `refresh_token` grant, the claim is still `user` and `/probe/admin` answers 403. Email signup is not attempted, since CI sends no email; the local 0003 test already covers signup metadata.
- **Scanner `scripts/check_service_role.py`:** stdlib only, so it runs in `deploy-web` without uv. Findings name the file or variable and the rule, never the value. Exit codes: 1 for findings, 2 for a missing path (fail, not skip). Rules:
  - a JWT-shaped string whose payload has `role == "service_role"`;
  - `sb_secret_` followed by a key body;
  - in source only, the identifier `SERVICE_ROLE_KEY`.
  `NEXT_PUBLIC_*` values come from `os.environ` and from an optional `--env-file`, and are checked with the first two rules. `--build` skips the `.next/cache` directory, which is not deployed. `--source` walks the tree minus `node_modules`, `.next`, `.vercel` and `test-results`.
- **Where it runs:**
  - `unit` runs it after "Web build" with `--build web/.next --source web`. That build has no `NEXT_PUBLIC_*` set, so it guards inlined literals and source.
  - `deploy-web` runs it after "Build prebuilt output" with `--build .vercel/output --env-file .vercel/.env.production.local`, which is the real production env. The step uses the VERCEL guard.

## Boundaries & Constraints

**Always:**
- Reuse `fixture_users`, `test_user`, `jwt_payload`, `login_session` and `build_probe_app`.
- CI `integration` fails rather than skips.
- Append the new files to `REQUIRED_FILES`.
- Keep `api/openapi.json` byte-identical.

**Never:**
- Edit 0001–0003.
- Write a policy that grants clients access.
- Disable the hook.
- Print keys or tokens.
- Edit planning docs.
- Force a hook error on dev (shared login path); fail-closed is proven on local Postgres.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected |
|---|---|---|
| Hook lookup error | SELECT on `profiles` revoked from `supabase_auth_admin` (rolled-back txn), stored role `admin` | `user_role = user` + one WARNING |
| Hook bad id | `user_id: "not-a-uuid"` | `user`, WARNING |
| Hook normal | stored `editor` | `editor`, other claims kept (existing tests pass) |
| Ledger | `anon`/`authenticated` SELECT `schema_migrations` | `InsufficientPrivilege`; `relrowsecurity` true |
| A reads/patches B | A's JWT, `profiles?id=eq.B` GET/PATCH, and the mirror | 403; B's role unchanged in DB |
| Self-escalation | client paths above | no 2xx on PostgREST; DB role `user`; refreshed JWT `user`; `/probe/admin` 403 |
| Scanner | service-role JWT / `sb_secret_…` in build, `NEXT_PUBLIC_X` = service-role JWT (env or file), `SERVICE_ROLE_KEY` in source | exit 1 naming file/var |
| Scanner clean | anon JWT in build; service-role JWT only in `.next/cache` or a non-`NEXT_PUBLIC` var | exit 0 |
| Scanner missing path | `--build` dir absent | exit 2 |

</frozen-after-approval>

## Code Map

- `api/db/migrations/0003_profiles.sql:48-71` -- current hook body; copy into 0004 with the guarded lookup. Grants at `:73-75` survive `CREATE OR REPLACE`.
- `api/db/migrations/0001_bootstrap.sql` -- unqualified `schema_migrations`; local tests run with a per-test `search_path`, so 0004 must stay unqualified for it.
- `api/tests/test_migrations.py:37,107` -- `ALL_MIGRATIONS` and the "applied 3 migration(s)" assertion get updated to 4. Reuse `_call_hook` at `:183` and the `migrated`/`conn`/`user_ids` fixtures. `_reset_0003_ledger` re-applies the old hook, so no hook assertion may follow it.
- `api/integration_tests/conftest.py` -- `DevEnv`, `test_user`, `fixture_users`, `jwt_payload`, `login_session`. `test_caller_matrix_dev.py:14-17,76-85` shows the probe client and the refresh grant.
- `api/integration_tests/test_auth_dev.py` -- already asserts that signup creates a `user` profile and that REST denies `profiles`; do not duplicate it.
- `.github/workflows/ci.yml:84-86` -- unit "Web build"; `:443-449` -- deploy-web "Build prebuilt output" with its guard pattern.
- `tests/test_ci_workflow.py:182-187` -- add the new deploy-web step name to `DEPLOY_ACTION_STEPS["deploy-web"]`. `tests/test_repo_layout.py` `REQUIRED_FILES` is append-only.
- `web/.env.example:1` -- the comment "service-role" must not trip the source rule; the rule matches the identifier `SERVICE_ROLE_KEY` only.

## Tasks & Acceptance

**Execution:**
- [x] `api/db/migrations/0004_hook_fail_closed_ledger_rls.sql` -- the hook and the ledger per Decisions.
- [x] `api/tests/test_migrations.py` -- 4 migrations; the hook rows of the matrix (capture WARNING via `conn.add_notice_handler`); the ledger row; the signup trigger still creates a `user` profile after 0004.
- [x] `api/integration_tests/test_rls_matrix_dev.py` -- the matrix assertions; A/B in both directions; the trigger regression (`handle_new_user` has `prosecdef`, `proconfig` `search_path=""`, and `on_auth_user_created` is enabled).
- [x] `api/integration_tests/test_self_escalation_dev.py` -- the client paths on `test_user`; the DB role; the refreshed claim; `/probe/admin` 403.
- [x] `scripts/check_service_role.py`, `tests/test_check_service_role.py` -- the scanner, plus one test per scanner row (fake JWTs built in tests, signature segment arbitrary). The test also asserts the real `--source web` passes.
- [x] `.github/workflows/ci.yml`, `tests/test_ci_workflow.py` -- the two "Service-role isolation check" steps, plus a workflow test that pins both commands.
- [x] `tests/test_repo_layout.py` -- append the 0004 migration, the two integration files, the scanner and its test.

**Acceptance Criteria:**
- Given local Postgres, when `pytest api/tests` runs, then the hook and ledger rows pass with no skips.
- Given dev migrated to 0004 and the four secrets, when `integration` runs, then the RLS matrix, A/B, self-escalation and trigger tests pass and nothing is skipped.
- Given a client policy added to any `public` table outside `CLIENT_POLICY_TABLES`, or a table without RLS, when the matrix runs, then it fails naming the table.
- Given the CI web build, when `unit` runs, then the scanner exits 0; a planted service-role JWT makes it exit 1.

## Verification

**Commands:**
- `DATABASE_URL=<local pg> uv run --locked --project api pytest -q -rs api/tests` -- pass, 0 skipped.
- `uv run --locked --project api python scripts/migrate.py --dir api/db/migrations` (DATABASE_URL = dev), then `uv run --locked --project api pytest -q -rs api/integration_tests` -- pass.
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- pass.
- `cd web && npm run build`, then `python scripts/check_service_role.py --build web/.next --source web` -- exit 0.
- `PYTHONPATH=api uv run --locked --project api python scripts/export_openapi.py --check` -- unchanged.

## Implementation Notes

- 2026-10-23, implementation (subagent): 0004 (guarded hook lookup with RAISE WARNING; ledger RLS + REVOKE); local hook/ledger/trigger tests; dev `test_rls_matrix_dev.py` and `test_self_escalation_dev.py`; stdlib `scripts/check_service_role.py` + tests; CI steps in `unit` and `deploy-web`; layout list.
- Orchestrator fix: the `unit` scan step runs via `uv run --locked --python 3.12 python` (like Font check) instead of a bare `python`.
- Verification (orchestrator, local): `api/tests` 217 passed, 0 skipped (postgres 16 container); root suite 103 passed; `export_openapi.py --check` OK; subagent ran `npm run build` + scanner → exit 0. **Not run:** `api/integration_tests` against dev (no dev credentials in this environment) — 0004 is not yet applied to dev; the CI `integration` job applies it on the next push.
- Review pass 1 patches (subagent): predicates moved to `api/testing/rls_matrix.py` (+ matviews) with local planted-violation tests; hook resets non-object `claims`; scanner requires a target and fails on an empty tree; PUT response and DELETE checked; `severity_nonlocalized`. Re-verified: `api/tests` 222 passed, root suite 105 passed, `export_openapi.py --check` OK, scanner on `web/.next` clean, 18 integration tests collect. Dev run still pending (CI `integration`).

## Spec Change Log

## Review Triage Log

Pass 1 (2026-10-23): blind-hunter (BH), edge-case-hunter (EC), verification-gap (VG).
- VG-1: the matrix predicates run only against compliant dev; an inverted filter stays green. Verdict medium, verified (no local test exercises them). Route: patch (helpers in `api/testing/rls_matrix.py`; local planted-violation tests).
- EC-10: materialized views in `public` bypass RLS but `pg_views` omits them. Verdict low, verified. Route: patch (cover `pg_matviews`).
- EC-8: `claims` null/non-object makes `jsonb_set` raise outside the guarded lookup, failing the login. Verdict low, verified (0004 only coalesces SQL NULL). Route: patch (typeof guard + test).
- EC-1: no target args or an empty tree prints "clean". Verdict low, verified (`main` has no such check). Route: patch (require a target; empty tree → exit 2).
- EC-12 / BH-6a / VG-other: the `PUT /auth/v1/user` response is discarded; DELETE not attempted. Verdict low, verified. Route: patch.
- BH-8b: notice filter uses the localized `severity`. Verdict low, verified. Route: patch (`severity_nonlocalized`).
- VG-other / BH-8e: dev integration tests not yet run. Verdict medium, real — environment has no dev credentials. Route: reported to the owner (runs in CI `integration` on the next push).
- EC-9: unknown/NULL stored role emitted as a claim. Verdict false: `profiles.role` is `NOT NULL` with `CHECK (role IN ('user','editor','admin'))` (0003).
- EC-11: A/B hard-codes the target role `user`. Verdict false: the seed fixes `a`/`b` to `user` (`FIXTURE_ROLES`).
- EC-13: a successful POST leaves a junk admin row. Verdict false: `profiles.id` references `auth.users`, so a random id fails the FK.
- EC-14 / EC-15: manual BEGIN/ROLLBACK or the schema GRANT could leak. Verdict false: `finally` rolls back; the per-test schema is dropped in teardown.
- EC-16: runner may not own the ledger on dev. Verdict low/maybe-false: 0001 is created by the runner role (owner bypass), and Supabase's `postgres` has BYPASSRLS; a mismatch would fail loudly on the PK. Rejected.
- EC-17: REVOKE omits PUBLIC. Verdict false: tables carry no PUBLIC grant by default; Supabase grants anon/authenticated explicitly.
- EC-2: symlinks not followed. Verdict low: Vercel symlinks duplicate functions whose targets are scanned anyway. Rejected.
- EC-3 / BH-2: split/escaped/base64-wrapped keys evade the regex. Verdict low: the spec's rule set; detection needs a different design. Rejected.
- EC-4 / BH-1: env-file inline comments/multi-line values. Verdict low: `vercel pull` writes `KEY="value"` lines. Rejected.
- EC-5 / BH-4: whole-file reads, `.map` files. Verdict low: `.next` output is small; the identifier rule is source-only by Decision. Rejected.
- EC-6 / EC-7 / BH-5: deploy-web env-file absence, bare `python3`, repeated guard. Verdict low: exit 2 on a missing file is the intended fail-not-skip; the script is stdlib-only by Decision; the guard pattern is pinned by `test_ci_workflow.py`. Rejected.
- BH-3: env decode not exercised in PR CI. Verdict false: a spec Decision (unit build has no `NEXT_PUBLIC_*`).
- BH-7: `WHEN OTHERS` is broad; unqualified ALTER; no FORCE/down note. Verdict false: the breadth is the frozen fail-closed Decision; unqualified matches 0001 and the runner's search_path; the runner relies on owner bypass by Decision.
- BH-6b: own-row read and anon RPC not tested. Verdict false: `test_auth_dev.py` asserts anon 401 and own-row 403 on `profiles`.
- BH-8a/c/d: bracket style, layout list, empty logs. Verdict low/false: cosmetic; specs are not layout entries. Rejected.
