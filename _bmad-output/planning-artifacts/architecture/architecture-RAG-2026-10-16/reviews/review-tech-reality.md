# Review: technical reality check of ARCHITECTURE-SPINE.md

Date checked: 2026-10-16. Method: PyPI JSON API, npm registry, vendor docs fetched live. Spine not edited.
Confidence tags: CONFIRMED (primary source read), PARTIAL (primary source silent on a detail), UNCONFIRMED (only secondary source or none).

## Verdict
The stack and platform claims are largely correct. No blocker. Four items need a spine correction or an explicit decision: the AGPL rationale, snapshot durability, the stale Python 3.12 rationale, and the IAM role for Cloud Run job overrides.

## Findings (by severity)

### F1 [MEDIUM] PyMuPDF "AGPL, accepted: private non-commercial" rationale is wrong
- Claim (Stack table): AGPL accepted because the project is private and non-commercial.
- Reality: PyPI metadata for pymupdf 1.28.2 says "Dual Licensed - GNU AFFERO GPL 3.0 or Artifex Commercial License". AGPL has no non-commercial exemption. Its network clause (section 13) applies when users interact with the program over a network. `/v1/ask` is public and the ingest job runs in the same image as the API. Whether PyMuPDF counts as remotely interacted with (it runs only in the admin ingest path) is arguable, but the stated reason does not hold.
- Correction: publish the API source under AGPL-compatible terms, buy the Artifex licence, or isolate parsing behind a permissive library (pypdfium2, pdfplumber). Record the real reason.
- Source: https://pypi.org/project/PyMuPDF/ (license field).

### F2 [MEDIUM] Qdrant snapshots on the free tier are not a durable freeze
- Claim (AD-10, OQ-3): `freeze_corpus.py` takes a snapshot per collection and stores `snapshot_names`; free-tier support "to confirm".
- CONFIRMED: free tier supports "Only manual snapshots and restores via API" (https://qdrant.tech/documentation/cloud/create-cluster/). The create-snapshot endpoint exists (api.qdrant.tech). OQ-3 can be closed as "supported, manual".
- Gap 1 (UNCONFIRMED, secondary sources only): restore on Cloud via recover-from-URL reportedly does not work because outbound traffic is blocked; use multipart upload of the snapshot file. Qdrant's backups page only shows `file:///qdrant/snapshots/...` recovery.
- Gap 2 (CONFIRMED): free clusters are suspended after 1 week of inactivity and deleted after 4 weeks. Snapshots live on the cluster, so a deleted cluster takes the "frozen" snapshot with it. The AD-10 fallback (rebuild from Supabase, verify fingerprint) is the real durable path, not the fallback.
- Correction: make freeze = download snapshot to local or Storage plus fingerprint, and treat rebuild-and-verify as primary. Test one upload-restore round trip in week 2.
- Capacity: free tier is 1 GB RAM, 0.5 vCPU, 4 GB disk; two sparse vectors plus dense, up to 3 layouts, must fit (NFR-4 already to be recomputed).

### F3 [LOW-MEDIUM] Python 3.12 pin rationale is stale
- Claim: "3.12 pinned for wheel availability of underthesea dependencies; local machine has 3.14".
- Reality: underthesea 9.5.0 is `py3-none-any`, `requires_python >=3.10`, classifiers list 3.10 to 3.14. Its only compiled dependency, `underthesea_core` 3.3.2, ships cp310 to cp314 wheels (Windows, macOS, manylinux, musllinux). So 3.14 is supported. 3.12 is fine but the reason is wrong. All other pinned Python packages require >=3.10 (supabase >=3.9).
- Correction: reword the reason (image/CI parity) or drop the pin; aligning local to 3.12 via uv is optional. Not verified: grpcio and numpy wheels on 3.14 (qdrant-client deps).
- Sources: https://pypi.org/pypi/underthesea/9.5.0/json, https://pypi.org/pypi/underthesea-core/3.3.2/json.

### F4 [MEDIUM] Cloud Run Jobs run with env overrides needs more than Invoker
- Claim (AD-11): API calls the Cloud Run Jobs `run` API with `JOB_ID`.
- CONFIRMED: `POST https://run.googleapis.com/v2/{name}:run`, body `overrides.containerOverrides[].env[]` (merged with existing env), plus `args`, `taskCount`, `timeout`. https://docs.cloud.google.com/run/docs/reference/rest/v2/projects.locations.jobs/run
- Gap: per https://docs.cloud.google.com/run/docs/execute/jobs, `roles/run.invoker` allows basic execution only; execution with overrides needs `roles/run.developer`. The spine names no role; the API service account gets 403 with only Invoker. Alternative: send no override and let the job claim the oldest `queued` row (it already uses SKIP LOCKED).

### F5 [LOW] Qdrant IDF vs bm25s lucene: formula matches
- Claim (Open Issue 7, Assumptions): Qdrant IDF equals `ln(1 + (N - n + 0.5)/(n + 0.5))`.
- CONFIRMED by the Qdrant 1.10 release post: IDF = ln((N - n + 0.5)/(n + 0.5) + 1), N = documents in the collection, n = documents with a non-zero value for that term, computed at collection level, updated on streaming writes. https://qdrant.tech/blog/qdrant-1.10.x/ This equals the bm25s `lucene` idf. The assumption can be downgraded to "confirmed formula".
- Keep the empirical rank-agreement test: docs say nothing on per-shard/segment behaviour or on filtered queries; the `(k1+1)` numerator in the spine weight is a constant factor (harmless); bm25s stopword/stemming options must be off. The Qdrant vectors docs page does not state the formula; the blog is the only primary source found.

### F6 [LOW] Qdrant feature claims: confirmed, state the version floors
- Multiple named sparse vectors per collection: CONFIRMED (sparse since v1.7.0). https://qdrant.tech/documentation/concepts/indexing/
- `modifier: idf` per sparse vector: CONFIRMED (1.10 post).
- Query API `prefetch` + RRF: CONFIRMED. Current docs show `models.RrfQuery(rrf=models.Rrf(k=..., weights=...))` (parametrised RRF from 1.16, weighted from 1.17). The spine's `FusionQuery(RRF)` is the older form and still exists; prefer `RrfQuery` so `k` is explicit and hashed into `config_hash` (Open Issue 2 needs identical RRF params). https://qdrant.tech/documentation/concepts/hybrid-queries/
- Collection-level metadata: CONFIRMED, since v1.16.0, settable at create and PATCH. https://qdrant.tech/documentation/concepts/collections/ The server version of the free cluster was not verified; confirm it is >= 1.16.
- Point id UUID: CONFIRMED (uint64 or UUID; hyphenated accepted).
- Datetime payload index: CONFIRMED. Create payload indexes before ingest for filterable HNSW benefit; send RFC 3339 strings.

### F7 [LOW] Supabase Storage and pgvector claims: confirmed
- 50 MB per file on Free: CONFIRMED ("For Free projects, the limit can't exceed 50 MB"; bucket limits cannot exceed it). https://supabase.com/docs/guides/storage/uploads/file-limits and pricing page. OQ-6 can close on this. Other Free limits: 1 GB storage, 500 MB database, 5 GB egress, project paused after 1 week of inactivity.
- Signed upload URLs: CONFIRMED. Valid for 2 hours (fixed); supabase-py/storage3 2.32.0 has `create_signed_upload_url` and `upload_to_signed_url`. https://supabase.com/docs/reference/javascript/storage-from-createsigneduploadurl
- halfvec: CONFIRMED. pgvector >= 0.7.0; stored up to 16,000 dims; HNSW/IVFFlat index up to 4,000 dims (vector only 2,000). https://github.com/pgvector/pgvector Supabase's installed pgvector version was not checked.
- Sizing risk (not a claim error): 500 MB database with chunk text, `chunk_terms` and halfvec duplicated across up to three layouts and two tokenizers; recompute once the embedding model is chosen.

### F8 [INFO] Cloud Run CPU throttling: confirmed
- "With request-based billing, CPU is only allocated during request processing"; instance-based billing allocates CPU outside requests. AD-11's rejection of BackgroundTasks is correct. https://docs.cloud.google.com/run/docs/configuring/cpu-allocation

### F9 [INFO] Library versions: all match registries on 2026-10-16
fastapi 0.143.2, uvicorn 0.54.0, pydantic 2.14.1, qdrant-client 1.19.1, supabase 2.32.0, pymupdf 1.28.2, underthesea 9.5.0, bm25s 0.3.13 (PyPI latest); next 16.4.1, tailwindcss 4.3.3, shadcn 4.21.5, openapi-typescript 7.13.0 (npm latest).
- Next 16.4.1: node >=20.9, React 18.2 or 19 peers. shadcn CLI needs node >=20.18.1 (stricter).
- shadcn officially supports Tailwind v4 and React 19 (https://ui.shadcn.com/docs/tailwind-v4). Tailwind v4 targets modern browsers only.
- openapi-typescript 7.13.0 peer `typescript ^5.x`; a TypeScript 6 toolchain would warn. Not checked which TS the Next scaffold uses.

## Not verified
- Free-cluster Qdrant server version and snapshot upload on free tier (secondary sources only).
- Qdrant IDF behaviour per shard/segment and with filters.
- grpcio and numpy wheels on Python 3.14.
- Supabase's installed pgvector version.
