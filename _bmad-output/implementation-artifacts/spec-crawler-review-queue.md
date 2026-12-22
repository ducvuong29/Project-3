# Spec: phapluat.gov.vn crawler + admin review queue + HTML ingest

Owner-approved 2026-12-23 (conversation). Scope addition after eval phase; production
corpus only — frozen eval artifacts (`work/questions/eval_v2/*`, `work/corpus/manifest.csv`,
frozen `corpus_versions`) are never touched.

## Goal
Thông luồng: nightly crawl → `crawl_candidates` (pending) → admin review screen
(search/filter/preview/bulk approve-reject) → approve creates `documents` + `ingest_jobs`
(same path as upload) → worker (local via dev.sh) ingests from HTML → chunks + Qdrant →
answer cites the new document on localhost.

## Facts established by the spike (do not re-derive)
- Source: `https://phapluat.gov.vn/legal-documents/{id}`; page HTML is Next.js App Router.
  Concatenate `self.__next_f.push([1,"..."])` chunks (JSON-unescape each) = RSC flight text.
  Document object starts at `{"id":"<id>","docType"` → `json.JSONDecoder().raw_decode`.
  Fields: `docNum, docType{name,code}, title, docAbs, issueDate, effFrom, effTo,
  effStatus{name,code}, agencyName, organization{name,code,orgType}, documentFields[{id,name}],
  documentMajors, isConsolidatedDocument, updatedDate, documentContent{content:"$<hexref>"}`.
  Full text HTML = RSC text row `<ref>:T<hex utf8 byte length>,<html>`; match with lookbehind
  `(?<![0-9a-zA-Z])<ref>:T` (row is NOT newline-prefixed). Reference code: `crawler/fetch_doc.py`.
- Relations: `GET /api/legal-documents/diagram?docGUId={id}` (JSON, no cookies) →
  `data.documentNamesByType{code:[{id,name,docTypeId,issueDate,...}]}` (outgoing) and
  `data.documentNamesBySource{code:[...]}` (incoming). Codes seen: 3, 4, 9, 12. For BLDS:
  ByType 12 = BLDS 2005 (replaced), ByType 3 = Hiến pháp (căn cứ), BySource 3 = 107 docs that
  cite it as căn cứ. Code meanings are NOT confirmed → store raw JSON; never auto-follow code 3.
- Article tree: `GET /api/legal-documents/provision-tree/{id}` exists (not yet inspected) — use
  for expected article count if its shape allows; otherwise count from parsed text and record
  `expected_source='parsed'`.
- Discovery: sitemap index `https://phapluat.gov.vn/sitemap.xml` → `sitemaps/legal-1..N.xml`
  (~166k URLs, ids numeric or UUID). `<lastmod>` == issue date, NOT update date → discovery is
  "ids not yet known", changes are detected via `updatedDate`.
- Local (địa phương) docs: `organization.orgType`/`agencyName` with HĐND/UBND/province; central
  docs observed with `organization.name="Bộ Tư pháp"` and agency e.g. "Quốc hội".
  Exclude local at crawl time (config switch `include_local=false`).
- Portal `documentFields` is unreliable ("Chưa phân loại" for BLDS, Luật HNGĐ) → keep it as
  `portal_fields` AND compute `suggested_domain` (keyword rules over title/docAbs first; else
  relation to a known law_id → inherit its domain; else `khac`: a law often cites documents of
  another domain, so relations are only the fallback).
- robots.txt: allowed: pages, `/api/legal-documents*`; DISALLOWED: `/api/legal-documents/download`
  (never call). 1 request/second, generic User-Agent, retry/backoff on 429/5xx.
- Validated: BLDS id 95942 → 689 Điều, Luật HNGĐ id 36870 → 133 Điều, text ≥99% identical to
  `work/data/fulltext_cache` for 675/689 and 132/133 articles.

## Decisions
1. Table `crawl_candidates` (migration `0016`): portal_id (unique), law_id (docNum), title,
   doc_type_name, agency_name, issue/effective/expiry dates, eff_status, portal_fields jsonb,
   suggested_domain, relations jsonb, portal_updated_at, content_storage_path, content_sha256,
   n_articles, status (`pending|approved|rejected|ingested|failed`), already_in_corpus bool
   (law_id has a live `documents` row), doc_id (after approve), reviewed_by/at, timestamps.
   Indexes for filters (status, suggested_domain, issue_date, doc_type) + trigram/FTS on
   title/law_id for search. RLS enabled + REVOKE from anon/authenticated (API uses service
   connection, like every other table). Follow `api/db/migrations/README.md`.
2. Full HTML in Supabase Storage (bucket = existing `STORAGE_BUCKET`, prefix `crawl/`), DB holds
   metadata only.
3. Rejected candidates are not re-queued unless portal `updatedDate` changes (then back to pending).
4. Approve (bulk): for each candidate → insert `documents(status='processing', source...)` +
   `ingest_jobs(queued)` exactly like `rag/upload.py` does, then best-effort trigger
   (`rag/ingest/trigger.py`, failure swallowed). Domain = suggested_domain (admin may override).
   Need a way for the worker to know the source is HTML (e.g. `documents.source_kind`
   `pdf|html` + `source_url`), added in migration 0016.
5. Worker: new `parse_html` returning the same `ParseResult` as `parse_pdf`; page numbers = 1
   for HTML; `run_fetch` reads the HTML object; article-count expectation for crawled docs from
   candidate `n_articles`/provision-tree instead of the frozen CSV (CSV path unchanged for PDFs).
6. Citation: for `source_kind='html'` the "xem văn bản gốc" link opens `source_url`
   (phapluat.gov.vn) instead of a signed PDF URL.
7. Crawler runs in GitHub Actions `.github/workflows/crawl.yml`: nightly cron + workflow_dispatch,
   secrets `DEV_DATABASE_URL`, `SUPABASE_DEV_URL`, `SUPABASE_DEV_SERVICE_ROLE_KEY` (already exist).
   Caps: max new candidates per run (default 50), politeness delay.
8. `scripts/dev.sh` also starts a background worker loop (poll queued jobs ~30 s, run
   `rag.ingest.worker` once per job). Never in the API process.
9. Domains: keep the 12 existing + `khac`; add `giao_thong` (seed in migration 0016 with
   ON CONFLICT DO NOTHING).
10. Code lives in `api/rag/crawl/` (package) + CLI `scripts/crawl.py`; `crawler/` spike folder
    is removed after its logic moves (its `data/` stays gitignored or is deleted).

## Interface contracts (fixed by the orchestrator — all batches must follow)
- Migration 0016 is DONE (`api/db/migrations/0016_crawl_candidates.sql`): `crawl_candidates`
  (candidate_id uuid PK, portal_id unique, law_id, title, doc_type_name, agency_name, issue_date,
  effective_date, expiry_date, eff_status, portal_fields, suggested_domain default 'khac',
  relations, portal_updated_at, content_storage_path, content_sha256, n_articles,
  expected_source ('provision_tree'|'parsed'), status, already_in_corpus, doc_id FK, reviewed_by,
  reviewed_at, created_at, updated_at); `documents.source_kind` ('pdf'|'html', default 'pdf') +
  `documents.source_url`; domain `giao_thong` (in `api/rag/domains.py` DOMAIN_LABELS too).
  B2 adds migration 0017 for crawler bookkeeping (see B2 task). No other batch edits migrations.
- Crawler Storage key for candidate HTML: `crawl/{portal_id}/{content_sha256}.html`
  (bucket = the existing STORAGE_BUCKET / ObjectStore port used by upload).
- Approve (B4) for candidate C, inside one DB transaction per candidate:
  copy object `C.content_storage_path` → `documents/{doc_id}.html`; insert `documents` with
  `source_kind='html'`, `source_url='https://phapluat.gov.vn/legal-documents/{portal_id}'`,
  `file_name='content.html'`, `file_size`, `content_hash=C.content_sha256` (sha256 hex of the exact
  HTML bytes, same hash format upload uses — verify), law_id, title_vi, domain (override or
  suggested), doc_type code mapped from doc_type_name (luat|nghi_dinh|thong_tu|other — check the
  values documents.doc_type uses), issued/effective/expiry dates, status 'processing',
  uploaded_by = admin identity; insert `ingest_jobs` the same way `rag/upload.py` does (including
  replaces_doc_id when law_id already has a ready document — reuse upload's replacement logic) and
  put `{"source":"crawler","candidate_id":..,"expected_articles":C.n_articles}` where the job can
  read it (prefer an existing jsonb column such as `ingest_jobs.detail`; do not add columns);
  candidate → status 'approved', doc_id, reviewed_by/at; doc_events row; then best-effort trigger.
- Worker (B6b): if `documents.source_kind='html'` → fetch `documents/{doc_id}.html`, verify hash,
  `parse_html`; article-count expectation = `expected_articles` from the job (fallback: the
  parsed count, recorded as such) instead of the frozen CSV; everything else unchanged. Cleanup and
  `index_sync` storage scanning accept `documents/{uuid}.(pdf|html)`. When a job ends `ready` →
  candidate with that doc_id → 'ingested'; ends `failed` → 'failed'.

## Rules for every agent
- TDD: write failing tests first, then code. Tests: `api/tests/` (unit, offline — use saved HTML
  fixtures, never the network), `tests/` root guards. Run: `cd F:/RAG && PYTHONUTF8=1 uv run
  --locked --project api pytest -q api/tests` and root `... pytest -q tests`.
- Load the matching skill first (Skill tool): SQL → `supabase-postgres-best-practices`; Python
  tests → `python-testing-patterns`; web → `frontend-design`.
- Match existing style (ports/adapters, failure codes, docstrings). No speculative features.
- Secrets: NEVER read/print `.env` or env values. Do not run commands containing `.env`.
- Never modify frozen eval artifacts or `work/corpus/manifest.csv`.
- Do not commit or push (the orchestrator does). Report concisely (≤25 lines): files changed,
  tests run + result, open issues.
