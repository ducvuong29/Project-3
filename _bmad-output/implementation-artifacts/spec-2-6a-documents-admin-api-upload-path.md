---
title: 'Story 2.6a: Documents Admin API: Upload Path'
type: 'feature'
created: '2026-10-27'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '05449b1d532a99f8499d004cf608191cd426ef3e'
context: ['{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md']
story_key: '2-6a-documents-admin-api-upload-path'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Only the Operator CLI (`scripts/seed_corpus.py`) can add documents, so the live corpus is frozen at the 49 seeded PDFs. No signed upload URL, upload validation, duplicate/replacement checks, HTTP-created ingest jobs, or Cloud Run trigger exists — an admin cannot upload a new law, and every corpus change is a manual operation.

**Approach:** Three `require_admin` endpoints under `/v1/documents` — upload-url (2-hour signed URL for `documents/{doc_id}.pdf` with file_name/file_size/content_hash pinned in a new `upload_urls` row), POST (validate metadata with stable 422 codes, re-hash the stored object, deduplicate by content hash, create `documents(status=processing)` + `ingest_jobs(state=queued)` rows, trigger the ingest job best-effort, return 202 `{job_id}`), and check (existing document for a `law_id`) — plus a `StorageQuota` probe (507 `storage_full`) and `scripts/run_pending_ingest.py` to drain queued rows when a trigger fails.

## Boundaries & Constraints

**Always:**
- Uploads live only at `documents/{doc_id}.pdf` in `STORAGE_BUCKET` (default `rag-corpus-store`) — the fetch stage (`api/rag/ingest/stages.py:89,186`), 2.3b cleanup and 2.2b's orphan purge only know that key (epics 2.6a amended to pin this key, owner-approved 2026-10-27; the deferred-work spec-2-2b entry is resolved).
- `upload_urls` is the server record of every issued URL: new `doc_id` uuid, pinned file_name/file_size/content_hash (SHA-256 hex, lowercase), `expires_at = issued_at + 2 h`, `created_by`. Single-use: the first POST that finds the object sets `consumed_at` (success, duplicate, 409 or hash mismatch all consume; `upload_missing` does not).
- POST validation order: metadata (first missing field → 422 `missing_field`; the five pinned codes) → object presence (422 `upload_missing`; expired URL counts as missing; consumed → 422 `upload_url_consumed`) → SHA-256 recompute (mismatch → 422 `content_hash_mismatch`, object deleted) → duplicate content (200 with the existing document, object deleted, no rows) → law_id live check (409 `document_exists` unless `replaces_doc_id` names a live same-law_id document; a wrong target → 409 `invalid_replacement`) → succeeds target must be ready with a different law_id (else 422 `succeeds_law_not_found`).
- Metadata rules: mandatory law_id, title_vi, domain, doc_type, issued_date, effective_date; expiry strictly after effective (422 `expiry_before_effective` — an eff==exp one-day document is refused by upload even though seed/DB allow it); `replaced_by` without expiry → 422 `replaced_by_requires_expiry`; `succeeds_law_id` without the old expiry → 422 `succeeds_law_requires_expiry`; `effective_status` in the body → 422 `effective_status_not_allowed`; doc_type outside {luat, nghi_dinh, thong_tu, other} → 422 `invalid_doc_type`. Upload-url refuses non-PDF (422 `invalid_file_type`) and file_size > 52,428,800 (422 `file_too_large`, message states the 50 MB limit; exactly 52,428,800 accepted).
- Success writes: `documents(status='processing', uploaded_by = JWT email, uploaded_at = now())` + `ingest_jobs(state='queued', test_questions ≤ 2 items of {question, expected_article}, replaces_doc_id, succeeds_law_id + succeeds_expiry_date)`; response 202 `{job_id}`.
- `StorageQuota` is probed at upload-url and POST; full → 507 `storage_full` "Kho văn bản đã đầy. Hãy xóa bớt văn bản trước khi tải lên." with zero rows written; probe errors fail open (upload proceeds).
- The trigger is best-effort: failure leaves the job queued, POST still returns 202; `scripts/run_pending_ingest.py` triggers each queued row once and exits 0.
- Every error uses the ApiErrorResponse envelope `{code, message_vi, retryable}`; all Vietnamese strings live in `api/rag/messages_vi.py`; new `ApiErrorCode` values are additive — `SCHEMA_VERSION` stays 1.
- Caller matrix: anonymous → 401, user → 403 (pinned messages), editor and admin succeed identically.

**Never:** store a 'failed' status (`documents.status` stays processing/ready/replaced); create documents rows at upload-url time; run ingest inline (no BackgroundTasks/Cloud Tasks); store uploads outside `documents/{doc_id}.pdf`; import supabase/storage3/qdrant_client outside `api/adapters/`; validate domain membership (epics pin none); bump `SCHEMA_VERSION`; write Vietnamese strings inline; rate limiting (owner decision reconfirmed 2026-10-27 — the epics 2.6a rate-limit AC was removed; compass/addendum/spine stand as-is, no 429, no limiter code).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Valid upload | doc_id + metadata, object stored | 202 `{job_id}`; processing + queued rows; URL consumed | N/A |
| Missing field | POST without `effective_date` | No writes | 422 `missing_field` naming the first missing field |
| Bad metadata combos | expiry ≤ effective; replaced_by w/o expiry; succeeds w/o expiry; effective_status present; doc_type='quyet_dinh' | No writes | The five pinned 422 codes |
| Non-PDF / oversize declared at upload-url | `.docx` name; file_size 52,428,801 | No `upload_urls` row | 422 `invalid_file_type` / `file_too_large` (message states the 50 MB limit); 52,428,800 accepted |
| Quota full | Probe reports full | 507, zero rows (both endpoints) | 507 `storage_full`, pinned message |
| Missing / expired / consumed object | POST on unknown doc_id | No writes | 422 `upload_missing` / `upload_url_consumed` |
| Hash mismatch | Stored bytes ≠ pinned hash | Object deleted, URL consumed | 422 `content_hash_mismatch` |
| Duplicate content | content_hash matches a live document | 200 existing `{doc_id, title_vi, status}`; object deleted; no rows | N/A |
| Existing law_id, no replaces | Live doc with same law_id | Object deleted | 409 `document_exists` with existing in body |
| Bad replaces_doc_id | Different law_id or not live | Object deleted | 409 `invalid_replacement` |
| Invalid succeeds target | Not ready or same law_id | No writes | 422 `succeeds_law_not_found` |
| Trigger fails | Run API errors | 202 anyway; job stays queued; drain script recovers | N/A |
| Caller matrix | anonymous / user / editor / admin | 401 / 403 / equal success | Pinned messages |

</frozen-after-approval>

## Code Map

- `api/db/migrations/0009_upload_urls.sql` -- NEW: `upload_urls` (doc_id uuid PK, file_name text NOT NULL, file_size bigint NOT NULL, content_hash text NOT NULL, expires_at timestamptz NOT NULL, created_by text NOT NULL, consumed_at timestamptz, created_at timestamptz NOT NULL DEFAULT now()); `ALTER TABLE documents ADD COLUMN file_name text NULL, ADD COLUMN file_size bigint NULL` (seeded rows keep NULL); RLS deny-by-default per `api/db/migrations/README.md:11-12`.
- `api/rag/messages_vi.py` -- NEW string catalog (spine :271); `api/app/errors.py` keeps the envelope/lookup but imports strings from here; add every new code's `message_vi`.
- `api/rag/contracts.py` -- NEW models (DocType, UploadUrlRequest/Response, TestQuestion, DocumentCreateRequest/Response, ExistingDocument, LawCheckResponse) + extend `ApiErrorCode` (:162) with the new codes; `SCHEMA_VERSION` (:57) unchanged.
- `api/rag/ports.py` -- extend `ObjectStore` (:265) with `signed_upload_url(path, *, expires_seconds) -> str`; NEW `StorageQuota` Protocol + `StorageQuotaUnavailable` (near :86).
- `api/adapters/object_store/{supabase,fake}.py` -- implement `signed_upload_url` via storage3 `create_signed_upload_url` (`storage3/_sync/file_api.py:98`; options carry only `upsert` — no per-request TTL).
- `api/adapters/storage_quota/{__init__,supabase,fake}.py` -- NEW: Supabase adapter probes platform usage over httpx (`SUPABASE_ACCESS_TOKEN`); probe errors raise `StorageQuotaUnavailable` (caller fails open).
- `api/config/settings.py` -- extend the frozen Settings (:19-26): service_role_key, database_url, storage_bucket (default rag-corpus-store), supabase_access_token, gcp_project, gcp_location (default asia-southeast1), ingest_job_name (default ingest).
- `api/rag/upload.py` -- NEW service: issue_upload_url / create_document / check_law_id as pure functions over injected deps (db, ObjectStore, StorageQuota, clock). Reuse `NfcStr`/`NonBlankStr` conventions (`contracts.py:80-85`), `MAX_FILE_BYTES` (`ingest/parse.py:50`) and the sha256-hex-lowercase semantics of `stages.py:195-202`.
- `api/app/routes/documents.py` + `api/app/deps/services.py` -- NEW: `APIRouter(prefix="/v1")` with router-level `Depends(require_admin)` (`deps/auth.py:106`); services dep builds the service-role psycopg connection + adapters from settings; mount in `app/main.py:37`.
- `api/rag/ingest/trigger.py` -- NEW: `trigger_ingest()` — google-auth ADC (`google.auth.default()`) + httpx POST to the Cloud Run Jobs run API with **no overrides** (`run.invoker` forbids them, `reviews/review-tech-reality.md:31-34`; the worker's SKIP LOCKED claim makes them unnecessary); returns a success bool, caller ignores failure.
- `api/rag/ingest/stages.py` -- ready commit writes exactly one `doc_events(event_type='upload', actor=uploaded_by)` inside the same guarded commit as the status flip (AD-13, spine :276) — every worker-ready document gets one, seed included (Operator is its uploader).
- `scripts/run_pending_ingest.py` -- NEW operator CLI: select `state='queued'` rows, trigger each once, exit 0.
- `scripts/export_openapi.py` -- also mount `app.routes.documents.router` (:30) so the contract carries the admin paths; regen `api/openapi.json`; `npm run gen:types` regen `web/lib/api-types.ts` (additive — `check_contract.py` passes without a version bump).
- `api/pyproject.toml` -- add `google-auth` + `httpx` to dependencies (httpx is currently dev-only); update the root `uv.lock`.
- `.github/workflows/ci.yml` -- deploy-api (main-only, secret-gated): runtime env for the api service (DATABASE_URL, Supabase service key, storage bucket, GCP project/location/job name, SUPABASE_ACCESS_TOKEN) and a service account holding `roles/run.invoker` on the ingest job (`story-1-1/runbook.md:333-399`).
- Tests to update: `api/tests/test_migrations.py` (ALL_MIGRATIONS 8→9, "applied 8 migration(s)"→9), `api/tests/fixtures/corpus_schema_columns.json` + `test_corpus_schema.py` (add file_name/file_size); NEW `api/tests/test_upload.py` (validation/hash/duplicate/quota over fakes), `api/tests/test_documents_routes.py` (probe-app 4-caller matrix, `api/testing/probe.py:12-25`), `api/tests/test_trigger.py` (fake ADC/httpx), `tests/test_run_pending_ingest.py` (root suite); `api/tests/test_ready_stage.py` (upload event assertion); `api/integration_tests/test_caller_matrix_dev.py` — extend the matrix to upload-url + check (POST stays offline-only: dev DB mutation).

## Tasks & Acceptance

**Execution:**
- [x] `api/db/migrations/0009_upload_urls.sql` -- NEW -- upload_urls + documents file columns.
- [x] `api/rag/messages_vi.py` + `api/app/errors.py` -- NEW catalog; rewire string lookups.
- [x] `api/rag/contracts.py` -- NEW upload/document models + `ApiErrorCode` values.
- [x] `api/rag/ports.py` -- `ObjectStore.signed_upload_url` + `StorageQuota`.
- [x] `api/adapters/object_store/{supabase,fake}.py` + `api/adapters/storage_quota/*` -- adapters + fakes for both.
- [x] `api/config/settings.py` -- new env fields.
- [x] `api/rag/upload.py` -- upload service (validate, hash, dedupe, rows, consume).
- [x] `api/app/routes/documents.py` + `api/app/deps/services.py` + `api/app/main.py` -- routes, wiring, mount.
- [x] `api/rag/ingest/trigger.py` -- Cloud Run Jobs trigger (ADC, best-effort).
- [x] `api/rag/ingest/stages.py` -- upload doc_event in the ready commit.
- [x] `scripts/run_pending_ingest.py` -- drain queued rows, exit 0.
- [x] `api/pyproject.toml` + `uv.lock` -- google-auth, httpx.
- [x] `scripts/export_openapi.py` + `api/openapi.json` + `web/lib/api-types.ts` -- mount documents router; regen both.
- [x] `.github/workflows/ci.yml` -- deploy-api runtime env + SA (main-only).
- [x] `api/tests/*`, `tests/test_run_pending_ingest.py`, integration matrix -- all new/updated tests above.

**Acceptance Criteria:**
- Given the four callers, when any of the three endpoints is called, then anonymous → 401 "Chưa đăng nhập. Đăng nhập để tiếp tục.", user → 403 "Bạn không có quyền thực hiện việc này.", editor and admin succeed identically.
- Given an issued upload URL, when inspected, then it targets `documents/{doc_id}.pdf` in the private bucket, expires 2 h from issuance, and its row pins file_name/file_size/content_hash; a declared non-PDF or size over 52,428,800 → 422 with the 50 MB message; exactly 52,428,800 accepted.
- Given a full quota, when upload-url or POST runs, then 507 `storage_full` with the pinned message and zero documents/ingest_jobs rows.
- Given a POST, when metadata violates a rule, then the exact pinned 422 code and no writes (`missing_field` names the first missing field).
- Given a stored object whose bytes differ from the pinned hash, when POST runs, then 422 `content_hash_mismatch` and the object is deleted; given a hash matching a live document, then 200 with the existing document, object deleted, no new rows.
- Given a live document with the same law_id, when check is called, then 200 existing `{doc_id, title_vi, status}`; POST without `replaces_doc_id` → 409 `document_exists` (existing in body, object deleted); a replaces target with a different law_id or not live → 409 `invalid_replacement`.
- Given `succeeds_law_id` pointing at a ready document with a different law_id plus the old expiry, when the job reaches ready, then one transaction sets `old.replaced_by = new.law_id` and `old.expiry_date` and marks new ready (2.3b commit); an invalid target → 422 `succeeds_law_not_found`.
- Given valid metadata and a matching object, when POST runs, then 202 `{job_id}`, `documents(status='processing', uploaded_by = JWT email, uploaded_at set)` and `ingest_jobs(state='queued', test_questions ≤ 2)`; a trigger failure still returns 202 with the job queued, and `run_pending_ingest.py` triggers the row exactly once and exits 0.
- Given the contract, when models are added, then they live in `api/rag/contracts.py`, `openapi.json` and `api-types.ts` are regenerated, CI fails on drift, and `SCHEMA_VERSION` stays 1.
- Given a document during processing, when `doc_events` is read, then no 'upload' row yet; after ready exactly one 'upload' row with actor/time and `uploaded_at` unchanged.

## Implementation Notes

- 2026-10-27, implementation round 1 (implementer agent, fresh context, route dispatch): all 15 tasks landed. Notable: (a) `api/rag/ingest/stages.py` needed **no change** — the ready commit already writes the `upload` doc_event with actor = `uploaded_by` (2.3b code, `stages.py:1063-1193`), so the Code Map's "NEW" framing was stale at planning time; the existing `test_ready_stage.py` assertions pin exactly-one + `uploaded_at` unchanged. (b) `scripts/export_openapi.py` needed no edit: it builds via `create_app`, which now mounts the documents router (a second mount would duplicate paths). (c) Extra additive `ApiErrorCode` values beyond the spec's list (`invalid_date`, `invalid_file_size`, `invalid_content_hash`, `invalid_succeeds_pair`) cover format-level 422s the spec did not enumerate — same envelope, no `SCHEMA_VERSION` bump. (d) The session fixed a deploy-order defect in `ci.yml` after diff review: the `run.invoker` grant originally ran before the ingest job deploy (first-ever prod deploy would 404), and the service deploy referenced the `api-runner` SA before it was created — now: ensure-SA → deploy service → deploy job → grant. (e) `Caller.email` added to the auth dependency (`uploaded_by` = JWT email, falls back to `sub`). Verification: api suite 833 passed / 300 skipped without DB and **1130 passed / 3 skipped** against a local pgvector Postgres after `migrate.py` applied 0009; root suite 121 passed (incl. workflow guards); `export_openapi.py --check`, `uv lock --check` and `npm run gen:types` all clean (no drift); `check_contract.py` reports no breaking changes (version 1 → 1). Integration dev matrix (28 tests) needs dev secrets — runs in CI.
- 2026-10-27, post-implementation verification (orchestrator): re-ran the offline api suite (833/300), the DB-backed suite on a restarted pgvector container after applying 0009 to its existing schema (1130/3), the root suite (121) and the workflow/layout guards (42) after the `ci.yml` reorder; regenerated TS types with zero drift. All matrix rows have a covering test that ran and passed (offline fakes); the dev-matrix integration test is CI-gated by design.
- 2026-10-27, review pass 1 patch round (implementer, re-engaged): 13 findings patched — per-outcome atomic single-use claims (hash mismatch/duplicate/409s claim first; the pre-INSERT claim guards the double-insert race; a lost claim returns `upload_url_consumed` without deleting the shared object; a follow-up fix moved the claim off the invalid-succeeds path because the frozen spec pins "No writes" there), downloaded-bytes-vs-declaration checks (`file_too_large` / new `file_size_mismatch`), early 422s mirroring the ready-stage causes (`conflicting_intent`, succeeds expiry before effective), trigger warnings on every False path, drain strip-then-default + triggered/failed counts, quota fail-open logged at WARNING, ci.yml secretAccessor grants for the four secrets + grant-guard alignment, workflow/config/`.env.example` test coverage, the catalog-completeness test, and DATABASE_URL-gated real-schema tests (`create_document` read-back, `check_law_id` ready-first tie-break, drain `_queued`). Verification: api suite 848 passed / 303 skipped without DB and **1148 passed / 3 skipped** with pgvector (one earlier full-run failure in `test_worker_claim.py` proved a pre-existing timing flake — the test passes in isolation, alongside the new DB tests, and in a clean full re-run; it is untouched by this diff); root suite 125 passed; `export_openapi.py --check`, `uv lock --check` and `gen:types` all clean.

## Spec Change Log

## Review Triage Log

Pass 1 (2026-10-27) — layers: blind-hunter (BH, 15 findings), edge-case-hunter (E, 9), verification-gap (VG, 4 gaps pre-verified + 1 other):

- BH-1/VG-O1 — the api service now runs as `api-runner` with `--set-secrets`, but no grant gives that SA `roles/secretmanager.secretAccessor` on the four secrets; the runbook itself records the requirement (`story-1-1/runbook.md:377-378`) — medium, verified: the pre-existing deploy used the default compute SA, so this regression is introduced here; the first production deploy with secrets present fails to start the revision. → patch (grant secretAccessor on the four secrets in ci.yml).
- BH-2 — `--set-secrets` references `prod-supabase-access-token` which no workflow step or runbook §5 creates — low, verified: the pre-existing prod secrets follow the same out-of-band pattern, but the runbook's demo-phase secret list is now stale. → defer (runbook §5 demo-phase update).
- BH-3 — `DEPLOY_ACTION_STEPS` in `tests/test_ci_workflow.py:170` omits the two new deploy-api steps, so their SKIP guards are never checked — low, verified: the guard test passes while the new steps exist. → patch (register the steps; assert service ENV_VARS/secrets/SA after the ci.yml patch).
- BH-4 — `.env.example:12` still documents `DATABASE_URL` as scripts-only and lacks the six new env vars; `test_config.py` has no load_settings cases for them — low, verified. → patch (update `.env.example`, add test_config cases).
- BH-5/E-2 — `create_document` never compares the downloaded bytes with the pinned `file_size` or `MAX_FILE_BYTES`, so a client can declare 1 byte, upload a 100 MB object (full in-memory download), and persist the false `file_size`; the worker's gate rejects it only later as a doomed job — medium, verified: `upload.py:321-329` recomputes only the SHA-256. → patch (after download: `len(data) > MAX_FILE_BYTES` → `file_too_large`; `len(data) != file_size` → new `file_size_mismatch`; both consume + delete; move the quota probe ahead of the download).
- BH-6/E-1 — single-use consumption is not atomic: `_upload_record` is a plain SELECT and `_consume` ignores its rowcount, so two concurrent POSTs for one doc_id both pass and the loser dies on a PK violation as a non-envelope 500 — medium, verified: the migration comment overstates the guarantee. → patch (claim atomically right after the object download — `UPDATE ... WHERE consumed_at IS NULL RETURNING`, rowcount 0 → `upload_url_consumed`; map the documents INSERT `UniqueViolation` to the existing duplicate 200).
- BH-7/E-8 — "Every error uses the ApiErrorResponse envelope" is contradicted by FastAPI validation errors keeping `{detail}` and raw psycopg errors returning plain 500 — false: the envelope bullet governs errors the upload path raises (the ACs pin only those codes); FastAPI's own `{detail}` shape is a pre-existing contract pinned by `test_stream_contract.py`'s `HTTPValidationError` component, and converting it globally would break the `/v1/ask` contract; the demonstrated raw-500 path is closed by the BH-6 patch (the race was the reachable trigger).
- BH-8 — the openapi for the three documents paths declares no 401/403/409/507 responses and no `ApiError` component, so the generated client cannot type errors or the 409 `existing` payload — medium, verified: only the 200/202/422 entries exist in `api/openapi.json`. → defer (declare the error responses when Story 2.7 builds the consuming admin UI; the 2.6a ACs require only the models + regen, which landed).
- BH-9 — POST accepts `replaces_doc_id` + `succeeds_law_id` together and `succeeds_expiry_date < effective_date`, both of which `run_ready` rejects (`stages.py:1224-1241`, causes `conflicting_intent`/`expiry_before_effective`), so the 202 returns and the job fails only after parse/chunk — medium, verified. → patch (422 at POST: `conflicting_intent` for the combination, `expiry_before_effective` for the succeeds-expiry-before-effective case; no writes).
- BH-10 — `trigger_ingest` returns False silently on missing project/job config, missing token, and non-2xx statuses, so a misconfigured deploy yields 202 with a permanently queued row and no log line — low, verified: only the exception path logs. → patch (log a warning on each False path, including the response status).
- BH-11/E-7 — the drain prints "triggered N queued job(s)" and exits 0 even when every trigger returned False, so an operator cannot distinguish a real drain from a no-op — low, verified: `run_pending_ingest.py:74-83` ignores the boolean and the try/except is dead for the real trigger. → patch (report per-job failures to stderr and attempted/failed counts; keep exit 0).
- BH-12 — the 507 guarantee rests on an unverified Management API shape and a fail-open probe that logs at INFO only, so a shape change or missing token silently disables the gate — medium, verified as written: fail-open is the spec's own Design Note, and the INFO log exists, but a live check of the endpoint shape is still owed. → patch (log the fail-open at WARNING) + defer (verify the Management API usage shape against the real dev project before the demo 507 test).
- BH-13 — `SUPABASE_ACCESS_TOKEN` is a personal access token with account-level power injected into the public API runtime — low, verified as a fact: the runtime already holds `SUPABASE_SERVICE_ROLE_KEY` (full DB access), so the PAT adds no new threat class; the scope/rotation documentation belongs to the BH-2 runbook defer. → reject-low (fix is docs + process, covered by the defer).
- BH-14 — `upload_urls` has no retention path, CHECK constraints, or `expires_at` index, and `sync_check --purge-orphans` never sweeps it — low for the CHECKs (API validation already covers them; adding DB guards is beyond a direct correction) and real for retention. → reject-low (CHECKs) + defer (retention: purge consumed/expired `upload_urls` rows, owned by 2.6b's purge work or a periodic job).
- BH-15 — no test asserts every `ApiErrorCode` has a `MESSAGES_VI` entry or that placeholders are supplied, so a missing entry turns the intended envelope into a KeyError 500 — low, verified: `message()` uses `.format(**fields)`. → patch (parametrized completeness + placeholder test).
- E-3 — two concurrent POSTs with different doc_ids and the same new law_id both queue; the loser fails at ready on the ready-only unique index — low, verified as a race: the admin UI (2.7) calls check first, the loser fails loudly with cleanup, and an advisory lock is more complexity than the demonstrated need. → reject-low.
- E-4 — two different upload URLs holding identical bytes POSTed concurrently race the `documents_live_content_hash_key` and the loser gets a 500 instead of the 200 duplicate — medium, verified: same root cause as BH-6 (non-atomic dedupe, unmapped conflict). → grouped with BH-6 (map `UniqueViolation` on the documents INSERT to the duplicate 200).
- E-5 — the run.invoker grant step's SKIP guard (GCP_SA_KEY/PROD_DATABASE_URL/PROD_CORS_ORIGINS) differs from the job-deploy guard (PROD_SUPABASE_URL), so a partial secret set skips the job deploy and then 404s the grant — low, verified: `ci.yml` guards diverge. → patch (align the grant step's guard with the job deploy's).
- E-6 — whitespace-only `GCP_LOCATION`/`INGEST_JOB_NAME` strip to empty and make every drain trigger fail silently with exit 0 — low, verified: `(source.get(...) or DEFAULT).strip()` never re-applies the default. → patch (strip then default; test).
- E-9 — `uploaded_by` falls back to the token `sub` when no email claim exists — false: the fallback only fires for email-less tokens, attribution still works via the subject, and this product's admin auth always carries email; the degradation is correct, not a defect.
- VG-1 — the POST write path is never executed against a real schema: `FakeConn` scripts canned rows and the dev integration matrix deliberately excludes POST, so a typo in the 17-column INSERT breaks every upload while CI stays green — verified pre-filed (gap). → patch (DATABASE_URL-gated test calling `create_document` against the migrated schema and reading the rows back, `test_seed_corpus.py:237-260` pattern).
- VG-2 — the production values enabling the trigger are asserted nowhere: no workflow assertions for the service `ENV_VARS`, `--service-account`, secret list or grant step, and no `load_settings` case maps `GCP_PROJECT`/`INGEST_JOB_NAME` — verified pre-filed (gap); deleting `GCP_PROJECT=${GCP_PROJECT}` keeps every test green while the deployed trigger silently no-ops. → patch (extend `tests/test_ci_workflow.py` in the style of the ingest-job test + `api/tests/test_config.py` cases).
- VG-3 — `check`'s live-document lookup is only ever run against a fake or an empty result, so column order and the ready-first tie-break are unobserved — verified pre-filed (gap); reordering the SELECT silently swaps the reported fields. → patch (DATABASE_URL-gated case with a ready + processing row sharing the law_id).
- VG-4 — the drain's `QUEUED_SQL` is asserted only against itself (`tests/test_run_pending_ingest.py:74` compares the executed statement to the same module constant) — verified pre-filed (gap); the recovery path can be broken by a column typo while green. → patch (DATABASE_URL-gated test executing `_queued` against the migrated `ingest_jobs` schema).

Route summary: no bad_spec or intent_gap (all roots are implementation-level, none require frozen-block changes — the doomed-job validations reuse/add additive codes without altering the pinned rules, and the SA design is corrected within the runbook's own sanctioned plan). One patch batch goes to the implementer; defer entries land in deferred-work.md.

## Design Notes

- The API-side 2-hour window is authoritative: storage3's `create_signed_upload_url` takes no expires option, so the platform token TTL is server-configured; if the dev bucket TTL proves shorter than 2 h, record it and renegotiate with the owner.
- The quota probe fails open: an unavailable probe never blocks uploads (only a positive "full" does) — 507 must not depend on a third-party endpoint's uptime.
- One-day documents (eff == exp) are refused by upload (the epics pin strictly-after) though the DB CHECK and `effective.py` allow equal — seed-only for now.
- The trigger uses ADC with no overrides; a short timeout keeps POST latency bounded and failure non-fatal.
- The upload event is written by the ready commit for every worker-ready document (seed included) — AD-13's "one doc_events row per upload" holds corpus-wide.

## Verification

**Skills to load before implementation:** `supabase-postgres-best-practices` (migration 0009), `python-testing-patterns` (new api tests).

**Commands:**
- `PYTHONUTF8=1 uv run --locked --project api pytest -q api/tests` -- expected: green; DB-backed tests need `DATABASE_URL` and skip without it (run against the dev DB per `story-2-4/runbook.md`).
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- expected: green (root suite).
- `PYTHONPATH=api PYTHONUTF8=1 uv run --locked --project api python scripts/export_openapi.py --check` -- expected: exit 0.
- `cd web && npm run gen:types` -- expected: `web/lib/api-types.ts` gains the new models, no other diff.
- `uv lock --check` -- expected: exit 0 (google-auth/httpx pinned).
- `PYTHONUTF8=1 uv run --locked --project api python scripts/migrate.py --dir api/db/migrations` -- expected: "applied 9 migration(s)" on dev.
- `PYTHONUTF8=1 uv run --locked --project api pytest -q integration_tests` -- expected: green (caller matrix extended to upload-url + check).
