# Story 2.4 Runbook — Seed the 49-Document Corpus

- Spec: `_bmad-output/implementation-artifacts/spec-2-4-seed-the-49-document-corpus.md`
- Baseline commit: `c7d49cbf0079d484c9975570267a06b8901c2985`
- Owner/operator: Vượng
- Executor: Operator (local CLI on the operator machine; never the HTTP API)
- Target: the live corpus in Supabase + Qdrant (`APP_ENV=prod`, collection `live__article_bc__word`)
- Result: **NOT YET RUN IN THIS ENVIRONMENT.** The implementation and its local test evidence are complete (section 9); the real seed and its acceptance evidence (section 8) remain an operator step.

## 0. Evidence rules

1. Every numbered step gets one status line: `PASS` or `FAIL`.
2. A `PASS` carries the real command output (at minimum the exit code and the report lines quoted in section 8). Never paste a secret value into this file or git.
3. A blocked step is recorded `FAIL` with the failing command and the operator action that unblocks it. Never fabricate output.
4. `reports/` is gitignored; `reports/seed_corpus.md` is a local artifact. Copy the quoted evidence into the section 8 table before the report is overwritten by a later run.
5. The seed writes the live corpus. Run it against the intended `DATABASE_URL`/`QDRANT_URL` pair only (they are a fixed pair; see `.env.example`).

## 1. Preconditions

| Item | Value / check |
| --- | --- |
| Python | 3.14 project, run through `uv` |
| Windows shell | Set `PYTHONUTF8=1` before any Python command (Vietnamese output) |
| Database | Target Supabase/Postgres reachable; migrations through `0008_domains.sql` applied |
| Qdrant | Target cluster reachable (`QDRANT_URL`, optional `QDRANT_API_KEY`) |
| Storage | Private bucket `rag-corpus-store` exists (or `STORAGE_BUCKET` names another) |
| Embeddings | `OPENAI_API_KEY` with access to `text-embedding-3-large` |
| PDFs | `work/raw/pdfs/` holds every `file` named in `corpus/manifest.csv` (gitignored) |
| Manifest | `corpus/manifest.csv` committed, 22 columns + 49 rows |

Apply the migrations (idempotent; the ledger records what is already applied):

```bash
uv run --locked --project api python scripts/migrate.py --dir api/db/migrations
# expected: applied 0008_domains.sql on the first run, or "applied 0 migration(s)" afterwards
```

## 2. Promote the manifest (only when it changes)

`corpus/manifest.csv` is the product copy; product code never reads `work/`. It is a byte-verbatim copy of the owner-approved `work/corpus/manifest.csv` (CRLF preserved), so promote with a copy and verify bytes:

```bash
cp work/corpus/manifest.csv corpus/manifest.csv
cmp work/corpus/manifest.csv corpus/manifest.csv && echo IDENTICAL
# expected: IDENTICAL
```

PowerShell equivalent:

```powershell
Copy-Item work/corpus/manifest.csv corpus/manifest.csv -Force
if ((Get-FileHash work/corpus/manifest.csv).Hash -eq (Get-FileHash corpus/manifest.csv).Hash) { "IDENTICAL" }
```

Do not edit either file by hand; a manifest change needs the owner's approval and a re-promote.

## 3. Environment

Load the operator environment (secrets from the local secret store / shell, never from git):

```bash
set -a; . ./.env; set +a
export APP_ENV=prod
export PYTHONUTF8=1
```

| Variable | Required | Value |
| --- | --- | --- |
| `APP_ENV` | yes | `prod` (any other value exits 2; `live__` collections are refused elsewhere) |
| `DATABASE_URL` | yes | Supabase session-pooler DSN of the target project |
| `QDRANT_URL` | yes | Qdrant REST URL that belongs to that database |
| `QDRANT_API_KEY` | optional | Required only for an authenticated cluster |
| `SUPABASE_URL` | yes | Project URL (Storage upload) |
| `SUPABASE_SERVICE_ROLE_KEY` | yes | Service-role key (server-side only; never `NEXT_PUBLIC_*`) |
| `STORAGE_BUCKET` | optional | Default `rag-corpus-store` |
| `OPENAI_API_KEY` | yes | Embeddings API key (server-side only) |
| `OPENAI_BASE_URL` | optional | Default `https://api.openai.com/v1`; set for a proxy |

The seed exits 2 before any write when a required variable is missing.

## 4. Preflight (inside the run; nothing is written on failure)

There is no separate dry-run: `scripts/seed_corpus.py` preflights the manifest and every PDF before it opens the database or builds an adapter. It exits 2 with one `seed_corpus: <code>: <message>` line on: a missing, unreadable or malformed manifest, a wrong 22-column header, a row with the wrong cell count, an empty required field, a `file` value that is not a bare filename (a `..` or absolute path), an invalid ISO date, `expiry_date < effective_date`, a domain outside the 13, two rows normalizing to the same `law_id` or file, two PDFs with identical content, a missing/corrupt/empty PDF, a missing PDF directory, or a `law_id` set that differs from `corpus/expectations/article_counts.csv` (including duplicate or empty expectation ids). After connecting, it also exits 2 before any write when a manifest `law_id` is already ready under a different `source_file` (`law_id_conflict`).

Optional sanity check of the source manifest (run from `work/`; this is the owner's tooling, not the seed):

```bash
cd work
python tools/manifest.py validate corpus/manifest.csv --pdf-dir raw/pdfs
cd ..
```

## 5. Run the seed

From the repository root:

```bash
uv run --locked --project api python scripts/seed_corpus.py \
  --manifest corpus/manifest.csv \
  --pdf-dir work/raw/pdfs \
  --cache-file corpus/cache/embed_cache.json \
  --report reports/seed_corpus.md
```

Expected: exit 0 and no stdout. A document-level failure prints
`seed_corpus: N document(s) failed; see reports/seed_corpus.md` and exits 1; invalid input
exits 2; unavailability **before any write** (database connection, Qdrant/Storage adapter
construction, or the single-text embed probe just before the first document) exits 4.
An embeddings or network outage while a document is running fails that document after its
cleanup, so the run ends with exit 1, not 4. The report is written for exit 0 and 1. If every
document is ready but the avgdl post-pass fills fewer than four `(layout, tokenizer)` pairs,
the seed exits 1 with `avgdl_incomplete` after writing the report.

What one run does:

1. Preflight (section 4).
2. Insert the 13 domain names `ON CONFLICT DO NOTHING`.
3. For each of the 49 rows: find an existing document by `source_file` (`ready` -> skip;
   `processing` -> resume; missing -> insert), upload `documents/{doc_id}.pdf` with upsert,
   create/reuse the job, write the worker claim shape (`state='running'`, `attempts+1`, fresh
   lease/heartbeat), and run `worker.run_job` with `SEED_LAYOUTS` and `app_env='prod'`.
   Four chunk sets are persisted per document; only `live__article_bc__word` is indexed.
4. Recompute `avgdl` for the four `live` `(layout, tokenizer)` rows (`k1=1.2`, `b=0.75`).
5. Write `reports/seed_corpus.md`.

Cost/time: one single-text probe call plus one OpenAI batch per document's uncached chunk
texts (about US$1 for the full corpus per the spec's design note), plus 49 Storage
round-trips. The embed cache is saved after each non-skipped document; a re-run therefore
does not re-embed completed content, but the interrupted document's in-flight batches
(already sent but not yet cached) are embedded again.

## 6. Re-runs, resume and kill

- Re-run the exact same command. `ready` documents are skipped, domains stay at 13, and the
  persisted cache means cached content costs 0 embed calls (each run still makes the one
  pre-write probe call). The report is refreshed.
- If the process is killed while a document is `processing`, its job row is still `running`
  with a valid lease. The next run force-expires that lease, reclaims the job (`attempts+1`)
  and resumes from `fetch`; chunk ids are deterministic and rows/points are upserted, so no
  duplicates remain.
- A handled failure (gate, embed retries exhausted, article-count mismatch) leaves only its
  `ingest_jobs` row: the seed's cleanup removes chunks, points, events and the documents row,
  so the next run re-inserts that document.
- To start over deliberately, delete only the affected rows/points; never drop the collection
  while other data is live. `scripts/sync_check.py --version live --purge-orphans` removes
  index points without Supabase rows and abandoned Storage uploads older than 24 h.

## 7. Post-seed verification

```bash
export APP_ENV=prod
uv run --locked --project api python scripts/sync_check.py --version live
# expected: exit 0, diff JSON with count_delta 0 and empty missing/mismatch lists
```

Database checks (psql or the Supabase SQL editor):

```sql
-- 49 ready documents
SELECT count(*) FROM public.documents WHERE status = 'ready';
-- 13 domains
SELECT count(*) FROM public.domains;
-- four live rows; k1=1.2, b=0.75; avgdl > 0
SELECT layout, tokenizer, k1, b, avgdl FROM public.corpus_versions WHERE name = 'live';
-- four chunk sets per document (expect each document to have fixed/article/article_bc rows
-- and both word and syllable term rows for article_bc)
SELECT c.layout, t.tokenizer, count(*)
FROM public.chunks c JOIN public.chunk_terms t ON t.chunk_id = c.chunk_id
GROUP BY c.layout, t.tokenizer ORDER BY 1, 2;
-- no documents left in processing
SELECT count(*) FROM public.documents WHERE status = 'processing';
-- no failed job row for a document that still exists (cleanup deletes failed documents, so a
-- failed job without a document row is the expected residue of an already-recovered failure)
SELECT count(*) FROM public.ingest_jobs j
JOIN public.documents d ON d.doc_id = j.doc_id
WHERE j.state = 'failed';
-- no live running jobs (a claim with an unexpired lease)
SELECT count(*) FROM public.ingest_jobs
WHERE state = 'running' AND lease_expires_at > now();
```

Qdrant check: exactly one live collection (`live__article_bc__word`); its point count equals
the `article_bc` chunk count and no `test__`/`dev__` collection was created by the seed.

Report check (`reports/seed_corpus.md`): 49 documents, 13 domains, 4,885 actual / 4,887
expected articles, the two exceptions (33/2005/QH11 775/777 and 283/2026/NĐ-CP 66/66), six
scanned documents with `ocr_used=false`, per-document actual counts, actor
`operator@rag.local`, and a `## Mốc dữ liệu` section.

## 8. Real-seed evidence (operator, to fill)

| # | Step | Command | Output / evidence | Status |
| --- | --- | --- | --- | --- |
| 1 | Migrations applied | `migrate.py --dir api/db/migrations` | pending | pending |
| 2 | Manifest identical | `cmp work/corpus/manifest.csv corpus/manifest.csv` | pending | pending |
| 3 | Seed exit code | `seed_corpus.py --pdf-dir work/raw/pdfs ...` | pending | pending |
| 4 | `sync_check` | `sync_check.py --version live` | pending | pending |
| 5 | Report totals | `reports/seed_corpus.md` | pending | pending |
| 6 | Re-run converges | second `seed_corpus.py` | pending | pending |

Do not mark a row PASS without the real output; this table stays `pending` until the operator
runs section 5 on the live environment.

## 9. Local implementation evidence (this repository)

- `api/tests/test_seed_corpus.py` with a local pgvector Postgres
  (`DATABASE_URL=postgresql://app:p@localhost:55432/app`, no `QDRANT_URL` -> fake index):
  **57 passed twice in a row** (cleanup verified), and 31 passed / 10 skipped with no
  database. It covers the preflight matrix (including unreadable/malformed manifests,
  duplicate PDF content, bare filenames, empty PDFs, duplicate/empty expectation ids), the
  stage-function identity spy, only-production-indexed, four chunk sets, the two-document
  global avgdl mean (and k1/b repair on conflict), domains idempotency, resume after a
  `KeyboardInterrupt`, embed-cache reuse and non-finite rejection, the pre-write probe, the
  ready-law-id conflict guard, the `01/VBHN-VPQH` pin, both frozen exceptions, all six scanned
  prefixes, and the OpenAI adapter (index permutation) units.
- `api/tests/test_object_store.py`: **13 passed**, including the new
  `test_put_uploads_with_upsert_and_maps_errors` (upsert option and error mapping).
- `uv run --locked --project api pytest -q api/tests` with the same database, before the
  review-fix tests were added: **987 passed, 3 skipped, exit 0** (the 3 skips are the
  server-Qdrant tests, which need `QDRANT_URL`). The full suite is re-run by the coordinator
  after the review pass.
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests`:
  **113 passed, exit 0**, including the new `tests/test_corpus_manifest.py` guard (22 columns,
  49 rows, 13 domains, unique normalized `law_id`, totals 4,885/4,887, the two exceptions, and
  a byte-identical promoted manifest).
- The real preflight is exercised locally by `tests/test_seed_corpus.py` when
  `work/raw/pdfs/` is present: 49 rows, 4,885 actual / 4,887 expected, `01/VBHN-VPQH` =
  "Bộ luật Hình sự" issued 2017-07-10. The real seed itself (OpenAI key, live Supabase,
  live Qdrant, Storage) is not run here.

## 10. Open items and risks

| Item | Impact | Action |
| --- | --- | --- |
| Real seed not yet executed | The live corpus, the report totals and `sync_check` are unproven on the operator environment | Run sections 1-7; fill section 8 |
| `reports/` is gitignored | `reports/seed_corpus.md` is local-only; a lost machine loses the seed record | Quote the evidence into section 8 and keep the local `reports/` backup |
| `OPENAI_API_KEY` handling | A committed or shell-logged key is a leak; the adapter reads env only | Keep it in the operator secret store; rotate if exposed; never put it in `NEXT_PUBLIC_*` |
| Embedding model pin | `Qwen/Qwen3-Embedding-8B`/1024 on DeepInfra (OQ-2 closed 2026-11-08) | Changing it is a config swap plus `scripts/reembed_corpus.py` and a rebuild of every collection; the cache is config-keyed and will re-embed |
| Embed cost | About US$1 for the corpus, plus retries on failed batch calls | The cache persists after each non-skipped document; a re-run pays only the probe and the interrupted document's in-flight batches |
| `httpx` is an API dev dependency | The OpenAI adapter imports it; the deployed API image uses `--no-dev` and does not run the seed | The seed is an operator-local CLI (`uv --project api`); no product import path needs `httpx` |
