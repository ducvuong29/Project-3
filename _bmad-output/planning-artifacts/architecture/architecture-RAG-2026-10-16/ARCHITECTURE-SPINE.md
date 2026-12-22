---
name: 'Vietnamese Legal RAG with Trust Labels'
type: architecture-spine
purpose: build-substrate
altitude: initiative
paradigm: 'Pipeline-and-ports: one config-driven RAG pipeline in the API; model and index adapters behind ports; the web app is a pure renderer'
scope: 'Whole system: web/, api/, eval/, scripts/, Supabase schema, Qdrant index, the API and event-stream contract'
status: final
created: '2026-10-16'
updated: '2026-10-20'
binds: [FR-1, FR-2, FR-3, FR-5, FR-6, FR-9, FR-10, FR-11, FR-12, FR-14, FR-16, FR-17, FR-23, FR-24, FR-25, FR-26, FR-27, FR-28, FR-30, FR-31, FR-32, FR-33, FR-34, FR-35, FR-36, FR-37, FR-38, NFR-1, NFR-2, NFR-5, NFR-6, NFR-8]
sources:
  - _bmad-output/planning-artifacts/prds/prd-RAG-2026-10-14/prd.md
  - _bmad-output/planning-artifacts/prds/prd-RAG-2026-10-14/addendum.md
  - _bmad-output/planning-artifacts/project-compass.md
  - work/tools (textutil, article_pages, manifest, schema, eval_retrieval, check_pdf) and work/corpus/manifest.csv
  - work/reports/07_corpus_currency_audit.md (read only) and work/questions/v2_drafts/reviews/VERIFY-report.md (read only)
companions: []
---

# Architecture Spine: Vietnamese Legal RAG with Trust Labels

Written non-interactively. Every inference is tagged `[ASSUMPTION]`. Undecided items the PRD marks "chưa chốt" stay in Open Questions. Out of this document by the owner's decision: rate limiting and a cost cap.

## Design Paradigm

**Pipeline-and-ports.** `api/rag/pipeline.py` is the only place that turns a question into an answer. It is driven entirely by a frozen `RungConfig`. Every Rung and Baseline Arm (B0, V0 to V6, V5a/V5b, `V6_shadow`, `B_thr`, `B_prompt`) is a preset of flags, never a branch of code. Models, the search index and the store are ports with adapters.

```mermaid
flowchart LR
  subgraph Vercel
    WEB[web: Next.js, renders events only]
  end
  subgraph CloudRun[Google Cloud Run]
    API[api service: FastAPI]
    JOB[ingest job: same image]
  end
  EVAL[eval/ and scripts/: Python CLIs]
  SB[(Supabase: Auth, Storage, Postgres)]
  QD[(Qdrant Cloud free: search index)]
  LLM[Model APIs: generator, checker, embed, rerank]
  WEB -- "SSE and REST, JWT for ask; JWT+role for admin" --> API
  EVAL -- "same /v1/ask endpoint" --> API
  API --> SB
  API -- "read-only search" --> QD
  API --> LLM
  API -- "jobs.run" --> JOB
  JOB --> SB
  JOB -- "only writer of the index" --> QD
  JOB --> LLM
  EVAL --> SB
```

Dependency rule (who may import whom, inside `api/`):

```mermaid
flowchart TD
  routes --> pipeline
  pipeline --> stages
  stages --> ports
  ingest --> ports
  ingest --> text
  stages --> text
  pipeline --> contracts
  routes --> contracts
  adapters -. implements .-> ports
  eval_pkg[eval/] -. "HTTP + contracts + text only" .-> contracts
```

`web/` depends on generated types only. `eval/` and `scripts/` never import `pipeline` or `stages`.

## Invariants & Rules

### AD-1 — One pipeline, one config, Rungs are presets [ADOPTED]
- **Binds:** FR-24, FR-25, FR-26, FR-32, FR-38, NFR-5, every Rung
- **Prevents:** eval measuring a different system than the UI; a Rung implemented as a code fork
- **Rule:** `RungConfig` (Pydantic, frozen) holds: `layout` (`fixed` | `article_bc` | `none` — `none` for the no-retrieval arm B0; `article` stays a legal enum value but is no longer built, see AD-9), `dense` (bool), `sparse` (`off` | `bm25`), `tokenizer` (`word` | `syllable`), `fusion` (`none` | `rrf`), `rerank`, `rewrite`, `grounding` (`off` | `observe` | `shadow` | `enforce`; `shadow` runs the checker and logs verdicts without changing claims or Citations, eval-only, added 2026-11-21), `refusal_gate` (`off` | `score_threshold`) with `refusal_threshold` (float, set only when the gate is on), `abstain_prompt` (bool), `features` {`split_parts`, `exceptions_prompt`, `xref`, `version_select`}, `xref_cap`, pool sizes (named `retrieve_top_k`, `rerank_pool_size`), `top_k`, `context_token_budget`, model ids, temperature 0, prompt-set hash. Preset metadata (`thesis_phase`, `tuned`) lives in `rungs.yaml` next to each preset, never inside the frozen `RungConfig` (owner-approved 2026-10-22). Presets live in `api/config/rungs.yaml`: B0, V0, V3, V4, V5a, V5b, `V6`, `V6_shadow`, plus `prod` (alias of `V6`, `grounding=off`, `abstain_prompt=true`; decision 2026-11-21), and the named variants the PRD needs: `B_thr` and `B_prompt` (the PRD's B-thr and B-prompt refusal baselines, FR-38, AD-19; presets use underscores), `V5a_v4` and `V5b_v4` (thesis phase, on V4) — 13 presets in all (11 before 2026-11-21, plus `V6` and `V6_shadow`). `V6_v4` (V6 on V4, thesis phase, the `prod` switch target in Epic 5; it replaces `V5b_v4` as that target) is added with Epic 5 and makes 14. `B2`, `V1a_nofeat`, `V2_syl`, `V1a`, `V1b` and `V2` were removed on 2026-10-30 (owner decision, two steps): the reporting protocol has four comparison points B0, V0, V3, V5 (V6 instead of V5 from 2026-11-21, V5a/V5b kept as an ablation). The `tokenizer=syllable` value stays valid in `RungConfig`. `/v1/ask` takes a preset name only; `eval/` may request only named presets, never ad-hoc flags. Fusion parameters (RRF `k`) belong to the preset and to `config_hash`. A component absent at a Rung is `off`/`none`, so `V3=V0 with layout article_bc + sparse bm25 + rrf + rerank + version_select`, `V5a/V5b=V3(or V4)+grounding observe/enforce` (ablation, eval-only), `V6=V3+abstain_prompt=true+grounding=off` plus deterministic Citation resolution in `compose` (production; the B_prompt flags, AD-4), `V6_shadow=V6+grounding=shadow`, `B_thr=V3+refusal_gate=score_threshold`, `B_prompt=V3+abstain_prompt=true`. The resolved config, its hash, `git_commit`, `corpus_version` and `question_date` (AD-18) are returned in the first event and written to `pipeline_log`. `git_commit` is the commit hash (the repository exists since 2026-10-19); the `nogit:` + SHA-256 of the `api/` source tree form remains the fallback `[ASSUMPTION]`. Every preset has a `description` string in `rungs.yaml`. V3's reads "article_bc chunks + one BM25 sparse leg + RRF fusion + rerank; bundles chunking, breadcrumb, sparse leg, fusion, word segmentation and rerank (V1a/V1b/V2 removed 2026-10-30)".

### AD-2 — The backend decides content; the web renders [ADOPTED]
- **Binds:** FR-10, FR-14, FR-16, FR-17, FR-32
- **Prevents:** the UI rewording, relabelling or re-citing; a Claim without a resolvable Citation becoming visible
- **Rule:** the API sends Vietnamese answer text, gap texts, the Trust Summary text and emoji, and the display string of each Citation. `web/` may style them but never create, edit, reorder claims within a part, or recompute status. Status-step events carry codes only; UI wording is owned by `bmad-ux`. A `prod` request never emits a claim without a Citation that resolved deterministically (AD-4); its claims carry `verdict=unchecked`. The Grounding Check is never on the answer path (decision 2026-11-21). A contract test fails unless the `prod` preset has `grounding=off` and `abstain_prompt=true` (it is the alias of `V6`).

### AD-3 — Contract defined once in Pydantic [ADOPTED]
- **Binds:** FR-32, `web/`, `eval/`
- **Prevents:** hand-written TS types and eval schemas drifting from the API
- **Rule:** all request, response and stream-event models live in `api/rag/contracts.py`. The stream is a discriminated union `AskEvent` (field `type`) exposed in OpenAPI through a documentation-only route so that types are generated. `scripts/export_openapi.py` writes `openapi.json`; `web/lib/api-types.ts` is generated from it with `openapi-typescript`. CI fails on a diff. Every SSE `data:` JSON object includes `type` (equal to the SSE `event:` name), `schema_version` (integer, bumped on any breaking change), `request_id` and one global `seq` (1-based, increasing across all event types). Stream grammar: `meta`; then `status` and `parts` events; then, after `compose`, `claim` and `gap` events; then exactly one terminal event, `final`, `clarify` or `error` (`debug`, if any, precedes the terminal event). The `clarify` terminal event (FR-18) carries the clarification question, emits no claim and sets no answer_status. No `error` follows the first `claim`. `pipeline_log` is written before the terminal event. `eval/` imports `contracts.py` to validate responses.

### AD-4 — Claims stream only after compose; Citations are resolved deterministically (rewritten 2026-11-21)
- **Binds:** FR-10, FR-14, FR-16, FR-17
- **Prevents:** a draft claim visible before `compose`; a Citation that does not resolve to a retrieved Chunk in force at `question_date`; a checker on the production answer path
- **Rule:** stage order is split, retrieve, generate draft, ground (one batch call, one retry), compose, emit. `claim` and `gap` events are emitted only by `compose`, after Citation resolution (and, where the preset runs the check, after it returned). Draft text never leaves the process except in `pipeline_log`. The generator returns structured claims `{part_id, text, cited_chunk_ids}`; `cited_chunk_ids` are hints. With `grounding=off` (`prod` = V6, B0, V0 to V3, `B_thr`, `B_prompt`) `ground` is a pass-through: claims are `verdict=unchecked`. `grounding=off` is allowed for `prod`; the `prod` guard requires `prod` to be the alias of `V6` (`abstain_prompt=true`, AD-2). **Citation resolution:** a Citation is built from the generator hints `cited_chunk_ids` and kept only if the chunk was retrieved in this request and its Document is in force at `question_date` (AD-18); kept Citations are marked `source=generator`. In `prod` a claim with no resolvable Citation is not emitted, and if no `answer` claim remains for its part, that part gets `gap{kind: part_not_found}` `[ASSUMPTION: gap kind]`. This is a deterministic rule, not a checker decision. With `grounding=shadow` (`V6_shadow`, eval-only) the checker runs on the same drafts and its verdicts are logged in `pipeline_log` only; claims and Citations are exactly V6's, and an unavailable check is logged and the run continues without verdicts `[ASSUMPTION]`. With `observe` or `enforce` (V5a, V5b: the ablation, eval-only), a Citation is built only from the `support_chunk_ids` (and optional `clause`) returned by the checker and generator hints are discarded; under `enforce` a claim with no support id is dropped. Gap kinds `domain_limited` and `pages_unindexed` are notes and do not count as gaps in `status.compute`; only `part_not_found` and `claim_dropped` do. A Citation's `display` comes from one function, `format_citation()` in `api/rag/citations.py`, using `documents.title_vi`, `documents.law_id`, `documents.effective_date`, `chunks.article_title` and the clause. Under `observe` or `enforce`, if the check is unavailable after one retry, emit a single `error{code: grounding_unavailable}` and no claim; this cannot occur in `prod`, which has no check. `answer_status` is a pure function `status.compute(parts, claims, gaps)` in `api/rag/status.py`, with no model call.

### AD-5 — Supabase is the source of truth; Qdrant is a derived, disposable index
- **Binds:** FR-3, FR-9, NFR-8
- **Prevents:** data that exists only in Qdrant; a dangling citation; an unrecoverable suspended cluster
- **Rule:** text, embeddings, term counts, vocabulary and metadata are written to Supabase first. Qdrant payload holds filter fields and ids only (no chunk text); the ask path hydrates text from Supabase by `chunk_id` after fusion. Write order on upload: Supabase rows, then Qdrant points, then `documents.status=ready`. Delete order: Qdrant points first, then Supabase rows and the Storage object. Only `ingest` and `scripts/` write to Qdrant; the ask path is read-only. A hit whose chunk is missing in Supabase is dropped and logged as `sync_fault`. `scripts/rebuild_index.py` recreates any collection from Supabase with no embedding call; `scripts/sync_check.py` diffs ids and payload (all documents, or one `--doc-id`; the worker uses the scoped form) and runs after every upload, delete, replace and rebuild. The Qdrant payload field `lifecycle` (`staging`, `ready` or `retired`) is set `ready` only by the last ingest stage, and `build_filter` always requires `lifecycle=ready`; points written earlier are invisible to search. The one exception: the ingest verify stage's per-document search check may include the staging points of the Document under test via a verify-only filter (the ask path never does; owner-approved 2026-10-21).

### AD-6 — All search goes through `SearchIndex`
- **Binds:** FR-12, FR-31, NFR-8
- **Prevents:** Qdrant calls scattered through stages; a pgvector fallback that behaves differently
- **Rule:** port `SearchIndex.search(SearchQuery) -> list[Hit]` with `SearchQuery{collection, dense_vec?, sparse_vec?, sparse_name?, fusion, filter, limit_per_leg, limit}` and `upsert/delete/count/ids`. Adapters: `QdrantIndex` (primary), `PgVectorIndex` (fallback, dense plus Postgres FTS, not required for MVP). Hybrid is one Query API call: two `prefetch` legs (dense, one sparse) and `query=RrfQuery(rrf=Rrf(k=...))` with `k` from the preset. The domain filter, the question-date window (AD-18; active wherever `version_select` is on, from V3), `lifecycle=ready` and the collection's layout are always in the Qdrant `filter` when they apply, never applied after retrieval. One filter builder, `build_filter(ctx)`, serves FR-18, FR-31 and FR-37.

### AD-7 — One text function for everything; NFC first
- **Binds:** FR-2, FR-11, V3, NFR-5
- **Prevents:** ingest and query tokenizing differently; normalization mismatches in ids and regexes
- **Rule:** `api/rag/text.py` owns `nfc()`, `norm_law_id()`, `norm_article_id()` (promoted unchanged from `work/tools/textutil.py`) and `tokenize(text, tokenizer) -> list[str]` (NFC, lowercase, then underthesea word segmentation for `word` or `[0-9a-zà-ỹđ]+` syllables for `syllable`). Ingest, query building and `scripts/validate_bm25.py` all call it. No other module imports `underthesea` or calls `unicodedata`. All ids stored in Supabase and Qdrant are already normalized.

### AD-8 — Sparse vector: one `sparse_bm25` named vector, counts in Supabase, weights derived
- **Binds:** V3, NFR-8
- **Prevents:** a second sparse leg confounding V3; weights that cannot be recomputed; collisions in term ids
- **Rule:** each hybrid collection has one named sparse vector, `sparse_bm25`, with no modifier; its document weight is `tf·(k1+1) / (tf + k1·(1 − b + b·dl/avgdl))`, computed by the client from the `chunk_terms(chunk_id, tokenizer, dl, counts)` rows. There is no raw-count vector: `sparse_tf` was removed on 2026-10-16 when V2a and V2b were merged into V2. IDF is applied on the query side only: the client sends the unique query term ids, each weighted by Lucene IDF `ln(1 + (N − df + 0.5)/(df + 0.5))`, where N and df are computed from Supabase for the searched collection's ready chunks (same population as the validator: chunks of the layout with `chunk_terms` of the tokenizer, documents `ready` and not deleted; a frozen version counts all its `corpus_version_docs` members' chunks with no status/deleted filter, because the frozen collection serves every member as ready; domain/date filters never change IDF); document weights are unchanged. **Change reason (2026-11-04):** Qdrant's `Modifier.IDF` computes N and df from segment-level indexed vectors that still include soft-deleted point versions, so every rebuild, re-upsert, replace or delete inflates IDF until a segment rebuild that Qdrant neither guarantees nor exposes (upstream qdrant#6735). Live evidence: `live__article_bc__word` (5176 points) scored as if N ≈ 5744 (implied from single-term scores vs stored weights), rank agreement with `bm25s` 0.922 against the registered 0.95; with true N/df ≈ 0.998. The adapter refuses a collection whose `sparse_bm25` still has the IDF modifier. Term ids come from the append-only `vocab(tokenizer, term, term_id)` table (no hashing; ids never change, so frozen versions stay valid). Vocabulary ids come from a database sequence inside an upsert (`INSERT ... ON CONFLICT DO NOTHING`, then re-read), so concurrent jobs never give one term two ids; workers re-read terms missing from a cache. `k1`, `b`, `avgdl` are stored per `(corpus_version, layout, tokenizer)` in `corpus_versions` (one row each); defaults 1.2 and 0.75, tuned on the Dev Set only. Changing them means rerunning the rebuild script (counts to weights), never re-embedding. A live upload after a freeze uses the live version's stored `avgdl`; the next rebuild recomputes all weights. The sparse vector is queried only at Rungs with `sparse=bm25`.

### AD-9 — One collection per layout and corpus version
- **Binds:** V0, V3, FR-3, NFR-4
- **Prevents:** IDF and avgdl polluted by chunks of another layout; mixed chunk granularities in one result list
- **Rule:** chunking and breadcrumb change the embedded text, so `fixed` and `article_bc` are separate chunk sets (`chunks.layout`; the `article` layout stays in the schema but is not built since 2026-10-30, and the seed builds only `fixed` and `article_bc`, both with the `word` tokenizer). A collection holds exactly one layout and one tokenizer: `{version}__{layout}__{tokenizer}` (e.g. `live__article_bc__word`, `v1__fixed__word`, `v1__article_bc__syllable`). The `prod` preset pins layout `article_bc` and `tokenizer=word`. The product serves only the production layout (`article_bc`) from `live__article_bc__word`. The `fixed` layout is an eval-only baseline: its Chunks may span Articles and record every covered `article_id`; the FR-2 merged-Article rule applies to `article`/`article_bc` only, and `fixed` is never a product layout (owner-approved 2026-10-21). This still honors "one collection, no multi-collection fusion": a request touches exactly one collection. Experiment layouts are built from Supabase by `scripts/rebuild_index.py --layout`, kept one at a time, and dropped after measurement. Qdrant IDF is computed over the whole collection, so the domain filter does not change IDF.

### AD-10 — Corpus version = fingerprint + snapshot + git tag
- **Binds:** FR-3, FR-24, FR-29, NFR-5
- **Prevents:** eval silently running on a changed corpus; unreproducible numbers
- **Rule:** `corpus_versions(name, fingerprint, layout, tokenizer, k1, b, avgdl, built_at, snapshot_names, snapshot_paths, snapshot_sha256, git_tag, freeze_manifest_sha256, frozen_at)` (`git_tag` is null when the freeze is recorded by the SHA-256 manifest contingency) and `corpus_version_docs(name, doc_id)` written at freeze. `fingerprint` = SHA-256 over the sorted `(doc_id, content_hash, metadata)` of the member Documents plus the chunking config hash. Freeze runs in a quiet window (no queued or running job). After a freeze, deleting or replacing a member Document only tombstones it (`documents.deleted_at`: it leaves search and the UI, but rows, chunks and file stay) so the version stays rebuildable; physical purge happens only when no frozen version references it. A frozen version must contain every layout the Rungs under test need, else `error{layout_unavailable}`. `scripts/freeze_corpus.py <name>` takes a Qdrant snapshot of each used collection, downloads it and uploads the file to Supabase Storage (snapshots live on a free cluster that can be deleted), records its path and SHA-256, writes the version rows, copies `corpus/manifest.csv` to a git tag (or writes the SHA-256 freeze manifest below), and records the fingerprint in the collection's metadata. A request with `corpus_version` other than `live` restores or addresses the named collection and returns 409 `corpus_mismatch` if the fingerprint differs. `corpus_version` defaults to `live` and is accepted only on eval requests (AD-12). The snapshot is part of the freeze (owner decision 2026-10-16: most retrieval state lives in Qdrant): a freeze is complete only when each snapshot file is in Storage with its checksum recorded, and restore reads that file. Rebuild from Supabase into the named collection, accepted only if the fingerprint matches, is the fallback when the snapshot is missing, corrupt or fails to restore. Supabase Free caps a Storage file at 50 MB: a larger snapshot is gzip-compressed and, if still too large, split into parts `[ASSUMPTION: verify in week 2]`. Restore uses multipart snapshot upload rather than recover-from-URL `[ASSUMPTION: verify one round trip in week 2]`. **Git state (updated 2026-10-20):** the repository was initialised and committed on 2026-10-19 (OQ-10 resolved). Git tags are the freeze record; `scripts/freeze_corpus.py` keeps writing `freeze_manifest.json` (path and SHA-256 of `corpus/manifest.csv` and of the question and split files, a timestamp and the script hash) and stores its SHA-256 in `corpus_versions.freeze_manifest_sha256` as the contingency — the Test gate (`freeze-test-*`, AD-15 and AD-16) requires both the git tag and a matching manifest hash. Freeze timing and the eval Document set are open (OQ-1).

### AD-11 — Ingest is a job row plus a Cloud Run Job
- **Binds:** FR-1, FR-6, FR-9, NFR-7
- **Prevents:** background work frozen by Cloud Run CPU throttling; lost uploads; leftovers after failure
- **Rule:** `POST /v1/documents` validates JWT, role and metadata, inserts `ingest_jobs(state=queued)`, (and creates the `documents` row, status `processing`, after the duplicate-hash check; no other component creates it), then calls the Cloud Run Jobs `run` API for the job `ingest` with no override. The job claims the oldest `queued` row, so the API's service account needs only `roles/run.invoker`. The job claims the row with `FOR UPDATE SKIP LOCKED`, runs the stages in the Ingest Pipeline, writes `stage` and `progress`, and ends in `done` or `failed`. Each claimed row carries a heartbeat/lease; a stale lease (worker crash, SIGKILL) is reclaimable, so a dead worker never blocks a Document forever (owner-approved 2026-10-21). If the trigger call fails the row stays `queued` and `scripts/run_pending_ingest.py` (or the next trigger) picks it up. Every stage is idempotent: `chunk_id = uuid5(doc_id, layout, ordinal)`, so identical content in two Documents never shares ids, and cleanup deletes by `doc_id` only. On any failure a `finally` cleanup removes the Document row, chunks, Qdrant points and Storage object, leaving only the failed job row (`ingest_jobs.doc_id` has no foreign key) with its reason. `DELETE /documents/{id}` returns 409 while a job for that document is `queued` or `running`. Rejected: FastAPI `BackgroundTasks` (CPU is throttled after the response unless instance-based billing is paid for the whole service), Cloud Tasks (a third service for one queue). The seed script runs the same worker code locally against the same stages.

### AD-12 — Access model: signed-in ask, per-user history, admin write, privileged eval switches
- **Binds:** FR-5, FR-6, FR-9, FR-10, FR-20, NFR-1, FR-24
- **Prevents:** a client writing to Storage or tables directly; anonymous callers asking, or choosing Rungs or corpus versions; one user reading another user's conversations
- **Rule:** `/v1/ask` and the conversation routes (`GET`/`POST /v1/conversations`, `GET /v1/conversations/{id}/messages`, `DELETE /v1/conversations/{id}` and `DELETE /v1/conversations`) require a valid Supabase JWT of any signed-in role (`user`, `editor`, `admin`). `/v1/domains` and `/v1/articles/{chunk_id}` remain public: the guest home needs domains, sample questions and the label legend, and Articles are public law text. Admin routes verify the Supabase JWT signature and the `app_metadata.user_role` claim (`admin` or `editor`, same rights `[ASSUMPTION]`) in one dependency `require_admin` (the top-level `role` claim is Supabase's `authenticated` and is never read; owner-approved 2026-10-20). Postgres has RLS enabled on every table. `conversations` and `messages` carry per-user policies for the `authenticated` role (`auth.uid() = user_id`); all other tables keep no policy for `anon` or `authenticated` (deny-by-default for NFR-1). The API's service-role key still mediates all access, and the web app never holds the service-role key. The Storage bucket is private with signed URLs. The browser uploads the PDF directly to Storage with a signed upload URL issued by `require_admin`, then posts metadata (the 4.5 MB Vercel limit never applies). `rung` other than `prod`, `corpus_version`, `question_date`, `debug`, `eval_mode`, `stop_after` and `stage_cache` are honored only when the request carries `X-Eval-Key` (a secret held by `eval/`) or an admin JWT `[ASSUMPTION]`; the `B_thr` and `B_prompt` presets are reachable only with `X-Eval-Key` (AD-19, owner decision 2026-10-20). A signed-in request without those privileges that carries `question_date` has it ignored and always gets today's date (AD-18). **Changed 2026-10-19:** auth mandatory to ask, history server-side, per-user RLS on history tables (owner-approved, from UX session; reverses the earlier "not per-user RLS" wording).

### AD-13 — Document lifecycle and replacement
- **Binds:** FR-6, FR-8, FR-9, FR-4
- **Prevents:** searchable half-ingested files; a replace that loses the old law on failure; stale citations
- **Rule:** `documents.status`: `processing`, `ready`, `failed`, `replaced`, plus `deleted_at` for tombstones (AD-10). (`failed` is never persisted: the AD-11 cleanup removes the Document row, and failures are visible via `ingest_jobs.failure_code`/`detail` — owner-approved 2026-10-21.) Search sees only points whose payload `lifecycle=ready`, set by the last stage (AD-5). `law_id` (normalized document number) is unique among live documents (partial unique index `WHERE status='ready' AND deleted_at IS NULL`). Replace: the form sends `replaces_doc_id`; the new Document's points are written with `lifecycle=staging`, then in one database transaction the old row becomes `replaced` and the new row `ready`; afterwards the old points are set `retired` and deleted, and the new points are set `ready`; on failure the old one is untouched. Duplicate content hash returns the existing document. Effective status is not entered and not stored: the Admin enters `effective_date`, an optional `expiry_date` (last day in force, inclusive) and an optional `replaced_by`, and the status is computed from them for a question date (AD-18). `documents.status=replaced` is the file replacement above (same `law_id`); legal succession by another law is `replaced_by`, and both Documents stay `ready`. Legal succession on upload (owner-approved 2026-10-21): `POST /documents` may carry `succeeds_law_id` (the succeeded law's document number) plus that old Document's expiry date; one transaction sets `old.replaced_by = new.law_id` and `old.expiry_date`, and the new Document `ready` — both stay `ready`, and a failure leaves both untouched. Deletion writes `doc_events` (who, when) and removes file, chunks and points.

### AD-14 — Reuse the offline tooling; do not fork it
- **Binds:** FR-1, FR-2, FR-12, FR-27, FR-30
- **Prevents:** two article parsers, two normalizers, a second retrieval scorer
- **Rule:** `work/tools/` is promoted, not copied: `textutil.py` becomes `api/rag/text.py`; `article_pages.py` becomes `api/rag/ingest/article_index.py` (its `Article` gains the line span `start_line`/`end_line` into the cleaned stream, which the chunker needs); `check_pdf.py` becomes the text-layer gate in `api/rag/ingest/parse.py`; `manifest.py`, `schema.py`, `split.py`, `map_labels.py`, `load_zalo_vire.py`, `eval_retrieval.py` move to `eval/tools/`. Their tests move with them. `eval_retrieval.py` gains an **article mode**, which is the primary scoring: the gold unit is `(law_id, article_id)` and a debug chunk covers every Article in its `article_ids`. The PDF mode (file plus page-overlap) stays only as a secondary diagnostic, because a page often holds several Articles, and is never reported as Recall@k. Each debug chunk carries `file` (the manifest `file` name, stored as `documents.source_file`), `start_page`, `end_page`, `law_id`, `article_ids`. Seeding reads `corpus/manifest.csv`; it carries `domain`, `doc_type`, `issued_date`, `expiry_date` and `replaced_by` (OQ-4, resolved 2026-10-18), and its dates were audited on 2026-10-18 (A1/A2 summaries). `role` (core/guidance/distractor) is an informational manifest column: it stays eval-side, never enters the product schema, and is never read by retrieval, status or scoring (AD-18). Any `effective_status` label kept in the manifest is a dated annotation that no code reads.

### AD-15 — Eval uses the product endpoint; everything is logged
- **Binds:** FR-24, FR-25, FR-26, FR-33, NFR-5
- **Prevents:** a private eval path; unreproducible rows
- **Rule:** `eval/runner.py` calls `POST /v1/ask` and parses `AskEvent`s; it never imports `pipeline`. `debug=true` appends one `debug` event (retrieved chunk list per stage with rank and score); it adds data only. `eval_mode{options}` changes only prompt framing and adds `final.eval.choice`. Every ask, from UI or eval, writes one `pipeline_log` row (provenance: config hash, commit, corpus version and `question_date`; parts, claims with verdicts, status, degraded flag, timings, tokens). `eval_results` rows reference `pipeline_log.request_id`. Metrics, paired bootstrap and McNemar come from `eval/tools/eval_retrieval.py` and `eval/metrics.py`. The four tiers (smoke, dev, retrieval gate, test) are a `tier` field on `eval_runs` (definitions and split in AD-16); the Test tier refuses to run unless the git tag `freeze-test-*` exists on the current commit lineage and the SHA-256 freeze manifest recorded in `eval_runs` matches the files (AD-10). Each run also records `cost_usd` and cache hits.

### AD-16 — Eval protocol: cluster split, tiers, stage cache, `stop_after`
- **Binds:** FR-24, FR-26, FR-29, FR-30, FR-33, FR-34, FR-36, NFR-5
- **Prevents:** Dev/Test leakage; tuning that touches the Test set; paying twice for an unchanged stage; LLM calls in a retrieval-only run
- **Rule:** the split is data, not code. `eval/tools/build_split.py` builds clusters (shared gold `(law_id, article_id)`, near-duplicates at token Jaccard ≥ 0.85, manually merged repeated topics; paraphrases, follow-up turns and version pairs inherit their source's cluster) and assigns clusters to sides with a recorded seed, writing `split_manifest.json` with the script hash and its SHA-256. `verify_split.py` runs in CI and fails on any shared gold Article, shared cluster or near-duplicate pair across sides, or a smoke id outside Dev. `verify_dates.py` runs in CI and fails when an item has no `question_date`, when a gold Document is not in force on the item's `question_date` (except items with `depends_on_text_signal`, whose key facts must carry the Version Note facts), or when a `distractor_evidence` Document is in force, using `effective_status_at` of AD-18. Frozen items carry an explicit date, default 2025-06-01 (PRD FR-39). `schema.py` carries the FR-36 gold fields (including an optional ISO `question_date`), accepts `split` in {dev, test} only, and rejects items whose `review_status` is `draft` from any tier. Tiers (field `tier`): `smoke` (20–30 ids, subset of Dev), `dev`, `retrieval_gate` (= the Dev id list, run with `stop_after=retrieve`), `test` (once, retrieval included; gated by the `freeze-test-*` tag and a matching SHA-256 freeze manifest, AD-10). Eval-only request fields, honored only with `X-Eval-Key` (AD-12): `stop_after` in {`retrieve`, `rerank`, `context`}, which ends the pipeline after that stage and returns `final` with `answer_status=null` and `stopped_after` (the `debug` event is still sent), and `stage_cache` (bool, default false). The pipeline wraps each stage in one cache helper, so there is still one code path. Cache key = SHA-256 of (stage, **prefix config hash**, question id, corpus fingerprint, and from `retrieve` on the resolved `question_date`; the Question-Part split does not depend on it), where the prefix hash covers only the `RungConfig` fields, prompt hashes and model ids that the stage and the stages before it consume; the global `config_hash` is not used because it would invalidate everything on any change. The `refusal_gate` fields enter only the `gate` stage's own key, so `B_thr` reuses the V3 cache for the questions it lets through (AD-19). Cached payloads, in table `stage_cache(key, stage, payload, created_at)`: the Question-Part split (so a retrieval-only run makes no LLM call), query embeddings, the top-100 list of each retrieval leg, rerank order, the draft, and Grounding Check verdicts. V5b replays V5a: verdicts are cached by (draft hash, chunk-set hash), so V5b makes no model call. The cache is off for the product (`prod` without `X-Eval-Key`) and off for latency runs. Offline sweeps of RRF `k` and pool size use the saved legs; `k1` and `b` use `scripts/validate_bm25.py` (`bm25s`) followed by one rebuild. Run cadence is policy in the addendum §E4, not code. Each run also records a `scope`: `all` for retrieval-only runs (`stop_after=retrieve` or `rerank`) and `civil_family` (domains `dan_su`, `hon_nhan_gia_dinh`) for runs that call an LLM; the runner refuses an LLM run on `all` without an explicit override (PRD FR-39); the scoped SM-2 exception — the unanswerable items of all domains (Dev 43 / Test 63) — runs under an explicit override (owner decision 2026-10-20).

### AD-17 — Stage timings and structured-output robustness
- **Binds:** FR-24, FR-35, NFR-2
- **Prevents:** latency that cannot be attributed to a stage; a parse failure scored as an unsupported Claim
- **Rule:** `usage.timings_ms` has a fixed key set defined in `contracts.py`: `lang_check, split, tokenize, embed, qdrant, hydrate, xref, rerank, gate, context, generate_ttft, generate, ground, compose, total`, plus `time_to_first_status_ms`; `usage.tokens` is per LLM stage and `cache_hits` per stage. The clock is monotonic and server-side. `generate_ttft` is measured on the provider stream (the generator is called in streaming mode and buffered, so AD-4 still holds: draft text never leaves the process). Percentiles are computed by `eval/cost_latency.py` over sequential runs on the deployed service with `stage_cache=false`; cold start is measured separately by `eval/latency.py` against a scaled-to-zero service and is excluded from p50 and p95. Every structured model output goes through one helper, `call_structured(port, schema, prompt)`, that validates with Pydantic and retries once; after the second failure it returns a `ParseFailure`. Counts go to `usage.parse_failures` by stage and to `pipeline_log`. The pipeline maps a `ParseFailure` to a path, never to a verdict: split → single-part fallback (FR-11); ground → `error{grounding_unavailable}`; generate → `error{generation_failed}`. A `ParseFailure` is never recorded as `unsupported`, and eval keeps those items out of the SM-1, SM-2 and SM-C1 counts and lists them beside them.

### AD-18 — Question date: Effective Status is computed per question, never stored or inferred from role
- **Binds:** FR-4, FR-8, FR-18, FR-24, FR-32, FR-37, SM-6
- **Prevents:** a historical question answered with today's law, or a current one with an expired law; a stored status label that is wrong on another date; the manifest `role` leaking into retrieval or scoring; an eval run whose date cannot be reproduced
- **Rule:**
  - **Data:** `documents.effective_date` (required), `documents.expiry_date` (the last calendar day in force, inclusive; null means no known end), `documents.replaced_by` (the successor's `law_id`, nullable; needs an `expiry_date`). Nothing stores or accepts a status. One pure function, `effective_status_at(doc, d)` in `api/rag/effective.py`, returns `not_yet_in_force` if `d < effective_date`, `replaced_repealed` if `expiry_date` is not null and `d > expiry_date`, else `in_force`. The Qdrant payload holds `effective_date` and `expiry_date` (datetime indexes) and no status field. A unit test checks that `build_filter` and `effective_status_at` agree on a table of boundary dates.
  - **One name:** `question_date` is the field in the eval items, in `AskRequest`, in `meta` and in `pipeline_log`. `resolve_question_date()` takes the request value only for an eval-privileged request (AD-12); otherwise it returns today's date in Asia/Ho_Chi_Minh `[ASSUMPTION]`, and a public request that carried one has `question_date_source=today` and `ignored=true` logged. `eval/runner.py` sends the item's `question_date`; every frozen item has one (default 2025-06-01, PRD FR-39), and the run date is only a fallback for unfrozen items. The run date is fixed once per run and stored in `eval_runs.run_date`.
  - **Filter:** where `version_select` is on (V3 onward and `prod`), `build_filter(ctx)` adds `effective_date <= question_date AND (expiry_date IS NULL OR expiry_date >= question_date)` to the Qdrant `filter`. At V0 and B0 there is no window filter, but the status of every cited Document at `question_date` is still computed and logged, so SM-6 is scorable at every Rung.
  - **Historical context:** a Document outside the window is never retrieved by default. Only the FR-18 explicit-signal path (a stated year, an old-law name or number) may admit it, and its Citation then carries a `version_note`. The question date decides what is current and never disables the signal (changed 2026-10-18). Detection is rule-based in `effective.py` (`detect_version_signal(question, documents)` over manifest names, years and numbers), adds the matched repealed Document to the filter as an extra allowed id, and is logged, so it is scorable at `stop_after=retrieve`. `[ASSUMPTION, owner-approved 2026-10-22]` a year counts as a signal only next to a law name or a document number.
  - **Logging:** `meta` and the `pipeline_log` row carry `question_date` and `question_date_source` (`request` | `today`) next to the rung config hash, `git_commit` and `corpus_version`.
  - **Scoring:** SM-6, the version stratum and `verify_dates.py` call `effective_status_at` with the logged date. `role` is never read. Retrieval credit goes to the item's gold `(law_id, article_id)`.
  - **Cache:** the resolved `question_date` is part of the stage-cache key from `retrieve` on (AD-16).

### AD-19 — Refusal baselines `B_thr` and `B_prompt` are presets of the one pipeline
- **Binds:** FR-38, FR-17, FR-24, SM-2
- **Prevents:** a baseline built as a second pipeline; a threshold tuned on Test; a baseline that cannot reuse the stage cache
- **Rule:**
  - **`B_thr`** = V3 + `refusal_gate=score_threshold`. The `gate` stage runs after `rerank` and before `context`. Its score is the highest reranked score over the hits of all Question Parts `[ASSUMPTION]`. Below `refusal_threshold` it ends the run: no `generate`, no `ground`, one `gap{kind: part_not_found}` per Question Part and no claim, so `status.compute` returns `refused`. At or above it nothing changes and the run is V3. The gate works on the whole Question and cannot refuse some parts only. If rerank is unavailable (`degraded=true`) the gate is skipped and the item is listed apart.
  - **Threshold:** `eval/tools/tune_refusal_threshold.py` reads the Dev side's top reranked scores from a `stop_after=rerank` run (cached), tries every distinct score as a threshold, and keeps the one that maximizes the F1 of refusal (Dev unanswerable = positive class, Dev answerable = negative class; partial-gold items left out `[ASSUMPTION]`; ties go to the lowest threshold). It refuses to read Test items. The value is committed in the `B_thr` preset, hash-covered, and frozen with the split.
  - **`B_prompt`** = V3 + `abstain_prompt=true`: a separate prompt file in `api/prompts/` (hash-covered) tells the generator to say "không tìm thấy trong các văn bản đã tra cứu" when the documents are insufficient. Under this flag only, the structured output gains a per-part `insufficient` boolean, which `compose` maps to `gap{kind: part_not_found}` with the standard Gap text. All other claims stay `verdict=unchecked`. There is no `ground` stage.
  - **Guards:** both presets have `grounding=off` and are reachable only with `X-Eval-Key`; neither is the `prod` preset (the `prod` guard requires the alias of `V6`, AD-2; `V6` and `B_prompt` have the same flags and config hash, since the deterministic Citation resolution of AD-4 runs for every preset, so the guard is by preset name; corrected 2026-12-01).
  - **Cost:** the `refusal_gate` fields enter only the gate's own cache key (AD-16), so `B_thr` replays V3's cached drafts for the questions it lets through and costs about zero. `B_prompt` has a new prompt hash, so only generation is paid again.
  - The pre-registered comparisons (PRD FR-38, D8, changed 2026-11-21) are V6 vs `B_prompt`, V6 vs `B_thr`, V6 vs V5b and V5b vs V5a, plus the ladder pairs V0 → V3 → V6 each against B0; they use paired bootstrap 95% CIs in `eval/` (unadjusted). On Test each pair has one confirmatory test, in one Holm family of 8 at α = 0.05 (PRD §11, owner 2026-11-24): V6 vs `B_thr` SM-2, V6 vs V5b SM-12, V5b vs V5a SM-C1, V0 → V3 SM-12, V3 → V6 SM-2, V0/V3/V6 vs B0 SM-12; exact McNemar for SM-2/SM-C1, paired bootstrap p for SM-12 (`eval/metrics/compare.py`, `stats.py`). (Before 2026-11-21: V5b vs `B_thr` and V5b vs `B_prompt`.) `V6` has exactly `B_prompt`'s flags (same config hash), so V6 vs `B_prompt` is an identity check outside the Holm family, and `V6_shadow` and `V6` replay `B_prompt`'s cached generation where the prompt hash matches.

### AD-20 — Crawler source + review queue (owner decision 2026-12-23; production corpus only)
- **Binds:** FR-40, FR-41, FR-42, FR-43, FR-3, FR-6, FR-9, AD-5, AD-11, AD-12
- **Prevents:** a crawled document entering the Corpus without human review; the eval corpus or frozen artifacts changing; a crawler inside the API process; a PDF-only ingest path blocking HTML sources
- **Rule:**
  - **Where it runs:** the crawler is `api/rag/crawl/` with CLI `scripts/crawl.py`, run by GitHub Actions `.github/workflows/crawl.yml` (nightly cron + `workflow_dispatch`, existing dev secrets, a cap on new candidates per run). Never in the API process. Runner constraint: `phapluat.gov.vn` returns HTTP 403 to GitHub-hosted runners (datacenter IPs), so the nightly run needs a self-hosted runner or scheduled task on a Vietnamese IP (`CRAWL_RUNNER` repo variable, `scripts/crawl_local.sh`); without one the cron is skipped.
  - **State:** Supabase holds `crawl_candidates` (migration 0016; `portal_id` unique; status `pending|approved|rejected|ingested|failed`; metadata, `suggested_domain`, raw `relations` JSON, `already_in_corpus` (computed live from `documents` in the list/detail queries), `doc_id` after approve, `failure_code` of a failed ingest); RLS enabled with access revoked from `anon`/`authenticated`, API through the service connection (AD-12). The full HTML lives in the existing Storage bucket under `crawl/`; the DB keeps metadata and the SHA-256 only. Rejected and failed candidates re-queue only when the portal `updatedDate` or the content hash changes; a failed one can also be approved again. `suggested_domain` is keyword rules first, the relation to a corpus law only as fallback, else `khac`.
  - **Source:** HTML from `phapluat.gov.vn` (Next.js flight data, not PDF). robots.txt is respected: 1 request/second, no call to `/api/legal-documents/download`. Local-authority documents excluded by default. Relations are stored, never auto-followed.
  - **Approve:** bulk; for each candidate it inserts `documents(status='processing')` plus `ingest_jobs(queued)` exactly like the upload path (AD-11) and triggers best-effort. `documents` gains `source_kind` (`pdf|html`) and `source_url`; domain `giao_thong` is seeded (ON CONFLICT DO NOTHING).
  - **Worker:** the unchanged pipeline (AD-11, Ingest Pipeline) with a new `parse_html` returning the same `ParseResult` as `parse_pdf` (page 1); `run_fetch` reads the HTML object; the expected article count for crawled Documents comes from the candidate (`expected_articles`), the frozen CSV path stays for PDFs. That count is made by the same `parse_html`, so the verify check is self-consistency (`expected_source=parsed`, `article_check=self_parsed`), not an independent completeness gate: human review of the candidate is the gate. Approving over a `ready` document with the same law number needs an explicit `replace`; one `processing` document per law number blocks a second approve (advisory lock on `law_id`). Locally, `scripts/dev.sh` also starts a background loop that polls queued jobs (~30 s) and runs the worker once per job.
  - **Citation:** for `source_kind=html` the source link opens `source_url`, not a signed PDF URL.
  - **Rejected:** Supabase Edge Functions for the crawler or ingest. Segmentation uses Python-only `underthesea` (AD-7) and the 2 s CPU limit does not fit parse and chunk; keeping one Python pipeline also keeps eval and production on the same code.
  - **Guards:** no `corpus_versions` row is created or altered; the eval `manifest.csv` and `work/` are not read or written by the crawler.

## Ingest Pipeline (stages)

`fetch → gate → parse → chunk → tokenize → embed → persist → index → verify → ready`

| Stage | Does | Failure |
| --- | --- | --- |
| fetch | read PDF from Storage; verify SHA-256 equals `content_hash`; dedupe | job failed |
| gate | size ≤ 50 MB; ≥ 90% of non-blank pages have a text layer (`check_pdf`); list unindexed pages | reject with reason |
| parse | PyMuPDF lines, NFC, header/footer removal, Article index (`article_index.py`), chapter/section breadcrumb | job failed |
| chunk | per layout: `fixed` (token window, ignores Articles), `article` (one Article; long ones split by Khoản, tiny ones merged and the merge recorded), `article_bc` (same plus breadcrumb in embedded text). Deterministic `chunk_id = uuid5(doc_id, layout, ordinal)` | failed |
| tokenize | `tokenize()` for each needed tokenizer; upsert `vocab`; write `chunk_terms` | failed |
| embed | batch embedding API; cache by text hash | retry x2 then failed |
| persist | one transaction: chunks (with `article_title`), chunk_terms | rollback |
| index | compute sparse weights from counts and the version's `k1,b,avgdl`; upsert points | cleanup |
| verify | `sync_check` for this document; compare counts and article count against the Article index; if test questions were supplied, run them (document indexed vs not) and write the `doc_search_checks` row | cleanup |
| ready | flip `documents.status`; if replacing, retire the old document | — |

Uploaded Documents build only the production layout. `scripts/seed_corpus.py` builds every layout for the seed Corpus.

## Ask Pipeline per Rung

Stages run in this order; a stage whose flag is off is skipped. `retrieve` runs per Question Part and the hits are unioned and deduplicated `[ASSUMPTION]`.

`lang_check → rewrite(V4) → split_parts → retrieve → hydrate → xref → rerank → gate(B_thr) → context → generate → ground → compose → emit`

| Rung | layout | dense | sparse | fusion | rerank | rewrite | grounding | Features on |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B0 | none (no retrieval) | – | – | – | – | – | off | split_parts, exceptions_prompt |
| V0 | fixed | yes | off | none | off | off | off | split_parts, exceptions_prompt |
| V3 | article_bc | yes | bm25 | rrf | on | off | off | + xref, version_select |
| V4 (thesis) | article_bc | yes | bm25 | rrf | on | on | off | same |
| V5a (ablation) | as V3 | yes | bm25 | rrf | on | off | observe | same |
| V5b (ablation) | as V3 | yes | bm25 | rrf | on | off | enforce | same |
| V6 = prod | as V3 | yes | bm25 | rrf | on | off | off | same, `abstain_prompt=true`, deterministic Citation resolution |
| V6_shadow (eval-only) | as V3 | yes | bm25 | rrf | on | off | shadow | same as V6 |
| B_thr (outside the ladder) | as V3 | yes | bm25 | rrf | on | off | off | same, `refusal_gate=score_threshold` |
| B_prompt (outside the ladder) | as V3 | yes | bm25 | rrf | on | off | off | same, `abstain_prompt=true` |

- Fixed across V0 and V3: the same `context_token_budget`; chunks are added in rank order until it is full.
- Eval-only `stop_after` ends the run after the named stage (AD-16); the stage cache applies only to evaluation requests.
- `rerank` failure sets `degraded=true` and continues with the fused order (FR-23). `split_parts` failure falls back to one part and is logged (FR-11). Empty retrieval refuses without calling the generator (FR-17). Invalid structured output is retried once, then `error{generation_failed}`.
- `xref` adds same-Document Articles named by "Điều X" in retrieved Articles, one hop `[ASSUMPTION]`, logged. `version_select` is the question-date window of `build_filter` (AD-18): the Document is in force on `question_date`, which is today for a real user; an explicit year, old-law name or number admits the matching repealed Document and adds a Version Note, whether or not a `question_date` was supplied (AD-18).
- FR-19 before V4: retrieval query = current question plus the previous user questions from the last 3 turns, which the client sends (or the server reads from the stored conversation, FR-20). Conversation history is persisted server-side for display only and is never a source for the Grounding Check.
- V6 (`prod`) emits the claims whose Citations resolve, with `verdict=unchecked`; `V6_shadow` emits the same claims and logs checker verdicts apart. V5a emits every draft claim with its verdict (`observe_only=true` in the first event); V5b emits only grounded claims (both ablation, eval only). V0 to V3, `B_thr` and `B_prompt` claims carry `verdict=unchecked`; they exist for eval only.

## Contract

REST (all JSON, snake_case, `/v1`):

| Route | Auth | Purpose |
| --- | --- | --- |
| `POST /ask` (SSE) | signed-in | body `AskRequest{question, history[≤3], domain?, rung="prod", corpus_version="live", question_date?, debug=false, eval_mode?, stop_after?, stage_cache=false}` (`rung` other than `prod`, `corpus_version`, `question_date` and the last four are eval-only, AD-12); any signed-in role; `question_date` is an ISO date and absent means today (AD-18); `domain=null` means "Tất cả"; the turn is appended to the user's conversation (FR-20) |
| `GET /domains` | public | `{domains[{value,label}], corpus_as_of}` — `corpus_as_of` = `corpus_versions.built_at` of the live version |
| `GET /articles/{chunk_id}` | public | `{chunk_id, doc_id, law_id, article_ids[], article_title, doc_number, title_vi, effective_date, expiry_date, effective_status, text, clause_span?, pdf_url}` — `clause_span{clause_id?, start_char, end_char}`; `pdf_url` signed with TTL 300 s; 404 for a deleted Document |
| `GET /conversations` | signed-in | list the caller's conversations, newest `updated_at` first (`{conversation_id, title, created_at, updated_at, last_answer_status}`); conversations are created by `/ask`, not by a route |
| `GET /conversations/{id}` | signed-in | one conversation summary; another user's id is the same 404 `conversation_not_found` as a missing one |
| `GET /conversations/{id}/messages` | signed-in | messages of one conversation, oldest first, `cursor` (opaque base64url of `{created_at, message_id}`) + `limit`, `has_more`; scoped by `user_id` |
| `DELETE /conversations/{id}`, `DELETE /conversations` | signed-in | delete one conversation or all history; corresponding debug-log rows are removed or anonymized |
| `POST /documents/upload-url` | admin | signed Storage upload URL and `doc_id` |
| `POST /documents` | admin | metadata (title, document number, effective date, domain, `doc_type`, `issued_date`; optional expiry, `replaced_by`, `succeeds_law_id` with the succeeded law's expiry date, two `test_questions[]`) and `replaces_doc_id?`; returns 202 `{job_id}` |
| `GET /documents`, `GET /documents/{id}`, `GET /jobs/{job_id}` | admin | list, status, progress |
| `DELETE /documents/{id}` | admin | delete |
| `GET /documents/check?law_id=` | admin | duplicate document number (drives "Thay thế văn bản cũ?") |
| `GET /healthz` | public | liveness, also wakes the instance |

Stream events (`event:` name equals `type`; each `data:` is JSON with `schema_version`, `request_id`, `seq`):

| type | Payload | Notes |
| --- | --- | --- |
| `meta` | `rung`, `config_hash`, `git_commit`, `corpus_version`, `question_date`, `question_date_source`, `observe_only` | first event; provenance |
| `status` | `step` in {`split`,`retrieve`,`rerank`,`generate`,`check`} | code only |
| `parts` | `parts[{part_id, text}]` | |
| `retrieved` | `articles[{chunk_id, law_id, article_id, title, doc_number}]` | titles of retrieved Articles, sent before the check; no answer text |
| `claim` | `claim_id`, `part_id`, `text`, `kind` in {`answer`,`exception`}, `verdict`, `citations[{chunk_id, doc_id, law_id, article_id, clause?, doc_number, effective_date, display, version_note?}]` | `prod`: `verdict=unchecked`, every Citation resolved (AD-4); `kind=exception` never answers a Part |
| `gap` | `part_id?`, `kind` in {`part_not_found`,`claim_dropped`,`domain_limited`,`pages_unindexed`}, `text` | text begins "Không tìm thấy quy định trong các văn bản đã tra cứu" |
| `final` | `answer_status` in {`fully`,`partial`,`refused`,null}, `trust_summary{emoji,label,text}`, `suggestions[]` (static strings), `message_vi?` (non-Vietnamese turn), `status_counts{articles_checked,claims_checked,segments_retrieved,docs_retrieved}?`, `interpretation{intro,items[]}?`, `documents_searched[]?`, `corpus_as_of`, `degraded`, `usage{timings_ms, tokens, parse_failures, cache_hits}`, `stopped_after?`, `eval?{choice}` | |
| `clarify` | `question_vi` | FR-18 clarifying question; terminal event, no claims, no answer_status |
| `debug` | `chunks[{chunk_id, file, law_id, article_ids, start_page, end_page, rank, score, stage}]` | only with `debug=true` |
| `error` | `code`, `message_vi`, `retryable` | `grounding_unavailable` (not reachable in `prod`), `generation_failed`, `corpus_mismatch`, `layout_unavailable`, `internal` |

`claim` events are ordered by part order, then `seq`. A client that sees `error` discards nothing it showed, because nothing was shown before `claim` events. Conversation history is stored server-side and scoped to the signed-in user (FR-20); opening an old conversation never re-runs it, and an old answer shows "Trả lời ngày … · dữ liệu đến …" with a "Hỏi lại với dữ liệu mới" button. A stored Citation whose `GET /articles` returns 404 is shown as "Tài liệu đã bị xóa".

## Consistency Conventions

| Concern | Convention |
| --- | --- |
| Naming | JSON keys and DB columns `snake_case`; enum values lowercase snake; event `type` equals SSE `event:`; Rung names as in the PRD (`V3`), baseline presets `B_thr` and `B_prompt` (PRD B-thr, B-prompt); collections `{version}__{layout}__{tokenizer}` |
| Ids | `doc_id`, `request_id`: UUID; `chunk_id`: deterministic UUIDv5 (Ingest Pipeline, chunk stage); `law_id` via `norm_law_id`; `article_id` via `norm_article_id` (string, e.g. `15a`); `part_id`, `claim_id`: `p1`, `c1` scoped to the request |
| Dates and text | ISO 8601 (`YYYY-MM-DD` for document dates and `question_date`, UTC timestamps; "today" is the date in Asia/Ho_Chi_Minh); all text NFC at every boundary; Vietnamese user-facing strings only in `api/` message catalog `api/rag/messages_vi.py` (answer text, gaps, trust summary, errors) |
| Errors | RFC 7807-like `{code, message_vi, retryable}`; stream failures use the `error` event; HTTP 4xx for validation and auth (`unknown_rung`, `invalid_question`, `eval_mode_unavailable`), 409 for conflicts (`corpus_mismatch`, `document_exists`, `job_running`, `rung_not_available`, `conversation_busy`), 404 for `conversation_not_found`, 507 for `storage_full`; job-stage failures use `ingest_jobs.failure_code` (owner-approved 2026-10-21/22) |
| Models | each provider behind a port in `adapters/` (generator, checker, embedder, reranker); checker family must differ from the generator, enforced at config load; structured output validated by Pydantic, retried once; temperature 0 |
| Prompts | files in `api/prompts/`, versioned in git, hashed into `config_hash`; document text is always passed as quoted data |
| Config and secrets | presets in `api/config/*.yaml`; secrets only in environment (Cloud Run secrets, Vercel env); service-role key never reaches `web/` |
| Logging | one `pipeline_log` row per ask (AD-15); one `doc_events` row per upload, replace, delete; no Langfuse in MVP |
| Tests | `eval/tools/tests` and `api/tests` run in CI; contract diff check (AD-3); `sync_check` against a `test__` collection prefix |

## Stack

Seed, verified against PyPI and npm on 2026-10-16; pins updated and re-verified on 2026-10-22 (owner decision: latest versions). The code owns this once it exists.

| Name | Version |
| --- | --- |
| Python (api, eval, scripts) | 3.12 `[ASSUMPTION: pinned for image and CI parity; underthesea 9.5.0 supports 3.10 to 3.14]` |
| FastAPI / uvicorn | 0.159.1 / 0.54.0 |
| Pydantic | 2.14.1 |
| qdrant-client | 1.20.0 |
| supabase-py | 2.33.0 |
| PyMuPDF (dual: AGPL-3.0 or Artifex commercial; AGPL has no non-commercial exemption, see OQ-7) | 1.28.2 |
| underthesea | 9.5.0 |
| bm25s (validation only) | 0.3.13 |
| Next.js | 16.4.2 |
| Tailwind CSS | 4.3.3 |
| shadcn/ui CLI | 4.21.5 |
| openapi-typescript | 7.13.0 |
| React / React DOM | 19.3.1 |
| vitest | 5.0.5 |
| TypeScript | 5.9.3 |
| vite (vitest peer) | 8.3.5 |
| @types/react / react-dom / node | 19.3.0 / 19.3.0 / 24.19.2 |
| uv (Python env, workspace of `api/` and `eval/`) | current |
| Model picks (selection record `eval/runs/model-selection-2026-11-08.md`) | per addendum §B, behind adapters |
| Hosting | Vercel Hobby; Cloud Run service plus Cloud Run Job (one image); Supabase Free; Qdrant Cloud Free |

## Structural Seed

Data model (Supabase Postgres). Names and relations only; columns that are invariants are in the ADs.

```mermaid
erDiagram
  documents ||--o{ chunks : has
  chunks ||--o{ chunk_terms : has
  documents .. ingest_jobs : "processed_by (doc_id, no FK)"
  documents ||--o{ doc_events : audited_by
  documents ||--o{ doc_search_checks : checked_by
  corpus_versions ||--o{ eval_runs : pins
  eval_runs ||--o{ eval_results : has
  pipeline_log ||--o| eval_results : recorded_as
  vocab ||--o{ chunk_terms : term_ids
  domains ||--o{ documents : classifies
  conversations ||--o{ messages : has
  documents {
    uuid doc_id PK
    text law_id "unique among ready"
    text source_file
    text title_vi
    timestamp deleted_at
    text domain
    text doc_type "loại văn bản"
    date issued_date "ngày ban hành"
    date effective_date "required"
    date expiry_date "last day in force, nullable"
    text replaced_by "law_id of successor, nullable"
    text content_hash "unique"
    text status "processing ready failed replaced"
    uuid uploaded_by
    timestamp uploaded_at "who and when"
    int pages_unindexed
    int[] pages_unindexed_pages "list of unindexed pages"
    text succeeds_law_id "succeeded law number, nullable"
  }
  chunks {
    uuid chunk_id PK
    uuid doc_id FK
    text layout "fixed article article_bc"
    text article_ids "array"
    text breadcrumb
    text article_title
    text text
    int start_page
    int end_page
    halfvec dense "dimension 1024 (OQ-2 closed 2026-11-08)"
  }
  conversations {
    uuid conversation_id PK
    uuid user_id "auth.users; RLS auth.uid() = user_id"
    text title "first question, stored whole"
    timestamp created_at
    timestamp updated_at
  }
  messages {
    uuid message_id PK
    uuid conversation_id FK
    uuid user_id "RLS auth.uid() = user_id"
    text role "user or assistant"
    text content
    text answer_status "label: fully partial refused, nullable"
    text error_code "nullable"
    jsonb citations
    jsonb answer_payload "versioned replay schema"
    date corpus_as_of
    timestamp created_at
  }
  doc_search_checks {
    uuid check_id PK
    uuid doc_id
    text question
    text expected_article
    boolean hit_before
    boolean hit_after
    int rank_before
    int rank_after
    text status
    timestamp checked_at
  }
```

Qdrant payload per point (no text), point id = `chunk_id`:

```text
doc_id, law_id, article_ids[], domain (keyword index),
lifecycle (staging|ready|retired), effective_date, expiry_date (datetime indexes; the question-date window, AD-18)
vectors: dense (cosine), sparse_bm25 (no modifier; IDF is applied on the query side)
```

Deployment and environments: one production stack (Vercel project, Cloud Run service and job in one region near Singapore `[ASSUMPTION]`, one Supabase project, one Qdrant cluster). Development uses a second free Supabase project (`dev`) and the same Qdrant cluster with collection prefixes `dev__` and `test__`, so dev ingest can never touch live `law_id` uniqueness or Storage; no local Supabase (rejected for RAM). Operations: migrations are SQL files in `api/db/migrations/` applied by a script before deploy; CI builds one image (with `GIT_COMMIT`), deploys the service and the job, and runs the contract-diff and unit tests; Supabase Free has no point-in-time backup, so `scripts/` includes a nightly-on-demand `pg_dump` of metadata plus the Storage PDFs and `corpus/manifest.csv` in git are the recovery set; Storage objects with no `documents` row (orphans from abandoned signed uploads) are purged by `scripts/sync_check.py --purge-orphans`; `pipeline_log` is purged after the thesis defense and on request by `request_id` (PRD §8). Demo readiness (NFR-7) is `scripts/wake_services.py`: PASS/FAIL ping of Supabase, Qdrant and the local API; `--recover` runs `sync_check.py --version dev`, and only if out of sync `rebuild_index.py --version dev` plus `sync_check.py` again (same collections; a suspended Qdrant cluster is resumed by the owner in the console). `scripts/demo_snapshot.py` takes a checksummed snapshot (metadata dump, Storage PDFs, manifest) and runs the restore drill on the local Supabase stack and `test__`. The demo runs on localhost against `dev` Supabase and `dev__` collections (owner 2026-12-17). No Cloud Scheduler keep-alive and no `min-instances` setting are part of demo readiness (the demo is local; owner 2026-12-17). CORS allows only the Vercel origin and local dev.

Repository layout:

```text
web/                    Next.js app; lib/api-types.ts is generated, lib/sse.ts parses AskEvent; routes: / (chat), /admin (documents), /eval (dashboard: admin-only, read-only over the Supabase eval tables — parallel workstream, not on the critical path, target before week 3–4 when the first V0 numbers arrive)
api/
  app/                  FastAPI: routes/, deps/auth.py
  rag/                  contracts.py, config.py, pipeline.py, stages/, status.py, text.py, messages_vi.py
    ingest/             parse.py, article_index.py, chunk.py, sparse.py, worker.py (job entrypoint)
  adapters/             llm, embed, rerank, search_index (qdrant, pgvector), store (supabase)
  config/               rungs.yaml, models.yaml
  prompts/              versioned prompt files
  db/migrations/        SQL
  tests/  Dockerfile
eval/                   runner.py, metrics.py, cost_latency.py, latency.py, prices.yaml, grading/ (sample, agreement), questions/, runs/ ;
                        tools/ = promoted work/tools plus build_split.py and verify_split.py
scripts/                seed_corpus, rebuild_index, sync_check, freeze_corpus, validate_bm25,
                        export_openapi, run_pending_ingest, wake_services
corpus/                 manifest.csv (git-tagged at each freeze; the SHA-256 freeze manifest stays as the contingency)
work/                   existing offline workspace, kept as history after promotion
_bmad-output/           planning artifacts
```

## Capability → Architecture Map

| Capability | Lives in | Governed by |
| --- | --- | --- |
| Corpus seed, FR-1 | `scripts/seed_corpus.py`, `api/rag/ingest/` | AD-11, AD-14 |
| Chunking, FR-2 | `ingest/chunk.py`, `article_index.py` | AD-9, AD-14 |
| Freeze, FR-3 | `scripts/freeze_corpus.py`, `corpus_versions` | AD-10 |
| Admin auth and upload, FR-5, FR-6 | `deps/auth.py`, `routes/documents.py`, `worker.py` | AD-11, AD-12, AD-13 |
| Effective status and versions, FR-4, FR-8, FR-18, FR-37 | `build_filter`, `effective.py`, `documents` | AD-13, AD-18, Ask Pipeline |
| Refusal baselines, FR-38 | `stages/gate.py`, `rungs.yaml`, `tune_refusal_threshold.py` | AD-1, AD-19 |
| Delete, FR-9 | `routes/documents.py` | AD-5, AD-13 |
| Ask, parts, retrieve, FR-10 to FR-13 | `pipeline.py`, `stages/` | AD-1, AD-6 |
| Domain filter, FR-31 | `build_filter` | AD-6 |
| Citations, grounding, status, FR-14 to FR-17 | `stages/ground.py`, `compose.py`, `status.py` | AD-2, AD-4 |
| Degraded mode, FR-23 | `stages/rerank.py` | AD-1 |
| Eval harness and metrics, FR-24 to FR-30, FR-33 to FR-36 | `eval/`, `stage_cache` | AD-14 to AD-17 |
| Eval dashboard (visualisation) | `web/` route `/eval`, reads the Supabase eval tables | AD-15, AD-16 |
| One contract, FR-32 | `contracts.py`, `web/lib/api-types.ts` | AD-2, AD-3 |
| Rebuildable index, NFR-8 | `scripts/rebuild_index.py`, `sync_check.py` | AD-5, AD-6, AD-8 |
| Model portability, NFR-6 | `adapters/` | Consistency Conventions |

## Open Issues

### Hybrid retrieval rung (V2a and V2b merged 2026-10-16; folded into V3 2026-10-30)

Result: the owner merged the pair into one Rung, later folded into V3. It is implementable on Qdrant with a single sparse vector. Conditions, encoded in AD-1, AD-8 and AD-9:
1. **One named vector, `sparse_bm25`.** No `sparse_tf`, no raw-count leg, so no second set of weights to keep consistent.
2. **Query side:** unique query term ids weighted by Lucene IDF from Supabase ready-chunk statistics (changed 2026-11-04, AD-8); the collection has no modifier. RRF is rank-based, so the score scale is harmless.
3. **V0 → V3 is not one component.** It bundles per-Article chunking with breadcrumb, a sparse leg, RRF fusion, word segmentation (touching only the sparse leg) and reranking. The owner accepts this; the report states it and does not credit the gain to BM25 alone. The flag-only Dev run `V2_syl` that would have isolated segmentation was removed on 2026-10-30, so the report states that segmentation is not isolated. The tokenizer is a `RungConfig` field and vocabulary rows are keyed by tokenizer (AD-8).
4. **Not comparable to earlier V2a/V2b figures** (none exist under the Qdrant design).
5. **Verification needed before any V3 claim:** the IDF is the Lucene-style `ln(1 + (N − n + 0.5)/(n + 0.5))`, now computed by the client from Supabase statistics; validate the ranking against `bm25s` with `method="lucene"` on identical tokens, same `k1`, `b`, no filter `[ASSUMPTION]`. Report rank agreement. If it does not match, investigate the cause (stale statistics, `avgdl` drift, tokenization), report the measured agreement and document any remaining difference.
6. **Obsolete:** the V2b timebox, the "V2b slips, `bm25` rejected by config, V3 and V5 use `sparse=tf`" fallback, and the `V2a`/`V2b` sub-arm comparisons. `bm25` is always valid.

### Open questions

- **OQ-1** Freeze timing: open (PRD OQ11). The eval Document set and legal reference date were decided on 2026-10-18: all 49 manifest Documents, law as of 2025-06-01 (PRD FR-39). Owner: Vượng, before the first V5 run. The mechanism is fixed (AD-10).
- **OQ-2** Embedding model and dimension: **closed 2026-11-08** (owner): `Qwen/Qwen3-Embedding-8B` at 1024 via DeepInfra, so `halfvec(1024)` and the `dense` vector config are unchanged. Query-side instruction prefix lives in `models.yaml` and is part of `config_hash`.
- **OQ-3** Snapshots on the free tier are supported (manual, via API). Still to confirm in week 2: one upload-restore round trip, that the snapshot file fits the 50 MB Supabase Storage limit (compress or split if not, AD-10), and that the free cluster runs Qdrant 1.16 or later (collection metadata). If metadata is unavailable, the fingerprint is stored in `corpus_versions` only.
- **OQ-4 — resolved 2026-10-18 (one domain-value detail open).** `corpus/manifest.csv` now has `domain`, `expiry_date` and `replaced_by`; all 49 rows carry `domain` and `effective_date`, 17 carry `replaced_by`, and 32 have no expiry date (open-ended). The dates were audited on 2026-10-18 against official and secondary sources (`work/questions/v3_work/legal_verify/A1-summary.md`, `A2-summary.md`); the audit's corrections for the consolidated texts (`03/VBHN-VPQH`, `07/VBHN-VPQH`, `26/VBHN-VPQH`) and the successor of `60/2014/QH13` are applied. Two caveats are recorded rather than resolved: `100/2015/QH13` keeps the nominal text window 2016-07-01 to 2017-12-31 with `effective_status = superseded_text` (the audit found the original text never took effect; no evaluation item cites it), and the manifest uses 13 distinct `domain` values — the 12 legal domains plus `khac` (2 Documents) — so confirm that `khac` is seeded as a filter value or mapped `[ASSUMPTION]`. The manifest `effective_status` label remains a dated annotation that no code reads.
- **OQ-5** Exact context token budget, pool sizes and `top_k`; set at the week-4 checkpoint and then fixed per AD-1.
- **OQ-6** Closed: Supabase Free allows 50 MB per file and signed upload URLs last 2 hours, matching FR-6.
- **OQ-7** PyMuPDF licence: AGPL-3.0 applies to a publicly reachable service. Options are to publish the repository under AGPL-compatible terms (the project is open source), buy the Artifex licence, or swap the parser for pypdfium2 or pdfplumber behind `parse.py`. Decide before any public launch (PRD §8 already flags it); no AD depends on PyMuPDF specifics except `article_index.py` using its text order.
- **OQ-8** Resolved 2026-10-18; counts filled 2026-10-19: all domains are split; retrieval-only tiers run on all questions, LLM tiers on the Civil–Family slice (PRD OQ13, FR-39; AD-16). The frozen set has 1,566 items (Dev 527, Test 1,039, smoke 24); the Civil–Family slice is 672 (Dev 231, Test 441). Counts per type, source and domain: `work/questions/README_eval_v2.md` (v3 update).
- **OQ-9** Resolved 2026-10-18 (owner): both baselines are adopted as the presets `B_thr` and `B_prompt` (PRD OQ14, FR-38; AD-1, AD-19). Still open inside them: the `B_thr` threshold value, which is tuned on Dev when V3 runs.
- **OQ-10** Resolved 2026-10-20: the repository was initialised and committed on 2026-10-19; git tags are the freeze record and the Test gate also requires the SHA-256 freeze manifest to match (AD-10). The `freeze-test-*` tag itself is still to be created before the first Test run.

## Deferred

- Langfuse tracing; pgvector fallback adapter implementation (the port exists, the adapter is built only if Qdrant fails).
- Citation presentation, status-step wording, reminder text: `bmad-ux`.
- Clause-level highlight format returned by `GET /articles` (field names beyond `clause?`).
- Tiny-Article merge and long-Article split thresholds: set in week 3 against the Article index; recorded per merge.
- Table handling (vision LLM), V4 internals, cross-law references: thesis phase. (OCR of the 6 scanned files is no longer needed: text-layer copies replaced them on 2026-10-18.)
- RAGAS and AI-judge wiring: `eval/grading/`. The sampling and agreement tooling is specified in addendum §E2 (FR-28); the AI judge grades the whole sample and the author grades a blind calibration sample of 50–100 Claims (changed 2026-10-30; the second human grader was removed).
- Observability beyond `pipeline_log`: out of scope for MVP.

## Assumptions Index

- Retrieval runs per Question Part, hits unioned.
- Query sparse vector: unique term ids weighted by Lucene IDF from Supabase ready-chunk statistics of the searched collection (AD-8), identical for every Rung with `sparse=bm25`.
- `X-Eval-Key` or admin JWT gates `rung`, `corpus_version`, `debug`, `eval_mode`.
- Admin and editor roles have the same rights (PRD).
- The Lucene-style IDF is now computed by the client (2026-11-04, AD-8); the rank-agreement test against `bm25s` still runs in week 6.
- One snapshot upload-restore round trip works on the free tier (week 2).
- Python 3.12 pinned for image and CI parity.
- Region near Singapore for Cloud Run, Supabase and Qdrant.
- One-hop cross-reference expansion (PRD).
- Domain values come from a seeded `domains` table.
- Fixed `avgdl` per corpus version; live uploads reuse it until the next rebuild.
- A corpus snapshot fits the 50 MB Storage limit, or can be compressed or split (week 2).
- Near-duplicate threshold of token Jaccard ≥ 0.85 for the cluster build.
- Cached stage outputs are the outputs of record, because DeepSeek is not strictly deterministic at temperature 0.
- Stage-cache keys use a prefix config hash per stage, not the global `config_hash`.
- "Today" for `question_date` is the date in Asia/Ho_Chi_Minh; a public request carrying `question_date` has it ignored.
- `expiry_date` is the last day in force, inclusive; `replaced_by` needs an `expiry_date`.
- *Replaced 2026-10-18:* explicit old-law signals are honored whether or not a `question_date` is supplied; detection is rule-based (AD-18).
- `B_thr` gates at the Question level on the highest reranked score; partial-gold items are left out of its tuning; ties go to the lowest threshold.
- `B_prompt` reports insufficiency in a structured per-part field, not by string match.
- `git_commit` is the commit hash; the `nogit:` + source-tree SHA-256 form remains the fallback.

## Changelog

- **2026-12-23 — crawler source and review queue** (owner decision; PRD addendum §I, FR-40 to FR-43; `spec-crawler-review-queue.md`). **AD-20** added. No change to AD-1 to AD-19, the eval protocol or frozen artifacts. Earlier entries unchanged.
- **2026-12-17 — demo runs on localhost** (owner decision, Story 4.7a; PRD NFR-7). **Deployment and environments:** demo readiness is the `wake_services.py` checklist plus `demo_snapshot.py`; the Cloud Scheduler keep-alive and `min-instances=1` demo requirement are dropped. Earlier entries unchanged.
- **2026-12-01 — confirmatory tests for the Test run** (owner decisions 2026-11-24, Story 4.6b; PRD §14). **AD-19:** Holm family of 8 on Test with exact McNemar / paired bootstrap p; `V6` and `B_prompt` share flags and config hash, so their pair is an identity check and the `prod` guard is by preset name. Earlier entries unchanged.

- **2026-11-21 — Grounding Check leaves the answer path; production = V6** (owner decisions D1–D9; PRD §14; `sprint-change-proposal-2026-11-21.md`). **AD-1:** `grounding` gains `shadow`; presets 11 → 13 (`V6`, `V6_shadow`); `prod` is an alias of `V6`, `grounding=off`; `V6_v4` is a thesis-phase preset added with Epic 5 (total 14 once added). **AD-2:** "a `prod` request never emits a claim whose `verdict != grounded`" and the test "`prod` has `grounding != enforce`" replaced by "`prod` has `grounding=off` and `abstain_prompt=true`; claims carry `verdict=unchecked`". **AD-4:** rewritten: Citations come from generator hints after deterministic resolution (retrieved, in force at `question_date`); `grounding=off` is allowed for `prod`; `grounding_unavailable` cannot occur in `prod`. **AD-19:** pre-registered pairs per D8. **Ask Pipeline:** rows `V5b = prod` → `V6 = prod`, V5a/V5b marked ablation, `V6_shadow` added. **Contract:** `claim` note `prod`: `verdict=unchecked`; `error` list note. Earlier entries unchanged.

- **2026-11-16 — freeze gate:** Test tier requires tag AND manifest match (owner decision, story 4.1 spec review).

- **2026-11-13 — self-service account deletion cut; conversation routes pinned** (owner decision, Story 3.13a). Contract: `deletion_in_progress` removed from the error list; `POST /conversations` removed (asks create conversations); `GET /conversations/{id}` added; `conversation_not_found` (404) added; messages are paged with an opaque cursor. `/ask` returns 404 `conversation_not_found` for a `conversation_id` the caller does not own and appends each completed turn (user + assistant message) to history in one transaction, backfilling `pipeline_log.message_id`. Deleting one conversation or all history anonymizes the matching `pipeline_log` rows (`question`, `user_id` null; `request_id` kept). No account-deletion route and no Supabase Auth admin call.

- **2026-10-30 (c) — V1a, V1b and V2 removed** (owner decision; `sprint-change-proposal-2026-10-30-b.md`). **AD-1:** presets 17 → 11; V3 carries `article_bc` chunks, BM25 + RRF, rerank and `version_select`; preset descriptions updated. **AD-6, AD-8, AD-9:** bindings point to V0 and V3; the seed builds two chunk sets (`fixed`, `article_bc`) instead of four. Ask Pipeline table: V1a, V1b, V2 rows removed. Open Issues item 3 reworded for V0 → V3. This supersedes the "Dev retrieval-only diagnostic" wording of the entry below. Code follow-ups: `SEED_LAYOUTS` in `api/rag/ingest/stages.py` and the `Rung` enum in `api/rag/contracts.py` (Story 3.2).

- **2026-10-30 (b) — grading by an AI judge calibrated by the author** (owner decision; PRD §14, `sprint-change-proposal-2026-10-30-grading.md`). `eval/grading/` wiring note updated: the judge grades the whole sample, `agreement.py` reports human–AI kappa on the calibration sample, and there is no human–human kappa. No AD changed.

- **2026-10-30 — evaluation protocol reduced to four comparison points** (owner decision; PRD §14, `sprint-change-proposal-2026-10-30.md`). **AD-1:** presets 17 → 14; `B2`, `V1a_nofeat` and `V2_syl` removed. Ask Pipeline table: `V2_syl` row removed. Open Issues item 3: segmentation is no longer isolated. V1a, V1b and V2 stay as presets and run only as Dev retrieval-only diagnostics. No other AD changed. Code follow-up: the `Rung` enum in `api/rag/contracts.py` still lists the three removed names (Story 3.2).

- **2026-10-20 — owner decisions from the epic-review session.** AD-3/Contract: new terminal event `clarify` (FR-18) and `layout_unavailable` added to the error list; data model: `documents` gains `doc_type` and `issued_date`, new `doc_search_checks` table, the ER diagram no longer implies an `ingest_jobs` FK (AD-11 rule); the ingest verify stage runs the optional test questions; `POST /documents` carries the new metadata fields; account deletion uses the Supabase Auth service-role flow (AD-12); git-repository references updated (repo exists since 2026-10-19; OQ-10 resolved); Consistency conventions collection naming corrected to `{version}__{layout}__{tokenizer}`. The AD-12 vs AD-19 `X-Eval-Key` gating conflict was resolved the same day (owner): `B_thr`/`B_prompt` are reachable only with `X-Eval-Key`. SM-2 scope: all 63 Test unanswerable items (scoped FR-39 exception with an explicit `scope` override, AD-16).

- **2026-10-19 (c)** — owner-approved changes from the UX session (`ux-RAG-2026-10-19`). **AD-12 rewritten:** `/v1/ask` and the conversation routes require a signed-in Supabase JWT (any role); `/v1/domains` and `/v1/articles/{chunk_id}` stay public; RLS is enabled on every table, with per-user policies on `conversations`/`messages` (`auth.uid() = user_id`) and deny-by-default elsewhere. The Contract table gains the conversation routes, the data model gains `conversations`/`messages`, and the FR-19 note no longer says the server holds no conversation state. No other AD changed.

- **2026-10-19 (b)** — owner decisions after the frontend/deployment discussion. Web layer stays **Next.js + Vercel** (Streamlit was evaluated for the whole UI, including Community Cloud as host, and rejected on UX grounds; it is not part of the stack). `web/` gains an `/eval` dashboard route: admin-only, read-only over the Supabase eval tables, a **parallel workstream** that does not block `api/` (target: before week 3–4). NFR-7: a Cloud Scheduler warm ping of `GET /healthz` every ~5 minutes is **always on** (near-zero cost); `min-instances=1` is **reserved for the defense-demo window** and switched on by the owner when the demo date approaches, off again afterwards. No AD behaviour changed.

- **2026-10-19** — consistency pass after the v3 corpus update. OQ-4 marked resolved: `corpus/manifest.csv` has `domain`, `expiry_date` and `replaced_by` on all 49 rows (32 open-ended, 17 with a successor) and the dates were audited on 2026-10-18 (A1/A2); AD-14 updated from "must gain" to the present state. Recorded caveats: the `100/2015/QH13` nominal text window and the `khac` domain value.
  - **Phase 2 (counts):** OQ-8 counts filled from the frozen set — 1,566 items (Dev 527 / Test 1,039 / smoke 24); Civil–Family 672 (Dev 231 / Test 441). No AD behaviour changed.

- **2026-10-18 (b)** — PRD FR-39 and FR-18 change. AD-18: explicit old-law signals no longer depend on the absence of `question_date`; rule-based `detect_version_signal`. AD-16: `verify_dates.py` requires a date on every frozen item and exempts `depends_on_text_signal` items; LLM tiers use the Civil–Family slice, retrieval tiers all questions. OQ-1 partly and OQ-8 fully resolved. The 6 scanned files were replaced by text-layer copies, so OCR leaves the Deferred list.

- **2026-10-18** — amended after the owner decisions of 2026-10-18 (PRD §14, FR-37, FR-38); the memlog has the matching entries.
  - **New AD-18:** `question_date` and Effective Status computed per question from `effective_date`, `expiry_date` and `replaced_by`; the Qdrant filter by date is explicit; `role` is informational; the date is eval-gated, logged and part of the cache key.
  - **New AD-19:** `B_thr` and `B_prompt` are presets (gate stage, Dev-only threshold tuning, prompt flag). **AD-1:** new `RungConfig` fields and presets. **OQ-9 resolved.**
  - **Amended in place:** AD-6 (filter wording), AD-10 (git prerequisite, `freeze_manifest_sha256`), AD-12 (`question_date` is eval-only), AD-13 (status no longer entered), AD-14 (manifest columns), AD-15 and AD-16 (freeze fallback, `question_date` in logs, schema, `verify_dates.py`, cache key), AD-17 (`gate` timing key). Ask Pipeline, Contract, data model, payload, capability map and open questions updated. **New OQ-10** (git repository). Rate limiting and a cost cap remain out of the document.

- **2026-10-16 (b)** — amended after the stack and eval review (`reviews/stack-eval-review-2026-10-16/`) and owner decisions.
  - **AD-1, AD-7, AD-8, Ask Pipeline, Contract, payload, Open Issues:** V2a and V2b merged into V2; `sparse` is `off | bm25`; `sparse_tf` removed; presets `V2` and `V2_syl`; `rungs.yaml` descriptions; the V2b timebox/fallback text is obsolete.
  - **AD-10:** the Qdrant snapshot stays in the freeze and its file is stored in Supabase Storage (path and SHA-256 recorded); rebuild plus fingerprint is the fallback; 50 MB file-size check added to OQ-3.
  - **AD-12, AD-14, AD-15:** `stop_after` and `stage_cache` are eval-only switches; article-id scoring is primary and the page mode is a diagnostic; runs record `cost_usd` and cache hits.
  - **New AD-16:** cluster split, tiers, stage cache keyed by prefix config hash, `stop_after`, V5b replay. **New AD-17:** fixed per-stage timing keys, TTFT, cold start measured apart, `call_structured` with one retry, parse failures never scored as unsupported.
  - **Open questions added:** OQ-8 (re-split scope), OQ-9 (two proposed baselines, awaiting decision). Rate limiting and a cost cap remain out of the document.
