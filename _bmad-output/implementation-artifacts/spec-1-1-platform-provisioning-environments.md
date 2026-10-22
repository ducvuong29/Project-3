---
title: 'Platform Provisioning & Environments'
type: 'chore'
created: '2026-10-22'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: c791b03f96ccadaefe835b6a827d2bfc96d3c652
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The repo exists (corpus tooling, eval, planning docs; remote `git@github.com:ducvuong29/Project-3.git`) but no platform is provisioned — no Supabase, Qdrant, Vercel, or Google Cloud resources. Every later story needs one of these to deploy, test, or index; nothing proceeds until they exist.

**Approach:** Provision and connect all platforms once, evidence-backed: Supabase `dev` + `prod`, one Qdrant Cloud free cluster, a Vercel project linked to the GitHub repo, GCP `asia-southeast1` resources (Artifact Registry, Cloud Run service `api` + job `ingest` on the placeholder image, service account, warm-ping scheduler), a private Storage bucket, per-environment Secret Manager. Claude authors the runbook and evidence checklist; the operator executes console/CLI steps and pastes outputs; every item ends PASS/FAIL with proof, saved as the timestamped T-0 report.

## Boundaries & Constraints

**Always:**
- Two separate Supabase projects `dev` + `prod` (dev usable now, prod stands by). Both: Auth on, email confirmation on, min password 8, 60s resend throttle; SMTP = Supabase built-in email on both projects (owner decision 2026-10-22, replaces the Mailtrap/Brevo/Resend plan — no extra accounts; tradeoff recorded in Decisions). Redirect URLs wildcard-by-path: `http://localhost:3000/**` + `https://<prod-domain>/**`, honoring `/auth/login**` and `/auth/reset-password**`.
- One Qdrant free cluster; runbook documents `{version}__{layout}__{tokenizer}` naming with `dev__`/`test__` prefixes for non-live; the `live__` guard is the 1.2 config-load test.
- Vercel project linked to the GitHub repo; origins: `http://localhost:3000`, Vercel production domain, project-scoped preview pattern (never wide `*.vercel.app`). Public env only: `NEXT_PUBLIC_SUPABASE_URL` + `NEXT_PUBLIC_SUPABASE_ANON_KEY`; no service-role material.
- GCP (`asia-southeast1`; dev-phase billing posture from Decisions): Artifact Registry repo; Cloud Run service `api` + Job `ingest` on placeholder `us-docker.pkg.dev/cloudrun/container/hello` (replaced in 1.2); API service account with only `roles/run.invoker`; Cloud Scheduler cron `*/5 * * * *` → `GET /healthz` with that SA's OIDC token (first 200 in 1.2).
- Private bucket (public access off, signed URLs only). Per-environment Secret Manager: `X-Eval-Key`, model API keys, that environment's Supabase service-role key. No secret in Vercel or the repo.
- Each checklist item carries evidence: one PASS/FAIL line + console output. Supabase/Qdrant Free pause after ~1 week idle — the warm-ping scheduler is the mitigation (NFR-7, warm ping only).

**Never:**
- One Supabase project shared across environments; secrets in Vercel env or committed files; service-role key in `NEXT_PUBLIC_*`.
- Wide-open origins or a public bucket.
- Extra GCP resources beyond the AC list; no paid tiers.
- A fabricated PASS — an item without real console output stays FAIL/deferred.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Platform provisioned normally | Console/CLI steps completed | PASS line + captured console output in checklist | N/A |
| Precondition missing (billing off, account not created) | Checklist item cannot run | Item recorded FAIL/deferred with the reason | Never a fabricated PASS; operator fixes precondition, item re-runs |
| Name collision (GCP project ID / repo name taken) | Create command errors | Alternate picked per naming scheme; actual name recorded | Deviation noted in checklist evidence |

## Decisions

- **Execution mode** — install-then-automate: operator installs and logs in `gcloud` + `vercel` CLIs; Claude runs every step it can; console-only steps (e.g. SMTP sender settings) stay with the operator.
- **Billing posture (dev phase)** — no paid commitments and no billing card until a required step actually demands it: GCP items run on free tier/free trial; if a GCP step is blocked without billing, the checklist item is recorded FAIL/deferred with the reason (I/O matrix row 2), not fabricated.
- **SMTP** — Supabase built-in email on both `dev` and `prod` (owner decision 2026-10-22, replacing the E2 Mailtrap/Brevo/Resend plan). Tradeoff: no API-observable inbox in dev — Story 1.5's integration assertion "exactly 1 confirmation email to the address, correct host/path link" will need rework or a sandbox inbox added before 1.5; free-tier quota is a few emails/hour, fine for dev. Planning docs (epics E2 note) now diverge from this story decision — flag for owner sync.
- **Prod domain** — deferred: keep the `<prod-domain>` placeholder; the Vercel default project-scoped URL serves as the production origin; redirects + origins are updated before demo.
- **Naming** — GCP project `rag-project3`, Artifact Registry `rag-images`, bucket `rag-corpus-store`, Qdrant cluster `rag-dev-cluster`, Vercel project `can-cu`, secrets `eval-key` / `model-api-keys` / `supabase-service-role`.
- **Production-scope deferral (owner decision 2026-10-22)** — production deployment belongs to the demo phase, not the dev phase. Deferred with a reminder register (`runbook.md` §7): Supabase `prod`, prod-domain redirects, the Vercel project, and all GCP resources incl. Secret Manager (supersedes the earlier plan to install gcloud/vercel now). Dev-phase scope = dev Supabase (done) + the Qdrant cluster (dev search index for Epic 2/3) + runbook/checklist/T-0 evidence. Reminders: prod Supabase + GCP + Secret Manager → Story 1.2 first prod deploy / pre-demo; Vercel + prod domain → first web deploy / pre-demo.

</frozen-after-approval>

## Code Map

- `_bmad-output/planning-artifacts/epics.md:392-426` — story ACs; one checklist row per clause. `:115` — NFR-7 (warm ping only).
- `_bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md` — AD-9 (naming, `live__` guard), AD-11 (service/job, invoker role), AD-12 (private bucket, secret placement).
- `_bmad-output/implementation-artifacts/epic-1-context.md` — epic constraints (loaded via frontmatter context).
- `.gitignore` — secrets policy; add `*.key`/`*.pem` entries before such files exist.
- Repo root — no `api/`/`web/` yet; story adds no code, only artifacts under `_bmad-output/implementation-artifacts/story-1-1/`.
- `reports/` — advisor progress reports, not the T-0 location.

## Tasks & Acceptance

**Execution:**
- [x] `_bmad-output/implementation-artifacts/story-1-1/runbook.md` -- ordered per-platform steps with exact console/CLI commands and the settings each AC fixes, marking deferred Open-Question decisions -- the operator and later stories (1.2 CI, demo prep) read this
- [x] `_bmad-output/implementation-artifacts/story-1-1/checklist.md` -- one row per AC clause: status PASS/FAIL + evidence cell + timestamp -- the AC's required evidence vehicle
- [x] Walk the runbook with the operator -- platform by platform; operator runs console/CLI steps (via `!` in-session where a CLI exists) and pastes outputs; record each item PASS/FAIL with real output -- evidence must exist, never invented
- [x] `_bmad-output/implementation-artifacts/story-1-1/t0-evidence.md` -- the timestamped T-0 evidence report from the completed checklist -- the story's final AC deliverable

**Acceptance Criteria:**
- Given a Supabase account, when the operator creates the projects, then two separate projects `dev` and `prod` exist (dev usable now, prod standing by) with the Auth/SMTP/redirect settings from Boundaries, and the redirect wildcards honor `/auth/login**` and `/auth/reset-password**`
- Given a Qdrant Cloud account, when the operator creates the free cluster, then the cluster exists and the `{version}__{layout}__{tokenizer}` naming with `dev__`/`test__` prefixes is documented in the runbook
- Given a Vercel account, when the operator links the project to the GitHub repo, then the origin list per Boundaries is recorded and public env `NEXT_PUBLIC_SUPABASE_URL` + `NEXT_PUBLIC_SUPABASE_ANON_KEY` are declared with no service-role material
- Given a Google account with billing, when the operator creates `asia-southeast1` resources, then exist: Artifact Registry repo, Cloud Run service `api` + Job `ingest` on the placeholder image, API service account with only `roles/run.invoker`, and scheduler cron `*/5 * * * *` → `GET /healthz` with that SA's OIDC token
- Given the projects exist, when the operator configures Storage + Secret Manager, then the bucket is private (signed URLs only) and each environment's Secret Manager holds `X-Eval-Key`, model API keys, and its own Supabase service-role key — no secret in Vercel or the repo
- Given all ACs above are done, when the operator walks the checklist, then every item has checkable evidence (one PASS/FAIL line + console output) and the timestamped report is saved as T-0 evidence

## Implementation Notes

- 2026-10-22, implementation walk (session 1): Supabase `dev` provisioned and verified — ref `hodpucawnuodqmcgjkta`, region `ap-southeast-1`, `ACTIVE_HEALTHY`. Auth settings pushed via `supabase config push` (template at `story-1-1/supabase-config/supabase/config.toml`): signup on, email confirmation on, min password 8, `max_frequency = "1m0s"`, redirect wildcard `http://localhost:3000/**` (login/reset-password paths verified with 303; disallowed host falls back to site_url). Private bucket `rag-corpus-store` created (`public:false`). Checklist: 22 PASS / 23 FAIL (deferred) with real output; T-0 report written.
- Blocked on operator preconditions: Supabase `prod` (free plan 2-active-project limit; org has `Project-2` active — owner decision needed), Vercel (CLI 65.0.0 installed, cached token expired, `vercel login` interactive), Qdrant (no account/API key), GCP (gcloud absent, no credentials/billing — dev-phase billing posture: record FAIL, don't fabricate).
- Surprises corrected: first config push changed MFA TOTP + email OTP length from hosted defaults (restored and re-pushed); storage-vector (Pro feature) rejected with HTTP 402 (disabled locally). Built-in email quota exhausted during walk (HTTP 429) — behavioural 60s resend test deferred to quota reset.
- Secrets: dev URL/anon/service-role/DB password in gitignored `.env.story-1-1.local`; move to operator password manager + Secret Manager when GCP exists.
- 2026-10-22, Qdrant walk (session 2): operator created the free cluster in Qdrant Cloud (region `australia-southeast1`, Sydney; the runbook's Singapore preference was overridden by the operator). Verified with REST: no api-key -> HTTP 403; with api-key -> `/collections` HTTP 200, `/cluster` `status: enabled`, consensus working. URL + API key in the gitignored secrets file (check-ignore verified). QD-01/QD-05 -> PASS (checklist now 24 PASS / 21 FAIL). Observed: Qdrant Cloud sample collection `star_charts` present on the cluster — flagged for owner deletion before Epic 2.
- 2026-10-22, owner decision (recorded in frozen Decisions): production = demo phase. Supabase `prod`, Vercel, GCP/Secret Manager and prod-domain rows stay FAIL (deferred) with reminder triggers in `runbook.md` §7 (Story 1.2 first prod deploy / pre-demo). Dev-phase scope is complete.
- 2026-10-22, warm ping (session 3): the GCP scheduler being deferred, the dev-phase pause mitigation is a local Windows Task Scheduler task `RAG-Warm-Ping` running `story-1-1/wake/warm_ping.py` every 5 min (Supabase `/auth/v1/health` + Qdrant `/collections`, log gitignored). First run 16:16 ICT: `OK supabase_dev_url=200 qdrant_url=200`. Checklist NP-02 PASS → 25 PASS / 21 FAIL.

## Spec Change Log

## Review Triage Log

Pass 1 (2026-10-22) — blind-hunter (BH), verification-gap (VG), edge-case-hunter (EC):

- BH-1 runbook.md:8/§3/§6 still record Qdrant as FAIL (deferred) while QD-01..05 PASS — medium — verified: header Result line, §3 heading+text, §6 item 4 contradict checklist/t0-evidence; operator could duplicate the cluster → patch.
- BH-2 checklist.md:4 / t0-evidence.md:3 timestamp window excludes the 15:43–15:47 Qdrant session — low — verified → patch.
- BH-3 epics.md:404/535/563 still name Mailtrap/Brevo/Resend vs the built-in-email owner decision — medium — verified; syncing planning docs needs owner approval → defer.
- BH-4 frozen ACs + Verification not reconciled with the deferral decision; Change Log empty — low — verified; fix would edit the spec (and frozen block) → reject per rules (Triage/Change Log populate by workflow).
- BH-5 status divergence: spec `in-review` / checklist "DEV-SCOPE DONE" / sprint-status `in-progress` — low — verified → patch (sprint sync + wording).
- BH-6 dev resources left without the NFR-7 warm-ping pause mitigation — medium — verified: scheduler deferred; Supabase/Qdrant Free pause after ~1 week idle; manual wake commands + register row mitigate → patch.
- BH-7 secret placement model inconsistent (AC "per-environment Secret Manager" vs runbook §5 one GCP project with dev-/prod- prefixes) — low — verified; GCP deferred, owner settles topology → defer.
- BH-8 runbook variable names don't match the secrets file (§2.5 `$SERVICE_ROLE_KEY`, §2.3 `$ANON`, §5 shared `$VALUE`) — medium — verified: following literally fails → patch.
- BH-9 "no prod DB password was generated" — false — the local secrets file contains a non-empty `SUPABASE_PROD_DB_PASSWORD` (pre-generated before the failed create); the runbook statement is accurate.
- BH-10 stray `F:/RAG/supabase/.temp/linked-project.json` (14:59) unignored, and t0-evidence §3.6 git-status omits it — medium — verified on disk → patch (delete stray dir, correct evidence).
- BH-11 config.toml ships unannotated defaults (totp enroll/verify, otp_length 8, analytics, 0.0.0.0/0) and `sql_paths=["./seed.sql"]` with no seed.sql — low — verified: next prod push would re-apply them → patch (annotate, add empty seed.sql).
- BH-12 EV-03 accepts "runbook section reference" while §0.2 requires console output — low — verified → patch (reword EV-03; mark doc-only rows).
- BH-13 no AC-level rollup; partial PASSes (SB-10 config-only, ST-03 inferred, QD-01 name in prose) uncaveated — low — verified → patch (rollup + caveats).
- BH-14 I/O matrix lacks the scenarios the walk actually hit (quota 429, plan limit, config drift, expired token) and a teardown row — low — verified; matrix is in the frozen block → reject.
- BH-15 Code Map note "add `*.key`/`*.pem`" stale (`.gitignore:20-21` already has them) and `signing_keys.json` referenced but unignored — low — verified: spec-note part → reject; gitignore gap → patch.
- BH-16 sprint-status format issues (MM-DD-YYYY, absolute `story_location`, truncated keys) — low — verified pre-existing generated file, not caused by this story → defer.
- BH-17 epic-1-context.md stale ("turns an empty repository"; omits the two owner decisions) — low — verified → patch.
- BH-18 runbook §5 "no extra IAM role" for secret injection unsupported (Cloud Run `--set-secrets` needs `roles/secretmanager.secretAccessor` on the runtime SA) — low — verified → patch (correct note).
- BH-19 §5 scheduler OIDC token vs `--allow-unauthenticated` contradiction, no OIDC checklist row — low — verified → patch (clarify: enforcement decided in 1.2).
- BH-20 §0.4 "delete the local secrets file when the story is accepted" — stories 1.2/1.5 need these dev secrets locally — low — verified → patch (keep for dev; backup to password manager; delete only after Secret Manager exists).
- VG-1 SB-10 PASS rests on config readback only; behavioral resend test deferred and untracked — medium — pre-verified gap finding; disposition patch: run the two-request sequence after quota reset and paste the 429 evidence, else add §7 row "before Story 1.5".
- VG-2 runbook Qdrant stale — grouped with BH-1.
- VG-3 spec Verification requires `supabase projects list` to show both projects while EV-04 is FAIL(deferred) — low — verified; fix = spec edit → reject.
- VG-4 timestamp inconsistency — grouped with BH-2.
- VG-5 epic-1-context SMTP line + owner-sync list omits it — grouped with BH-3/BH-17.
- EC-1 runbook Qdrant stale — grouped with BH-1.
- EC-2 dev-resource pause risk — grouped with BH-6.
- EC-3 Qdrant API key absent from the Secret Manager register/§5 — low — verified: AC-scoped list excludes it; add §7 register row → patch.
- EC-4 sprint-status `in-progress` vs spec `in-review` — grouped with BH-5.
- EC-5 epic-context SMTP — grouped with BH-3.
- EC-6 collection-naming grammar conflict: epics.md:408 requires `dev__`/`test__` prefix for non-live; AD-9 examples (`v1__fixed__word`) are bare — low — verified pre-existing planning-doc conflict → defer.
- EC-7 matrix row 3 promises an alternate naming scheme but runbook §5 hardcodes `rag-project3` — low — verified → patch (define alternates).
- EC-8 runbook §4 sets both public env vars for all Vercel targets with no prod/dev value mapping — low — verified → patch (production→prod values; preview/development→dev).
- EC-9 timestamps — grouped with BH-2.
- EC-10..14 spec "claim" findings (approach/AC1/AC3/AC4/AC5 vs deferred rows) — false — every artifact states the owner deferral prominently (checklist.md:6-7, spec Decisions); a reader of the artifact set is not misled.

## Verification

**Manual checks (no build/test applies to provisioning):**
- Every PASS row in `checklist.md` has pasted console output; no PASS with an empty evidence cell
- `supabase projects list` output shows `dev`; `prod` is deferred per the Decisions block (production = demo phase, re-run per `runbook.md` §7)
- `_bmad-output/implementation-artifacts/story-1-1/t0-evidence.md` exists with a timestamp
