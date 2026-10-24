# Epic 2 Context: Corpus & Accountable Document Management

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Epic 2 builds the corpus every answer and evaluation draws from, plus its accountable admin path: upload a text-layer PDF with mandatory metadata, watch four-stage progress over a ten-stage ingest, replace or delete documents, and see Effective Status computed from dates. The Operator seeds all 49 documents through the same ingest path, freezes named versions, and rebuilds the index without re-embedding. Trust labels and reproducible evaluation depend on this corpus being complete, accountable and immutable per frozen version.

## Stories

- Story 2.1a: Text Utilities, Article Index & Text-Layer Gate
- Story 2.1b: Legal-Structure Chunker
- Story 2.2a: SearchIndex Port, Qdrant Adapter, Schema & Embedder Foundation
- Story 2.2b: Sync Check & Rebuild
- Story 2.3a: Ingest Worker Stages
- Story 2.3b: Ingest Verify, Ready, Replacement & Cleanup
- Story 2.4: Seed the 49-Document Corpus
- Story 2.5: Effective Status from Dates
- Story 2.6a: Documents Admin API: Upload Path
- Story 2.6b: Documents Admin API: List, Detail, Jobs, Domains & Delete
- Story 2.7: Admin Shell & Upload Surface (D)
- Story 2.8: Documents Table (E), Ingest Status & Delete
- Story 2.9a: Corpus Version Freeze: Fingerprint & Members
- Story 2.9b: Corpus Version Freeze: Snapshot, Restore & Tombstones

## Requirements & Constraints

- The corpus is exactly the 49 manifest documents, seeded through the same stage functions as uploads (no second parser or chunker). Article counts match Operator expectations or a recorded exception (BLDS 2005 775/777; 283/2026/NĐ-CP 66, two missing); total 4,885 Articles.
- Chunks follow Part/Chapter/Section/Article/Clause. Long Articles split by Khoản; tiny Clauses or Articles merge only within the same Chapter/Section, each merge recorded. Every chunk maps to at least one `(law_id, article_id)`. Eval-only `fixed` chunks may span Articles and never serve production.
- Upload: text-layer PDF only, ≤50 MB (52,428,800 bytes), ≥90% of non-blank pages with text; mandatory title, number, effective date, domain, document type and issue date; optional expiry, `replaced_by`, `succeeds_law_id` (with the old expiry) and two test questions. Expiry must follow the effective date; `replaced_by` and `succeeds_law_id` require expiry; `effective_status` is rejected. Duplicate content returns the existing document; an existing number needs explicit replacement confirmation; a failed upload leaves no Document, file, chunks or points (only the failed job row); full storage returns 507.
- Effective Status is computed, never stored or entered: before `effective_date` not yet in force; after the inclusive `expiry_date` repealed/replaced; otherwise in force. `replaced_by` alone never expires a document. Today is Asia/Ho_Chi_Minh. `replaced_by` is legal succession (both stay ready); `status='replaced'` is a same-number file replacement.
- List newest-first, hiding deleted rows. Delete order is Qdrant → Supabase → Storage, audited, and refused with 409 while a job runs. A frozen-version member is tombstoned (`deleted_at`, points retired), purged only when unreferenced. A frozen version is a name + fingerprint (SHA-256 over sorted document hashes/metadata plus chunking config) + snapshots in Supabase Storage + a git tag (SHA-256 manifest contingency). Freeze needs a quiet window, 49 ready documents, every layout under test and a clean repo; a rebuild needs a fingerprint match; live uploads continue.
- Qdrant is derived and disposable: rebuild from Supabase with zero embedding calls; a sync check compares ids, payload and counts (all or `--doc-id`), purges orphans, and runs after every corpus change. Only `editor`/`admin` write (401 anonymous, 403 user); `uploaded_by`, `uploaded_at` and `doc_events` make changes accountable; Storage is private with short-lived signed URLs.

## Technical Decisions

- One ingest path: fetch → gate → parse → chunk → tokenize → embed → persist → index → verify → ready. Uploads build only `article_bc` × `word`; the seed builds `fixed`/`article`/`article_bc` × `word` plus `article_bc` × `syllable`. Chunk ids are `uuid5(doc_id, layout, ordinal)`; retries are idempotent.
- Supabase is the source of truth; Qdrant is derived. Write order: Supabase rows → Qdrant points (`lifecycle=ready`) → `documents.status=ready`. Payload carries filter fields and ids only, never text or status. Verify may include the tested document's staging points via a verify-only filter; the read-only ask path always requires `lifecycle=ready`.
- Ingest is an `ingest_jobs` row plus a Cloud Run Job, claimed with `FOR UPDATE SKIP LOCKED` and a 30 s heartbeat / 5 min lease. `documents.status` is only `processing`/`ready`/`replaced` (never `failed`); failures leave only the job row (`failure_code`, `detail jsonb`), and cleanup deletes by `doc_id` with no FK. Verify runs the test questions and writes `doc_search_checks`; a miss warns but does not block ready.
- Ports: `SearchIndex` (only the Qdrant adapter imports `qdrant_client`) and `Embedder` (dimension pinned in `models.yaml`, `halfvec`). BM25 is one `sparse_bm25` vector with client-computed weights from `chunk_terms`; `vocab` ids are append-only; `k1`/`b`/`avgdl` live per corpus version. Collections are `{version}__{layout}__{tokenizer}`; production is `live__article_bc__word`.
- `api/rag/text.py` exports `nfc`, `norm_law_id`, `norm_article_id`, `tokenize` and is the only importer of `underthesea`/`unicodedata`. `work/tools/` is promoted, not copied; product code never imports `work/`. Chunk thresholds are required config keys (placeholders 1200/80/50/512/64 + `split_overlap_tokens` 64; tiny-article 200→50 owner decision 2026-10-24).
- Admin models live in `api/rag/contracts.py`; OpenAPI and generated TS types are regenerated and CI fails on drift. Upload returns 202 `{job_id}`; validation errors are 422 with stable codes; job-stage failures use `ingest_jobs.failure_code`, not HTTP codes. Vietnamese strings live in the registry, never inline.

## UX & Interaction Patterns

- A separate admin shell: fixed 240 px sidebar with "Văn bản trong kho" → `/admin`, "Tải văn bản lên" → `/admin/upload`, and "Kiểm tra tự động" → `/eval` only if built; `/admin/documents` redirects to `/admin`; no user-management or chat-reading screens. Reflows below 1024 px into stacked cards, with no horizontal page scroll.
- D: dropzone (2 px dashed `border-strong`, PDF only, one file) → mandatory metadata form → replacement confirmation for an existing number → four-stage progress card polled every 2 s. Ingest progress is the product's only percentage. Success shows "Sẵn sàng" plus the unindexed-page note; failure shows "Xử lý văn bản thất bại", "Thử lại" and a job-detail block.
- E: a real table with a caption and `th scope="col"` inside a focusable scroll wrapper; columns show document, number, domain, effective-from, backend-computed status, processing state, uploader email, and a per-document search-check badge (stable/warn, blank when absent) — no global banner. Delete is a 44×44 button with a confirm dialog naming the document and "Không thể hoàn tác", then a toast.
- States: permission denied (`user` redirected to `/` with the locked message, no admin content), offline (draft kept), session expired (login redirect, values kept), loading skeletons (`aria-busy`), empty, and load error with retry. Copy is locked to the string registry (copy-lint). Forms use visible labels, 44 px controls, inline errors and focus on the first invalid field.

## Cross-Story Dependencies

- Critical path: 2.1a → 2.1b → 2.2a → 2.3a → 2.3b → 2.4 → 2.5 → 2.6a → 2.6b → 2.7/2.8; 2.2b also gates 2.3b and 2.9a; 2.9b needs 2.6b and 2.9a.
- Epic 1 supplies auth/JWT roles, migrations, the contract and CI (`index-sync` becomes required in 2.2b; `integration` is extended). Epic 3 consumes the seeded live corpus, `/v1/domains`, the computed `effective_status` field and contract additions; Epic 4 uses frozen versions and rebuild; Epic 6 reuses ingest.
- Slip #2: 2.6b and 2.8 may be cut, leaving minimal admin (upload + seed) — but `/v1/domains` still ships. Story 2.10 (capacity measurement) moved to Epic 4.
