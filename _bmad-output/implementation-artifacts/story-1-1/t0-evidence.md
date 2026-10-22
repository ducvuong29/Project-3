# T-0 Evidence Report — Story 1.1 Platform Provisioning & Environments

- Generated: **2026-10-22T15:05:49+07:00** (UTC **2026-10-22T08:05:49Z**); last updated **2026-10-22T16:00+07:00** (end of walk: Qdrant `star_charts` deletion 15:47, behavioural resend re-test 16:00 ICT)
- Baseline commit: `c791b03f96ccadaefe835b6a827d2bfc96d3c652`
- Operator: Vượng
- Executor: Claude agent for CLI steps available on this machine; operator for console/auth/billing steps
- Spec: `_bmad-output/implementation-artifacts/spec-1-1-platform-provisioning-environments.md`
- Checklist: `_bmad-output/implementation-artifacts/story-1-1/checklist.md`
- Provisioning/verification window: 2026-10-22T13:44–16:00+07:00 (UTC 2026-10-22T06:44–09:00Z); Qdrant verified 15:43–15:47, behavioural resend re-test 16:00 ICT

## 1. Executive summary

| Platform / area | Result |
| --- | --- |
| Supabase `dev` project | PROVISIONED and VERIFIED (`hodpucawnuodqmcgjkta`, `ap-southeast-1`, `ACTIVE_HEALTHY`) |
| Supabase `dev` Auth settings | VERIFIED: Auth on, email confirmation on, min password 8, 60 s resend interval, wildcard redirects for `/auth/login` and `/auth/reset-password`, built-in email |
| Supabase `dev` Storage | VERIFIED: bucket `rag-corpus-store` exists with `public: false` |
| Supabase `prod` project | DEFERRED (owner): production = demo phase (also free-plan 2-active-project limit) |
| Qdrant Cloud cluster | PROVISIONED and VERIFIED (`australia-southeast1`, Sydney; `GET /cluster` -> `status: enabled`) |
| Vercel project | DEFERRED (owner): production = demo phase (CLI installed, cached token expired) |
| GCP `asia-southeast1` resources | DEFERRED (owner): production = demo phase (`gcloud` absent, no billing) |
| Secret Manager | DEFERRED (owner): with GCP |
| Checklist / T-0 report | Checklist has 46 rows: **25 PASS / 21 FAIL (deferred)**; this timestamped report is the T-0 record |

**Story status: DEV-SCOPE DONE; production items deferred by owner decision 2026-10-22.** Supabase `dev` and the Qdrant cluster are provisioned and verified. `prod`, Vercel, GCP and prod-domain items are deferred to the demo phase and tracked in `runbook.md` §7. No PASS is fabricated; every deferred item lists its reminder trigger and unblock action.

### What exists now

- Supabase project `dev`, ref `hodpucawnuodqmcgjkta`, region `ap-southeast-1`, status `ACTIVE_HEALTHY`.
- Auth settings on `dev`: signup enabled, email provider enabled, email confirmation required, minimum password length 8, resend interval 60 s, redirects allowed for `http://localhost:3000/**`, built-in email (no custom SMTP).
- Private Supabase Storage bucket `rag-corpus-store` on `dev` (`public: false`).
- Qdrant Cloud free cluster (region `australia-southeast1`, Sydney), reachable with its API key; collection naming convention documented in runbook §3.
- Local dev warm ping: Windows Task Scheduler task `RAG-Warm-Ping` runs `story-1-1/wake/warm_ping.py` every 5 minutes against Supabase dev `/auth/v1/health` and Qdrant `/collections` (evidence in §3.10).
- Dev API keys, DB password and Qdrant URL/API key in the gitignored local file `_bmad-output/implementation-artifacts/story-1-1/.env.story-1-1.local` (never committed).

### What does not exist (deferred to demo phase)

- Supabase `prod` project (and therefore prod Auth settings, prod bucket, prod keys).
- Vercel project `can-cu` and its env vars.
- GCP project resources: Artifact Registry `rag-images`, Cloud Run service `api`, Job `ingest`, SA `api-runner`, Scheduler `warm-ping`, Secret Manager secrets.

## 2. Environment

| Item | Value |
| --- | --- |
| OS | Windows 11 Home 10.0.26200, Git Bash |
| Python | 3.14.0 |
| Node | v24.18.1 |
| Supabase CLI | 2.111.0 (installed and authenticated) |
| Vercel CLI | 65.0.0 (installed during this walk; token expired) |
| gcloud | not installed (`bash: gcloud: command not found`) |
| Git remote | `git@github.com:ducvuong29/Project-3.git` |
| GitHub CLI | authenticated as `ducvuong29` (not needed for platform provisioning) |

## 3. Evidence

### 3.1 Supabase `dev` project created

Command:

```bash
supabase projects create dev \
  --org-id kevxolllnebmayvikzst \
  --region ap-southeast-1 \
  --db-password "$SUPABASE_DEV_DB_PASSWORD" --yes
```

Output:

```text
Created a new project at https://supabase.com/dashboard/project/hodpucawnuodqmcgjkta
{"id":"hodpucawnuodqmcgjkta","ref":"hodpucawnuodqmcgjkta",
 "organization_id":"kevxolllnebmayvikzst","name":"dev",
 "region":"ap-southeast-1","created_at":"2026-10-22T06:44:08.094057Z",
 "status":"ACTIVE_HEALTHY","message":"Created project"}
```

Usability:

```text
$ curl -s .../auth/v1/health -H "apikey: $SUPABASE_DEV_ANON_KEY"
{"version":"v2.197.0","name":"GoTrue","description":"GoTrue is a user registration and authentication API"} HTTP 200

$ curl -s .../rest/v1/nonexistent?select=* -H "apikey: ..." -H "Authorization: Bearer ..."
{"code":"PGRST205","details":null,"hint":null,
 "message":"Could not find the table 'public.nonexistent' in the schema cache"} HTTP 404
```

A 404 "table not found" (not 401) proves PostgREST is reachable with the public key.

### 3.2 Supabase `prod` creation failed — deferred

Command:

```bash
supabase projects create prod \
  --org-id kevxolllnebmayvikzst \
  --region ap-southeast-1 \
  --db-password "$SUPABASE_PROD_DB_PASSWORD" --yes
```

Output:

```text
{"_tag":"Error","error":{"code":"LegacyProjectsCreateUnexpectedStatusError",
 "message":"Unexpected error creating project: {\"message\":\"The following organization
 members have reached their maximum limits for the number of active free projects within
 organizations where they are an administrator or owner: ducvuong29 (2 project limit).
 To continue, these users will need to either delete, pause or upgrade one or more of
 these projects.\"}"}}
```

Current project list (`supabase projects list`, our project first; the other four belong to the same organisation):

```text
dev                    hodpucawnuodqmcgjkta  ap-southeast-1  ACTIVE_HEALTHY
Project-2              woqguusfarihjlnncsqc  ap-northeast-1  ACTIVE_HEALTHY
smart-research-vault   urgjxfcicvuhqjwnfprp  ap-southeast-1  INACTIVE
kudos-social           fnolwjpymenregzlxopj  ap-southeast-2  INACTIVE
NotebookLM             qreqmcprolrpqkrdpwrl  ap-southeast-2  INACTIVE
```

Operator action: pause or delete one active free project (`Project-2` is the only other active one) or upgrade the organisation, then re-run the create command. Do not touch `Project-2` without owner approval.

### 3.3 Auth config pushed to `dev`

The repeatable template is `supabase-config/supabase/config.toml`. First push diff (relevant lines):

```text
Updating Auth service with config: diff remote[auth] local[auth]
--- remote[auth]
+++ local[auth]
@@
 enabled = true
 site_url = "http://localhost:3000"
-additional_redirect_urls = []
+additional_redirect_urls = ["http://localhost:3000/**"]
@@
-minimum_password_length = 6
+minimum_password_length = 8
@@
 enable_confirmations = true
 secure_password_change = false
 max_frequency = "1m0s"
```

`enable_confirmations = true` and `max_frequency = "1m0s"` were already the hosted values; the push set the redirect wildcard and minimum length. The first full-template push also changed MFA TOTP and email OTP length from the hosted values; both were restored and re-pushed. The storage-vector default would have enabled a Pro feature and was rejected with HTTP 402; it was set to `false` locally and the final push was idempotent:

```text
Remote API config is up to date.
Remote DB config is up to date.
Remote Auth config is up to date.
Remote Storage config is up to date.
{"project_ref":"hodpucawnuodqmcgjkta","services":[
  {"service":"api","status":"up_to_date"},
  {"service":"db.settings","status":"up_to_date"},
  {"service":"auth","status":"up_to_date"},
  {"service":"storage","status":"up_to_date"},...]}
```

Auth settings readback:

```text
$ curl -s .../auth/v1/settings -H "apikey: $SUPABASE_DEV_ANON_KEY"
{"external":{"anonymous_users":false,...,"email":true,"phone":false},
 "disable_signup":false,"mailer_autoconfirm":false,
 "phone_autoconfirm":false,"sms_provider":"twilio","saml_enabled":false,...}
```

- `disable_signup:false` -> signup enabled (Auth on).
- `external.email:true` -> email provider on.
- `mailer_autoconfirm:false` -> email confirmation required.

Minimum password evidence:

```text
$ curl -s -X POST .../auth/v1/signup -H "apikey: ..." -H "Content-Type: application/json" \
    -d '{"email":"story11-short@users.noreply.github.com","password":"short7!"}'
{"code":422,"error_code":"weak_password",
 "msg":"Password should be at least 8 characters.",
 "weak_password":{"reasons":["length"]}}
```

Resend interval: remote config readback `max_frequency = "1m0s"` (60 s). The behavioural resend test remains deferred: the built-in email hourly quota was exhausted during the walk and was still exhausted on the re-test at the end of the walk (2026-10-22T16:00+07:00), which returned 429 on the first signup:

```text
$ curl -s -X POST .../auth/v1/signup ... (valid 13-char password)
{"code":429,"error_code":"over_email_send_rate_limit","msg":"email rate limit exceeded"} HTTP 429
```

No auth user was created by the failed attempts (`GET /auth/v1/admin/users` -> `{"users":[],"aud":"authenticated"}`), so no test user cleanup was needed. Tracked in runbook §7 (before Story 1.5).

Redirect allow-list evidence:

```text
$ curl -s -D - -o /dev/null \
  ".../auth/v1/verify?token=invalid&type=signup&redirect_to=http%3A%2F%2Flocalhost%3A3000%2Fauth%2Flogin"
HTTP/1.1 303 See Other
Location: http://localhost:3000/auth/login#error=access_denied&error_code=otp_expired...

$ curl -s -D - -o /dev/null \
  ".../auth/v1/verify?token=invalid&type=recovery&redirect_to=http%3A%2F%2Flocalhost%3A3000%2Fauth%2Freset-password"
HTTP/1.1 303 See Other
Location: http://localhost:3000/auth/reset-password#error=access_denied...

$ curl -s -D - -o /dev/null \
  ".../auth/v1/verify?token=invalid&type=signup&redirect_to=https%3A%2F%2Fevil.example%2Fauth%2Flogin"
HTTP/1.1 303 See Other
Location: http://localhost:3000#error=access_denied...
```

The first two land on the exact requested paths; the disallowed host falls back to `site_url`, proving the allow-list is enforced.

### 3.4 Private Storage bucket `rag-corpus-store` (`dev`)

Create:

```text
$ curl -s -X POST .../storage/v1/bucket \
    -H "Authorization: Bearer $SUPABASE_DEV_SERVICE_ROLE_KEY" \
    -H "apikey: $SUPABASE_DEV_SERVICE_ROLE_KEY" \
    -H "Content-Type: application/json" -d '{"name":"rag-corpus-store","public":false}'
{"name":"rag-corpus-store"} HTTP 200
```

Readback:

```text
$ curl -s .../storage/v1/bucket -H "Authorization: Bearer ..." -H "apikey: ..."
[{"id":"rag-corpus-store","name":"rag-corpus-store","owner":"","public":false,
  "type":"STANDARD","file_size_limit":null,"allowed_mime_types":null,
  "created_at":"2026-10-22T08:01:11.098Z","updated_at":"2026-10-22T08:01:11.098Z"}]
HTTP 200
```

`public:false` satisfies the private-bucket / signed-URLs-only requirement. No public policy was added.

### 3.5 API keys

`supabase projects api-keys --project-ref hodpucawnuodqmcgjkta` returned four keys. Values are not reproduced here; only names and lengths:

```text
anon          208 chars
service_role  219 chars
default       sb_publishable_...  46 chars
default       sb_secret_...       67 chars
```

The dev URL, anon key and service-role key are stored in the gitignored local file. The service-role key and DB password are secrets and never appear in this report, the repo, or Vercel.

### 3.6 Repo secret check

```text
$ git check-ignore -v _bmad-output/implementation-artifacts/story-1-1/.env.story-1-1.local
.gitignore:18:.env.*  _bmad-output/implementation-artifacts/story-1-1/.env.story-1-1.local

$ git status --short -- supabase
(no output: no stray supabase/ directory)
```

No secret file is tracked. A stray `F:/RAG/supabase/` directory (only `.temp/linked-project.json`, from a `supabase link` run at the repo root) existed at capture time and was deleted on 2026-10-22; the real config lives in `story-1-1/supabase-config/supabase/`. The story artifacts were untracked at capture time and were later staged by the coordinator; nothing was committed by this walk.

### 3.7 Qdrant Cloud — cluster created by the operator and verified

Operator created the free cluster in the Qdrant Cloud console (region `australia-southeast1`, Sydney). URL and API key were stored in the gitignored local secrets file:

```text
$ git check-ignore -v _bmad-output/implementation-artifacts/story-1-1/.env.story-1-1.local
.gitignore:18:.env.*  _bmad-output/implementation-artifacts/story-1-1/.env.story-1-1.local
```

Verification without API key (403, proving auth is enforced), then with it:

```text
$ curl -s -o /dev/null -w "HTTP %{http_code}" "https://<cluster-url>/collections"
HTTP 403  (no api-key header -> forbidden)

$ curl -s "https://<cluster-url>/collections" -H "api-key: $QDRANT_API_KEY"
{"result":{"collections":[{"name":"star_charts"}]},"status":"ok"}  HTTP 200

$ curl -s "https://<cluster-url>/cluster" -H "api-key: $QDRANT_API_KEY"
{"result":{"status":"enabled","peer_id":6824106574600442,
  "peers":{...},"raft_info":{"term":1,"commit":5,"pending_operations":0,
  "leader":6824106574600442,"role":"Leader","is_voter":true},
  "consensus_thread_status":{"consensus_thread_status":"working",...}},"status":"ok"}
```

Cluster exists and is healthy (`status: enabled`, consensus working, Leader elected). The sample collection `star_charts` that came with the cluster was deleted on owner request:

```text
$ curl -s -X DELETE "https://<cluster-url>/collections/star_charts" -H "api-key: $QDRANT_API_KEY"
{"result":true,"status":"ok"}  HTTP 200

$ curl -s "https://<cluster-url>/collections" -H "api-key: $QDRANT_API_KEY"
{"result":{"collections":[]},"status":"ok"}
```

The cluster display name is dashboard prose; the API confirms status, not the name. No product collection was created in Story 1.1, per runbook §3.

### 3.8 Vercel — could not run

```text
$ npm install -g vercel
added 285 packages in 29s
$ vercel --version
Vercel CLI 65.0.0

$ vercel whoami
Vercel CLI 65.0.0 (Node.js 24.18.1)
Error: The specified token is not valid. Use `vercel login` to generate a new token.
```

The CLI is installed, but the cached token is expired and `vercel login` is interactive; no `VERCEL_TOKEN` is present. No project was created; no PASS is claimed.

### 3.10 Local dev warm ping (free-tier pause mitigation)

The GCP Cloud Scheduler job is deferred to the demo phase (NP-01), so the dev-phase mitigation is a local scheduled task created on owner request:

```text
$ schtasks /create /tn "RAG-Warm-Ping" /sc minute /mo 5 \
    /tr "\"C:\Users\PC\AppData\Local\Python\pythoncore-3.14-64\python.exe\" \"F:\RAG\_bmad-output\implementation-artifacts\story-1-1\wake\warm_ping.py\"" /f
SUCCESS: The scheduled task "RAG-Warm-Ping" has successfully been created.

$ schtasks /run /tn "RAG-Warm-Ping"
SUCCESS: Attempted to run the scheduled task "RAG-Warm-Ping".

$ cat story-1-1/wake/warm_ping.log
2026-10-22T16:16:00+0700 OK supabase_dev_url=200 qdrant_url=200
```

The script exits 0 only when both pings return 200; the log is gitignored. This covers the dev phase; the production `warm-ping` scheduler (NP-01) is re-run with GCP in the demo phase.

### 3.9 GCP — could not run

```text
$ gcloud --version
bash: gcloud: command not found

$ gcloud auth list
bash: gcloud: command not found
```

No Google credentials or billing link is available. All GCP items are FAIL (deferred); no resource was created.

## 4. Deferred register

| Checklist IDs | Platform | Reason | Remind at / re-run |
| --- | --- | --- | --- |
| SB-02, SB-05, SB-07, SB-09, SB-11, SB-13, ST-02, EV-04 | Supabase `prod` | Owner decision: production = demo phase (was also free-plan 2-active-project limit) | Story 1.2 first prod deploy / pre-demo. Pause `Project-2` (owner-approved then), run runbook §2.2 with `prod`, then §2.3–§2.6 |
| SB-15, VC-02 | Prod domain | Vercel production domain not created; `<prod-domain>` placeholder | Pre-demo / first web deploy. Add `https://<prod-domain>/**` to both Supabase projects; update API CORS |
| VC-01, VC-03, VC-04 | Vercel | Owner decision: production = demo phase (cached CLI token expired) | First web deploy / pre-demo. `vercel login`, then `vercel link --yes --project can-cu`, set only the two public env vars (runbook §4) |
| GC-01 to GC-06, GC-08, NP-01 | GCP | Owner decision: production = demo phase (`gcloud` absent, no billing) | Story 1.2 first prod deploy / pre-demo. Install/login `gcloud`, create/link `rag-project3`, run runbook §5 |

## 5. Deviations, risks and owner actions

1. **Supabase prod is deferred to the demo phase (owner decision 2026-10-22); it is also blocked by the Free plan limit.** The organisation has two active free projects (`Project-2` and the new `dev`). When the demo phase starts, pause/delete one or upgrade. Do not touch `Project-2` without owner approval.
2. **Vercel CLI was installed during this walk** (65.0.0). Its cached token is expired; `vercel login` is the only next step. No Vercel resource was created.
3. **Config-push side effects were corrected.** The first full-template push changed MFA TOTP and email OTP length from the hosted defaults; both were restored. A storage-vector default tried to enable a Pro feature and was rejected with HTTP 402; it was disabled locally. The final push reported API/DB/Auth/Storage `up_to_date`.
4. **SMTP decision diverges from the epics.** The story uses Supabase built-in email (owner decision 2026-10-22); `epics.md` still names Mailtrap/Brevo/Resend. Owner sync is required. Consequence: Story 1.5's "exactly one confirmation email" assertion has no API-observable inbox and must be reworked or given a sandbox inbox before 1.5.
5. **60 s resend test is config-only for now.** The built-in email hourly quota returned HTTP 429 during the walk and was still exhausted on the 16:00 re-test. The remote config readback confirms `max_frequency = "1m0s"`; the behavioural test is tracked in runbook §7 before Story 1.5.
6. **Prod domain remains a placeholder.** The Vercel default project-scoped URL will serve as the production origin; update Supabase redirects and API CORS before the demo.
7. **`live__` guard is not implemented in 1.1.** The collection naming is documented in the runbook; the config-load test that forbids dev code touching `live__` is Story 1.2's deliverable.
8. **No secrets in git.** The local `.env.story-1-1.local` file (dev Supabase keys/DB password + Qdrant URL/API key) is matched by `.gitignore` `.env.*`; keep it locally for Stories 1.2/1.5, back up its values to the operator password manager, and delete it only after GCP Secret Manager holds them.
9. **Qdrant region is Sydney.** The operator chose `australia-southeast1` (Sydney) for the free cluster instead of a Singapore region. Latency to the future API (asia-southeast1) is acceptable for dev; recorded here for later tuning decisions.
10. **Sample collection `star_charts` on the Qdrant cluster — RESOLVED.** Qdrant Cloud's demo dataset was present; it did not follow our `dev__`/`test__`/`live__` convention and consumed free-tier memory. Deleted via REST API on owner request 2026-10-22T15:47+07:00; `GET /collections` now returns an empty list.

## 6. Next walk order (demo phase)

1. Unblock Supabase `prod` (SB-02), then run §2.2–§2.6 against the prod ref.
2. `vercel login`, link `can-cu` (VC-01), record the origin list and set the two public env vars (VC-02/03).
3. Install/login `gcloud`, create the GCP resources and Secret Manager entries (GC-01..08, NP-01).
4. Update `checklist.md` statuses with the new console output; regenerate this report with a new T-0 timestamp.

## 7. Sign-off

This T-0 report records the **complete dev-phase scope** of Story 1.1: Supabase `dev` and the Qdrant cluster are provisioned and verified with real output. The production-scope items (Supabase `prod`, Vercel, GCP/Secret Manager, prod-domain redirects) are deferred by owner decision 2026-10-22 (production = demo phase) and tracked in `runbook.md` §7 with their reminder triggers. Story 1.1's full checklist (45 rows) is re-run in the demo phase before the story can be marked fully done.
