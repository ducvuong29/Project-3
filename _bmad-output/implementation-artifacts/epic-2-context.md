# Epic 2 Context: Corpus & Accountable Document Management

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Epic 2 builds the corpus every answer and evaluation draws on, plus the accountable admin path: upload a text-layer PDF with mandatory metadata, follow four-stage progress over the ten-stage ingest, replace or delete Documents, and see Effective Status computed from dates. The Operator seeds the 49-Document corpus through the same ingest path, freezes named versions, and rebuilds the index without re-embedding; trust labels and reproducible evaluation depend on this.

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
- Story 2.10: Week-6 Capacity Measurement (moved to Epic 4)

## Requirements & Constraints

- Corpus: exactly the 49 manifest Documents over 13 domain values (12 legal domains plus `khac`), seeded through the same stage functions as uploads. Article counts match Operator expectations or a recorded exception (BLDS 2005: 775/777; 283/2026/NĐ-CP: 66, Điều 17 and 67 missing); total 4,885 Articles.
- Chunking follows Part/Chapter/Section/Article/Clause; long Articles split by Khoản; tiny Clauses or Articles merge only within the same Chapter/Section, each merge recorded; every Chunk maps to at least one `(law_id, article_id)`. The eval-only `fixed` layout may span Articles and never serves production.
- Upload: text-layer PDF only, ≤ 50 MB, ≥ 90% of non-blank pages with text. Mandatory title, number, doc type, domain, issue date and effective date; optional expiry, `replaced_by`, `succeeds_law_id` (with the old law's expiry) and two test questions. Expiry must follow effective date; `replaced_by` requires expiry; `effective_status` is rejected. Duplicate content returns the existing Document; an existing number prompts replacement; failure leaves only the failed job row; full storage returns 507.
- Effective Status is computed, never stored or entered: not yet in force before `effective_date`, repealed/replaced after the inclusive `expiry_date`, otherwise in force; `replaced_by` alone never expires a Document; "today" is Asia/Ho_Chi_Minh. Legal succession (both stay `ready`) differs from same-number replacement (`status='replaced'`). The manifest `role` is never read.
- Delete order is Qdrant → Supabase → Storage, audited in `doc_events`, refused with 409 while a job runs; a frozen-version member is tombstoned and purged only when unreferenced. A frozen version is a name + fingerprint (SHA-256 over sorted `(doc_id, content_hash, metadata)` plus chunking hash) + Storage snapshots with checksums + a git tag, one row per `(name, layout, tokenizer)`, 49 members. Freeze needs a clean repo, a quiet window, all 49 ready and every needed layout/tokenizer; rebuild needs a fingerprint match.
- Qdrant is derived: rebuild from Supabase with zero embedding calls; `sync_check` compares ids/payload/counts (all or `--doc-id`), purges orphans and runs after every corpus change. Only `editor`/`admin` write (401 anonymous, 403 user); admin routes check the role claim; RLS is deny-by-default; Storage is private; every change records who and when. SM-6 depends on the Admin-entered dates.

## Technical Decisions

- Pipeline-and-ports: `SearchIndex`, `Embedder` and store adapters behind ports; `qdrant_client` only under `api/adapters/`.
- One ingest path: fetch → gate → parse → chunk → tokenize → embed → persist → index → verify → ready. Uploads build only `article_bc` × `word`; the seed also builds `fixed`/`article` × `word` and `article_bc` × `syllable`. Chunk ids are `uuid5(doc_id, layout, ordinal)`; stages are idempotent.
- Supabase is the source of truth; Qdrant payload holds ids and filter fields only. Write order: Supabase rows → Qdrant points (`lifecycle=ready`) → `documents.status=ready`; delete order reverses it. `lifecycle` is `staging`/`ready`/`retired`; ask always requires `ready`; only verify may include the tested Document's staging points.
- Ingest is an `ingest_jobs` row plus a Cloud Run Job claimed with `FOR UPDATE SKIP LOCKED` (reclaimable lease). `documents.status` is only `processing`/`ready`/`replaced` — never `failed`; failures live on `ingest_jobs.failure_code`/`detail jsonb`, and cleanup leaves only that row. Verify writes `doc_search_checks`; warnings do not block ready.
- Schema: `documents`, `chunks`, `chunk_terms`, `vocab`, `domains`, `corpus_versions`, `corpus_version_docs`, `ingest_jobs`, `doc_events`, `doc_search_checks`. `chunks.dense` is `halfvec` with the dimension pinned in `models.yaml` (bake-off placeholder; a change means re-migrate and re-embed). BM25 uses one `sparse_bm25` vector with client-computed weights from `chunk_terms`; `k1`/`b`/`avgdl` are per corpus version. Collections are `{version}__{layout}__{tokenizer}`, production `live__article_bc__word`; hybrid is one Query API call with dense + sparse prefetch and RRF.
- `api/rag/text.py` owns `nfc`, `norm_law_id`, `norm_article_id`, `tokenize` and is the only importer of `underthesea`/`unicodedata`. `work/tools/` is promoted, not copied; product code never imports `work/`.
- Contract models live in `api/rag/contracts.py`; OpenAPI and generated TS types are regenerated, CI fails on drift; upload returns 202 `{job_id}`; validation uses 422 codes; job failures use `failure_code`. Chunking thresholds are required config keys (placeholders pending tuning) and feed the fingerprint; Vietnamese strings live in the catalog/registry.

## UX & Interaction Patterns

- Separate admin shell: 240 px sidebar with "Văn bản trong kho" → `/admin`, "Tải văn bản lên" → `/admin/upload`, "Kiểm tra tự động" → `/eval` only if built; no user-management or chat-reading screens. Below 1024 px the sidebar collapses, the form stacks and tables become stacked cards.
- Upload (D): PDF-only dropzone (dashed `border-strong`, one file, 50 MB) → mandatory metadata form with optional "Thay thế cho" pair and two test questions → replacement confirmation → four-stage progress polled every 2 s. Success shows "Sẵn sàng" plus the unindexed-page note; failure shows "Xử lý văn bản thất bại", "Thử lại" and a detail block.
- Documents (E): real table with caption and scoped headers; Document, number, domain, effective-from, computed status, processing state, uploader email and a per-Document search-check badge (worst-question stable/warn, blank when absent; no global banner). Delete is a 44×44 control with a confirm dialog and "Không thể hoàn tác". States cover permission, offline, expiry, loading, empty and retry; copy comes from the string registry.

## Cross-Story Dependencies

- Critical path: 2.1a → 2.1b → 2.2a → 2.3a → 2.3b → 2.4 → 2.5 → 2.6a → 2.6b → 2.7/2.8; 2.2b gates 2.3b and 2.9a; 2.9b needs 2.6b and 2.9a.
- Epic 1 supplies platforms, migrations, the contract, design tokens, roles/RLS and CI (`index-sync` becomes required in 2.2b). Epic 3 consumes the seeded corpus, `GET /v1/domains`, computed `effective_status` and payload dates; Epic 4 uses frozen versions and rebuild; Epic 6 reuses ingest.
- Epics 1–2 run in parallel with a second dev agent, so stories must stand alone against stated dependencies. Slip #2 may cut 2.6b and 2.8, keeping minimal admin (sign-in, upload, seed) — but `GET /v1/domains` still ships for Epic 3. All other stories are never-cut.
