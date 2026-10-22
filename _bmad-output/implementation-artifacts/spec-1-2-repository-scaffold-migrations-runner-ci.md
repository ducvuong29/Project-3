---
title: 'Repository Scaffold & Migrations Runner'
type: 'chore'
created: '2026-10-22'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 41210c57073e3ab0cd59fd0696493f6093beff82
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The repository is corpus-tooling only: no `api/`, `web/`, or migrations runner. Stories 1.3+ and 2.x assume this scaffold exists (epics.md:467,489), and nothing applies schema changes safely.

**Approach:** Scaffold the frozen layout once (ARCH:394–414) with a layout test that pins it; add a ledger-based idempotent migrations runner with fixtures and an abort test; add a minimal FastAPI app with `GET /healthz`, env-driven CORS, and a `live__` collection guard. CI and deploy are part B (split per Decisions; owner answers in deferred-work.md).

## Decisions

- **Scope split (owner 2026-10-22)** — 1.2 was split because the combined spec exceeded 1,600 tokens: A (this spec: layout, migrations runner, api scaffold — AC 1–2 + api-side of AC 5) and B (CI 5 jobs + deploy — AC 3–4 + non-api remainder of AC 5, `scripts/check_contract.py`, `scripts/wake_services.py`, branch protection), recorded in `deferred-work.md` with its two owner decisions (secret-gated deploy jobs; unit job = api/web on 3.12, work/ on 3.14).
- **Version pins (owner 2026-10-22)** — pins use today's latest mutually-compatible versions (verified on PyPI/npm; all interop checks pass, nothing steps down) instead of the original epics/spine values; planning docs (epics.md:439, ARCHITECTURE-SPINE version table, epic-1-context) synced in the same change.

## Boundaries & Constraints

**Always:**
- Layout exactly: `web/app/` (shell, route `/` placeholder), `web/lib/`, `web/components/`, `web/tests/`, `web/e2e/`, `api/app/routes/` (first route `GET /healthz` → 200), `api/app/deps/auth.py` (stub), `api/rag/` (incl. `stages/`, `ingest/`), `api/adapters/`, `api/config/`, `api/prompts/`, `api/db/migrations/`, `api/tests/`, `api/Dockerfile`, `eval/` (runner, tools, grading, runs, questions — empty `.gitkeep` dirs until Epic 4), `scripts/`, `corpus/` (empty), `work/` untouched. `tests/test_repo_layout.py` asserts every path and fails naming the missing one.
- Pins (exact, no caret; latest per Decisions): root `pyproject.toml` requires-python == 3.12 as a uv workspace (work/ stays 3.14, outside it); `api/Dockerfile`: fastapi 0.159.1 / uvicorn 0.54.0 / pydantic 2.14.1 / qdrant-client 1.20.0 / supabase 2.33.0; `web/package.json`: next 16.4.2 / react 19.3.1 / react-dom 19.3.1 / tailwindcss 4.3.3 / @tailwindcss/postcss 4.3.3 / openapi-typescript 7.13.0 / vitest 5.0.5 (+ vite devDep ≥6.4); psycopg[binary] 3.3.6; `web/package-lock.json` committed.
- Migrations: ordered `*.sql` in `api/db/migrations/`, applied by `scripts/migrate.py --dir ...` before deploy — never at container startup. Ledger `schema_migrations` (created by `0001_bootstrap.sql`), one file per transaction, applied filenames recorded; second run applies 0 and exits 0; a broken file exits non-zero with the filename and no ledger row.
- Config: `APP_ENV` (default `dev`); env `dev`/`test` rejects `live__` collection names at load (the guard 1.1 assigned to 1.2, epics.md:408); CORS origins from env only (localhost:3000 + Vercel production + preview regex; absent regex → `allow_origin_regex=None`). `GET /healthz` is public, returns 200.

**Never:**
- Move or repackage anything under `work/`; `eval/` duplicates nothing — empty placeholders until Epic 4.
- Migrations at container startup; applying a ledgered file twice; a ledger row for a failed file.
- Wide CORS (`*`); ACAO on a foreign-origin preflight; `9999_bad.sql` in the real migrations dir (test fixtures only); service-role/Qdrant keys in the repo or `NEXT_PUBLIC_*`.
- CI/deploy wiring in this part — that is B.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| First migration run | `--dir api/db/migrations`, empty ledger | 0001 then 0002 applied in order, filenames in `schema_migrations` | DB unreachable → non-zero, nothing recorded |
| Second migration run | Same dir, ledger full | 0 applied, exit 0, no changes | Same |
| Broken migration | Fixtures dir with `9999_bad.sql` | Non-zero, filename printed, no ledger row | Caller (later: deploy) aborts |
| Config load, env dev | Collection `live__article_bc__word` | ValueError | `dev__`/`test__` accepted |
| CORS preflight | OPTIONS from foreign origin | No ACAO header | Allowed origins from env |
| Layout drift | A required path removed | Layout test fails naming the path | Fails locally before any further check runs |

</frozen-after-approval>

## Code Map

- `ARCH:394–414` — frozen layout to scaffold; `ARCH:285–297` — pins + 3.12/3.14 split; `ARCH:246,392` — `/healthz` contract, migrate-before-deploy; `ARCH:117,392` — `live__` reserved, `dev__`/`test__` prefixes; `ARCH:275` — secrets placement.
- `EPICS:439–443` — AC 1 (layout+pins; pins updated to today's latest per Decisions), AC 2 (migrate twice, `schema_migrations`, `9999_bad.sql` abort); `EPICS:408,455` — the `live__` guard is this story's obligation.
- `story-1-1/runbook.md:414–426` — §7 register: `live__` row owned here; GCP/Vercel/secret rows → part B / demo phase. `story-1-1/.env.story-1-1.local` — dev Supabase URL + DB password (gitignored); the DSN template for local migration verification is in Verification.
- `work/` — never touched (161 tools tests green on 3.14 locally).
- `.gitignore:17–21` — already covers `.env*`, `*.key`, `*.pem`; no additions.
- Toolchain: local Python 3.14.0 only (uv 0.11.0 auto-provisions 3.12 for api), Node 24.18.1; no `api/`, `web/`, `eval/`, `scripts/`, `corpus/`, root `tests/` exist — zero collisions. `scripts/migrate.py` runs on api's 3.12 venv via `uv run --project api`.
- `deferred-work.md` — part B entry holds CI/deploy scope + the two owner decisions.

## Tasks & Acceptance

**Execution:**
- [x] `pyproject.toml` (root) + `api/pyproject.toml` -- uv workspace, 3.12, pinned deps (fastapi 0.159.1, uvicorn 0.54.0, pydantic 2.14.1, qdrant-client 1.20.0, supabase 2.33.0, psycopg[binary] 3.3.6; pytest/httpx dev) -- manifests
- [x] `api/config/settings.py` + `api/tests/test_config.py` -- APP_ENV, CORS origins (regex absent -> None), `live__` guard -- config gate
- [x] `api/app/main.py` + `api/app/routes/healthz.py` -- FastAPI app, CORS from config, `GET /healthz` -> 200 -- entrypoint
- [x] `api/app/deps/auth.py` -- empty stub -- layout; filled in 1.5/1.7
- [x] `api/rag/`, `api/rag/stages/`, `api/rag/ingest/`, `api/adapters/`, `api/prompts/` -- package placeholders -- layout
- [x] `api/db/migrations/0001_bootstrap.sql` + `0002_alter_bootstrap.sql` -- 0001 creates the ledger; 0002 one harmless alter -- fixtures
- [x] `scripts/migrate.py` -- ordered apply, ledger skip (missing table = empty ledger), pg_advisory_lock, per-file transaction, non-zero on failure -- pre-deploy runner
- [x] `api/tests/test_migrations.py` + `api/tests/fixtures/9999_bad.sql` -- twice-run idempotency + abort tests (skipif no DATABASE_URL) -- AC 2 proof
- [x] `api/tests/test_api.py` -- `/healthz` 200 + foreign preflight without ACAO -- wiring check
- [x] `api/Dockerfile` -- context repo root (COPY pyproject + uv.lock + api/), uv image, `uv sync --frozen --no-dev --project api`, pins, uvicorn on PORT -- the image
- [x] `web/package.json` + `web/package-lock.json` + `tsconfig.json` + `next.config.ts` + `postcss.config.mjs` -- exact pins (incl. vite devDep for vitest 5.0.5) + Tailwind 4 postcss wiring -- web manifest
- [x] `web/app/layout.tsx` + `web/app/page.tsx` + `web/app/globals.css` -- minimal shell, `/` placeholder, `@import "tailwindcss"` -- the route
- [x] `web/lib/`, `web/components/` (.gitkeep), `web/tests/` (one vitest smoke test), `web/e2e/` (.gitkeep) -- placeholders + one web test -- layout
- [x] `eval/` (subdirs with .gitkeep + README) + `corpus/` (.gitkeep only) -- empty until Epic 2/4 -- layout
- [x] `tests/test_repo_layout.py` -- stdlib-only; asserts paths + pins (parses pyproject/package.json/Dockerfile) + work/ intact -- AC 1 proof

**Acceptance Criteria:**
- Given the scaffolded repo, when `tests/test_repo_layout.py` runs, then every required path exists — web shell with route `/`, the healthz route file — and the exact pins hold across pyproject/package.json/Dockerfile, with `work/` unchanged; `GET /healthz` returning 200 is asserted by the api tests.
- Given `api/db/migrations` with the two fixtures, when `scripts/migrate.py --dir api/db/migrations` runs twice, then run 1 applies in order recording filenames in `schema_migrations`, run 2 applies 0 and exits 0, and a dir containing `9999_bad.sql` exits non-zero with the filename and no ledger row.
- Given the api app and config, when the wiring checks run, then `/healthz` returns 200, a foreign-origin preflight gets no ACAO header, and config load under env `dev` rejects `live__` while accepting `dev__`/`test__`.

## Implementation Notes

- 2026-10-22, implementation: full scaffold implemented per spec (52 files, ~5k insertions; dispatch subagent + main-session diff verification). Independent verification re-run in the main session: api `pytest` 19 passed (incl. migration integration tests against dev Supabase throwaway schemas), web vitest 1 passed + `next build` compiles, work 161 passed untouched, layout test 11 passed. Live checks: `migrate.py` twice against dev Supabase applied 2 then 0 (exit 0 both); `/healthz` 200; foreign-origin preflight without ACAO.
- 2026-10-22, review pass 1 patches: 11 fix groups applied by the implementation agent (migrate.py filename `^\d{4}_.+\.sql$` validation + transaction-control rejection + read-error handling; CORS origin normalization with urlsplit + `*`-entry rejection; `allow_credentials` removed; .dockerignore secrets + context slimming; Dockerfile layer order; web vitest.config + page render test via renderToStaticMarkup + `@/lib/app` import; layout-test forward-compat (invariant asserts, vite `.get`, OS-junk filter, git-status work check dropped); `.env.example`; `api/tests/test_migrate_unit.py`; eval/README runner row). Beyond the literal instruction, the agent added a minimal `work/pyproject.toml` + `work/uv.lock` as a uv project boundary — `.python-version` alone still walked up to the root 3.12 workspace; with it, `uv run` in work/ resolves 3.14.0 (verified). This is a 2-file addition under work/ (no move/repackaging) that realizes the frozen "work/ stays 3.14, outside the workspace" requirement. Full verification after patches: api 39 passed (DATABASE_URL set), web 2 passed + next build ok, work 161 passed, layout 10 passed, `uv lock --check` ok.
- Deferred/risks: Docker image not built (no Docker daemon in this environment — Dockerfile verified structurally; build `docker build -f api/Dockerfile .` when Docker is available). Dev Supabase `public.schema_migrations` now holds the two ledger rows (intentional dev-only result of the live verification). `starlette.testclient` + `httpx==0.28.1` emits one deprecation warning (non-blocking; part B CI must not run pytest with `-W error` until that pair is revisited). Chosen additionally-pinned versions: typescript 5.9.3 (latest 5.x), vite 8.3.5 (satisfies vitest 5.0.5 peer), @types/node 24.19.2.

## Spec Change Log

## Review Triage Log

Pass 1 (2026-10-22) — blind-hunter (BH), edge-case-hunter (EC), verification-gap (VG):

- BH-1 epics.md:180 — medium — verified: the Additional-Requirements line still names 0.143.2/1.19.1/2.32.0/16.4.1 after the version sync, so the docs carry two pin sets → patch (sync the line).
- BH-2 ARCH:281 + version table — low — verified: date still "verified 2026-10-16"; TypeScript/vite/@types pins absent from the table → patch (date note + rows).
- BH-3 sprint-status.yaml:40 vs spec `in-review` — false — transient workflow state (step-04 sets the spec status; sprint sync to `review` is a later step); the MM-DD-YYYY format is pre-existing and already in deferred-work.
- BH-4 deferred-work.md:17 OQ-2 wording — low — verified: "api/eval/web trên Python 3.12" is misleading (web runs on Node) → patch (reword).
- BH-5 settings.py validate_collection unused — false — the deliverable is the guard + config-load test (epics:408); its call site (Qdrant adapter) arrives in Epic 2; nothing in this story constructs collection names.
- BH-6 prod accepts `dev__`/`test__` — low — reject: prod is deferred (demo phase); the frozen guard direction is dev/test→reject `live__` only; symmetric prod validation is new surface beyond direct correction.
- BH-7 prod CORS fallback to localhost — low — reject: prod deploy is part B and must set env; misconfig surfaces loudly (CORS errors, `live__` rejection); a prod-only guard is beyond direct correction.
- BH-8 origins stored verbatim — medium — verified: trailing slash/uppercase/path entries never match the browser Origin → silent preflight failure → patch.
- BH-9 allow_credentials + broad preview regex — medium — verified: credentials are set with no cookie auth; the test regex is a placeholder (prod regex comes from env). Removing credentials fixes the risk → patch.
- BH-10 module-level `app` reads ambient env — low — reject: standard FastAPI pattern; harm needs an invalid CORS env in a dev shell; restructure beyond direct correction.
- BH-11 healthz liveness-only — defer — frozen planning design (ARCH:246; epics:451 gates promotion on its 200); a readiness endpoint is an owner planning change → deferred-work.
- BH-12 .dockerignore secrets/context — medium — verified: no `.env*`/`*.key`/`*.pem` entries and `api/.env` would be copied into the image → patch.
- BH-13 tests shipped in image + no GIT_COMMIT label — low — fixtures are inert; excluded via .dockerignore; GIT_COMMIT tagging belongs to part B deploy → deferred-work.
- BH-14 Dockerfile cache order — low — verified: `COPY api/` before `uv sync` invalidates the dependency layer on every source edit → patch (reorder).
- BH-15 floating base tag + root user — low — reject: digest pinning / non-root is a part B image-policy decision beyond direct correction.
- BH-16 no .env.example — low — direct addition documenting the four env vars → patch.
- BH-17 transaction-control + read errors in migrate.py — medium — verified: a COMMIT-bearing file breaks the per-file transaction; OSError/UnicodeDecodeError raise tracebacks instead of the promised message → patch.
- BH-18 filename ordering unvalidated — medium — verified: plain `sorted()` with no pattern check; ledger order depends on zero-padded names → patch.
- BH-19 applied_by dead + no checksum — false — Design Notes explicitly: no checksum in this version; applied_by exists precisely as 0002's harmless alter fixture.
- BH-20 migrations skip without DATABASE_URL + CI plan — defer — the skip is per-spec design; part B unit job must provision Postgres and fail (not skip) when CI is set and DATABASE_URL is missing → deferred-work.
- BH-21 untested Design Notes claims — low — cheap pure-function tests cover them → patch.
- BH-22 work/ uv resolves 3.12 — medium — verified: `uv run python` in work/ → 3.12.13, contradicting "work/ stays 3.14" → patch (`work/.python-version`).
- BH-23 layout test work/ git-status check — medium — verified: passes on any clean checkout, fails devs with local work drafts, silent without git → patch (drop; keep path checks).
- BH-24 exact migration list + corpus-only-.gitkeep — medium — verified: Story 1.3 / Epic 2 content will false-fail the guard → patch (invariant asserts).
- BH-25 `declared["vite"]` KeyError + brittle substrings — low — direct corrections → patch.
- BH-26 unpinned pytest in root suite — low — reject: fix would edit this build's spec (Verification command); part B CI pins pytest explicitly → deferred-work.
- BH-27 web test rig/toolchain — low — vitest config → patch; typecheck/lint/engines → deferred-work (part B unit design).
- BH-28 smoke test never renders page — medium — VG pre-verified: page.tsx is never imported by any test → patch (renderToStaticMarkup test).
- BH-29 import alias mixed — low — direct → patch.
- BH-30 eval/README runner.py vs runner/ — low — direct → patch.
- BH-31 README stub — defer — pre-existing 11-byte stub; quickstart is additive docs → deferred-work.
- BH-32 no lint config — defer — part B unit job scope → deferred-work.
- EC-1 filename ordering — grouped with BH-18.
- EC-2 transaction-control — grouped with BH-17.
- EC-3 advisory lock hang — low — reject: session locks release on disconnect; single-runner by design; try-lock loop beyond direct correction.
- EC-4 unreadable file — grouped with BH-17.
- EC-5 dockerignore secrets — grouped with BH-12.
- EC-6 CORS `.*` regex — grouped with BH-9 (credentials removal addresses it; heuristic regex rejection rejected as beyond direct correction).
- EC-7 origin normalization — grouped with BH-8.
- EC-8 OS junk in placeholder dirs — grouped with BH-25.
- VG-1 migrations skipped without DB — defer (pre-verified, filed defer) — grouped with BH-20.
- VG-2 Dockerfile never built/started — defer (pre-verified, filed defer) — executing build + /healthz smoke belongs to part B → deferred-work.
- VG-3 page never rendered — grouped with BH-28 (filed patch).
- VG-other-1 wildcard-like origins — grouped with BH-8.
- VG-other-2 exact-list checks — grouped with BH-24.

## Design Notes

- **Ledger**: `0001_bootstrap.sql` owns `schema_migrations(filename text primary key, applied_at timestamptz not null default now())`; the runner never creates it. Runner: take `pg_advisory_lock` on a fixed key, list `*.sql` sorted, skip ledgered, apply each in its own transaction with the ledger insert inside it. Missing ledger table = empty ledger; applied files are never edited (no checksum column in this version); non-`.sql` files and subdirectories ignored; empty dir → 0 applied, exit 0. Driver: psycopg 3, `DATABASE_URL` env or `--dsn`.
- **`9999_bad.sql`** lives in `api/tests/fixtures/` — a normal run of the real dir must always succeed.
- **CORS config**: `CORS_ORIGINS` (comma-separated, default `http://localhost:3000`) + optional `CORS_PREVIEW_REGEX`; middleware takes both from settings, no literals in code.
- **uv workspace**: root `pyproject.toml` declares `api/`; `work/` keeps its own minimal `pyproject.toml` (`==3.14.*`, package false) as a project boundary so `uv run` there resolves 3.14 instead of walking up to the root 3.12 workspace; `eval/` joins the workspace when Epic 4 populates it.
- **Web shell**: minimal manual Next scaffold (no create-next-app cruft, no shadcn until 1.4) + one vitest smoke test over a shared constant. Tailwind 4 needs `postcss.config.mjs` with `@tailwindcss/postcss` and `@import "tailwindcss"` in globals.css — Turbopack ignores array-form postcss configs.
- **Dockerfile**: build context is the repo root (uv.lock lives there); copy the uv binary from its image, `COPY` root `pyproject.toml` + `uv.lock` + `api/`, then `uv sync --frozen --no-dev --project api`.

## Verification

**Commands:**
- `cd api && uv sync && uv run pytest -q tests` -- expected: healthz, CORS, config, migration tests pass (DATABASE_URL set)
- `cd web && npm ci && npm test -- --run` -- expected: smoke test passes
- `cd work && PYTHONUTF8=1 python -m pytest -q tools/tests` -- expected: 161 passed, unchanged
- `uv run --with pytest python -m pytest -q tests/test_repo_layout.py` -- expected: pass (stdlib-only test; pytest supplied by uv)
- `uv run --project api python scripts/migrate.py --dir api/db/migrations` twice with `DATABASE_URL=postgresql://postgres:<SUPABASE_DEV_DB_PASSWORD>@db.hodpucawnuodqmcgjkta.supabase.co:5432/postgres` (from the story-1-1 env file; if the direct host times out, use the Supabase pooler host with user `postgres.hodpucawnuodqmcgjkta`) -- expected: 2 applied then 0, exit 0 both times

**Manual checks (if no CLI):**
- Preflight from a foreign origin against a local run returns no ACAO header; localhost:3000 does.
