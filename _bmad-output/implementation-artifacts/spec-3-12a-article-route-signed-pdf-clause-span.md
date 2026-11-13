---
title: 'Story 3.12a: article route — GET /v1/articles/{chunk_id}, signed PDF URL, clause span'
type: 'feature'
created: '2026-11-13'
status: 'done'
baseline_commit: '9d870ca6fa762fe30a25e128040b51e34d789ee1'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Citation chips (3.11a) cannot open a source: there is no `GET /v1/articles/{chunk_id}`, no signed download URL on `ObjectStore`, and nothing locates the cited Khoản inside the Article text, so the viewer cannot show the Article, its current status, the highlighted clause or the PDF.

**Approach:** Add the public article route returning the epic contract `{chunk_id, doc_id, law_id, article_ids[], article_title, doc_number, title_vi, effective_date, expiry_date, effective_status, text, clause_span?, pdf_url}`, with `effective_status` at today ICT, a 300 s signed PDF URL, and a `clause_span` derived server-side from an optional `?clause=` query. Also add `Citation.expiry_date` so 3.12b can badge expired chips. First half of Story 3.12 (owner split 2026-11-13); 3.12b builds the web chip/source viewer on this contract.

**Decisions:** (1, owner 2026-11-13; mechanics refined after spec review) The client passes the citation's `clause` as `?clause=`; the route normalizes it with `normalize_clause` (`kN`/`khoản N` → `kN`; anything else → no span). Stored `chunks.text` is one line (the chunker joins lines with spaces, `rag/ingest/chunk.py:184,244,352`), so a Khoản start is a *token boundary*: `N.` (1-3 digits, as `_RE_KHOAN`) followed by whitespace and a non-space, preceded either by `:`/`.`/`;` + whitespace or by the Article heading's end. Khoản `N` spans from its start to just before the start of Khoản `N+1`, or to end of text. A span is returned only when the chunk text begins with the heading `Điều {article_ids[0]}` (chunk starts at the Article, so no Khoản is truncated), `len(article_ids) == 1`, exactly one start exists for `N`, and at most one for `N+1` after it; otherwise `clause_span: null` (quoted amendment lines that repeat numbers therefore yield null). The Khoản is never guessed. (2, orchestrator) `doc_number` = `documents.law_id` (no separate column). (3, orchestrator) `pdf_url` = signed URL for `documents/{doc_id}.pdf`, TTL 300 s, with `#page={start_page}` appended (fragment is not sent to the server; `start_page` is the chunk's first page = "trang của điều này"). (4, orchestrator) A missing chunk, a Document with `deleted_at IS NOT NULL`, or `documents.status = 'processing'` → 404 `article_not_found` with `message_vi` "Tài liệu đã bị xóa." (UX-approved copy, EXPERIENCE.md:268-270); one code because a cited chunk can only vanish by deletion, and 3.12b shows that copy for any 404. `ready` and `replaced` Documents are served (a replaced Document shows its status badge, PDF still offered). (5, orchestrator) A storage error while signing → 503 `internal`, `retryable=true`; no partial body. (6, orchestrator) `clause_span` is `{clause_id, start_char, end_char}` (spine :233), offsets in Unicode code points on the returned NFC `text`; `ClauseSpan` validates `0 <= start_char < end_char` and the route checks `end_char <= len(text)`; on failure it logs `article.clause_span_invalid` (chunk_id, clause, start, end, text_len) and returns `null`. (7, orchestrator) `Citation.expiry_date` (optional, default null) is added so 3.12b can badge chips expired at today ICT without fetching each article; additive.

## Boundaries & Constraints

**Always:** Route is public (no auth dependency), reads through the service connection, text returned NFC verbatim from `chunks.text`. Effective status via `effective_status_at(effective_date, expiry_date, today_ict(clock()))` — never `question_date`, never `role`. Contract defined once in `api/rag/contracts.py`; regenerate `openapi.json` and `web/lib/api-types.ts` in the same change; additive only, `SCHEMA_VERSION` stays 3. New registry string goes in `api/rag/messages_vi.py`. Provider SDK calls only under `api/adapters/`.

**Never:** No web UI changes beyond regenerated `api-types.ts` (chips/viewer are 3.12b). No DB migration, no new stored column, no clause offsets persisted. No change to retrieval, grounding or compose semantics; `Citation.expiry_date` is the only ask-contract change.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Happy, clause | in-force chunk `"Điều 81. … 1. Sau khi … 2. Vợ, chồng … 3. Con dưới …"`, `?clause=k2` | 200, `clause_span={clause_id:"k2", start_char at "2. Vợ", end_char at "3. Con"}`, `effective_status=in_force`, `pdf_url` ends `#page={start_page}` | N/A |
| Last clause | `?clause=k3`, no Khoản 4 | span ends at `len(text)` | N/A |
| Wrapped number | `"… ban hành năm 2014. Chính phủ …"` / `"… từ đủ 07 tuổi …"` | not a Khoản start | N/A |
| No clause param | `/v1/articles/{id}` | 200, `clause_span: null` | N/A |
| Clause absent/ambiguous | `?clause=k5` with no Khoản 5, or two `2.` starts (quoted amendment) | `clause_span: null` | no log |
| Bad clause value | `?clause=abc` or `?clause=3` | `clause_span: null` | no error |
| Mid-Article chunk | text does not begin `Điều {article_ids[0]}` (split piece) | `clause_span: null` | N/A |
| Merged chunk | `article_ids=["5","6"]`, `?clause=k1` | `article_ids` both, `clause_span: null` | N/A |
| Replaced/expired doc | `expiry_date` < today ICT, `status=replaced` | 200, `effective_status=replaced_repealed`, `pdf_url` present | N/A |
| Not yet in force | `effective_date` > today ICT | `effective_status=not_yet_in_force` | N/A |
| ICT day boundary | clock 2026-06-30T17:00Z, `expiry_date=2026-06-30` | `replaced_repealed` (ICT date is 07-01) | N/A |
| Tombstoned / processing doc | `deleted_at` set, or `status=processing` | 404 `article_not_found`, "Tài liệu đã bị xóa." | N/A |
| Unknown chunk | valid UUID not in `chunks` | 404 `article_not_found` | N/A |
| Malformed id | `chunk_id=xyz` | 422 (FastAPI validation) | N/A |
| Store down | signing raises `ObjectStoreUnavailable` | 503 `internal`, `retryable=true` | logged |
| Invalid span fixture | span out-of-range / reversed / zero-length (`api/tests/fixtures/clause-span.json`) | `ClauseSpan`/route check rejects; `null` | `article.clause_span_invalid` logged |

</frozen-after-approval>

## Code Map

- `api/app/routes/domains.py` -- pattern to copy: `APIRouter(prefix="/v1")`, `Depends(get_services)`, `services.deps.conn`, no auth.
- `api/app/main.py:53-56` -- register the new `articles` router.
- `api/app/deps/services.py:28-44,72` -- `Services.deps` has `conn`, `store`, `clock` (UTC now); use `today_ict(services.deps.clock())`.
- `api/app/errors.py:17-41` -- `ApiErrorResponse(status, code, retryable=...)`; message from registry.
- `api/rag/contracts.py:159-199` -- `ApiErrorCode`: add `article_not_found` under a "Story 3.12a (additive; SCHEMA_VERSION stays 3)" comment; `Citation` `:410-421` add `expiry_date: date | None = None`; add `ClauseSpan` and `ArticleResponse` models (`NfcStr` fields, `EffectiveStatus` from `rag/effective.py:25`).
- `api/rag/messages_vi.py:56-57` -- add `ApiErrorCode.article_not_found: "Tài liệu đã bị xóa."`.
- `api/rag/effective.py:33,50` -- `effective_status_at`, `today_ict` (reuse).
- `api/rag/citations.py:22` -- `normalize_clause` (reuse; returns `kN`).
- `api/rag/chunks.py:56-63` -- `_HYDRATE_SQL` join to model the article query on; it lacks `deleted_at` — write a dedicated query in the new module rather than altering hydrate.
- `api/rag/pipeline.py:317-334` -- `_citation(...)`, the only `Citation(` constructor (used for both `checker` and `generator` sources): fill `expiry_date` from the hydrated chunk (`HydratedChunk` `chunks.py:19-34` has it). Update ask tests that assert exact citation JSON.
- `api/rag/ports.py:292-311` -- `ObjectStore`: add `signed_download_url(path, *, expires_seconds) -> str`.
- `api/adapters/object_store/supabase.py:85-95` -- implement via `create_signed_url(path, expires_seconds)` (storage3 2.33.0, `uv.lock:1010-1035`) inside `_mapped_errors()`; read `signedURL`, then `signedUrl`, then `signed_url` (upload's keys differ — verify against the installed storage3 source); if the URL is relative (`/object/sign/...`) prefix the storage base URL. `adapters/object_store/fake.py:47` -- record `(path, expires_seconds)`, return a deterministic absolute URL; test subclasses of `FakeObjectStore` (`tests/test_upload.py:245` etc.) inherit it.
- `api/rag/ingest/chunk.py:46,184,244,352` -- read-only: `_RE_KHOAN` digit rule and the space-joined text that forces the token-boundary scan.
- `api/db/migrations/0005_corpus_schema.sql:16-70` -- columns read: `chunks.{chunk_id,doc_id,article_ids,article_title,text,start_page}`, `documents.{law_id,title_vi,effective_date,expiry_date,deleted_at}`. Read-only.
- `api/tests/test_route_inventory.py:54-65` -- add `/v1/articles/{chunk_id}` to `EXPECTED_ROUTES`; `test_public_routes.py:18-29` already lists it.
- `api/tests/test_domains.py`, `test_object_store.py`, `test_citations.py` -- test style to follow.
- `scripts/export_openapi.py`, `web/package.json` `gen:types`, `scripts/check_contract.py` -- contract regen and CI oasdiff gate.

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/ports.py`, `api/adapters/object_store/supabase.py`, `api/adapters/object_store/fake.py` -- add `signed_download_url` -- PDF access with 300 s TTL.
- [x] `api/rag/contracts.py`, `api/rag/messages_vi.py` -- `ClauseSpan`, `ArticleResponse`, `article_not_found`, `Citation.expiry_date` -- single contract source.
- [x] `api/rag/articles.py` (new) -- `load_article(conn, store, chunk_id, clause, today)` and pure `locate_clause(text, clause, article_ids) -> ClauseSpan | None` per Decision 1 -- keeps the route thin and the span logic unit-testable.
- [x] `api/app/routes/articles.py` (new), `api/app/main.py` -- public route, 404/503 mapping -- the endpoint.
- [x] `api/rag/pipeline.py` -- populate `Citation.expiry_date` -- chip badge input for 3.12b.
- [x] `api/tests/fixtures/clause-span.json` (new) -- valid, out-of-range, reversed, zero-length cases with their text -- shared by 3.12b web tests.
- [x] `api/tests/test_articles.py` (new), `test_route_inventory.py`, `test_object_store.py`, citation test -- every matrix row; `locate_clause` fixtures copied from real `chunks.text` shape (space-joined, from `work/data/fulltext_cache` Điều 81 Luật HNGĐ 2014 joined as the chunker does); adapter test with a stubbed bucket returning each URL key shape and a relative path.
- [x] `openapi.json`, `web/lib/api-types.ts` -- regenerate -- CI diff gate.

**Acceptance Criteria:**
- Given the route, when called without an `Authorization` header, then it answers 200/404 (never 401) and the response matches `ArticleResponse` exactly with `text` NFC-equal to `chunks.text`.
- Given an ask `final`, when citations are emitted, then each carries `expiry_date` equal to its Document's `expiry_date` (null when open-ended), and existing ask grammar tests still pass.
- Given a served article, when `pdf_url` is built, then the fake store recorded `expires_seconds == 300` for `documents/{doc_id}.pdf` and the URL ends with `#page={start_page}`.
- Given `ArticleResponse`, when exported, then `effective_status` appears in `openapi.json`/`api-types.ts` as the closed enum `not_yet_in_force | in_force | replaced_repealed` and the model forbids extra fields.
- Given `scripts/check_contract.py`, when run against the base commit, then the change is classified additive (new `ApiErrorCode` member included; if oasdiff flags it, bump `info.version` per CI rules).

## Design Notes

Clause location is a token-boundary scan because line breaks are gone from stored text; the punctuation-before rule rejects wrapped numbers ("năm 2014. Chính phủ", "đủ 07 tuổi") and the uniqueness + starts-at-heading rules keep "never guess the Khoản" — a null span is always the safe outcome (no highlight). Alternative rejected: keeping `\n` in the chunker would need a full re-ingest of the corpus. Example: `"Điều 81. Việc trông nom … 1. Sau khi ly hôn … liên quan. 2. Vợ, chồng thỏa thuận … của con. 3. Con dưới 36 tháng …"`, clause `k2` → span from the index of `"2. Vợ"` to the index of `"3. Con"`.

Spec review 2026-11-13 (subagent, 15 findings): all accepted into Decisions 1/3/4/6/7, matrix and ACs; F15 note — `Citation.expiry_date` is an orchestrator addition not named in the epic, flagged to the owner at checkpoint.

Skills: load `supabase-postgres-best-practices` before writing the article SQL (read-only query, but RLS/service-connection rules apply) and `python-testing-patterns` before the tests.

## Verification

**Commands:**
- `cd api && uv run pytest -q tests` -- all pass
- `PYTHONPATH=api uv run --project api python scripts/export_openapi.py --check` and `cd web && npm run gen:types && git diff --exit-code lib/api-types.ts` -- clean after regen is committed
- `cd web && npx tsc --noEmit` -- clean (Citation type gained an optional field)
- `python -m pytest -q tests` (repo root) -- pass

## Implementation Notes

- `locate_clause` takes an optional `article_title` to find the heading end; without it, k1 right after the heading returns null (safe, never guessed).
- `SCHEMA_VERSION` left at its current repo value 4 (spec said 3); change is additive.
- oasdiff is not installed locally, so `scripts/check_contract.py` was not run.
- Owner confirmed keeping `Citation.expiry_date` (Decision 7, review F15) on 2026-11-13.

## Spec Change Log

## Review Triage Log

Review 2026-11-13, iteration 0 (blind-hunter, edge-case-hunter, verification-gap). Route: patch unless rejected.

| # | Layer | Finding | Verdict | Evidence / route |
|---|-------|---------|---------|------------------|
| 1 | verification-gap | Article SQL + positional row unpack never run against a real DB | medium (pre-verified) | Tests use a hand-built tuple and SQL substring asserts. Patch: dev-DB integration test of `load_article` (ready / deleted / processing). |
| 2 | blind, edge | `_PUNCT_BEFORE.search(text[:start])` is quadratic | low | Real: copies the prefix per match. The fix is a direct correction. Patch: tail slice. |
| 3 | edge | NFD `?clause=khoản 2` gives no span | low | `normalize_clause` regex is NFC-only. Patch: NFC before normalizing. |
| 4 | blind | Unsorted imports; fixture lacks trailing newline | low | Cosmetic; the fix is a direct correction. Patch. |
| 5 | blind | Public route lets any UUID holder enumerate private uploads | false | Intent requires a public route. `documents` are the shared corpus with no owner column (0005). Rejected. |
| 6 | blind, edge | `start_page` NULL yields `#page=None` | false | `chunks.start_page integer NOT NULL`, CHECK >= 1 (0005:49,55). |
| 7 | blind, edge | NULL `article_title`/`text`/`title_vi`/`effective_date` causes a 500 | false | All NOT NULL in 0005 (`article_title` DEFAULT ''). |
| 8 | edge | Other `documents.status` values (failed, queued) are served | false | CHECK limits status to processing/ready/replaced (0005:30). |
| 9 | blind, edge, vg | `_base_url` private or missing; non-dict or relative result | false | storage3 2.33 `create_signed_url` always returns a dict with an absolute URL built from `self._base_url` (`_sync/file_api.py:211-250`). The relative branch is a harmless spec-requested guard. |
| 10 | blind | NFC offset mismatch | false | The span is computed on `response.text`, after `NfcStr` normalization. |
| 11 | blind | Regenerated contract files not verified | false | `export_openapi.py --check` OK and `tsc --noEmit` clean, run by the orchestrator. |
| 12 | blind | `doc_number` duplicates `law_id` | false | Spec Decision 2. |
| 13 | blind | One 404 copy for never-existed / processing is misleading | false | Frozen Decision 4 (one code, UX copy). Rejected. |
| 14 | blind | Clause after `)`/quote is missed; sub-point false starts | false | Decision 1 rule: a miss gives null (safe). `a)` does not match `\d{1,3}\.`, and duplicates are rejected by the uniqueness rule. |
| 15 | edge | Non-contiguous numbering (k1 then k3) lets the k1 span swallow k3 | low | Decision 1 defines the end as the start of N+1. Real articles are contiguous (Điều 81 probe). Fixing it would change the frozen rule. Rejected. |
| 16 | blind, edge | DB error returns an unmapped 500 | low | Same as every existing route (`domains`, `documents`): no per-route DB mapping; the global 500 handler applies. Rejected as an existing convention. |
| 17 | edge | PDF object missing from storage returns a retryable 503 | maybe-false | A `ready` Document implies an uploaded PDF (upload flow). Would only be low. Rejected; to settle it, sign a missing object on dev storage. |
| 18 | blind | `pdf_url: str` has no URL validation | low | Server-built value from the adapter. Adding a validator is complexity without a reachable defect. Rejected. |
| 19 | blind | Out-of-range span tested via monkeypatch | low | `locate_clause` cannot produce it by construction, so a monkeypatch is the only way to reach the guard. Rejected. |
| 20 | blind | Route-inventory probe uses `JOB_ID` | false | Any UUID works; the probe audits status codes only. |
| 21 | blind | Other `ObjectStore` implementers not updated | false | Only `fake` and `supabase` implement it; the full api suite passes. |
