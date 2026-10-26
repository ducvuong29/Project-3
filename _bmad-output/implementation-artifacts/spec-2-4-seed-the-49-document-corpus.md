---
title: 'Story 2.4: Seed the 49-Document Corpus'
type: 'feature'
created: '2026-10-26'
status: 'done'
baseline_commit: 'c7d49cbf0079d484c9975570267a06b8901c2985'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The evaluation corpus does not exist in the live system: nothing fills Supabase/Qdrant from the 49 manifest documents, no `domains` table exists, `corpus_versions` has no `live` rows, and nothing records what was seeded. Trust labels and reproducible evaluation depend on this corpus being complete, accountable and resumable.

**Approach:** A local CLI `scripts/seed_corpus.py` (run by the Operator, never via HTTP) reads the promoted `corpus/manifest.csv`, preflights fail-fast (manifest shape, dates, domains, duplicates, PDF readability), seeds 13 domains idempotently, then ingests each PDF through the same `worker.run_job` stage pipeline with `SEED_LAYOUTS`, indexing only the production collection. After all 49 documents are ready it recomputes `avgdl` for the four built `(layout, tokenizer)` pairs into the `live` `corpus_versions` rows and writes `reports/seed_corpus.md`. Re-runs converge: ready documents are skipped, crashed documents resume, and a persisted embed cache keeps re-embeds at zero.

## Boundaries & Constraints

**Always:**
- Read `corpus/manifest.csv` (promoted copy, committed) — never `work/` at runtime.
- Ingest each PDF through the exact stage functions via `worker.run_job` (spy-tested); no second parser/chunker; no HTTP API calls.
- Build `fixed`/`article`/`article_bc` × `word` + `article_bc` × `syllable` chunk sets in Supabase; index only `live__article_bc__word`; no experiment collections.
- Preflight fails before any write (0 DB rows, 0 points, 0 storage objects): missing or corrupt PDF, duplicate normalized `law_id`, wrong column count, invalid dates, domain outside the 13.
- Map metadata only: `source_file`, `title_vi`, normalized `law_id`, `doc_type`, `issued_date`, `effective_date`, `domain`, `expiry_date`, `replaced_by`, `uploaded_by=OPERATOR_EMAIL`; never read `role`/`effective_status`.
- Seed 13 domains idempotently (12 legal + `khac`).
- After seed: exactly one `live` `corpus_versions` row per built `(layout, tokenizer)` with `k1=1.2`, `b=0.75`, `avgdl` = mean `dl` of that chunk set; report at `reports/seed_corpus.md` (49 documents, 13 domains, 4,885 actual articles, two exceptions, six scans `ocr_used=false`, actor `OPERATOR_EMAIL`).
- Resume: `ready` document → skip; `processing` → resume its job; missing → re-insert and run. The embed cache persists across runs, keyed by embedding config, so already-embedded content costs 0 embed calls.
- Job rows follow the claim shape: the seed sets `state='running'`, increments `attempts`, and refreshes `lease_expires_at`/`heartbeat_at` before calling `run_job` (the mark/heartbeat filters require `state='running'`); on resume it force-expires its own stale lease first.
- The seed runs with `app_env='prod'` so `parse_collection_name` accepts `live__...`; the runbook requires `APP_ENV=prod`.
- Embedder: OpenAI `text-embedding-3-large` with `dimensions=1024` (owner decision 2026-10-26, temporary until the week-2 bake-off; a later model change is a config swap + idempotent re-seed, never a re-migration). Key from `OPENAI_API_KEY`; base URL from `OPENAI_BASE_URL` (default `https://api.openai.com/v1`).
- `OPERATOR_EMAIL = 'operator@rag.local'` (sentinel, owner decision 2026-10-26) in `documents.uploaded_by` and the `upload` `doc_event` actor; pipeline-internal events (`article_count_check`, `chunk_merge`) keep their pinned `system` actor.

**Never:** create experiment collections; write into `work/`; edit `work/corpus/manifest.csv`; commit secrets (provider API key via env); write anything when preflight could have caught it.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Happy path | 49 valid manifest rows + 49 readable PDFs | 49 ready documents, 4 chunk sets each, 13 domains, 4 live rows with avgdl, report written | N/A |
| Missing manifest | `corpus/manifest.csv` absent | exit 2 with path message | preflight, before any write |
| Missing PDF | row's file not in `--pdf-dir` | exit 2, nothing written | preflight |
| Corrupt PDF | PDF that cannot open | exit 2, nothing written | preflight |
| Duplicate law_id | two rows normalize to one `law_id` (incl. a 2025 reuse of `01/VBHN-VPQH`) | exit 2, nothing written | preflight |
| Bad row | wrong column count / invalid date / domain outside 13 | exit 2, nothing written | preflight |
| Kill mid-run | some documents `processing`, job rows present | re-run resumes jobs, converges to 49 ready, no duplicate chunks/points, 0 embed calls for cached content | resume logic |
| Re-run when done | all 49 `ready` | skips all, domains not duplicated, report refreshed | skip logic |
| Doc-level ingest failure | gate/embed/etc. failure on one PDF | job row failed, other docs continue, exit 1, failure in report | per-doc isolation |
| Embed API errors | OpenAI 429/timeout (retries exhausted) or 400 dimension mismatch | job fails `embed_failed`, other docs continue, exit 1 | per-doc isolation |
| Law_id without expectations row | manifest `law_id` absent from the frozen CSV | exit 2, nothing written | preflight cross-check |

</frozen-after-approval>

## Code Map

- `scripts/seed_corpus.py` -- NEW, following `scripts/sync_check.py` / `scripts/rebuild_index.py` conventions: argparse, `main(argv, environ, deps) -> int` with injectables, module docstring + exit-code table (0 done / 1 doc failures / 2 input / 4 unavailable), `sys.path.insert` + `os.environ` loading. Preflight includes a law_id ↔ expectations cross-check. Job lifecycle: insert `queued` → `claim_next` (or set the claim shape itself: `state='running'`, `attempts+1`, fresh lease/heartbeat) → `run_job` with `app_env='prod'`; resume force-expires its own stale lease before claiming. Post-pass: INSERT the three non-indexed pairs' `live` rows (k1=1.2, b=0.75) + a plain UPDATE (bypassing the fill-once `WHERE avgdl=0` guard) for `live__article_bc__word`.
- `api/rag/ingest/stages.py` -- reuse unchanged: `SEED_LAYOUTS` (L95–100) already defines the four seed pairs; `DEFAULT_LAYOUTS` (L93); `load_document` (L154), `run_fetch` (L182), `run_parse` (L207), `run_chunk` (L242), `run_tokenize` (L266), `run_embed` (L352), `run_persist` (L400), `run_index` (L468, fill-once avgdl upsert L451–455, `_avgdl` L458), `run_verify` (L853), `run_ready` (L1135), `run_cleanup` (L1216). EXTEND `EmbedCache` (L314–327) with `save(path)`/`load(path)` JSON persistence incl. an embedding-config header.
- `api/rag/ingest/worker.py` -- `run_job` (L312) callable in-process (needs pre-inserted `documents` + `ingest_jobs` rows); `WorkerDeps` (L148–162: `layouts`, `index_target`, `embed_cache`, …); `_validate_layouts` (L456) already accepts seed layouts with the production target; do NOT reuse `_default_deps` (L483–493, raises) or `main` (L496, queue path) — the seed builds deps itself.
- `api/rag/ports.py` -- `ObjectStore` protocol (L259): add `put(path, data)`; add `EmbedderUnavailable` (only `SearchIndexUnavailable`/`ObjectStoreUnavailable` exist today); `Embedder` protocol (L270) unchanged.
- `api/adapters/object_store/supabase.py` -- add `put` via `self._bucket.upload` with `{"upsert": "true"}` inside `_mapped_errors` (resume re-uploads must not raise); `api/adapters/object_store/fake.py` -- `FakeObjectStore` gains `put` and records `created_at` so `list()` ordering stays intact.
- `api/adapters/embed/openai.py` -- NEW: real Embedder adapter over httpx only (no OpenAI SDK; boundary test), calling `{base_url}/embeddings` with `model` and `dimensions` from config; raises `ports.EmbedderUnavailable` on 429/timeout so `run_embed`'s existing retry contract applies. Base URL comes from `OPENAI_BASE_URL` env (config loader rejects unknown keys, so it cannot live in `models.yaml`). `api/config/models.yaml` embedding section becomes `provider: openai`, `model: text-embedding-3-large`, `dimension: 1024` (keeps the OQ-2 marker; the bake-off may replace it); `api/tests/test_models_config.py` pins (L28–38) must be updated to the new values. Key from `OPENAI_API_KEY` env; add both variables to `.env.example`.
- `api/db/migrations/0008_domains.sql` -- NEW: `public.domains(name text PRIMARY KEY)`; RLS + revokes mirroring 0006/0007 (load `supabase-postgres-best-practices` before writing); seed fills 13 values `ON CONFLICT DO NOTHING`. No FK from `documents.domain` — app-side validation only.
- `corpus/manifest.csv` -- NEW committed copy of `work/corpus/manifest.csv` (22-column header + 49 data rows, verbatim promote; `role`/`effective_status` are kept in the file but never read), promoted once per runbook.
- `corpus/cache/` -- gitignored embed-cache JSON (default `--cache-file corpus/cache/embed_cache.json`), saved after each document.
- `reports/seed_corpus.md` -- NEW at seed time; follow `reports/README.md` conventions incl. a "Mốc dữ liệu" section.
- Tests: `api/tests/test_seed_corpus.py` NEW (load `python-testing-patterns`); `api/tests/test_migrations.py` adds 0008; `tests/test_repo_layout.py` adds `scripts/seed_corpus.py` + `corpus/manifest.csv` (keep `corpus/.gitkeep`); `tests/test_corpus_manifest.py` NEW counts 49 data rows + header.
- Runbook: `_bmad-output/implementation-artifacts/story-2-4/runbook.md` NEW (format per `story-1-1/runbook.md`); documents `--pdf-dir` = `work/raw/pdfs`, env vars, promote command, evidence.
- Do not touch: `work/` contents, `corpus/expectations/article_counts.csv` (frozen), the 2.3 stage semantics, `api/rag/index_sync.py`.

## Tasks & Acceptance

**Execution:**
- [x] `api/db/migrations/0008_domains.sql` -- NEW -- `domains` table + RLS so the seed can fill the 13 values idempotently.
- [x] `api/rag/ports.py` + `api/adapters/object_store/supabase.py` + `fake.py` -- add `ObjectStore.put` (upsert) + `EmbedderUnavailable` -- the seed uploads each PDF so `run_fetch` stays the single fetch path.
- [x] `api/rag/ingest/stages.py` -- extend `EmbedCache` with `save`/`load` (config header) -- resumable seed with 0 re-embeds.
- [x] `api/adapters/embed/openai.py` + `api/config/models.yaml` (embedding section: openai / text-embedding-3-large / 1024) + `api/tests/test_models_config.py` pin updates -- NEW real Embedder adapter -- the seed produces real vectors.
- [x] `corpus/manifest.csv` -- promoted copy (header + 49 rows), committed -- product code reads only this path.
- [x] `scripts/seed_corpus.py` -- NEW -- preflight → domains → per-doc `run_job` (`SEED_LAYOUTS`, production target) → avgdl post-pass → report; injectables + exit codes.
- [x] `api/tests/test_seed_corpus.py` -- NEW -- preflight fail-fast matrix, stage-function spy, only-production-indexed + no experiment collections, avgdl post-pass values, domains idempotent, resume convergence, embed-cache reuse, `01/VBHN-VPQH` pin, 283 exception.
- [x] `api/tests/test_migrations.py` + `tests/test_repo_layout.py` + `tests/test_corpus_manifest.py` -- guards: migration 0008, new script + manifest file, 49-row manifest count.
- [x] `.gitignore` -- add `corpus/cache/` -- cache never committed. `.env.example` gains `OPENAI_API_KEY` and `OPENAI_BASE_URL` (no secret values).
- [x] `_bmad-output/implementation-artifacts/story-2-4/runbook.md` -- NEW -- operator steps + evidence.

**Acceptance Criteria:**
- Given `corpus/manifest.csv`, when read, then it has the 22-column header plus exactly 49 data rows, and product code reads only this path.
- Given a manifest row pointing at a missing or corrupt PDF, when preflight runs, then the seed exits non-zero before writing anything (0 DB rows, 0 points, 0 objects).
- Given two rows normalizing to one `law_id` (e.g. a 2025 row reusing `01/VBHN-VPQH`), when preflight runs, then the seed exits non-zero and writes nothing.
- Given a wrong column count, an invalid date, or a domain outside the 13 values, when preflight runs, then the seed exits non-zero and writes nothing.
- Given a valid row, when the seed maps metadata, then `documents` gets `source_file`, `title_vi`, normalized `law_id`, `doc_type`, `issued_date`, `effective_date`, `domain`, `expiry_date`, `replaced_by`, `uploaded_by=OPERATOR_EMAIL`; `role`/`effective_status` are never read; `01/VBHN-VPQH` pins the BLHS 2017 title with `issued_date=2017-07-10`.
- Given the seed runs, when domains are seeded, then `domains` holds exactly the 13 values and a re-run adds no duplicates.
- Given `--pdf-dir`, when the seed runs, then PDFs are read from that directory and a missing directory fails with a path message (the runbook pins `work/raw/pdfs`).
- Given 49 PDFs, when the seed runs, then each file goes through the exact 2.3a/2.3b stage functions (spy test comparing function identity), not via the HTTP API, with no second parser/chunker.
- Given the Rungs config, when the seed runs, then the `fixed`/`article`/`article_bc` × `word` and `article_bc` × `syllable` chunk sets exist in Supabase, only `live__article_bc__word` is indexed, and no experiment collection exists afterwards.
- Given the six scanned documents (`guid_53-2022`, `guid_105-2021`, `guid_75-2022`, `guid_326-2016`, `dist_74-2024`, `dist_28-2026`), when the seed runs, then all six pass the ≥90% text-layer gate with their existing text layer and the report records `ocr_used=false`.
- Given the seed finishes, when article counts are checked against `corpus/expectations/article_counts.csv`, then every document matches or carries the `exception_reason` read from the frozen CSV, the exception list is exactly BLDS 2005 (777/775) and 283/2026/NĐ-CP (66, missing Điều 17/67), and the report totals are 4,885 actual / 4,887 expected.
- Given the seed is killed mid-run, when it is re-run, then there is no half document: it converges to 49 ready rows with no duplicate chunks/points and 0 embed calls for content already in the cache.
- Given the seed finishes, when `corpus_versions` is read, then exactly one `live` row exists per built `(layout, tokenizer)` with `k1=1.2`, `b=0.75` and `avgdl` equal to the mean `dl` of that chunk set.
- Given the seed finishes, when `reports/seed_corpus.md` is read, then it records 49 documents, 13 domains, per-document actual counts, the totals (4,885 actual / 4,887 expected), the two exceptions, the six scan results, and actor `OPERATOR_EMAIL`.

## Implementation Notes

- 2026-10-26, implementation round 1 (implementer agent, fresh context): all ten tasks landed — migration 0008 (domains + deny-by-default RLS), `ObjectStore.put` (upsert) + `EmbedderUnavailable` in ports/adapters, `EmbedCache` JSON persistence with config header, the OpenAI embedder adapter (httpx only, index-sorted, normalized, `EmbedderUnavailable` on every API/transport failure), models.yaml pinned to openai/text-embedding-3-large/1024 (OQ-2 marker kept, test pins updated), the byte-verbatim promoted `corpus/manifest.csv`, `scripts/seed_corpus.py` (preflight → domains → per-doc claim-shape + `run_job` with SEED_LAYOUTS → avgdl post-pass → report, exit 0/1/2/4, injectables), 41 seed tests + guards, `.env.example`/`.gitignore`, and the story-2-4 runbook. Verification independently re-run by the orchestrator against the local pgvector PG: api suite **987 passed / 3 skipped**, root suite **113 passed**. The real 49-document seed against live Supabase/Qdrant/Storage/OpenAI was not run (operator step; runbook section 8 stays `pending`). The seed reads PDFs via `--pdf-dir` (runbook pins `work/raw/pdfs` per the frozen AC) and never imports work/ code or data artifacts.

## Spec Change Log

## Review Triage Log

Pass 1 (2026-10-26) — layers: blind-hunter (BH, 23 findings), edge-case-hunter (E, 10), verification-gap (V, 3 gaps pre-verified + 2 other):

- V-1/BH-16 — `SupabaseObjectStore.put` is exercised only through the fake (`StubBucket` has no `upload`); dropping the upsert arg or the error wrapper keeps the suite green while a real-storage resume would abort exit 4 — medium, pre-verified: test_object_store.py is the only module constructing the real adapter and never calls upload. → patch (stub `upload` + put tests mirroring remove/download).
- V-2 — the scanned-report test pins one done row; the skipped→pass branch and five of six prefix matches are unprotected, so a typo in `SCANNED_FILES` or a dropped skipped-status renders wrong evidence with green tests — low, pre-verified. → patch (second-run skipped-row assertion + six-prefix matching).
- V-3 — avgdl is verified only in a single-document universe, so a per-document-mean regression is indistinguishable from the global mean — low, pre-verified. → patch (two-document seed test with differing chunk statistics).
- V-4/E-7 — `cache or EmbedCache.load(...)` treats an injected empty `EmbedCache` as falsy (`__len__`) and silently replaces it — low, pre-verified: no test passes a non-None cache. → patch (`if cache is None`).
- V-5/BH-19 — runbook/docstring claim an embeddings outage exits 4, but mid-job embed failures fail the job (exit 1); the `EmbedderUnavailable` branch in `_classify` only fires at adapter construction — low, pre-verified. → patch (correct docstring + runbook exit table).
- BH-1 — embedder provider selection is inert (only the OpenAI adapter is ever built; `_check_env`'s `openai_key` entry is dead; the config test still says "placeholders") — low: a non-OpenAI provider swap needs code anyway (NFR-6 adapters), and adding a dispatch factory now is speculative complexity; the shipped values are the owner-pinned temporary model. → reject-low.
- BH-2 — one `httpx.Client` per embed request discards connection reuse — low: one-shot operator CLI, hundreds of batches is still minutes not hours; client lifecycle ownership is more than a direct correction. → reject-low.
- BH-3/E-9 — response indices are sorted but never validated as an exact 0..n-1 permutation, so a duplicate+missing index pair would mispair vectors — low, verified: the count check alone cannot catch it. → patch (permutation assert + test).
- BH-4 — no backoff or `Retry-After` handling on 429 — low: the three-attempt contract is frozen 2.3a stage semantics; the corpus embed volume is far below OpenAI rate limits; the fix would edit frozen code. → reject-low.
- BH-5 — a revoked key or wrong model first surfaces per-document after DB rows and Storage objects exist (up to 49 failed jobs) — medium, verified: `connect` only checks the key is non-empty. → patch (one-input ping before any write, exit 4, with a call-count-aware test).
- BH-6a — `EmbedCache.load` admits NaN/Infinity (json + isinstance both allow them), which breaks the halfvec cast mid-persist — low, verified. → patch (`math.isfinite` guard + test).
- BH-6b/E-8 — the cache header omits `OPENAI_BASE_URL` and `normalize`, so a base-URL or normalize config change silently reuses vectors from the old setting — low: operator-controlled, rare, and the consequence is mild similarity drift, not corruption; the fix widens the save/load signature. → reject-low.
- BH-7 — the cache is fully rewritten after every document including skips, and the runbook's "does not pay twice" overstates the guarantee for the interrupted document — low, verified. → patch (save only on non-skipped outcomes; soften the runbook wording).
- BH-8a — `document.page_count` sits outside the error-handled block, so a lazily-failing PyMuPDF error escapes as a traceback instead of exit 2 — low, verified. → patch (move the access inside the protected block).
- BH-8b — PDF bytes are re-read between preflight and ingest (TOCTOU) and the pymupdf check is a "second parser" — false on the parser claim (an open-and-count validation extracts no text; parse remains the single extraction path) and reject-low on TOCTOU (local CLI; the ingested bytes' hash is computed from the same bytes uploaded, so the row is self-consistent).
- BH-9a — preflight lacks `issued_date <= effective_date` — reject-low: the real manifest's VBHN rows deliberately violate the naive rule (work tooling carries the VBHN exception), and no downstream consumer derives status from issued_date.
- BH-9b/E-3 — no duplicate `content_hash` preflight; the unique content-hash index then aborts the run mid-write with exit 4 — low, verified. → patch (hash every PDF in preflight, reject duplicates, exit 2).
- BH-9c/E-5 — a `file` cell with `..` or an absolute path escapes `--pdf-dir` — low, verified. → patch (reject cells where `Path(file).name != file`).
- BH-10 — `_claim_job` force-expires any live lease, so a concurrent holder could lose the job — low: the 2.3b attempts-fence ownership guard makes the loser's marks/cleanup no-ops, no real worker exists yet, and the freeze quiet-window covers the future case. → reject-low.
- BH-11/E-10 — `update_avgdl` runs even when documents failed, writing fewer than four rows while the report still lists them (frozen intent: recompute after all 49 ready); the conflict branch never reasserts k1/b — medium, verified (E-10 filed as claim). → patch (gate on zero failures, SET k1=1.2/b=0.75 in the conflict branch, treat <4 pairs as failure).
- BH-12/E-1 — a ready document is skipped without metadata/PDF reconciliation — rejected: the frozen AC pins converge-by-skipping, and the runbook documents the deliberate-restart path; reconciliation is a feature beyond the intent.
- BH-13 — the runbook's failed-job check can never pass after a recovered failure (failed job rows survive cleanup by design) and there is no live-running-job check — low, verified. → patch (scope the query to jobs of current documents; add a running-jobs check).
- BH-14 — the report's scanned section hardcodes "all six pass" regardless of outcomes — low, verified. → patch (derive the sentence from the six outcomes).
- BH-15 — the report lacks input-level evidence (manifest sha, PDF digests, embed counts, base_url) — rejected: the frozen AC pins the report fields; adding more is a feature, not a defect.
- BH-17 — the root test's `_norm` diverges from the seed's normalizer and CRLF drift passes the verbatim check — reject-low: the divergence cannot mask the frozen 49-row data (both normals pass today), CRLF normalization is deliberate for git checkouts, and CI's PDF absence is by design; the manifest-only checks do run in CI.
- BH-18 — httpx is a dev-only dependency of a shipped module — false: `uv.lock` shows httpx is a direct dependency of `supabase` (main dep), so the no-dev image resolves it transitively; the pre-existing storage adapter already relies on this, and the seed never runs inside the image.
- BH-20 — the seed test module imports across test modules and its `live` fixture skips whenever the dev DB holds a seeded corpus — reject-low: cross-module imports match the repo's existing test pattern, and the skip is the deliberate never-clobber-live-corpus guard; the five uncovered preflight branches are real gaps. → patch (add pdf_empty, manifest_unreadable, expectations_invalid, expectations_duplicate, expectations_law_id to the parametrized matrix).
- BH-21 — spec/status/planning docs out of sync — split: housekeeping (Implementation Notes, sprint-status) handled now; the compass/AGENTS pointer updates edit owner-gated planning/agent-context files. → defer (owner action).
- BH-22 — the "never `work/` at runtime" rule contradicts the runbook's `--pdf-dir work/raw/pdfs`; the cost estimate ignores the four layouts — rejected per rule (fix would edit this build's spec): the frozen AC itself pins the runbook pdf-dir value, so the constraint's intent is "no work/ code or data imports"; the $1 estimate is the right order of magnitude even at four layouts' volume.
- BH-23 — manifest provenance notes (source_url roots for 259/283; the dist_100 note) disagree with strict reproducibility — defer: the manifest is frozen owner data; raising it is the owner's call, not this story's code.
- E-2 — a manifest row whose law_id exists as a ready document with a different source_file fails `run_ready`'s unique ready-law_id index on every re-run (no exit-2 signal) — low, verified: preflight only checks within-manifest duplicates. → patch (post-connect, pre-write check against ready documents, exit 2).
- E-4 — `csv.Error` (NUL byte, oversized field) escapes preflight as a traceback — low, verified: only OSError is caught around the reader. → patch (catch csv.Error → SeedError manifest_invalid).
- E-6 — `_avgdl` includes chunks of replaced/processing documents, drifting from the indexed set — low, verified: no documents join in the query. → patch (filter `status='ready' AND deleted_at IS NULL`).

## Design Notes

- Single ingest path: the seed uploads each PDF to Storage via the new `ObjectStore.put` and lets `run_fetch` read it back, so seeded documents are identical to future uploads, cleanup/delete flows stay consistent, and the spy test covers all ten stages. Cost: one corpus round-trip to Storage, acceptable for a one-time seed.
- The seed inserts one `ingest_jobs` row per document and runs `worker.run_job` in-process; failure isolation matches the worker contract (a failed job leaves only its job row after cleanup).
- avgdl: `run_index` fills avgdl only while 0 and only for the indexed target, so after ingestion only `live__article_bc__word` exists with a stale value; the seed's post-pass INSERTs the three non-indexed pairs' `live` rows (k1=1.2, b=0.75) and plain-UPDATEs the target row with the true mean per `(layout, tokenizer)` chunk set, satisfying `_check_preconditions` before any rebuild/sync check.
- Job lifecycle: the worker's progress marks and heartbeat filter on `state='running'` + `attempts`, so the seed never hands `run_job` a `queued` row — it claims each seed job (`claim_next`) or writes the same shape itself, and on resume force-expires its own stale lease first (equivalent to waiting out the 5-minute lease, but deterministic). The seed passes `app_env='prod'` because `parse_collection_name` rejects `live__...` in any other environment.
- Embed cache: `EmbedCache` gains JSON file persistence with a config header (provider/model/dimension); a changed embedding config invalidates the cache, so a later bake-off re-seed re-embeds instead of reusing stale vectors. Saved after each document.
- 4,885 actual vs 4,887 expected: owner decision 2026-10-26 (recorded in 2.3b); the epics.md wording "4.885" is the actual total, consistent with the frozen expectations CSV.
- Embedder (owner decision 2026-10-26, "dùng tạm"): OpenAI `text-embedding-3-large` at `dimensions=1024` fits the pinned `halfvec(1024)` with no re-migration; `models.yaml` keeps the OQ-2 marker so the week-2 bake-off may replace it by config swap + idempotent re-seed (the embed cache is config-keyed). Vietnamese quality sits slightly below bge-m3, but the hybrid (dense + BM25) + rerank pipeline absorbs most of the gap; corpus cost is ~$1 on the operator's existing OpenAI key.
- The `domains` table is created in this story because no migration defines it yet; Epic 3's `/v1/domains` consumes it. The 13 values live in the manifest; the seed, not the migration, inserts them.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests` -- expected: green (local PG via `DATABASE_URL`; `QDRANT_URL` optional → fake index).
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- expected: green (root layout + manifest-count tests).
- Real seed per `story-2-4/runbook.md` (Operator env: `DATABASE_URL`, `QDRANT_URL`, `APP_ENV=prod`, `OPENAI_API_KEY`, optional `OPENAI_BASE_URL`; `PYTHONUTF8=1` on Windows) -- expected: exit 0, then `uv run --project api python scripts/sync_check.py` exits 0; `reports/seed_corpus.md` shows 49 / 13 / 4,885.

**Skills to load before implementation:** `supabase-postgres-best-practices` (migration 0008), `qdrant-search-quality` (index/collection assertions), `python-testing-patterns` (new api tests).
