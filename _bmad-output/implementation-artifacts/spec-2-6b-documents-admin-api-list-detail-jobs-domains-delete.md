---
title: 'Story 2.6b: Documents Admin API: List, Detail, Jobs, Domains & Delete'
type: 'feature'
created: '2026-10-27'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '2082128e0c51517a8148ebf87696b08212a6a539'
story_key: '2-6b-documents-admin-api-list-detail-jobs-domains-delete'
context: ['{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Admins can upload (2.6a) but cannot see the corpus, follow a job, or remove a Document; Epic 3's citizen header/filter needs the public `GET /v1/domains`. Without these, Stories 2.7/2.8 and Epic 3 are blocked.

**Approach:** Add the pinned read routes, the public domains route, and `DELETE /v1/documents/{id}` with the four-caller matrix, 409 `job_running`, AD-5 order Qdrant → Supabase → Storage plus one delete audit event, and the AD-10 tombstone branch for frozen-version members. The API gains Qdrant settings so DELETE can retire or delete points directly.

## Boundaries & Constraints

**Always:**
- `/v1/documents*` and `/v1/jobs/{job_id}` stay behind `require_admin` (editor = admin; pinned 401/403 envelopes); `/v1/domains` is public.
- List response is `{documents: [...]}`; each row carries exactly the pinned set: `doc_id`, `law_id`, `title_vi`, `domain`, `effective_date`, `expiry_date`, `effective_status` (computed at today ICT, inclusive expiry), `status`, `uploaded_by` (stored email), `uploaded_at`, `pages_unindexed`, `latest_job_id` (null when no job), `search_check{summary_hits,summary_total,status,checked_at}` (null when absent; latest verify run only, `warn` if any question warns). Deleted Documents never appear; newest `uploaded_at` first.
- Detail = the list fields plus `pages_unindexed_pages`, `doc_type`, `issued_date`, `replaced_by`, `succeeds_law_id`; unknown or tombstoned → 404 `document_not_found` ("Không tìm thấy văn bản.").
- Jobs: `{job_id, doc_id, state, stage, progress, failure_code, detail}`; unknown → 404 `job_not_found` ("Không tìm thấy tác vụ xử lý.").
- DELETE: unknown/already tombstoned → 404 `document_not_found`; queued/running job → 409 `job_running` ("Văn bản đang được xử lý, chưa thể xóa.") with nothing changed; frozen member (`corpus_version_docs`) → tombstone: set `deleted_at`, points to `retired`, keep rows/chunks/file; otherwise Qdrant delete → Supabase rows (`doc_search_checks`, `doc_events`, `chunk_terms`, `chunks`, `documents`) → Storage object, with exactly one `doc_events(event_type='delete', actor = caller email or user id)` in the same DB transaction; success is 204. Missing Qdrant config → 500 `internal`.
- Qdrant target: `PRODUCTION_COLLECTION` in prod, else `{app_env}__article_bc__word` (mirror `_production_collection`).
- `/v1/domains` returns the 13 seeded values with Vietnamese labels from one code registry (`DOMAIN_LABELS` in `api/rag/domains.py`; owner decision 2026-10-27): Dân sự, Hôn nhân và gia đình, Hình sự, Lao động, An ninh mạng, Ma túy, Viên chức, Cư trú, Giáo dục, Điện ảnh, Du lịch, Trọng tài, Khác; and `corpus_as_of` = the ICT date of `corpus_versions.built_at` over `name='live'` (null before any seed).
- Contract changes are additive (`SCHEMA_VERSION` stays 1); OpenAPI and generated TS types are regenerated.

**Never:**
- No tombstone purge or audit-read route (Story 2.9b), no admin UI, no pagination, no public list/detail/jobs.
- Don't delete a tombstone's rows/chunks/file or any `ingest_jobs` rows.
- Don't store `effective_status` or read the manifest `role`; don't edit planning artifacts, frozen eval data, or applied migrations.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| LIST_MIXED | ready, processing, replaced, one `deleted_at` | 4 rows minus deleted, newest first, computed status | N/A |
| CHECKS_TWO_RUNS | checks from two verify runs | latest run only, aggregated warn | N/A |
| DETAIL_MISSING | unknown id / tombstoned | — | 404 `document_not_found` |
| JOB_MISSING | unknown job id | — | 404 `job_not_found` |
| DELETE_BUSY | queued/running job | nothing deleted | 409 `job_running` pinned |
| DELETE_FROZEN | member of a frozen version | tombstone, points retired, list hides it | 204 |
| DELETE_PLAIN | not a member | Qdrant → rows → Storage, delete event, `sync_check --doc-id` exit 0 | 204 |
| DELETE_AGAIN | same id twice | — | 404 `document_not_found` |
| DELETE_QDRANT_DOWN | index raises | Supabase untouched, retry safe | 500 `internal` |
| STORAGE_FAIL | object removal raises after commit | row gone, object orphan | 204; `--purge-orphans` later |
| DOMAINS | public, seeded | 13 values + labels, `corpus_as_of` date | N/A |

</frozen-after-approval>

## Code Map

- `api/rag/contracts.py` -- add read/DELETE models and `document_not_found`/`job_not_found`/`job_running` codes (additive).
- `api/rag/messages_vi.py` -- two new strings + pinned `job_running`.
- `api/rag/documents_admin.py` (new) -- list/detail/job queries, computed status, delete/tombstone/audit logic; `DocumentError` like `UploadError`.
- `api/rag/domains.py` (new) -- label registry and live `built_at` read.
- `api/config/settings.py` -- add optional `qdrant_url`/`qdrant_api_key` + loader.
- `api/app/deps/services.py` -- build `QdrantIndex` when configured; extend `Services`.
- `api/app/routes/documents.py` -- GET list/detail/jobs, DELETE (dynamic detail route declared after static `/documents/check`).
- `api/app/routes/domains.py` (new) + `api/app/main.py` -- public router mount.
- `api/tests/test_documents_admin.py`, `api/tests/test_domains.py` (new); `api/tests/test_documents_routes.py` matrix; `api/integration_tests/test_caller_matrix_dev.py`.
- `.env.example`, `.github/workflows/ci.yml` -- API runtime Qdrant config; `api/openapi.json`, `web/lib/api-types.ts` regen.

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/contracts.py` -- add `DocumentSummary`, `SearchCheckSummary`, `DocumentListResponse`, `DocumentDetail`, `JobStatusResponse`, `DomainOption`, `DomainsResponse` + codes -- one contract module.
- [x] `api/rag/messages_vi.py` -- add the two 404 strings and the pinned 409 string -- catalog ownership.
- [x] `api/rag/documents_admin.py` -- list/detail/job reads; delete with job guard, tombstone branch, ordered deletes, single audit event; `DocumentError` -- HTTP-free testable logic.
- [x] `api/rag/domains.py` -- 13 labels in one registry; `corpus_as_of` query -- single source for the public shape.
- [x] `api/config/settings.py`, `api/app/deps/services.py` -- Qdrant settings and request-scoped index -- DELETE's adapter.
- [x] `api/app/routes/documents.py`, `api/app/routes/domains.py`, `api/app/main.py` -- routes and public mount -- pinned auth split.
- [x] `api/tests/test_documents_admin.py`, `api/tests/test_domains.py` -- matrix, fields, 409, tombstone, order, failures, domains shape -- AC coverage.
- [x] `api/integration_tests/test_caller_matrix_dev.py`, `api/tests/test_documents_routes.py` -- add the new routes -- real-DB and envelope proofs.
- [x] `api/openapi.json`, `web/lib/api-types.ts` -- regen export + `gen:types` -- contract drift gate.
- [x] `.env.example`, `.github/workflows/ci.yml` -- `QDRANT_URL`/`QDRANT_API_KEY` for api runtime (deploy env, secret + accessor) -- prod DELETE reachability.

**Acceptance Criteria:**
- Given the four callers, when calling any new admin route, then 401/403 are the pinned envelopes and editor/admin both succeed (editor deletes).
- Given mixed documents, when listing, then the pinned fields are present, deleted Documents are absent and order is newest first.
- Given two verify runs, when reading a row, then `search_check` reflects only the latest run.
- Given a frozen member, when DELETE, then it is tombstoned and hidden from list/detail while its rows and file remain.
- Given a non-member, when DELETE, then the delete order holds, one `delete` event exists, and a second DELETE returns 404.
- Given a queued/running job, when DELETE, then 409 `job_running` and no state changes.
- Given a public caller, when `GET /v1/domains`, then exactly 13 labelled values (with `khac`) and `corpus_as_of` return without auth.

## Implementation Notes

- Routes: `GET /v1/documents`, `GET /v1/documents/{doc_id}`, `GET /v1/jobs/{job_id}` and
  `DELETE /v1/documents/{doc_id}` on the guarded documents router; `GET /v1/domains` on a
  separate public router. `/documents/check` still precedes the dynamic detail route.
- `rag.documents_admin` is HTTP-free and takes `AdminDeps` (same request connection/store/clock
  as upload, plus the optional `SearchIndex` and `app_env`); `Services.admin` builds it.
- List uses three batched reads (documents, latest job per doc via `DISTINCT ON`, latest verify
  run via `max(checked_at)` + `bool_or(status='warn')`). Effective status is computed at today
  ICT and never stored; tombstones are filtered by `deleted_at IS NULL`.
- DELETE precedence: unknown/tombstoned 404 -> queued/running job 409 -> missing Qdrant config
  500 -> frozen member tombstone, else physical delete. Tombstone retires the points first, then
  dates the row and writes one `delete` event in one transaction (rows/chunks/file stay). The
  plain path mirrors `run_cleanup`: Qdrant delete, then one transaction deleting
  `doc_search_checks`, `doc_events`, `chunk_terms`, `chunks`, `documents`, then inserting the
  single `delete` event. Storage removal is best-effort after the commit and is only logged.
- `ingest_jobs` rows are never deleted, so `GET /v1/jobs/{job_id}` still resolves after DELETE.
- `rag.domains.DOMAIN_LABELS` is the single registry (13 values including `khac`);
  `corpus_as_of` is the ICT date of `max(built_at)` for `corpus_versions.name = 'live'`.
- Qdrant settings are optional at import/startup; when `QDRANT_URL` is unset DELETE answers 500
  `internal`. `build_services` builds the request-scoped `QdrantIndex` only when configured.
- Verification: `api/tests` passed 888/308 skipped offline and 1196 passed with throwaway
  pgvector Postgres + Qdrant containers (Docker mirrors the CI unit job); root `tests` 125
  passed; OpenAPI + TS regen is deterministic and `info.version` stayed `1`; `npm run typecheck`
  is clean. `api/integration_tests` needs the dev Supabase secrets and was not run locally (CI
  runs it; the new matrix rows are in `test_caller_matrix_dev.py`).
- Owner-side follow-up (not changed here): AD-5 still says only ingest/scripts write Qdrant;
  DELETE now writes API-side per this story's AC. The Qdrant client is per request and is not
  explicitly closed, matching the existing object-store/quota adapter pattern.

## Spec Change Log

## Review Triage Log

Pass 1 (2026-10-28) — layers: blind-hunter (BH, 20 findings), edge-case-hunter (E, 2), verification-gap (VG, 2 gaps pre-verified + 2 other findings):

- BH-1 — DELETE leaves the Document's `upload_urls` row (`doc_id` PK, no FK) behind forever; verified: `_delete_rows` touches only the five pinned tables, and 2.6a already deferred the table's retention path. → low; defer (extends the existing 2.6a `upload_urls` retention deferral — DELETE adds one more orphan source).
- BH-2 — the 409 busy check counts a `running` job whose lease expired as busy, so a crashed worker's row blocks DELETE — false: an expired-lease `running` row is still claimable by the worker (`claim_next` predicate), so ignoring the lease would race a reclaiming worker; the intent pins 409 for any queued/running job.
- BH-3 — cross-backend DELETE is non-atomic and two concurrent DELETEs could both pass the `EXISTS` check — false: the order is AD-5-pinned and Qdrant delete is idempotent; the second transaction's `DELETE FROM documents` returns rowcount 0 → rollback → 404 (`documents_admin.py:295-298`), and a pre-Qdrant failure is retry-safe per DELETE_QDRANT_DOWN.
- BH-4 — `_remove_object` runs after the commit and swallows failures, so a Storage failure still answers 204 and leaves the object — false: the pinned STORAGE_FAIL row requires exactly that (204, orphan, `--purge-orphans` later); the swallow is the contract.
- BH-5 — the delete event carries no `law_id`/title, so the deleted Document cannot be reconstructed — false: the frozen intent pins the event as `(event_type='delete', actor)` plus `doc_id`; audit-read and tombstone purge belong to Story 2.9b.
- BH-6 — CHECKS_TWO_RUNS is unreachable/aggregated wrongly — false: `_LATEST_CHECKS_SQL` joins each doc's `max(checked_at)` run with `bool_or(status='warn')`, and `test_db_latest_verify_run_is_the_only_search_check` (`test_documents_admin.py:595`) inserts an older warn run plus a two-question latest run, asserting latest-only 2/2 and `warn`.
- BH-7 — `0008_domains.sql`'s comment says Epic 3's `/v1/domains` reads the `domains` table, but the route now reads the code registry — low; reject out of scope: the intent forbids editing applied migrations, and the seeded table still backs the same values; cosmetic comment only.
- BH-8 — the domain list exists in `seed_corpus.DOMAINS`, the manifest and the new registry, and the dev matrix compares the API to the registry itself, so registry/manifest drift is invisible — low; grouped with VG-1 (derive + cross-check).
- BH-9 — public `/v1/domains` builds the full request-scoped adapters (object store, quota, Qdrant client) though it needs only the DB connection, and the Qdrant client is never closed — low; reject: the client opens sockets only when used (not on this path), per-request adapter construction is the established 2.6a pattern, and a lighter dependency adds new surface; the unclosed client is recorded in Implementation Notes.
- BH-10a — in a partial-secret state (base three set, `PROD_SUPABASE_URL`/`PROD_QDRANT_URL` unset) the deploy step SKIPs but Resolve/Smoke/Promote still run and promote `.status.latestCreatedRevisionName` to 100% traffic — medium, verified (`ci.yml:435` vs `:460`, `:477`, `:490`); grouped with E-2. → patch (guard the three steps with the deploy step's five-secret set).
- BH-10b — the ingest Cloud Run job deploy sets no `QDRANT_URL`/`QDRANT_API_KEY` while the API deploy now does — low; defer: pre-existing deploy block, and the deployed worker cannot start at all until `_default_deps` gains an `Embedder` (Story 3.1, `worker.py:483-493`), so the env belongs to that story.
- BH-11 — `QDRANT_URL`/`QDRANT_API_KEY` load through `_optional` with no URL or pairing validation — low; reject: a malformed URL fails loudly on the first DELETE as 500 `internal` with a logged warning, `DATABASE_URL` shares the same pre-existing loader pattern, and validation expands the diff beyond a correction.
- BH-12 — `Services.app_env` defaults to `"dev"`, so a caller that forgets it would target the dev collection in prod — false: `build_services` always passes `settings.app_env` (`services.py:80`); only test overrides use the default, and none construct an index.
- BH-13 — coverage gaps around DELETE/tombstone (`tombstone_ok=False`, retire failure, `replaced` status, stable badge, real-schema `get_job`) — low; reject: the missing-index 500 is covered at function level (`test_documents_admin.py:427`), the route internal envelope at `test_documents_routes.py:338`, and `replaced` rows are listed at `test_documents_admin.py:572`; the rest are test-only additions with no demonstrated user harm.
- BH-14 — `latest_job_id`/`search_check`/`replaced_by`/`succeeds_law_id` carry `= None` defaults, so the generated TS marks them optional (`?:`) though the API always emits the key, and routes declare no error responses — low; reject: the loose type is safe at runtime (JSON always carries the key), and making fields required-nullable or declaring error responses changes the OpenAPI contract surface owed to Story 2.7 (already deferred from 2.6a).
- BH-15 — the rewritten `epic-2-context.md` drops pinned decisions (e.g. "live uploads continue" during freeze, "vocab ids append-only", payload "never text or status") — medium, verified by diffing the two versions; developer-only harm: a future story (2.9a/b) can re-derive a rule the context no longer carries. → defer (fix edits an agent-context file).
- BH-16 — `sprint-status.yaml` keeps 2.6b `in-progress` while the spec is `in-review` — false: step-05 syncs sprint-status to `review`; the mismatch is transient by workflow design.
- BH-17 — `documents_admin._target_collection` duplicates `worker._production_collection`, and the `assert deps.index is not None` guards vanish under `python -O` — low; reject: the mirror is pinned by the frozen intent; under `-O` the stripped assert still raises `AttributeError` inside the try and maps to the same 500 `internal` (`_delete_points`/`_retire_points`).
- BH-18 — `rag.domains` repeats `_ICT = ZoneInfo("Asia/Ho_Chi_Minh")` and `astimezone` would misread a naive `built_at` — false: `corpus_versions.built_at` is `timestamptz` (`0005_corpus_schema.sql`), so psycopg returns an aware datetime; a one-line duplicated constant cannot diverge.
- BH-19 — `_public_schema` is now a third copy of the migrate-then-test fixture — low; reject: test-only duplication that predates this story (2.4 and 2.6a carry it); extracting it is a refactor, not a correction.
- BH-20 — no pagination and no `uploaded_at` index for the list query — low; reject: pagination is explicitly excluded by the frozen intent, and at 49 Documents the sort is trivial.
- E-1 — a freeze membership insert between `_FROZEN_SQL` and `DELETE FROM documents` violates `corpus_version_docs`'s RESTRICT FK after the points were deleted, answering a raw 500 and leaving the Document unsearchable until retry — false: no production writer inserts `corpus_version_docs` today (only tests and the read in `_FROZEN_SQL`; freeze is Story 2.9a/b backlog) and the context pins freeze to a quiet window; 2.9a owns serializing freeze with DELETE.
- E-2 — CI promotes an old revision when `PROD_QDRANT_URL` (or `PROD_SUPABASE_URL`) is missing although the deploy step skipped — medium, verified; same root as BH-10a. → grouped with BH-10a.
- VG-1 — `QDRANT_URL`/`QDRANT_API_KEY` loading and `build_services`' index wiring are untested (pre-filed gap): deleting the `if settings.qdrant_url` branch or swapping URL/key keeps the API suite green while every DELETE answers 500 `internal` — verified pre-filed. → patch (loader cases in `test_config.py`; new `test_services.py` exercising `build_services` with fakes).
- VG-2 — `scripts/seed_corpus.py`'s `DOMAINS` literal and `tests/test_corpus_manifest.py`'s `DOMAINS` set are hand-maintained beside the new registry; no test ties the registry to the manifest/seeded values (pre-filed gap) — verified pre-filed. → patch (derive seed `DOMAINS` from `DOMAIN_LABELS`; add a manifest cross-check test). Grouped with BH-8.
- VG-3 — `_target_collection` duplicates the worker's helper — low; reject, same refutation as BH-17.
- VG-4 — `_delete_rows` repeats `run_cleanup`'s five-statement purge, so a future dependent table must be added in both — low; reject: the mirror is pinned in Implementation Notes, the copies are five statements, and a new FK-bearing table fails loudly (RESTRICT/error) rather than silently; sharing would couple the API path to worker internals.

Route summary: no intent_gap or bad_spec (all roots are implementation-level; the tombstones/audit boundaries are already pinned). One patch batch: BH-8+VG-2 (domain single-sourcing), BH-10a+E-2 (smoke/promote guards), VG-1 (Qdrant settings/wiring tests). Defer: BH-1, BH-10b, BH-15. Everything else rejected on refutation or the low bar.

## Design Notes

- AD-5 says "only ingest and scripts/ write to Qdrant"; this story's DELETE AC requires API-side retire/delete — the spine needs an owner-side wording sync (planning docs are owner-only).
- Storage removal failure after the DB commit is logged, not retried: the row is already gone (retry → 404), and `sync_check --purge-orphans` after the TTL is the safety net; this mirrors `run_cleanup`.
- Derived collections for other layouts/tokenizers are not touched by DELETE; scripts own rebuild/purge for them.
- `corpus_as_of` is a date here (the header renders a build date); `AskEventFinal` keeps its aware datetime.
- `ingest_jobs` rows outlive a physical delete (no FK, audit), so `GET /v1/jobs/{job_id}` still resolves them afterwards.
- The upload-url expiry/consumed, orphan-purge and `run_pending_ingest` ACs in the story were already delivered by 2.6a/2.2b; this story adds no work for them.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests` -- expected: all pass.
- `uv run --locked --project api pytest -q api/integration_tests` -- expected: pass with DB/Qdrant env; matrix rows included.
- `PYTHONPATH=api uv run --locked --project api python scripts/export_openapi.py` then `cd web && npm run gen:types` -- expected: no drift after regen.
- `git diff --exit-code api/openapi.json web/lib/api-types.ts` -- expected: clean once committed.
