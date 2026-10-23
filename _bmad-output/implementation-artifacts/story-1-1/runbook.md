# Story 1.1 Runbook — Platform Provisioning & Environments

- Spec: `_bmad-output/implementation-artifacts/spec-1-1-platform-provisioning-environments.md`
- Baseline commit: `c791b03f96ccadaefe835b6a827d2bfc96d3c652`
- Owner/operator: Vượng
- Executor: Claude agent for CLI steps available on this machine; operator for console/auth/billing steps
- Provisioning/verification window: 2026-10-22T13:44–16:00+07:00 (UTC 2026-10-22T06:44–09:00Z); Qdrant verified 15:43–15:47, behavioural resend re-test 16:00 ICT
- Result: Supabase `dev` and the Qdrant Cloud cluster (`australia-southeast1`, Sydney) are provisioned and verified. Supabase `prod`, Vercel and GCP/Secret Manager are recorded **FAIL (deferred)** in `checklist.md` by owner decision 2026-10-22 (production = demo phase). No PASS is fabricated.

## 0. Evidence rules

1. Every checklist item gets one status line: `PASS` or `FAIL (deferred)`.
2. A `PASS` must carry real console output in its evidence cell (one line at minimum; full output in `t0-evidence.md`).
3. A blocked item is recorded `FAIL (deferred)` with the reason, the command that failed (or could not run), and the operator action that unblocks it. Never mark a blocked item PASS.
4. Never paste a secret value into `checklist.md`, `t0-evidence.md`, this runbook, Vercel, or git. Secret values live only in:
   - the gitignored local file `_bmad-output/implementation-artifacts/story-1-1/.env.story-1-1.local` (matched by `.gitignore` `.env.*`), and later
   - GCP Secret Manager per environment.
   Keep the local file for the dev phase: Stories 1.2 and 1.5 need these dev secrets locally. Back up the values to the operator password manager now; delete the local file only after GCP Secret Manager holds them (currently deferred with GCP).
5. Re-run a deferred item after the operator fixes the precondition; update `checklist.md` and regenerate `t0-evidence.md`.

## 1. Fixed names and decisions

| Item | Value |
| --- | --- |
| Supabase projects | `dev` (created, ref `hodpucawnuodqmcgjkta`), `prod` (deferred) |
| Supabase region | `ap-southeast-1` (Singapore; architecture assumption) |
| Supabase Storage bucket | `rag-corpus-store` (private, signed URLs only) |
| Qdrant cluster | `rag-dev-cluster` (free tier; one cluster) |
| Vercel project | `can-cu` |
| GCP project | `rag-project3` (alternate `rag-project3-2` if taken) |
| GCP region | `asia-southeast1` |
| Artifact Registry repo | `rag-images` (alternate `rag-images-2` if taken) |
| Cloud Run service / job | `api` / `ingest`, placeholder image `us-docker.pkg.dev/cloudrun/container/hello` |
| GCP service account | `api-runner` with only `roles/run.invoker` |
| Cloud Scheduler job | `warm-ping`, cron `*/5 * * * *`, `GET /healthz`, OIDC token of `api-runner` |
| Secret names (per environment) | `dev-eval-key`, `dev-model-api-keys`, `dev-supabase-service-role`; same with `prod-` prefix |
| Qdrant collections | `{version}__{layout}__{tokenizer}`; non-live prefixes `dev__` / `test__`; `live__` reserved |

Decisions that remain open are marked **DEFERRED** where they appear below. Do not silently change planning docs; the SMTP divergence is flagged for owner sync in §2.4.

## 2. Supabase

### 2.1 Create `dev` (done)

Precondition: Supabase CLI installed and authenticated (`supabase projects list` succeeds).

```bash
# Run from the repo root; password read from the gitignored local secrets file.
set -a; . _bmad-output/implementation-artifacts/story-1-1/.env.story-1-1.local; set +a
supabase projects create dev \
  --org-id kevxolllnebmayvikzst \
  --region ap-southeast-1 \
  --db-password "$SUPABASE_DEV_DB_PASSWORD" \
  --yes
```

Creation output (project `created_at` 2026-10-22T06:44:08Z = 13:44 ICT); re-verified 2026-10-22T15:00+07:00:

```text
Created a new project at https://supabase.com/dashboard/project/hodpucawnuodqmcgjkta
{"id":"hodpucawnuodqmcgjkta","ref":"hodpucawnuodqmcgjkta","name":"dev",
 "region":"ap-southeast-1","status":"ACTIVE_HEALTHY"}
```

Usability checks:

```bash
curl -s https://hodpucawnuodqmcgjkta.supabase.co/auth/v1/health \
  -H "apikey: $SUPABASE_DEV_ANON_KEY"
# {"version":"v2.197.0","name":"GoTrue",...} HTTP 200

curl -s "https://hodpucawnuodqmcgjkta.supabase.co/rest/v1/nonexistent?select=*" \
  -H "apikey: $SUPABASE_DEV_ANON_KEY" -H "Authorization: Bearer $SUPABASE_DEV_ANON_KEY"
# {"code":"PGRST205","message":"Could not find the table ..."} HTTP 404
# A 404 "table not found" (not 401) proves PostgREST is reachable with the public key.
```

### 2.2 Create `prod` — FAIL (deferred)

Precondition missing: the organisation already has two active free projects (`Project-2` and the new `dev`); Supabase Free allows two active free projects per user.

```bash
supabase projects create prod \
  --org-id kevxolllnebmayvikzst \
  --region ap-southeast-1 \
  --db-password "$SUPABASE_PROD_DB_PASSWORD" \
  --yes
```

Current output:

```text
Error: ... "The following organization members have reached their maximum limits for the
number of active free projects ... ducvuong29 (2 project limit). To continue, these users
will need to either delete, pause or upgrade one or more of these projects."
```

Operator action (needs owner approval before touching `Project-2`):

1. In the Supabase dashboard, pause or delete one active free project (currently `Project-2`, ref `woqguusfarihjlnncsqc`), or upgrade the organisation.
2. Re-run the command above. The pre-generated prod DB password is already in the local secrets file; rotate it in the Supabase dashboard before first use (it has been stored on disk since 2026-10-22).
3. Record the new prod ref, then run §2.3–§2.5 against it.

### 2.3 Auth settings

The repeatable config template is `_bmad-output/implementation-artifacts/story-1-1/supabase-config/supabase/config.toml`. The lines that implement the AC:

```toml
[auth]
site_url = "http://localhost:3000"
additional_redirect_urls = ["http://localhost:3000/**"]
minimum_password_length = 8

[auth.email]
enable_confirmations = true
max_frequency = "60s"
# [auth.email.smtp] stays commented out in the template: the owner configures Supabase SMTP (own email) in the dashboard, and `config push` is never used for it.
# [auth.hook.custom_access_token] is a record only (Story 1.5a): the hook is enabled from the dashboard.
# [storage.vector] enabled = false: free tier; otherwise config push fails with 402.
```

Push to a project:

```bash
cd _bmad-output/implementation-artifacts/story-1-1/supabase-config
supabase config push --project-ref <project-ref> --yes
```

Dev push evidence (final idempotence check, 2026-10-22T15:05+07:00):

```text
Remote API config is up to date.
Remote DB config is up to date.
Remote Auth config is up to date.
Remote Storage config is up to date.
{"project_ref":"hodpucawnuodqmcgjkta","services":[...,"auth","status":"up_to_date"},...]}
```

Caution: `config push` pushes the whole template. The first dev push also changed MFA TOTP and email OTP length because the template differed from the hosted defaults; both were restored to the hosted values and re-pushed. Before pushing to `prod`, diff the template against the dashboard and accept only intended changes.

Verification commands:

```bash
# Auth on, signup on, email confirmation required
curl -s https://hodpucawnuodqmcgjkta.supabase.co/auth/v1/settings \
  -H "apikey: $SUPABASE_DEV_ANON_KEY"
# {"external":{...,"email":true,...},"disable_signup":false,"mailer_autoconfirm":false}

# Minimum password 8 (7-char signup is rejected)
curl -s -X POST https://hodpucawnuodqmcgjkta.supabase.co/auth/v1/signup \
  -H "apikey: $SUPABASE_DEV_ANON_KEY" -H "Content-Type: application/json" \
  -d '{"email":"story11-short@users.noreply.github.com","password":"short7!"}'
# {"code":422,"error_code":"weak_password",
#  "msg":"Password should be at least 8 characters.","weak_password":{"reasons":["length"]}}

# Redirect allow-list honors /auth/login and /auth/reset-password
curl -s -D - -o /dev/null \
  "https://hodpucawnuodqmcgjkta.supabase.co/auth/v1/verify?token=invalid&type=signup&redirect_to=http%3A%2F%2Flocalhost%3A3000%2Fauth%2Flogin" \
  -H "apikey: $SUPABASE_DEV_ANON_KEY" | grep -E "HTTP/|Location:"
# HTTP/1.1 303 See Other
# Location: http://localhost:3000/auth/login#error=access_denied&error_code=otp_expired...

curl -s -D - -o /dev/null \
  "https://hodpucawnuodqmcgjkta.supabase.co/auth/v1/verify?token=invalid&type=recovery&redirect_to=http%3A%2F%2Flocalhost%3A3000%2Fauth%2Freset-password" \
  -H "apikey: $SUPABASE_DEV_ANON_KEY" | grep -E "HTTP/|Location:"
# HTTP/1.1 303 See Other
# Location: http://localhost:3000/auth/reset-password#error=access_denied...

curl -s -D - -o /dev/null \
  "https://hodpucawnuodqmcgjkta.supabase.co/auth/v1/verify?token=invalid&type=signup&redirect_to=https%3A%2F%2Fevil.example%2Fauth%2Flogin" \
  -H "apikey: $SUPABASE_DEV_ANON_KEY" | grep -E "HTTP/|Location:"
# HTTP/1.1 303 See Other
# Location: http://localhost:3000#error=access_denied...
# A disallowed host falls back to site_url, proving the allow-list is enforced.
```

Resend throttle (60 s):

- The remote auth config read back `max_frequency = "1m0s"` in the config-push diff (remote and local identical, so no change was pushed); that is the server-side resend interval.
- A behavioural resend test is a **manual check** (Story 1.5a; CI never calls `signUp`/`resend`). With Supabase SMTP on the owner's email, run it once: the first resend within 60 s must return 429 with the "only request this after N seconds" text (the throttle), not `over_email_send_rate_limit` (that is the quota); a resend after 60 s is accepted. Delete the test user afterwards. Method:

```bash
# first signup
curl -s -X POST .../auth/v1/signup -H "apikey: $SUPABASE_DEV_ANON_KEY" -H "Content-Type: application/json" \
  -d '{"email":"story11-throttle@users.noreply.github.com","password":"CorrectHorse9"}'
# immediate second request for the same email
curl -s -X POST .../auth/v1/signup -H "apikey: $SUPABASE_DEV_ANON_KEY" -H "Content-Type: application/json" \
  -d '{"email":"story11-throttle@users.noreply.github.com","password":"CorrectHorse9"}'
# expected when quota is available: HTTP 429 with
# "For security purposes, you can only request this after N seconds" (N <= 60)
```

For `prod` (deferred with the project): set `site_url = "https://<prod-domain>"` and `additional_redirect_urls = ["http://localhost:3000/**", "https://<prod-domain>/**"]`, keep confirmation on, minimum length 8 and `max_frequency = "60s"`, then push with the prod ref.

### 2.4 SMTP and the access-token hook (updated 2026-10-23, Story 1.5a)

- Owner decision 2026-10-23: the owner configures **Supabase SMTP with their own email**; Mailtrap/Brevo/Resend are dropped (epics.md synced the same day). Supersedes the 2026-10-22 built-in-email decision.
- CI never asserts on email delivery or the inbox and uses no SMTP secret. Integration tests create users only through the admin API (`email_confirm: true`). Email delivery and the resend throttle are manual checks (see Resend throttle in §2.3).
- Custom access-token hook: after `0003_profiles.sql` is applied, enable it in the dashboard (Authentication -> Hooks -> Customize Access Token -> `public.custom_access_token_hook`). Do not use `supabase config push`: the template also carries the commented SMTP block and could wipe the SMTP settings. Never drop that function in a later migration while the hook is enabled.

### 2.5 Private Storage bucket (dev done; prod deferred)

```bash
curl -s -X POST "https://<project-ref>.supabase.co/storage/v1/bucket" \
  -H "Authorization: Bearer $SUPABASE_DEV_SERVICE_ROLE_KEY" \
  -H "apikey: $SUPABASE_DEV_SERVICE_ROLE_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name":"rag-corpus-store","public":false}'
# {"name":"rag-corpus-store"} HTTP 200
```

Verify:

```bash
curl -s "https://<project-ref>.supabase.co/storage/v1/bucket" \
  -H "Authorization: Bearer $SUPABASE_DEV_SERVICE_ROLE_KEY" \
  -H "apikey: $SUPABASE_DEV_SERVICE_ROLE_KEY"
# [{"id":"rag-corpus-store","name":"rag-corpus-store","public":false,
#   "type":"STANDARD","file_size_limit":null,"allowed_mime_types":null,...}]
```

Requirements: public access off, signed URLs only, no public read policy. Do not add a public bucket policy later.

### 2.6 API keys and secret placement

```bash
supabase projects api-keys --project-ref <project-ref>
# anon, service_role, and the new sb_publishable_/sb_secret_ pair
```

- `NEXT_PUBLIC_SUPABASE_URL` = `https://<project-ref>.supabase.co` (public).
- `NEXT_PUBLIC_SUPABASE_ANON_KEY` = the project's public `anon` key (the `sb_publishable_` key is equivalent for new clients).
- `service_role` and the DB password are secrets. Dev values are in the gitignored local file; later they go to GCP Secret Manager as `dev-supabase-service-role` (and `prod-supabase-service-role`).
- Never put `service_role`, the DB password, `X-Eval-Key` or model keys in Vercel or any `NEXT_PUBLIC_*` variable.

Re-run check:

```bash
supabase projects list
# Expected after prod is unblocked: both `dev` and `prod` listed.
# Current: only `dev`; `prod` is FAIL (deferred) in §2.2.
```

## 3. Qdrant Cloud — created and verified

Operator created the free cluster in the Qdrant Cloud console (region `australia-southeast1`, Sydney; dashboard display name `rag-dev-cluster`). The cluster URL and API key are in the gitignored local secrets file. Verified 2026-10-22T15:43–15:47+07:00:

```bash
set -a; . _bmad-output/implementation-artifacts/story-1-1/.env.story-1-1.local; set +a

# Auth is enforced: no api-key header -> 403
curl -s -o /dev/null -w "HTTP %{http_code}\n" "$QDRANT_URL/collections"
# HTTP 403

curl -s "$QDRANT_URL/collections" -H "api-key: $QDRANT_API_KEY"
# {"result":{"collections":[]},"status":"ok"}  HTTP 200

curl -s "$QDRANT_URL/cluster" -H "api-key: $QDRANT_API_KEY"
# {"result":{"status":"enabled","role":"Leader",...},"status":"ok"}  HTTP 200
```

The sample collection `star_charts` shipped with the cluster was deleted on owner request; `GET /collections` now returns an empty list. The display name is dashboard prose; the API verifies cluster status, not the name.

No product collection was created in 1.1; Story 1.2/Epic 2 create them.

Collection naming documented here for later stories:

- Pattern: `{version}__{layout}__{tokenizer}`; examples `live__article_bc__word`, `v1__fixed__word`, `v1__article_bc__syllable`.
- Non-live collections use the `dev__` or `test__` prefix.
- Only `live__` collections serve the product. The guard that forbids dev code touching `live__` is the config-load test delivered by Story 1.2 (not implemented in 1.1).
- A request touches exactly one collection; no multi-collection fusion.

## 4. Vercel — FAIL (deferred)

Precondition missing: Vercel CLI 65.0.0 is installed, but the cached token is expired (`vercel whoami` -> "The specified token is not valid") and `vercel login` is interactive. No `VERCEL_TOKEN` is present. No project was created and no PASS is claimed.

Steps once the operator logs in:

```bash
vercel login
cd F:/RAG
vercel link --yes --project can-cu
```

Dashboard equivalent: Add New -> Project -> import `ducvuong29/Project-3` -> project name `can-cu` -> framework Next.js -> root directory `web` (created in Story 1.2).

Record the origin list in the checklist:

- `http://localhost:3000`
- the Vercel production domain (default project-scoped URL, for example `https://can-cu.vercel.app`; record the actual value)
- the project-scoped preview pattern only: `https://can-cu-<hash>-<scope>.vercel.app`. Never add a wide `*.vercel.app` origin.

Public env only, with target-specific values:

| Vercel target | Value source |
| --- | --- |
| `production` | Supabase **prod** URL + anon key — only after the prod project exists; never set production values before then |
| `preview` | Supabase **dev** URL + anon key |
| `development` | Supabase **dev** URL + anon key |

```bash
# preview/development use dev values now
vercel env add NEXT_PUBLIC_SUPABASE_URL preview
vercel env add NEXT_PUBLIC_SUPABASE_ANON_KEY preview
vercel env add NEXT_PUBLIC_SUPABASE_URL development
vercel env add NEXT_PUBLIC_SUPABASE_ANON_KEY development
# production: only in the demo phase, after SB-02
vercel env add NEXT_PUBLIC_SUPABASE_URL production
vercel env add NEXT_PUBLIC_SUPABASE_ANON_KEY production
```

Never add `SUPABASE_SERVICE_ROLE_KEY`, `X-Eval-Key`, model API keys, or the DB password. Verify:

```bash
vercel env ls
# Only NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY across the three targets.
```

Prod domain is **DEFERRED**: keep `<prod-domain>` as a placeholder until the Vercel project exists. The default project-scoped URL serves as the production origin; update the Supabase prod redirect URLs and the API CORS allow-list before the demo.

## 5. Google Cloud — FAIL (deferred)

Precondition missing: `gcloud` is not installed, no Google credentials are configured, and no billing account is linked. Dev-phase billing posture: no paid commitments and no billing card until a required step demands it. If a step is blocked without billing, record FAIL (deferred), do not fabricate.

Name collisions: if `rag-project3` or `rag-images` is already taken, use the alternates `rag-project3-2` and `rag-images-2` (I/O matrix row 3) and record the actual names in the checklist.

Run in this order after `gcloud auth login` and project creation:

```bash
gcloud config set project rag-project3

gcloud services enable \
  run.googleapis.com \
  artifactregistry.googleapis.com \
  cloudscheduler.googleapis.com \
  secretmanager.googleapis.com

# Artifact Registry
gcloud artifacts repositories create rag-images \
  --repository-format=docker \
  --location=asia-southeast1 \
  --description="RAG container images"

# Service account: only roles/run.invoker
gcloud iam service-accounts create api-runner \
  --display-name="API runner (invoke Cloud Run job)"
gcloud projects add-iam-policy-binding rag-project3 \
  --member="serviceAccount:api-runner@rag-project3.iam.gserviceaccount.com" \
  --role="roles/run.invoker"

# Cloud Run service on the placeholder image
gcloud run deploy api \
  --image=us-docker.pkg.dev/cloudrun/container/hello \
  --region=asia-southeast1 \
  --service-account=api-runner@rag-project3.iam.gserviceaccount.com \
  --allow-unauthenticated

# Cloud Run Job on the same placeholder image
gcloud run jobs create ingest \
  --image=us-docker.pkg.dev/cloudrun/container/hello \
  --region=asia-southeast1 \
  --service-account=api-runner@rag-project3.iam.gserviceaccount.com

# Warm ping every 5 minutes with the SA's OIDC token
API_URL="$(gcloud run services describe api --region=asia-southeast1 --format='value(status.url)')"
gcloud scheduler jobs create http warm-ping \
  --location=asia-southeast1 \
  --schedule="*/5 * * * *" \
  --time-zone="Asia/Ho_Chi_Minh" \
  --uri="${API_URL}/healthz" \
  --http-method=GET \
  --oidc-service-account-email=api-runner@rag-project3.iam.gserviceaccount.com \
  --oidc-token-audience="${API_URL}"
```

Notes:

- The `api` service runs as `api-runner`, which has only `roles/run.invoker`, matching AD-11. If Story 1.2 chooses Cloud Run native secret injection (`--set-secrets`), the runtime service account also needs `roles/secretmanager.secretAccessor` on the specific secrets; the injection mechanism is decided in Story 1.2.
- The placeholder service uses `--allow-unauthenticated` so the first `/healthz` 200 check in Story 1.2 is possible. While the service is unauthenticated, the scheduler's OIDC token is sent but not enforced by Cloud Run; whether `api` stays unauthenticated or switches to authenticated invocation (and how the OIDC token is enforced) is decided in Story 1.2.
- The first scheduler ping returning 200 is Story 1.2's acceptance, not 1.1's. 1.1 only verifies the scheduler job exists with the right cron, URI and OIDC identity.
- No extra GCP resources beyond this list; no paid tiers.

Per-environment Secret Manager (one GCP project, environment-prefixed secret names):

```bash
# Source the local secrets first. Each secret has its own value:
printf '%s' "$X_EVAL_KEY" | gcloud secrets create dev-eval-key --data-file=-
printf '%s' "$MODEL_API_KEYS" | gcloud secrets create dev-model-api-keys --data-file=-
printf '%s' "$SUPABASE_DEV_SERVICE_ROLE_KEY" | gcloud secrets create dev-supabase-service-role --data-file=-
# X_EVAL_KEY and MODEL_API_KEYS are supplied by the operator (not in the local file yet).
# For prod, repeat with prod- names and SUPABASE_PROD_SERVICE_ROLE_KEY.
```

Verify:

```bash
gcloud artifacts repositories describe rag-images --location=asia-southeast1
gcloud run services describe api --region=asia-southeast1
gcloud run jobs describe ingest --region=asia-southeast1
gcloud scheduler jobs describe warm-ping --location=asia-southeast1
gcloud secrets list --filter="name:(dev-eval-key OR dev-model-api-keys OR dev-supabase-service-role)"
```

## 6. Evidence and T-0 report

1. Walk every row in `checklist.md`; paste the command output into the evidence cell and set the timestamp.
2. Regenerate `t0-evidence.md` from the completed checklist; it must keep a visible timestamp (UTC and ICT).
3. Re-run deferred rows after the operator fixes the precondition; update the checklist and the T-0 report in place with the new timestamp.
4. The dev-phase scope is complete (dev Supabase + Qdrant). The story is not fully done until every AC clause has a PASS row with real output. Current deferred rows: `prod` Supabase, Vercel, GCP, prod-domain redirects, and prod-side secrets/storage (all demo-phase by owner decision 2026-10-22).

## 7. Deferred / open items

Owner decision 2026-10-22: **production deployment belongs to the demo phase, not the dev phase.** Production-only items are deferred by owner decision (not just blocked); the dev-phase scope is dev Supabase + the Qdrant cluster. This register is the reminder: surface each row when its "Remind at" story/event starts.

| Item | Reason | Remind at | Action | Owner | Date |
| --- | --- | --- | --- | --- | --- |
| Supabase `prod` | Production env, not needed in dev (was also blocked by the free-plan 2-active-project limit) | Story 1.2 first prod deploy, or pre-demo | Pause `Project-2` (owner-approved then), re-run §2.2 | Vượng | 2026-10-22 |
| Prod redirect URLs | `<prod-domain>` unknown | Pre-demo / first web deploy | Create the Vercel project; add `https://<prod-domain>/**` to both projects | Vượng | 2026-10-22 |
| Vercel project + env | Web deploy infra; dev runs on `localhost:3000` | First web deploy / pre-demo | `vercel login`, then §4 | Vượng | 2026-10-22 |
| GCP resources | Production deploy infra (was also `gcloud` absent, no billing) | Story 1.2 first prod deploy, or pre-demo | Install/login `gcloud`, create/link `rag-project3`, run §5 | Vượng | 2026-10-22 |
| Secret Manager | Blocked by GCP | With GCP row | §5 after GCP access | Vượng | 2026-10-22 |
| Prod Storage bucket | Prod project deferred | With Supabase prod row | §2.5 with the prod ref | Vượng | 2026-10-22 |
| Qdrant API key → Secret Manager | Cluster key is only in the local dev secrets file; the 1.1 AC lists only eval/model/Supabase secrets | Story 1.2 | Store as `dev-qdrant-api-key` (prod later); rotate if the local file is exposed | Vượng | 2026-10-22 |
| SMTP / Story 1.5 assertion | RESOLVED 2026-10-23: owner SMTP; CI asserts profile + RLS + JWT role on admin-created users only | Story 1.5a | Done (epics.md synced) | Vượng | 2026-10-23 |
| Behavioural resend test | Manual check after SMTP is configured (spec 1.5a): resend within 60 s -> 429 "only request this after N seconds"; after 60 s accepted; delete user | Before Story 1.5b | Run once on dev | Vượng | 2026-10-23 |
| Local dev warm ping — ACTIVE | Supabase/Qdrant Free pause after ~1 week idle; the GCP scheduler is deferred to the demo phase | Runs automatically (Task Scheduler); check the log if a resource pauses | Windows Task Scheduler task `RAG-Warm-Ping` runs `story-1-1/wake/warm_ping.py` every 2 days; log at `story-1-1/wake/warm_ping.log` (gitignored); restore in the dashboard if a resource still pauses | Vượng | 2026-10-22 |
| `live__` guard | Implemented by the Story 1.2 config-load test | Story 1.2 | Story 1.2 | Vượng | 2026-10-22 |
