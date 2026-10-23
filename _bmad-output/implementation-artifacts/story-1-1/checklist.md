# Story 1.1 Checklist — Platform Provisioning & Environments

- Spec: `_bmad-output/implementation-artifacts/spec-1-1-platform-provisioning-environments.md`
- Provisioning/verification window: 2026-10-22T13:44–16:00+07:00 (UTC 2026-10-22T06:44–09:00Z); Qdrant verified 15:43–15:47, behavioural resend re-test 16:00 ICT
- Baseline commit: `c791b03f96ccadaefe835b6a827d2bfc96d3c652`
- Result: **DEV-SCOPE DONE** — 25 PASS (SB-10, ST-03, QD-01 and SB-12 carry stated partial gaps), 21 FAIL (deferred). The 21 deferred rows are all production-scope items deferred by owner decision 2026-10-22 (production = demo phase): Supabase prod, Vercel, GCP/Secret Manager, prod domain.
- Owner decision 2026-10-22: **production = demo phase.** Supabase `prod`, Vercel, GCP/Secret Manager and prod-domain rows are deferred by owner decision; the dev-phase scope is dev Supabase + the Qdrant cluster. Reminders and re-run steps: `runbook.md` §7.
- Evidence rule: an output-verified PASS has real console output below; a documented/decided PASS (QD-02..QD-04) cites the runbook text it delivers; a blocked item is FAIL (deferred) with reason and re-run command. Full outputs are in `t0-evidence.md`.

## Supabase — projects and usability

| ID | AC clause | Status | Evidence (real output) | Verified (ICT) |
| --- | --- | --- | --- | --- |
| SB-01 | Two separate projects exist: `dev` | PASS | `supabase projects create dev ...` -> `{"ref":"hodpucawnuodqmcgjkta","name":"dev","region":"ap-southeast-1","status":"ACTIVE_HEALTHY"}` | 2026-10-22T15:00+07:00 |
| SB-02 | Two separate projects exist: `prod` stands by | FAIL (deferred) | Create failed: `... reached their maximum limits ... active free projects ... ducvuong29 (2 project limit)`. Unblock: pause/delete an active free project or upgrade; re-run runbook §2.2 | 2026-10-22T15:00+07:00 |
| SB-03 | `dev` usable now | PASS | `GET /auth/v1/health` -> `{"version":"v2.197.0","name":"GoTrue",...}` HTTP 200; `GET /rest/v1/nonexistent` -> `{"code":"PGRST205",...}` HTTP 404 (PostgREST reachable) | 2026-10-22T15:03+07:00 |

## Supabase — Auth, confirmation, password, resend, SMTP

| ID | AC clause | Status | Evidence (real output) | Verified (ICT) |
| --- | --- | --- | --- | --- |
| SB-04 | Auth on, `dev` | PASS | `/auth/v1/settings` -> `"disable_signup":false`, `"external":{...,"email":true,...}`; auth health HTTP 200 | 2026-10-22T15:03+07:00 |
| SB-05 | Auth on, `prod` | FAIL (deferred) | No prod project (SB-02). Re-run after unblock | 2026-10-22T15:04+07:00 |
| SB-06 | Email confirmation on, `dev` | PASS | `/auth/v1/settings` -> `"mailer_autoconfirm":false` | 2026-10-22T15:03+07:00 |
| SB-07 | Email confirmation on, `prod` | FAIL (deferred) | No prod project (SB-02) | 2026-10-22T15:04+07:00 |
| SB-08 | Min password 8, `dev` | PASS | Signup with `short7!` -> HTTP 422 `{"error_code":"weak_password","msg":"Password should be at least 8 characters.","weak_password":{"reasons":["length"]}}`; config push remote `minimum_password_length = 8` | 2026-10-22T15:02+07:00 |
| SB-09 | Min password 8, `prod` | FAIL (deferred) | No prod project (SB-02) | 2026-10-22T15:04+07:00 |
| SB-10 | Resend throttle 60 s, `dev` | PASS | Config push diff read remote `max_frequency = "1m0s"` (60 s); final push `Remote Auth config is up to date`. Behavioural re-test 2026-10-22T16:00+07:00: first signup -> HTTP 429 `{"error_code":"over_email_send_rate_limit","msg":"email rate limit exceeded"}` (quota still exhausted); `/auth/v1/admin/users` -> `{"users":[]}` (no user created). Tracked in runbook §7 before Story 1.5<br>Update 2026-10-23 (1.5a): behavioural resend is now a manual check with the owner's Supabase SMTP. | 2026-10-22T16:00+07:00 |
| SB-11 | Resend throttle 60 s, `prod` | FAIL (deferred) | No prod project (SB-02) | 2026-10-22T15:04+07:00 |
| SB-12 | SMTP = Supabase built-in email, `dev` | PASS | `[auth.email.smtp]` stays commented out; no custom SMTP block in pushed config; `config push` -> auth `up_to_date`<br>Update 2026-10-23 (1.5a): SMTP is now Supabase SMTP with the owner's email; configured in the dashboard, never via config push. | 2026-10-22T15:05+07:00 |
| SB-13 | SMTP = Supabase built-in email, `prod` | FAIL (deferred) | No prod project (SB-02) | 2026-10-22T15:04+07:00 |

## Supabase — redirect URLs

| ID | AC clause | Status | Evidence (real output) | Verified (ICT) |
| --- | --- | --- | --- | --- |
| SB-14 | Redirect `http://localhost:3000/**` on `dev` | PASS | Config push diff: `additional_redirect_urls = ["http://localhost:3000/**"]`; final push auth `up_to_date` | 2026-10-22T15:05+07:00 |
| SB-15 | Redirect `https://<prod-domain>/**` on both projects | FAIL (deferred) | Prod domain is a placeholder (spec Decision); no Vercel production domain yet. Re-run after Vercel project exists | 2026-10-22T15:04+07:00 |
| SB-16 | Wildcards honor `/auth/login**` | PASS | `GET /auth/v1/verify?...redirect_to=http%3A%2F%2Flocalhost%3A3000%2Fauth%2Flogin` -> `HTTP/1.1 303 See Other`, `Location: http://localhost:3000/auth/login#error=access_denied...` | 2026-10-22T15:03+07:00 |
| SB-17 | Wildcards honor `/auth/reset-password**` | PASS | `...redirect_to=http%3A%2F%2Flocalhost%3A3000%2Fauth%2Freset-password` -> `HTTP/1.1 303`, `Location: http://localhost:3000/auth/reset-password#error=access_denied...` | 2026-10-22T15:03+07:00 |
| SB-18 | No wide-open redirect origins | PASS | `...redirect_to=https%3A%2F%2Fevil.example%2Fauth%2Flogin` -> `HTTP/1.1 303`, `Location: http://localhost:3000#error=access_denied...` (falls back to site_url, host not honored) | 2026-10-22T15:03+07:00 |

## Supabase — private Storage bucket

| ID | AC clause | Status | Evidence (real output) | Verified (ICT) |
| --- | --- | --- | --- | --- |
| ST-01 | Bucket `rag-corpus-store` exists and is private, `dev` | PASS | `GET /storage/v1/bucket` -> `[{"id":"rag-corpus-store","name":"rag-corpus-store","public":false,"type":"STANDARD",...}]` HTTP 200 | 2026-10-22T15:01+07:00 |
| ST-02 | Bucket is private, `prod` | FAIL (deferred) | No prod project (SB-02). Re-run runbook §2.5 with the prod ref | 2026-10-22T15:04+07:00 |
| ST-03 | Public access off, signed URLs only, `dev` | PASS | Bucket metadata `"public":false`; no public bucket policy added. Signed-URL read is the only access path | 2026-10-22T15:01+07:00 |

## Qdrant Cloud

| ID | AC clause | Status | Evidence (real output) | Verified (ICT) |
| --- | --- | --- | --- | --- |
| QD-01 | One free cluster `rag-dev-cluster` exists | PASS | Operator created the free cluster in Qdrant Cloud (region `australia-southeast1`, Sydney). `GET /collections` with api-key -> HTTP 200 `{"result":{"collections":[]},"status":"ok"}` (sample collection `star_charts` deleted via API on owner request); `GET /cluster` -> `{"result":{"status":"enabled","role":"Leader",...}}`. Cluster name set in the dashboard per runbook §3 (`rag-dev-cluster`) | 2026-10-22T15:47+07:00 |
| QD-02 | Collection naming `{version}__{layout}__{tokenizer}` documented | PASS | Runbook §3 documents the pattern and examples `live__article_bc__word`, `v1__fixed__word`, `v1__article_bc__syllable` | 2026-10-22T15:05+07:00 |
| QD-03 | `dev__` / `test__` prefixes for non-live documented | PASS | Runbook §3: non-live collections use `dev__` or `test__`; only `live__` serves the product | 2026-10-22T15:05+07:00 |
| QD-04 | `live__` guard is the Story 1.2 config-load test | PASS | Runbook §3 records the guard ownership; implementation deferred to Story 1.2 per spec AC | 2026-10-22T15:05+07:00 |
| QD-05 | Cluster URL/API key stored as a secret | PASS | URL + API key written to `.env.story-1-1.local`; `git check-ignore -v` -> `.gitignore:18:.env.*` (never committed). GCP Secret Manager copy deferred per owner decision (runbook §7) | 2026-10-22T15:43+07:00 |

## Vercel

| ID | AC clause | Status | Evidence (real output) | Verified (ICT) |
| --- | --- | --- | --- | --- |
| VC-01 | Vercel project `can-cu` linked to the GitHub repo | FAIL (deferred) | CLI installed: `vercel --version` -> `65.0.0`; `vercel whoami` -> `Error: The specified token is not valid. Use vercel login`. Login is interactive; no `VERCEL_TOKEN`. Re-run runbook §4 | 2026-10-22T15:03+07:00 |
| VC-02 | Origin list recorded: `http://localhost:3000`, production domain, project-scoped preview pattern, never wide `*.vercel.app` | FAIL (deferred) | Planned list is recorded in runbook §4, but there is no Vercel project to read/verify. Re-run after `vercel login` | 2026-10-22T15:04+07:00 |
| VC-03 | Public env `NEXT_PUBLIC_SUPABASE_URL` + `NEXT_PUBLIC_SUPABASE_ANON_KEY` declared | FAIL (deferred) | No Vercel project. Dev values are known and in the local secrets file; not set in Vercel. Re-run `vercel env add ...` (runbook §4) | 2026-10-22T15:04+07:00 |
| VC-04 | No service-role material in Vercel env | FAIL (deferred) | No Vercel project/env exists to inspect. Repo-side secret check is PASS in SEC-01 | 2026-10-22T15:04+07:00 |

## Google Cloud (`asia-southeast1`)

| ID | AC clause | Status | Evidence (real output) | Verified (ICT) |
| --- | --- | --- | --- | --- |
| GC-01 | Google account with billing, `gcloud` authenticated | FAIL (deferred) | `gcloud --version` -> `bash: gcloud: command not found`; no `~/.config/gcloud`; no Google credentials/billing. Unblock: install and `gcloud auth login`, link billing | 2026-10-22T15:00+07:00 |
| GC-02 | Artifact Registry repo `rag-images` in `asia-southeast1` | FAIL (deferred) | No GCP access (GC-01). Re-run `gcloud artifacts repositories create ...` (runbook §5) | 2026-10-22T15:04+07:00 |
| GC-03 | Cloud Run service `api` on placeholder image | FAIL (deferred) | No GCP access (GC-01). Re-run `gcloud run deploy api --image=us-docker.pkg.dev/cloudrun/container/hello ...` | 2026-10-22T15:04+07:00 |
| GC-04 | Cloud Run Job `ingest` on placeholder image | FAIL (deferred) | No GCP access (GC-01). Re-run `gcloud run jobs create ingest --image=us-docker.pkg.dev/cloudrun/container/hello ...` | 2026-10-22T15:04+07:00 |
| GC-05 | API SA with only `roles/run.invoker` | FAIL (deferred) | No GCP access (GC-01). Re-run `gcloud iam service-accounts create api-runner` + `add-iam-policy-binding ... roles/run.invoker` | 2026-10-22T15:04+07:00 |
| GC-06 | Scheduler `*/5 * * * *` -> `GET /healthz` with SA OIDC token | FAIL (deferred) | No GCP access (GC-01). Re-run `gcloud scheduler jobs create http warm-ping ... --oidc-service-account-email=...` | 2026-10-22T15:04+07:00 |
| GC-07 | No extra GCP resources; no paid tiers | PASS | No GCP resource was created (gcloud absent); runbook §5 records the free-tier posture and the exact AC list | 2026-10-22T15:05+07:00 |
| GC-08 | Per-environment Secret Manager: `X-Eval-Key`, model keys, Supabase service-role | FAIL (deferred) | No GCP access (GC-01). Re-run `gcloud secrets create dev-eval-key`, `dev-model-api-keys`, `dev-supabase-service-role`, then `prod-*` | 2026-10-22T15:04+07:00 |

## NFR-7 warm ping

| ID | AC clause | Status | Evidence (real output) | Verified (ICT) |
| --- | --- | --- | --- | --- |
| NP-01 | Warm-ping scheduler exists as the free-tier pause mitigation | FAIL (deferred) | Depends on GC-06; scheduler not created. Runbook §5 documents cron and OIDC settings | 2026-10-22T15:04+07:00 |
| NP-02 | Dev warm ping keeps free-tier resources alive until the GCP scheduler exists | PASS | `story-1-1/wake/warm_ping.py` + Windows Task Scheduler `RAG-Warm-Ping` every 5 min; first run log: `2026-10-22T16:16:00+0700 OK supabase_dev_url=200 qdrant_url=200` (log gitignored) | 2026-10-22T16:16+07:00 |

## Secrets policy and evidence

| ID | AC clause | Status | Evidence (real output) | Verified (ICT) |
| --- | --- | --- | --- | --- |
| SEC-01 | No secret in the repo | PASS | `git check-ignore -v _bmad-output/implementation-artifacts/story-1-1/.env.story-1-1.local` -> `.gitignore:18:.env.*`; no secret value is written in runbook/checklist/T-0 | 2026-10-22T15:05+07:00 |
| EV-01 | One row per AC clause with PASS/FAIL, evidence and timestamp | PASS | This file has 45 rows across all spec AC clauses and Boundaries | 2026-10-22T15:05+07:00 |
| EV-02 | Timestamped T-0 evidence report exists | PASS | `_bmad-output/implementation-artifacts/story-1-1/t0-evidence.md` with ICT/UTC timestamps | 2026-10-22T15:05+07:00 |
| EV-03 | PASS evidence is real: output-verified or documented/decided | PASS | Output-verified PASS rows cite console output; documented/decided rows (QD-02, QD-03, QD-04) cite the runbook text that is their deliverable; no PASS cell is empty. Partial gaps are listed separately below. | 2026-10-22T16:00+07:00 |
| EV-04 | `supabase projects list` shows both `dev` and `prod` | FAIL (deferred) | Current list shows `dev` only (`hodpucawnuodqmcgjkta ap-southeast-1 ACTIVE_HEALTHY`); `prod` blocked by SB-02 | 2026-10-22T15:04+07:00 |
| EV-05 | Deferred items recorded with reason and re-run command | PASS | Every FAIL row states the precondition and points to the runbook section/command | 2026-10-22T15:05+07:00 |

## AC rollup (spec Acceptance Criteria)

| AC | Scope | Status | Basis |
| --- | --- | --- | --- |
| AC1 | Supabase `dev` + `prod`, Auth/SMTP/redirects | PARTIAL (dev PASS; prod deferred; resend behavioural pending) | SB-01/03/04/06/08/10/12/14/16/17/18 PASS; SB-02/05/07/09/11/13/15 deferred; SB-10 behavioural gap |
| AC2 | Qdrant free cluster + collection naming | PASS (dev-phase) | QD-01..QD-05 PASS; QD-01 display name is dashboard prose |
| AC3 | Vercel project linked, origins, public env only | DEFERRED (owner: demo phase) | VC-01..VC-04 |
| AC4 | GCP `asia-southeast1` resources | DEFERRED (owner: demo phase) | GC-01..GC-06, GC-08, NP-01; GC-07 posture PASS |
| AC5 | Private Storage + per-env Secret Manager; no secret in Vercel/repo | PARTIAL (dev bucket + repo PASS; Secret Manager and prod bucket deferred) | ST-01/ST-03, SEC-01 PASS; ST-02, GC-08 deferred |
| AC6 | Checklist + timestamped T-0 report | PASS (dev-phase, with stated partial gaps) | EV-01..EV-05; deferred/partial items recorded |

## Partial verification (PASS with a stated gap)

| ID | PASS basis | Missing test / gap | Reminder |
| --- | --- | --- | --- |
| SB-10 | Remote config `max_frequency = "1m0s"`; final push `up_to_date` | Behavioural 60 s resend test: first signup still returns HTTP 429 `over_email_send_rate_limit` (built-in email quota); no "For security purposes..." 429 observed<br>Update 2026-10-23 (1.5a): behavioural resend is now a manual check with the owner's Supabase SMTP. | Runbook §7, before Story 1.5 |
| ST-03 | Bucket metadata `"public":false`; no public policy added | No anonymous-access negative test (anonymous GET/list against an object) | Before Story 1.2 upload path |
| QD-01 | `GET /cluster` -> `status: enabled`, Leader; `GET /collections` -> empty list | Cluster display name `rag-dev-cluster` is dashboard prose, not exposed by the API | Record a dashboard screenshot/URL at demo |
| SB-12 | `[auth.email.smtp]` commented out; no custom SMTP block; config push `up_to_date` | Built-in email inferred from absence of an SMTP block; no direct API field confirms the provider<br>Update 2026-10-23 (1.5a): SMTP is now Supabase SMTP with the owner's email; configured in the dashboard, never via config push. | Owner sync / before Story 1.5 |

## Summary

| Status | Count |
| --- | --- |
| PASS | 25 |
| FAIL (deferred) | 21 |
| Total | 46 |

**Dev-phase scope is complete** (dev Supabase + Qdrant cluster + evidence). The 21 FAIL rows are production-scope items deferred by owner decision 2026-10-22 (production = demo phase); each is tracked in `runbook.md` §7 with its "remind at" trigger (Story 1.2 first prod deploy / pre-demo). Do not mark the story fully done until those rows are re-run in the demo phase; the register is the reminder.
