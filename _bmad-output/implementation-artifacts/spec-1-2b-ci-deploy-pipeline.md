---
title: 'CI & Deploy Pipeline'
type: 'chore'
created: '2026-10-22'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 4ab8b66fe39c45fc8af5b49eca6f76585ac4d19e
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Part A scaffolded the repo, but main still merges unchecked and nothing deploys. The epics AC 3–4 require five required checks on main and a safe deploy path (migrations → build → `--no-traffic` → healthz → promote); AC 5's remaining pieces (`scripts/wake_services.py`, scheduler first-200) are still missing.

**Approach:** One GitHub Actions workflow: five jobs on every push/PR plus two main-only deploy jobs (API on Cloud Run, web on Vercel — independent, per epics:451), both secret-gated per Decisions; a contract placeholder script; a wake-services script with per-dependency FAIL lines; and the `GIT_COMMIT` image label. Enforcement of required checks follows the owner's branching decision.

## Decisions

- **Part B scope (owner 2026-10-22, deferred-work)** — B covers AC 3–4 + the non-api remainder of AC 5 (`scripts/check_contract.py`, `scripts/wake_services.py`, branch protection). Owner decisions already recorded: deploy jobs are written fully but each starts with a secret-presence check — absent → printed skip, exit 0 (demo phase only adds secrets); the unit job runs api on Python 3.12, work/tools/tests (the current eval tooling) on 3.14, web on Node.
- **Review-pass-1 deferrals folded in** — Postgres service container for the migrate tests (fail, not skip, when CI is set and DATABASE_URL is missing); an executing Docker check; web `typecheck` in the unit job (lint stays out of scope until a later story adds config); `GIT_COMMIT` build-arg + OCI revision label on the image; pytest always pinned `==9.1.1` (never unpinned `--with pytest`).
- **Branching model (owner 2026-10-22, OQ-1)** — no GitHub Pro upgrade: branch protection is unavailable on a free private repo (403, verified). Instead: `main` is production-only; all development lands on `develop` through PRs, CI runs on every PR into `develop` (and `main`), and merges happen only when CI is green — enforced by process, not by branch protection. A GitHub-Pro re-evaluation is recorded in deferred-work (pre-demo).
- **Data-gates freeze (owner 2026-10-23, OQ-2)** — the current `FREEZE.sha256` mixes CRLF-content and LF-content hashes, so the hash gate is red on every platform (verified: 13/18 entries fail locally). Approved re-freeze: verify content unchanged (`verify_split` + `check_v3`), then regenerate `FREEZE.sha256` so every entry is the sha256 of the file's canonical LF content (git blob); CI hashes `git show HEAD:<path>` output — platform-neutral by construction.

## Boundaries & Constraints

**Always:**
- One workflow file `.github/workflows/ci.yml`, triggers `push` + `pull_request` (PRs into `develop` and `main`). Five jobs on every event: `unit`, `contract`, `data-gates`, `index-sync`, `retrieval-gate`. Two deploy jobs need all five and run only when `github.ref == refs/heads/main`: `deploy-api` (Cloud Run) and `deploy-web` (Vercel), independent of each other — a GCP failure cannot block Vercel and vice versa. A non-main push creates no Cloud Run revision. Every Python job installs uv via a shared `astral-sh/setup-uv@v10` step.
- `unit` — three interpreter steps in one job: api on 3.12 (`uv sync` then `uv run --project api pytest -q api/tests` against a `postgres:16-alpine` service, `DATABASE_URL=postgresql://app:p@localhost:5432/app`; when CI is set and DATABASE_URL is missing the migration tests fail, never skip), work on 3.14 (`uv python install 3.14`, then in work/: `uv run --with pytest==9.1.1 --with pymupdf -- python -m pytest -q tools/tests`), web on Node (`npm ci`, `npm run typecheck`, `npm test -- --run`). Zero collected tests fails naturally (pytest exit 5).
- `contract` — `python scripts/check_contract.py`: exit 1 the moment `api/rag/contracts.py`, `api/openapi.json`, or root `openapi.json` exists without the real diff, else exit 0 with the printed placeholder reason (Story 1.3 replaces).
- `data-gates` — Python 3.14 from work/: for each entry in `questions/eval_v2/FREEZE.sha256` (paths are work/-relative), compare the frozen sha256 against `git show HEAD:<path> | sha256sum` (canonical LF content, identical on every platform), then run `scripts/eval_v2/verify_split.py` and `tools/verify_dates.py` (stdlib-only, verified). A mismatch fails naming the file.
- `index-sync` / `retrieval-gate` — neutral skips: print exactly why, exit 0, until Epic 2 (script + `test__` collection) / Epic 3 (scorer) replace them.
- Retry: network steps only (install/download), via a retry wrapper with `max_attempts: 2` (exactly one retry) and a timeout; test steps and every deploy network call (gcloud/vercel/curl) never retry; a failing step's log is linked by the workflow UI.
- `deploy-api` (main only, `concurrency: group: deploy-api, cancel-in-progress: false`): migrations first (`uv run --project api python scripts/migrate.py --dir api/db/migrations` with the prod `DATABASE_URL` secret — the Supabase pooler host/credentials arrive with the prod secrets at demo phase, never hardcoded); image built with `ARG GIT_COMMIT` and labeled `org.opencontainers.image.revision`, tagged `asia-southeast1-docker.pkg.dev/rag-project3/rag-images/api:$GIT_COMMIT`; `gcloud run deploy api --no-traffic --tag smoke` then `gcloud run jobs deploy ingest --image … --region asia-southeast1` (job command arrives with Epic 2's ingest entrypoint); promote `update-traffic` only after the smoke tag URL returns 200 on `/healthz`; a failed step leaves the old revision serving. Env/config when secrets exist: `--set-env-vars APP_ENV=prod, DATABASE_URL, CORS_ORIGINS, CORS_PREVIEW_REGEX` from prod secrets, `--set-secrets` for `prod-supabase-service-role`/`prod-model-api-keys`/`prod-eval-key` (values arrive at demo phase).
- `deploy-web` (main only): guarded by `VERCEL_TOKEN` + `VERCEL_ORG_ID` + `VERCEL_PROJECT_ID`; `vercel pull --yes --environment=production`, `vercel build --prod`, `vercel deploy --prebuilt --prod --meta githubCommitSha="$GITHUB_SHA" --meta githubDeployment=1`, then assert the production deployment's commit SHA equals the trigger via `GET /v13/deployments/$URL` → `.meta.githubCommitSha`.
- Every deploy sub-step opens with its own secret-presence guard (`GCP_SA_KEY`, `PROD_DATABASE_URL`, `VERCEL_TOKEN`…): absent → `SKIP — <reason> (production deferred to demo phase)`, exit 0.
- `scripts/wake_services.py` — stdlib only; pings Supabase, Qdrant and `GET /healthz` (URLs/keys from env, `--env-file` supported), each with a per-ping timeout of 5–10 s; one `OK name` / `FAIL name: reason` line per dependency; exit non-zero if any FAIL.
- `web/package.json` gains `"engines": { "node": ">=22.12.0" }` (vitest 5 peer floor; local Node 24 qualifies).

**Never:**
- Secret values, tokens, or keys written into workflow files — only `secrets.*` / Secret Manager references.
- A required job that fails silently or skips without a printed reason; a fabricated PASS for anything needing GCP/Vercel (scheduler first-200 and the fail-image test stay deferred verifications per runbook §7).
- Deploy touching `live__` collections or dev resources; `prod` env vars without `APP_ENV=prod`; wide CORS origins in deploy config; hardcoded prod pooler hosts in the workflow.
- CI running work/ scripts on 3.12 or api tests on 3.14; unpinned pytest anywhere.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Push to a branch | Any commit | Five CI jobs run; deploy jobs skipped (not main) | Failing step links its log |
| PR into develop | Feature branch opened | Five CI jobs run on the PR; merge only when green (process-enforced) | Reviewer checks the checks |
| Merge to main, secrets absent | Deploy jobs start | Each sub-step prints SKIP + reason, exits 0 | Old revision keeps serving |
| Migration fails in deploy | Broken SQL in prod DB | Non-zero exit, filename printed, deploy aborts before build | No traffic shift |
| Smoke healthz fails | Tag URL non-200 | No promote; job fails | Old revision keeps serving |
| check_contract, contracts.py appears | Story 1.3 adds file without diff wiring | Exit 1 naming the file | Merge blocked |
| wake_services, one dependency hung | Unresponsive host | `FAIL name: timeout` after ≤10 s, other deps still checked, exit non-zero | Prints every dependency |
| data-gates, hash mismatch | Edited frozen file | Gate fails naming the file (canonical LF hashes) | Merge blocked |
| Unit, zero tests collected | A test dir removed | pytest exit 5 → job fails | Merge blocked |

</frozen-after-approval>

## Code Map

- `runbook.md:25–37` — inherited names: GCP `rag-project3` + AR `rag-images` + region `asia-southeast1`, service `api`, job `ingest`, secret names `dev-`/`prod-` prefixes; `runbook.md:414–426` — §7 rows for GCP/Vercel/scheduler (first-200 owned here but GCP-deferred).
- `deferred-work.md` — part B entry + the part-B verification-scope entry (Postgres service, docker smoke, web toolchain, GIT_COMMIT label).
- `FREEZE.sha256` — paths are `work/`-relative, CRLF; **currently mixes CRLF/LF content hashes (verified red) — the re-freeze task regenerates it with canonical LF hashes**. `work/pyproject.toml` pins `==3.14.*` so CI needs a 3.14 interpreter (setup-uv installs it).
- Repo facts (verified): private repo, gh admin ✓, **zero repo secrets**, no branch protection (403 on free plan), no `.github/` yet; docker CLI 29.2.1 + vercel CLI 65.0.0 available locally (no gcloud); Supabase direct host is IPv6-only → CI/deploy must use the pooler host from prod secrets.
- Current actions (2026-10): `actions/checkout@v7`, `actions/setup-node@v7`, `astral-sh/setup-uv@v10` (`python-version` input), `google-github-actions/auth@v3` (`credentials_json`), `nick-fields/retry@v4` (`max_attempts: 2`); Cloud Run deployer SA roles `run.admin` + `iam.serviceAccountUser` + `artifactregistry.reader`; deploy prints `Revision <rev> has been deployed…`; smoke tag URL `https://smoke---api-<hash>.asia-southeast1.run.app`; job-level `if:` cannot read secrets → bash guards inside steps.
- `api/Dockerfile` — needs the `ARG GIT_COMMIT` + revision label + `ENV GIT_COMMIT`; `web/package.json` — needs `typecheck` script + `engines`; `api/tests/test_migrations.py` — the CI-missing-DATABASE_URL fail-guard.

## Tasks & Acceptance

**Execution:**
- [x] `.github/workflows/ci.yml` -- five jobs + deploy-api/deploy-web per Boundaries, retry wrapper (max_attempts 2) on network steps only, concurrency group -- the AC 3–4 deliverable
- [x] `scripts/check_contract.py` -- exit 1 when contracts.py or either openapi.json location exists without the real diff, else exit 0 with reason -- the `contract` job
- [x] `scripts/wake_services.py` -- stdlib pings, 5–10 s per-ping timeout, per-dependency OK/FAIL lines, non-zero on any FAIL -- AC 5 remainder
- [x] `tests/test_check_contract.py` + `tests/test_wake_services.py` -- cover the matrix rows (missing files, files present, partial FAIL incl. timeout, mock server 200) -- matrix audit
- [x] `tests/test_ci_workflow.py` -- parse ci.yml and assert: five CI job ids, deploy-api/deploy-web need all five + refs/heads/main gate, retry only on network steps -- workflow-semantics verification
- [x] Re-freeze `work/questions/eval_v2/FREEZE.sha256` -- run verify_split + check_v3 from work/ (content unchanged), then regenerate with canonical LF (git-blob) hashes per Decisions OQ-2 -- makes data-gates platform-neutral
- [x] `api/Dockerfile` -- add `ARG GIT_COMMIT` + `LABEL org.opencontainers.image.revision` + `ENV GIT_COMMIT` -- the image CI tags
- [x] `web/package.json` -- add `"typecheck": "tsc --noEmit"` + `"engines": {"node": ">=22.12.0"}` -- the unit job's web type gate + toolchain pin
- [x] `api/tests/test_migrations.py` -- when CI is set and DATABASE_URL is missing, fail instead of skip -- the no-silent-skip guard
- [x] `tests/test_repo_layout.py` -- add the new required paths (.github/workflows/ci.yml, both scripts, root tests) -- keeps the layout guard honest
- [x] Branching setup -- create the local `develop` branch at the current HEAD and update the `AGENTS.md` policy line ("push straight to main") to the develop/main PR model -- the process side of required checks

**Acceptance Criteria:**
- Given a push or PR, when Actions run, then the five jobs execute with the exact checks and skip semantics above, retry applies only to network steps (exactly one retry), a failure links the failing step's log, and merges into `develop`/`main` happen only with CI green (process-enforced per Decisions — branch protection deferred until a Pro plan).
- Given a merge to main, when the deploy jobs run, then migrations run before deploy, the image carries `GIT_COMMIT`, service `api` + job `ingest` deploy with `--no-traffic`, promotion happens only after the smoke `/healthz` returns 200, a failed deploy leaves the old revision serving, non-main pushes create no revision, and the independent Vercel job asserts the production deployment's SHA equals the trigger commit (both jobs' sub-steps skip with a printed reason while secrets are absent).
- Given the deployed service and scripts, when the AC 5 wiring checks run, then `scripts/wake_services.py` prints one line per dependency (with per-ping timeouts) and exits non-zero when any fails, and the CORS origin list comes from env only (verified by the api tests from part A); scheduler first-200 and the fail-image test stay deferred verifications per runbook §7 (GCP).

## Implementation Notes

- 2026-10-23, implementation: `.github/workflows/ci.yml` with the seven jobs (five on every push/PR, two main-only deploy jobs), `scripts/check_contract.py` + `scripts/wake_services.py`, the three root test modules, canonical-LF re-freeze (`verify_split` + `check_v3` both PASS before regeneration; 23 entries, all matching working-tree canonical content), `api/Dockerfile` ARG/LABEL/ENV `GIT_COMMIT`, `web/package.json` `typecheck` + `engines` (lockfile unchanged; `npm ci` verified against it), the CI fail-not-skip migrations guard, layout paths, and local `develop` + the AGENTS.md PR policy.
- Deviations/choices: the root scaffold/script/workflow suite is its own unit-job step on Python 3.12 (`uv run --with pytest==9.1.1 python -m pytest -q tests`) instead of being appended to the 3.14 work step, matching the Verification command and keeping the work command literal; `--set-env-vars` uses a `^~^` custom delimiter because `DATABASE_URL` contains `@` and the CORS list contains commas (a `^@^` delimiter would split the DB URL); `google-github-actions/auth` pins `project_id: rag-project3` to match the hardcoded Artifact Registry path.
- Verification (local): `check_contract` exit 0 with the placeholder reason; `wake_services --env-file` live → `OK supabase`, `OK qdrant`, `FAIL api: connection refused` (no local API), exit 1; api 37 passed + 2 skipped (39 total), and with `CI=true` and no `DATABASE_URL` the migration tests fail (exit 1, never skip); work 161; root 28; web `npm ci` + typecheck + 2 tests; `verify_split`/`check_v3` PASS; the data-gates hash loop reports 22 OK and only the not-yet-committed `scripts/eval_v2/freeze.py` mismatched (resolves when `freeze.py` + `FREEZE.sha256` are committed together); workflow YAML parses (PyYAML, 7 jobs).
- Deferred/risks: the Docker build was not executed (no Docker daemon — `docker info` exits 1), so the image build/runtime `/healthz` check remains unverified; the workflow has not run on GitHub (no commit/push) and the Cloud Run/Vercel deploys are unexercised (no repo secrets, no gcloud); the Vercel CLI runs from the repo root per the frozen boundary, so the Vercel project's Root Directory must be `web`; the first production deploy assumes runbook §5 resources exist (service `api` created with `--allow-unauthenticated`, AR `rag-images`, job `ingest`, SA); scheduler first-200 and the fail-image test remain deferred (runbook §7).
- 2026-10-23, review pass 1 patches (38 findings from 3 lenses): ci.yml push filter + job timeouts + `--locked` + deploy-web concurrency + tilde guard + `--allow-unauthenticated` + ingest-after-promote + vars fallbacks + teamId + PROD_CORS_ORIGINS required + `npm run build` + verify_freeze extraction; wake_services hardening (ValueError/HTTPException/BOM/quotes); check_contract api-types.ts; new tests (verify_freeze, migrations_guard, docker_image, wake precedence/contract/503, check_contract default root, ci_workflow AC-2 ordering). Triage-side doc sync: AGENTS.md policy/pitfalls/surfaces, epic-1-context SMTP + current status, deferred-work wording. Windows fix applied after re-verification: `stdin=subprocess.DEVNULL` in the git subprocess calls (pytest's stdin has no valid fileno → WinError 6). Full verification green: api 48 passed, work 165 passed, web 2 + typecheck + build, root 43 passed + 1 skipped (docker test skips without a daemon), check_contract exit 0.

## Spec Change Log

## Review Triage Log

Pass 1 (2026-10-23) — blind-hunter (BH), edge-case-hunter (EC), verification-gap (VG):

- BH-1 ci.yml:9 unfiltered push doubles CI runs on PR branches — medium — verified → patch (push filter [develop, main]).
- BH-2 data-gates omits check_v3/schema validate — low — reject: the epics AC defines the three checks; the hash gate already blocks any frozen-file edit; adding check_v3 is beyond direct correction.
- BH-3 unit lacks `next build` — medium — verified: typecheck+vitest miss compile breaks; deploy builds only on main → patch (add npm run build step).
- BH-4 "executing Docker check" claims vs reality — medium — verified: spec Decisions/Verification and deferred-work contradict the unbuilt image → patch (docker build+inspect test in the unit job per VG-3; spec/deferred-work wording fixed by triage).
- BH-5 deploy-web lacks concurrency — grouped with EC-3.
- BH-6 job-level secret env + mutable action tags — medium/low — secret env scoped to consuming steps → patch; SHA-pinning of actions → reject-low (major-tag pinning is the recorded research choice; SHA pinning is supply-chain policy beyond this story).
- BH-7 gcloud run deploy lacks `--allow-unauthenticated` — medium — verified: recreated service would deploy private and smoke fails 403 (runbook §5 creates it public) → patch (add the flag).
- BH-8 ingest job deploys before promotion and without a command — medium — verified: failed smoke leaves the job on the new image; the command arrives with Epic 2 → patch (move job deploy after promotion).
- BH-9 hardcoded rag-project3/rag-images vs runbook alternates — low — verified → patch (vars.GCP_PROJECT/ARTIFACT_REPO with primary fallbacks).
- BH-10 AGENTS.md:11 policy contradicts itself ("PRs" vs "push straight to develop") — low — verified → patch (reword; direct pushes to develop fine, develop→main via PR).
- BH-11 AGENTS.md misses new surfaces + stale sha256sum pitfall — grouped with EC-8.
- BH-12 epic-1-context reverted to Mailtrap/Brevo/Resend + dropped Current-status — medium — verified (recompile followed unsynced planning docs; the built-in-email owner decision was lost) → patch (restore, edit freely).
- BH-13 epic-1-context:27 "all checks block merge and fail rather than skip" vs :34 placeholders — low — verified → patch (reword).
- BH-14 wake_services env-file BOM/quotes + uncaught ValueError — grouped with EC-1/EC-7.
- BH-15 test_wake_services misses `_DEV_` fallback names — grouped with VG-other-1.
- BH-16 no test for the HTTPError (non-200) branch — low — verified → patch (503 handler test).
- BH-17 test_ci_workflow never asserts AC 2 ordering — medium — verified: promote-before-smoke would stay green → patch (ordering + flag assertions).
- BH-18 check_contract omits web/lib/api-types.ts — medium — verified: the docstring names it as the generated artifact → patch (add to tuple).
- BH-19 freeze.py docstring loop unworkable + no .gitattributes — low — docstring fixed → patch; `.gitattributes` eol=lf → reject-low (blobs are already LF — verified 22/23 canonical; forcing LF checkouts would change the documented Windows workflow).
- BH-20 frozen Decisions "13/18" vs 23 entries — low — reject: fix would edit this build's frozen spec block.
- BH-21 wake_services pings vs spine NFR-7 rebuild/sync — false — epics:398 scopes warm-ping-only now; the full NFR-7 checklist is Epic 4.
- BH-22 uv without --locked in CI — medium — verified: CI can resolve outside uv.lock while the Dockerfile is --frozen → patch (--locked on uv sync/run).
- BH-23 Vercel REST lookup lacks teamId — low — verified: team-scoped projects 404 without it → patch (`?teamId=$VERCEL_ORG_ID`).
- BH-24 layout test doesn't assert GIT_COMMIT ARG/LABEL/ENV — low — verified → patch (extend the Dockerfile guard).
- BH-25 no job-level timeout-minutes — low — verified: only retried steps have timeouts → patch (per-job timeouts).
- BH-26 PROD_CORS_ORIGINS optional → prod could promote with localhost-only CORS — medium — verified (settings.py defaults localhost:3000) → patch (require it in the deploy-api guard).
- EC-1 wake_services ValueError/HTTPException uncaught → traceback, remaining deps unchecked — medium — verified → patch (catch, FAIL line).
- EC-2 data-gates loop: empty/truncated FREEZE.sha256 silently unchecked — medium — verified → patch (non-empty guard + final-line-without-newline handling).
- EC-3 deploy-web no concurrency group — medium — verified: interleaved deploys, stale prebuilt can win → patch (concurrency).
- EC-4 `~` delimiter collision with secret values — low — verified → patch (reject `~` in the three secrets).
- EC-5 CI env truthiness misread (empty/false) — low — verified → patch (robust truthiness in the guard).
- EC-6 freeze.py docstring cut/CR breaks on Windows — grouped with BH-19.
- EC-7 env-file UTF-16/BOM → traceback — grouped with BH-14.
- EC-8 AGENTS.md pitfall line stale (sha256sum -c vs git-show gate) — grouped with BH-11.
- EC-9 run() aborts before printing any line on uncaught ping error — grouped with EC-1.
- VG-1 data-gates `exit "$status"` untested — medium (pre-verified, filed patch) — deleting it leaves the gate silently green → patch (extract verify_freeze.py + test).
- VG-2 CI fail-not-skip guard never exercised — medium (pre-verified, filed patch) → patch (test_migrations_guard.py).
- VG-3 GIT_COMMIT image metadata has no executing check — medium (pre-verified, filed patch) → patch (docker build+inspect test, skip without daemon, runs in the unit job).
- VG-4 env-over-env-file precedence untested — medium (pre-verified, filed patch) → patch (precedence test).
- VG-5 check_contract default ROOT never exercised — medium (pre-verified, filed patch) → patch (default-root assertions).
- VG-6 per-dependency request contract invisible to tests — medium (pre-verified, filed patch) → patch (mock records path+headers, assert exact contract).
- VG-other-1 test_wake_services misses `SUPABASE_DEV_URL`/`SUPABASE_DEV_ANON_KEY` fallbacks — low — verified → patch (clear them too).

## Design Notes

- **Deploy gating** — GitHub cannot gate on secret presence at job level (`if:` cannot read secrets); each deploy sub-step opens with a bash guard (`[ -n "$GCP_SA_KEY" ] || { echo "SKIP …"; exit 0; }`) so the job is real but inert until demo phase adds secrets.
- **Unit interpreters** — one job, three steps: `setup-uv@v10` with `python-version: "3.12"` for api, `uv python install 3.14` for work (work's `pyproject.toml` requires it), `setup-node@v7` for web.
- **data-gates hashing** — canonical and platform-neutral: for each `FREEZE.sha256` entry, compare the frozen hash to `git show HEAD:<path> | sha256sum` (git-blob = LF content) instead of hashing working-tree bytes (CRLF on Windows, LF on Linux).
- **Promote mechanics** — deploy with `--tag smoke` prints `Revision <rev> has been deployed…`; curl `https://smoke---api-<hash>.asia-southeast1.run.app/healthz`; on 200, `gcloud run services update-traffic api --to-revisions=<rev>=100 --region asia-southeast1`.
- **Vercel in CI** — unlinked checkout: `vercel pull --yes --environment=production` (needs ORG_ID/PROJECT_ID) → `vercel build --prod` → `vercel deploy --prebuilt --prod --meta githubCommitSha="$GITHUB_SHA" --meta githubDeployment=1`; assert via REST (CLI deploys do not set the commit meta themselves).
- **Postgres in unit** — `postgres:16-alpine` service with health options; `DATABASE_URL=postgresql://app:p@localhost:5432/app`.

## Verification

**Commands:**
- `python scripts/check_contract.py; echo $?` -- expected: prints the placeholder reason, exit 0 (contracts.py absent today)
- `PYTHONUTF8=1 python scripts/wake_services.py --env-file _bmad-output/implementation-artifacts/story-1-1/.env.story-1-1.local` -- expected: `OK supabase`, `OK qdrant`, `FAIL api: …` (no local api) and exit non-zero; with a locally started api, all three OK
- `pytest tests/test_docker_image.py` -- expected: builds the image with a known GIT_COMMIT and asserts the revision label + env (skips where no Docker daemon; runs for real in the CI unit job); a container `/healthz` smoke remains deferred to the demo phase (no daemon locally)
- `cd api && uv run pytest -q tests` + `cd web && npm ci && npm test -- --run && npm run typecheck` + `cd work && PYTHONUTF8=1 python -m pytest -q tools/tests` + `uv run --with pytest==9.1.1 python -m pytest -q tests/` -- expected: all green (39 / 2 / 161 / layout + script + workflow tests)
- `cd work && PYTHONUTF8=1 python scripts/eval_v2/verify_split.py && PYTHONUTF8=1 python scripts/eval_v2/check_v3.py` then regenerate the freeze and re-run the canonical hash gate from `work/` -- expected: content verified unchanged, freeze regenerated, gate passes

**Manual checks (if no CLI):**
- Scheduler first-200 and the intentional-fail-image test remain deferred (runbook §7, GCP) — never marked PASS without real output.
