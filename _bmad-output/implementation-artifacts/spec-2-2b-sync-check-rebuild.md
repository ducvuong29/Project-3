---
title: 'Story 2.2b: Sync Check & Rebuild'
type: 'feature'
created: '2026-10-25'
status: 'done'
baseline_commit: '7fb9a0675e9e5f3ef1b74dc3107a5969b2930d32'
route: 'dispatch'
review_loop_iteration: 0
story_key: '2-2b-sync-check-rebuild'
context: ['{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Qdrant is meant to be a derived, disposable index (AD-5, NFR-8), but nothing checks that it matches Supabase, nothing removes orphan points or abandoned Storage objects, and nothing can rebuild a collection without the embedder; CI's `index-sync` job is still a neutral skip.

**Approach:** A pure core module `api/rag/index_sync.py` derives the expected point set from Supabase and diffs/purges/rebuilds through the `SearchIndex` port; a new `ObjectStore` port (Supabase adapter + fake) handles Storage orphans; thin CLIs `scripts/sync_check.py` and `scripts/rebuild_index.py`; CI `index-sync` seeds a fixture into `test__article_bc__word`, rebuilds and asserts sync; `integration` does the same on dev.

## Boundaries & Constraints

**Always:**
- Expected lifecycle per document of the collection's `layout` (rows that exist in `documents`): `deleted_at IS NOT NULL` (tombstone, AD-10/2.9b) → `retired`; else `ready` → `ready`; `processing` → `staging`; `replaced` (not tombstoned) → no points. Expected payload = seven keys from `documents` + `chunks`. Full mode reads the `processing` doc ids from the DB first and drops them on both sides (in-flight ingest: not compared, purged or rebuilt); `--doc-id X` compares only X (`processing` → `staging`; `replaced` or missing row → expected empty).
- Index side is read raw (`scan_payloads` → `{chunk_id: dict}`); a point whose payload does not parse as `PointPayload` is reported in `missing_in_supabase` (or as a payload mismatch if its id is expected) and never aborts the run.
- Diff JSON is always printed to stdout with exactly `missing_in_index`, `missing_in_supabase` (index ids not expected), `payload_mismatches` (`[{chunk_id, fields: {name: {expected, actual}}}]`), `count_delta` (index − expected over the same filtered sets); ids as sorted strings. Empty diff → exit 0, else exit 1.
- `--purge-orphans` deletes (batches of 500) only points whose `chunk_id` has no `chunks` row at all, then re-diffs and exits by the result (so exit 0 only when no other drift remains). With `--doc-id` it considers only that document's points and skips Storage.
- Storage purge (full mode only): list `documents/` in `STORAGE_BUCKET` (default `rag-corpus-store`), paging by `limit`/`offset` sorted by `created_at`, skipping folder entries (`id` null), de-duplicating names; key grammar `documents/{doc_id}.pdf`. Delete (full path) only objects older than 24 h by `created_at` whose `doc_id` has no `documents` row (tombstones are rows). Unparseable names and anything outside the prefix are never deleted (one stderr line each). The 24 h TTL is far above the 2 h signed-upload validity, so an in-progress upload is never purged.
- Rebuild: `ensure_collection` (never drop); read `c.dense::real[]` and `chunk_terms` in server-side-cursor batches of 256; sparse = `document_vector({int(k): v}, dl, Bm25Params)` with `k1/b/avgdl` from `corpus_versions(name=version, layout, tokenizer)`; upsert expected points (`ready`, `retired`; never `processing` docs); delete index points outside the expected set except those of `processing` docs; then run the full diff and exit by it. No `Embedder` dependency at all.
- Exit codes (both CLIs): 0 ok; 1 diff remains; 2 invalid input or precondition (`invalid_input`, `collection_config_mismatch`, `corpus_version_missing` = no params row while chunks exist, `avgdl_not_computed` = avgdl 0 while some `dl > 0`, `chunk_terms_missing` / `chunk_terms_invalid` with a count, `frozen_version_unsupported`); 4 Qdrant/DB/Storage unavailable or other remote error; 5 reserved for 2.9b `fingerprint_mismatch`. Rebuild precondition errors are raised before any upsert. One stderr line `<script>: <code>: <message>`; never `event:`/`data:` lines.
- Versions: allow-list `dev`/`test`/`live` (name guard via `Settings.validate_collection`); any other (frozen) version → exit 2 `frozen_version_unsupported`. Temporary: Story 2.9b widens it behind the fingerprint check.
- Env: `DATABASE_URL`, `QDRANT_URL`, `QDRANT_API_KEY`, `APP_ENV`; Storage purge also `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `STORAGE_BUCKET`. Supabase Postgres is only read.

**Owner decisions (2026-10-25):**
- Dev `integration` Qdrant: repo secrets `DEV_QDRANT_URL` / `DEV_QDRANT_API_KEY` (dev cluster); the integration test fails (never skips) when `CI` is set and they are missing.
- Spec kept as one story (~3,000 tokens) as the epic defines it.

**Never:** no ingest stages/worker/`pipeline` imports, no embedder construction, no `corpus_versions` writes (avgdl is computed by 2.3a/2.4), no fingerprint/frozen-version restore (2.9a/b), no migrations, no API routes or `openapi.json` changes, no `work/` changes; no `qdrant_client` outside `api/adapters/`, no `supabase`/`storage3` import outside `api/adapters/object_store/`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| IN_SYNC | 2 ready docs + 1 tombstoned doc, after rebuild | exit 0; tombstone points present with `retired` | N/A |
| DRIFT | one point deleted, one extra chunk-backed point (replaced doc), one payload `domain` changed | exit 1; each in its key; `count_delta` 0 | N/A |
| MALFORMED | extra point with payload missing `law_id` | listed in `missing_in_supabase`; run completes | N/A |
| SCOPED | drift only in doc B | `--doc-id A` exit 0; `--doc-id B` exit 1 | N/A |
| IN_FLIGHT | doc C `processing`, partial staging points | full mode ignores C; `--doc-id C` compares with `staging` | N/A |
| DELETED_DOC | `--doc-id` of a doc with no row | no points → exit 0; leftover point → exit 1 | N/A |
| ORPHAN_PURGE | point with no chunk row + point of a `replaced` doc | purge deletes the first only; second stays in `missing_in_supabase` → exit 1; without the second → exit 0 | N/A |
| STORAGE_PURGE | `documents/`: orphan 25 h, orphan 1 h, tombstoned-doc 25 h, `junk.txt`; `snapshots/x` | only the 25 h orphan is deleted | N/A |
| REBUILD | empty collection, `FakeEmbedder(fail=True)` in scope | points = expected; dense ≈ normalized DB-read `real[]`; sparse (sorted) = `document_vector`; embedder `calls == 0`; sync exit 0 | N/A |
| REBUILD_LAYOUT | `--layout fixed` | only `fixed` chunks in `test__fixed__word` | N/A |
| MISMATCH | target exists with another dimension | collection untouched | exit 2 `collection_config_mismatch` |
| BAD_PARAMS | no params row / avgdl 0 / `--tokenizer syllable` without its `chunk_terms` / non-int counts key | nothing upserted | exit 2 with the code |
| FROZEN | `--version v1` under `APP_ENV=prod` | — | exit 2 `frozen_version_unsupported` |
| UNAVAILABLE | Qdrant 503/timeout, DB connect error, Storage 5xx | — | exit 4, one stderr line |

</frozen-after-approval>

## Code Map

- `api/rag/ports.py` -- `SearchIndex` (`ensure_collection`, `upsert`, `delete(ids|doc_id)` — unbatched `PointIdsList`, `count`, `payloads` — parses via `PointPayload.from_dict`, which raises on malformed payloads), `PointPayload`, `IndexPoint`, `SparseVector`, `CollectionSpec`, `NON_PROD_VERSIONS`/`LIVE_VERSION`. Add `scan_payloads(collection, doc_id=None) -> dict[UUID, dict]` (raw) to the port, and `StoredObject(name, created_at)` + `ObjectStore` Protocol.
- `api/adapters/search_index/qdrant.py` -- `payloads()` scroll loop (lines 231–247) is the template for `scan_payloads`; `with_vectors=False`; `:memory:` reports an empty `payload_schema` and skips server checks, so DB tests use server Qdrant when `QDRANT_URL` is set (CI). `fake.py` = `QdrantIndex` over `:memory:`.
- `api/adapters/embed/fake.py` -- `FakeEmbedder(fail=True)`, `calls`.
- `api/rag/ingest/sparse.py` -- `document_vector` rejects `str` keys (jsonb keys) and drops zero weights (empty `SparseVector` upserts fine).
- `api/db/migrations/0005_corpus_schema.sql` -- `chunks.dense halfvec(1024)` (explicit cast to `real[]` exists in pgvector ≥ 0.7; psycopg decodes it to `list[float]`, half precision); `chunk_terms.counts` jsonb.
- supabase-py 2.33.0 / storage3: `from_(bucket).list(prefix, {limit, offset, sortBy})` is non-recursive, offset-paged, folders have `id: None`, `created_at` ISO with `Z`; `remove([...full paths])`.
- `scripts/ensure_collection.py` -- CLI pattern (`sys.path` insert, injectable `environ`/`make_index`); new CLIs use the exit-code table instead of its flat 1.
- `api/tests/test_search_index.py`, `api/tests/test_corpus_schema.py` -- `/readyz` poll and DB fixtures (fail when `CI` set and URL unset).
- `api/tests/test_boundary.py` -- `ALLOWED_IMPORTERS` (lines 24–29); no current importer of `supabase`/`storage3` in `api/`.
- `api/integration_tests/conftest.py` -- `dev_env`, advisory-lock pattern.
- `.github/workflows/ci.yml` -- `index-sync` placeholder (lines 209–223, Python 3.14, timeout 5); Qdrant service has no health-cmd. `tests/test_ci_workflow.py:156` pins `index-sync` timeout 5.
- `.env.example` -- add `SUPABASE_SERVICE_ROLE_KEY`, `STORAGE_BUCKET`.

## Tasks & Acceptance

Implementer must first invoke skills `qdrant-search-quality` and `python-testing-patterns` (and `supabase-postgres-best-practices` for the read queries).

**Execution:**
- [x] `api/rag/ports.py` + `api/adapters/search_index/qdrant.py` -- `scan_payloads` (raw dicts, scroll, optional `doc_id` filter); `delete(ids=…)` batched by 500 -- tolerant reads, safe mass purge.
- [x] `api/rag/ports.py` -- `StoredObject`, `ObjectStore` (`list(prefix) -> list[StoredObject]`, `remove(paths)`) -- Storage behind a port.
- [x] `api/adapters/object_store/supabase.py` + `fake.py` -- adapter per the Storage rule (paging, folders, dedupe, `Z` parsing, full paths; errors → unavailable) and in-memory fake -- sole Storage importer.
- [x] `api/rag/index_sync.py` -- `expected_points`, `diff -> SyncDiff` (`to_json`, `is_clean`), `purge_orphan_points`, `purge_storage_orphans(conn, store, now, ttl)`, `rebuild` per Always; typed errors carrying the code -- one core for both CLIs.
- [x] `scripts/sync_check.py` -- `--version --layout(article_bc) --tokenizer(word) [--doc-id] [--purge-orphans]`; `scripts/rebuild_index.py` -- `--version --layout(article_bc) --tokenizer(word)` -- CLIs with the exit-code table.
- [x] `api/testing/index_fixture.py` -- `seed(conn, *, version, law_id_prefix)`: 2 ready docs, 1 tombstoned doc, 1 processing doc; `article_bc` and `fixed` chunks; `chunk_terms` (`word` only); `corpus_versions` rows with avgdl > 0; dense from `FakeEmbedder`; `purge(conn, law_id_prefix)` -- one fixture for tests, CI and dev.
- [x] `api/tests/test_index_sync.py` -- every matrix row (DB + server Qdrant when `QDRANT_URL` set, else `:memory:`; vectors asserted through a raw `QdrantClient`; Storage via fake with injected `now`); CLI exit codes, stderr one-liners and no `event:`/`data:` via stubs -- matrix coverage.
- [x] `api/tests/test_object_store.py` -- adapter against a stub storage client: paging until a short page, folder skip, dedupe, `Z` timestamps, `remove` gets full paths -- adapter coverage.
- [x] `api/tests/test_boundary.py` -- `supabase`/`storage3` → `adapters/object_store/`; `rag/index_sync.py` and both scripts import no `rag.stages`/`pipeline`/`adapters.embed` -- boundaries.
- [x] `api/integration_tests/test_index_sync_dev.py` -- env `DEV_QDRANT_URL`/`DEV_QDRANT_API_KEY` (fail when `CI` set and missing): advisory lock, seed with a unique `law_id` prefix, `rebuild_index --version test`, `sync_check --version test` exit 0, purge the fixture rows in `finally` (stale points are removed by the next rebuild) -- dev check.
- [x] `.github/workflows/ci.yml` -- `index-sync`: Python 3.12, timeout 15, pgvector + Qdrant services, `uv sync --locked --project api`, wait for `/readyz`, migrate, seed, rebuild `test__article_bc__word`, `sync_check` exit 0, `APP_ENV=test`, no skip path; `integration`: pass the two Qdrant secrets -- CI gate.
- [x] `tests/test_ci_workflow.py` -- timeout 15 for `index-sync`; assert no "SKIP" step, both scripts run, `/readyz` wait precedes them -- workflow guard.
- [x] `.env.example`; `deferred-work.md` -- add vars; append: 2.6a must store PDFs at `documents/{doc_id}.pdf` (epics 2.6a pins no key; owner to amend epics); 2.3a/2.4 must write `corpus_versions` avgdl before indexing; 2.9b widens the version allow-list and adds exit 5 -- handoffs.

**Acceptance Criteria:**
- Given a push or PR, when CI runs, then `index-sync` fails (never skips) unless rebuild over the seeded fixture leaves `sync_check --version test` at exit 0.
- Given the `api/` import graph, when the boundary test runs, then `supabase`/`storage3` appear only under `api/adapters/object_store/` and the sync/rebuild code imports no stage, pipeline or embedder module.

## Implementation Notes

## Spec Change Log

## Review Triage Log

Planning review (2026-10-25, pre-approval) — layers: coverage (C), technical feasibility (T); folded into this draft:
- C1–C3 high, verified (epics 1375, 1669–1671; AD-10): tombstones must expect `retired` points and rebuild must keep them → lifecycle rule rewritten. C4 exit codes vs 2.9b (exit 4/5) → exit table. C5 frozen guard → temporary allow-list. C6 syllable tokenizer → BAD_PARAMS row. C7 purge exit 0 only without other drift → stated. C8 → DELETED_DOC row. C9 2.6a key not pinned in epics → deferred entry, owner to amend epics. C10 TTL vs upload race → stated. C11 always print JSON. C12 `count_delta` on filtered sets. C13 adapter test task. C14/C15 → manual checks.
- T1 malformed payload aborts `payloads()` → raw `scan_payloads`. T2 port reads no vectors → test uses raw client, normalized compare, sorted sparse. T3 processing ids from DB. T4 `dense::real[]`, half precision. T5 int keys / `chunk_terms_invalid`. T6/T7 storage3 paging, folders, `Z`, full paths, dedupe. T8 `storage3` in allow map. T9–T11 CI timeout 15, Python 3.12, `/readyz` wait. T12 batches of 256. T13 server Qdrant in DB tests. T14 scoped read via `doc_id` filter. T15 delete batched by 500.

Implementation review (2026-10-25, iteration 0) — layers: blind (B), edge-case (E), verification-gap (V):
- medium — B2/E6 non-snapshot reads: `open_readonly` is READ COMMITTED, so a doc inserted/flipped to `processing` between `processing_doc_ids` and `expected_points` is compared on one side only → patch (REPEATABLE READ).
- low — B6/V-other vacuous embedder assertion: `FakeEmbedder(fail=True)` never reachable → patch (class-level monkeypatch).
- V1 (pre-verified) `_default_store`/`connect` bucket wiring never executed by tests → patch.
- medium — B1/E2/E-claim rebuild with an empty expected set deletes every non-processing point (wrong DSN, fresh DB). Behaviour is what Always prescribes; a guard needs a new exit code → fix edits the frozen spec → rejected here, raised to the owner.
- medium — E12/B7 dev integration test: `chunks` are version-agnostic, so once 2.4 seeds dev, `rebuild --version test` indexes the whole dev corpus and `seed` overwrites the `test` avgdl row → defer.
- maybe-false (medium if true) — E7 `--purge-orphans --doc-id` of a `processing` doc deletes staging points whose `chunks` rows are not yet committed; depends on 2.3a write order → defer.
- maybe-false (medium if true) — B8/V1-optional real `storage3` list shape (`id: None` folders, `created_at`, offset paging) unverified on a live bucket → defer.
- false — E3 `counts` array/null, E5 NULL `dense`, `dl` NULL: migration 0005 has `counts CHECK jsonb_typeof = 'object'`, `dense NOT NULL`, `dl NOT NULL`.
- false — E4 avgdl 0 misreported: `test_bad_preconditions…[avgdl_zero]` asserts `avgdl_not_computed` and passes.
- false — V-other `delete(doc_id, ids)` both given: `_selector` runs first and raises.
- false — E9 naive datetimes: adapter always returns aware UTC, CLI `now` is aware. E16 Storage check-then-delete race: only objects > 24 h, upload URLs live 2 h.
- false — B12 `.env.example` `SUPABASE_SERVICE_ROLE_KEY` name and `nick-fields/retry` tag pin: both prescribed by the spec / existing workflow pattern.
- low, rejected — E1 non-UUID point id aborts scan; E10 offset-ignoring Storage API loop; E11 malformed `created_at` → exit 2; E13 fixture prefix colliding with a real `law_id`; B9 timestamp-less Storage entries not reported; B10 uppercase keys; B5 non-Operational DB errors → exit 4 (spec: "other remote error" is 4); B11 memory/double pass (49 docs); B12 CI stub SQL duplicates `test_migrations` stub; B13 fixture `KeyError` on missing env, `api/testing` packaging (pre-existing package); B13 multi-batch delete non-atomic (rerun rebuild).
- rejected (spec edit) — B3 `--dry-run`/listing deleted ids; B4 vector/content-hash comparison; E8 DB/bucket project match guard.

## Design Notes

Skipping `processing` docs in full mode: live uploads continue, so a full check mid-ingest would flag partial staging points; the worker's verify stage uses `--doc-id` and sees them. Purging only chunk-less points: a point whose chunk still exists (e.g. a `replaced` doc) is a lifecycle bug for 2.3b, not garbage — reporting it keeps it visible. Tombstones expect `retired` points so a frozen version stays rebuildable (AD-10, epics 2.9b "retired point of a tombstone is expected, exit 0").

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests` (repo root, `PYTHONUTF8=1`, `DATABASE_URL`/`QDRANT_URL` from Docker `pgvector/pgvector:0.8.7-pg16` + `qdrant/qdrant:v1.19.2`) -- expected: all pass, 0 skipped.
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- expected: green.
- Local replay of the `index-sync` steps against the Docker services -- expected: rebuild then `sync_check` exit 0.

**Manual checks:**
- GitHub: repo secrets `DEV_QDRANT_URL`/`DEV_QDRANT_API_KEY` exist; branch protection on `main` lists `index-sync` as required (owner).
- On the dev cluster (`APP_ENV=dev`): rebuild `dev__article_bc__word` twice (second run idempotent), `sync_check` exit 0.
