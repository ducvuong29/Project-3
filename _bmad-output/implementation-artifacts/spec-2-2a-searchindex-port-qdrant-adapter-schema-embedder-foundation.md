---
title: 'Story 2.2a: SearchIndex Port, Qdrant Adapter, Schema & Embedder Foundation'
type: 'feature'
created: '2026-10-24'
status: 'done'
baseline_commit: '6dd77a290eb1dc17fd6315f30bf5fbe7cb8eb492'
route: 'dispatch'
review_loop_iteration: 0
story_key: '2-2a-searchindex-port-qdrant-adapter-schema-embedder-foundation'
context: ['{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Ingest (2.3a), rebuild/sync (2.2b) and ask (Epic 3) need a corpus schema in Supabase and a search index behind a port, but no corpus tables, no `SearchIndex`/`Embedder` port, no Qdrant adapter, no BM25 sparse-weight code and no `models.yaml` exist.

**Approach:** One forward migration creates the six corpus tables (pgvector `halfvec` dense column, RLS deny-by-default); ports `SearchIndex` and `Embedder` live in `api/rag/ports.py`; `QdrantIndex` is the only Qdrant importer; a pure BM25 module computes AD-8 weights; `api/config/models.yaml` pins the embedder; fakes back tests.

## Boundaries & Constraints

**Always:**
- Point id = `str(chunk_id)`; payload is exactly `{doc_id, law_id, article_ids, domain, lifecycle, effective_date, expiry_date}` (all seven keys always present; dates ISO `YYYY-MM-DD`, `expiry_date` may be `null`) — no text, no status, no `article_title`. Keyword index on `domain`, `doc_id`, `lifecycle`; datetime index on both dates.
- Collection: dense vector `dense` (cosine, size = `models.yaml` dimension) + sparse `sparse_bm25` (`modifier: idf`). An existing collection whose dense name/size/distance or sparse name/modifier differ, or that has extra/missing vector names, raises `CollectionConfigMismatch` (code `collection_config_mismatch`); never drop or recreate.
- Hybrid search = one `query_points` call: two `prefetch` legs + `RrfQuery(rrf=Rrf(k))`. Every search requires a lifecycle condition: default `lifecycle=ready`; the verify-only form `staging_doc_id=X` means `ready OR (staging AND doc_id=X)` (AD-5 exception).
- BM25 weight `tf·(k1+1) / (tf + k1·(1 − b + b·dl/avgdl))`; client never applies IDF; query vector = unique term ids, weight 1.0; avgdl = 0 or tf = 0 → 0.0 (by design: callers index only after avgdl is computed); NaN/inf/negative input → `ValueError` before any write.
- Vocab ids from a DB identity via `INSERT … ON CONFLICT DO NOTHING` then re-read (READ COMMITTED); ids never change; gaps allowed.
- Qdrant REST only; `ResponseHandlingException` (timeouts, connect errors) and `UnexpectedResponse` with status ≥ 500 → `SearchIndexUnavailable`; 4xx propagate. Re-upsert of the same points never duplicates.
- Migrations are forward-only and immutable once applied; each new table gets `ENABLE ROW LEVEL SECURITY` + `REVOKE ALL … FROM anon, authenticated` (identity sequence too), no policies.

**Owner decisions (2026-10-24):**
- Collection naming (closes the Story 1.1 deferral): three segments `{version}__{layout}__{tokenizer}` everywhere; version slot is `live`, `dev`, `test` or a frozen version name (2.9a regex `^[a-z0-9][a-z0-9._-]{2,63}$`, never containing `__`); layout ∈ `LAYOUTS`, tokenizer ∈ {`word`, `syllable`}. With `APP_ENV` dev/test only versions `dev`/`test` are allowed; frozen-version collections are built with `APP_ENV=prod` (one shared cluster). Production collection `live__article_bc__word`.
- Spec kept as one story as the epic defines it.

**Never:** no ingest stages, worker, `sync_check`/`rebuild_index` (2.2b), `ingest_jobs`/`doc_events`/`domains` tables, embedding cache (2.3a), real embedding providers (3.1), `PgVectorIndex` adapter, `build_filter(ctx)`/date-window logic (Epic 3), API routes or `openapi.json` changes, `work/` changes; no `qdrant_client` import outside `api/adapters/`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| HYBRID | dense + sparse query, `fusion=rrf, k=60`, fixture with distinct fused scores | one Query API call; order equals the order from `Σ 1/(k + rank0)` (0-based rank, as observed in local mode); same order on server Qdrant | N/A |
| SINGLE_LEG | only dense (or only sparse) | plain query on that vector, no prefetch | N/A |
| VERIFY_FILTER | ready points of doc A, staging points of docs B and C, `staging_doc_id=B` | hits from A and B only | N/A |
| LIFECYCLE | `set_lifecycle("ready", doc_id=B)` | B's points become searchable under the default filter; vectors untouched | N/A |
| MISMATCH | collection exists, dimension/distance/vector names/modifier differ | collection untouched | `CollectionConfigMismatch` |
| UNAVAILABLE | client raises 503 / timeout / connect error | — | `SearchIndexUnavailable`; CLI exits 1, message on stderr |
| RETRY | same points upserted twice | count unchanged | N/A |
| BM25_GOLDEN | counts `{t1: 2, t2: 1}`, dl = 10, k1 = 1.2, b = 0.75, avgdl = 8 | weights equal the hand-computed values; query `[t1, t1, t2]` → `{t1: 1.0, t2: 1.0}` | N/A |
| BM25_EDGE | avgdl = 0; tf = 0 | weight 0.0 (finite) | N/A |
| BM25_BAD | tf/dl/k1/b/avgdl NaN, inf or negative | nothing written | `ValueError` |
| CFG_MISSING | `models.yaml` lacks `dimension` (or any key), or value invalid | — | `ValueError` naming the key |
| BAD_NAME | unknown layout/tokenizer, two segments, version containing `__`, version other than `dev`/`test` outside prod | — | `ValueError` |

</frozen-after-approval>

## Code Map

- `api/rag/contracts.py` -- pydantic wire models (AD-3), imported by `eval/` and the contract gate; ports do NOT go here (they are not wire contracts). `export_openapi.py` only walks `app.main`/routes.
- `api/rag/ingest/chunk.py` -- `LAYOUTS` (move the constant to `rag/ports.py`, keep `chunk.LAYOUTS` as a re-export), `Chunk` (fields mirror `chunks` columns; `chapter_ids` is not persisted — breadcrumb/merge_record cover it), `load_chunk_config` (strict YAML loader pattern to copy for `models.yaml`).
- `api/rag/text.py` -- `tokenize(text, tokenizer)`; tokenizers `word`/`syllable`.
- `api/config/settings.py` -- stdlib-only today; `Settings.validate_collection` (`live__` guard) → delegate to `rag.ports.parse_collection_name` (a pure module, no yaml/pymupdf imports).
- `api/tests/test_boundary.py` -- AST import scanner; `FORBIDDEN_ROOTS` + single allowed file. Generalize to a per-root allow-prefix map (`underthesea`/`unicodedata` → `rag/text.py`; `qdrant_client` → `adapters/`) and extend the planted-violation tests.
- `api/db/migrations/0001–0004` -- style: header comment, `IF NOT EXISTS`, `public.`-qualified names, `REVOKE ALL … FROM anon, authenticated` (0003). `scripts/migrate.py` wraps each file in one transaction; no `BEGIN/COMMIT`.
- `api/tests/test_migrations.py` -- runs migrations with `search_path` = a throwaway schema, but `public.`-qualified tables land in shared `public` (safe via `IF NOT EXISTS`); RLS predicates for the new tables must be called with `schema="public"`. Update `ALL_MIGRATIONS` and "applied 4 migration(s)" → 5. `_STUB_SQL` creates `auth.users` and roles.
- `api/integration_tests/test_rls_matrix_dev.py`, `conftest.py` (`dev_env`, `fixture_users`, `_rest`) -- dev Supabase checks; generic RLS/no-policy checks already cover every public table.
- `.github/workflows/ci.yml` -- `unit` job: `postgres:16-alpine` (no pgvector), no Qdrant service; Python 3.12 for `api`. `integration` migrates dev then runs `api/integration_tests`.
- Facts (verified 2026-10-24/25): qdrant-client 1.20.0; dev cluster Qdrant 1.19.2 (collection `metadata` supported); dev Supabase offers `vector` 0.8.2 (not yet installed); Docker Hub has `pgvector/pgvector:0.8.7-pg16` and `qdrant/qdrant:v1.19.2`. `QdrantClient(":memory:")` supports named dense+sparse, IDF, prefetch + `RrfQuery`, date range filters, `metadata`, `count`/`retrieve`/`scroll`; it does NOT build payload indexes (`payload_schema == {}`), raises `ValueError` for a missing collection (server: 404 `UnexpectedResponse`) and `NotImplementedError` on snapshots. The qdrant image has no curl/wget (no docker health-cmd).

## Tasks & Acceptance

Implementer must first invoke skills `supabase-postgres-best-practices` (migration), `qdrant-search-quality` (adapter) and `python-testing-patterns` (tests).

**Execution:**
- [x] `api/config/models.yaml` + `api/config/models.py` -- `embedding: {provider, model, dimension, normalize, batch_size}` placeholders `deepinfra` / `BAAI/bge-m3` / `1024` / `true` / `64`, each marked `# OQ-2 placeholder (bake-off week 2)`; `load_models_config(path)` strict like `load_chunk_config` (missing/unknown key, non-positive int, bool-as-int, bad YAML/IO → `ValueError`) -- the embedder pin.
- [x] `api/rag/ports.py` -- `LAYOUTS`, `TOKENIZERS`, `parse_collection_name(name, app_env)` / `collection_name(version, layout, tokenizer)`, `PRODUCTION_COLLECTION`; frozen dataclasses `SparseVector`, `PointPayload` (+ `to_dict()`), `IndexPoint`, `SearchFilter(staging_doc_id=None, domain=None, doc_id=None)`, `SearchQuery{collection, dense_vec, sparse_vec, sparse_name, fusion("rrf"|"none"), rrf_k, filter, limit_per_leg, limit}`, `Hit{chunk_id, score, payload}`, `CollectionSpec`, `SnapshotRef{name, size, checksum}`; exceptions `SearchIndexUnavailable`/`CollectionConfigMismatch` (`code` attr); Protocols `SearchIndex` (`ensure_collection, search, upsert, set_lifecycle(lifecycle, *, doc_id|ids), delete(*, ids|doc_id), count(filter?), payloads(doc_id?) -> dict[UUID, PointPayload], create_snapshot -> SnapshotRef, collection_metadata, set_collection_metadata`) and `Embedder` (`dimension`, `embed(texts) -> list[list[float]]`) -- the ports.
- [x] `api/rag/ingest/chunk.py` -- import `LAYOUTS` from `rag.ports` (re-export) -- one definition.
- [x] `api/config/settings.py` + `api/tests/test_config.py` -- `validate_collection` delegates to `parse_collection_name` (owner naming decision): outside prod only versions `dev`/`test`; prod any valid name -- one guard for every caller.
- [x] `api/db/migrations/0005_corpus_schema.sql` -- `CREATE SCHEMA IF NOT EXISTS extensions; CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions;` then the six tables per Design Notes; RLS + REVOKE on each table and on `vocab`'s identity sequence; comments on the intentional FK choices -- schema once.
- [x] `api/db/migrations/README.md` -- migration rules + OQ-2 re-migration path: a new migration drops/recreates `chunks.dense` at the new dimension, re-embed everything, rebuild the index; never ALTER in place -- documented path.
- [x] `api/adapters/search_index/qdrant.py` -- `connect(url, api_key) -> QdrantClient` (REST, timeout) and `QdrantIndex(client)`: `ensure_collection` = `collection_exists` → `create_collection` + payload indexes, else config compare; error mapping per Always; lifecycle filter translation -- sole Qdrant importer.
- [x] `api/adapters/search_index/fake.py` -- `FakeSearchIndex`: `QdrantIndex` over `QdrantClient(":memory:")` with `create_snapshot` returning a deterministic `SnapshotRef` (no reimplemented search/RRF) -- test double 2.2b reuses.
- [x] `api/adapters/embed/fake.py` -- deterministic `FakeEmbedder` (hash-seeded unit vectors of the configured dimension, `calls` counter, `fail=True` raises) -- 2.2b's embedder stub.
- [x] `api/rag/ingest/sparse.py` -- `Bm25Params(k1, b, avgdl)` validated, `bm25_weight`, `document_vector(counts, dl, params)` (omits zero weights), `query_vector(term_ids)` -- AD-8 math.
- [x] `api/rag/ingest/vocab.py` -- `term_ids(conn, tokenizer, terms) -> dict[str, int]` (dedupe, upsert, re-read; documented READ COMMITTED requirement) -- id assignment.
- [x] `scripts/ensure_collection.py` -- `--version --layout --tokenizer`, env `QDRANT_URL`/`QDRANT_API_KEY`, `APP_ENV`; imports only `connect`/`QdrantIndex`/ports; exit 0 ok, 1 on `SearchIndexUnavailable`/`CollectionConfigMismatch`/bad name with a one-line stderr diagnostic -- the CLI surface.
- [x] Tests (`api/tests/`): `test_models_config.py` (incl. SQL `halfvec(N)` literal == config); `test_sparse.py` (golden, edge, bad); `test_search_index.py` (`:memory:` suite for every matrix row; payload exactness + no `article_title`; recording-client test that `ensure_collection` requests the five payload indexes; error mapping via a stub client; CLI exit codes via stub; server-only cases — payload index schema, snapshot, metadata, RRF order — when `QDRANT_URL` is set, fixture polls `/readyz`, fail if unset and `CI` true like `test_migrations`); `test_corpus_schema.py` (DB: column-set fixture `api/tests/fixtures/corpus_schema_columns.json`, constraints, `format_type(chunks.dense)` == `halfvec(<config dim>)` with config loaded before migrating, vocab concurrency with two connections + barrier, RLS predicates on `public`, client roles denied on tables and the sequence); `test_boundary.py` generalization; `test_migrations.py` update -- every matrix row and AC.
- [x] `api/integration_tests/test_corpus_schema_dev.py` -- on dev: column-set fixture match, `halfvec` dim, anon key and both fixture-user JWTs get 401/403 on `/rest/v1/<table>` for all six tables -- two-JWT matrix.
- [x] `.github/workflows/ci.yml` -- `unit`: Postgres image → `pgvector/pgvector:0.8.7-pg16`; add service `qdrant/qdrant:v1.19.2` (port 6333, no health-cmd); `QDRANT_URL: http://localhost:6333` on the api pytest step -- real pgvector + server Qdrant in CI.
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- append: Epic 3 `build_filter` must treat `expiry_date` null as open-ended (`IsNull OR range`); 2.9a must reuse `parse_collection_name`'s version regex.

**Acceptance Criteria:**
- Given the migrated schema, when `information_schema.columns` is snapshotted for the six tables, then the column sets equal the fixture exactly (CI Postgres and dev).
- Given `documents`, when inserting `status='failed'`, a second ready live row with the same `law_id`, a second live row with the same `content_hash`, `expiry_date < effective_date`, or `pages_unindexed ≠ cardinality(pages_unindexed_pages)`, then the insert fails; `processing`/`ready`/`replaced` pass, and a tombstoned row does not block a new row with the same hash.
- Given `corpus_versions`, when a row is inserted with only name/layout/tokenizer, then `k1=1.2`, `b=0.75`, `avgdl=0`, and a duplicate `(name, layout, tokenizer)` fails.
- Given `models.yaml` without `dimension`, when the schema test starts, then it fails on config load before running any migration; with it, `chunks.dense` is `halfvec(<dimension>)`.
- Given a fixture Document and its chunks, when indexed into a fresh collection, then each point id is the `chunk_id`, the payload keys are exactly the seven, and `article_title`/text/status are absent; on server Qdrant the payload schema has `domain`/`doc_id`/`lifecycle` keyword and both dates datetime.
- Given the fake and the Qdrant adapter, when `set_collection_metadata` then `collection_metadata` run, then the fingerprint round-trips; `create_snapshot` returns a `SnapshotRef` with a non-empty name (server Qdrant in CI; fake always).
- Given the `api/` import graph, when the boundary test runs, then `qdrant_client` appears only under `api/adapters/`.
- Given two concurrent `term_ids` calls with overlapping new terms, when both finish, then each term has exactly one id and both callers see the same ids.

## Implementation Notes

- 2026-10-25: implemented per spec by the implementation subagent. Calls where the spec was silent: every SearchIndex method except nsure_collection/search takes collection first; count(collection, filter=None) counts all points, with a filter what that search could see; set_collection_metadata merges (Qdrant semantics); chunks.start_page/end_page NOT NULL; usion="none" needs exactly one leg; 	erm_ids raises RuntimeError under REPEATABLE READ/SERIALIZABLE; 	ests/test_ci_workflow.py updated for the new CI images.
- Verification fix: LIFECYCLES lacked etired (AD-5/AD-13 lifecycle staging|ready|retired, needed by 2.3b replacement) and a test asserted etired was rejected — added etired, test now covers ready → staging → retired visibility.
- Verification (orchestrator): pi/tests against pgvector/pgvector:0.8.7-pg16 + qdrant/qdrant:v1.19.2 (Docker, DATABASE_URL/QDRANT_URL set) → 620 passed, 0 skipped; root 	ests 105 passed; val/tests 33 passed; xport_openapi.py → no diff. Manual: scripts/ensure_collection.py on the dev cloud cluster (Qdrant 1.19.2) created dev__article_bc__word (dense 1024 cosine, sparse_bm25 idf, 5 payload indexes), second run ok, --version live under APP_ENV=dev exit 1; collection deleted afterwards. Not run locally: pi/integration_tests/test_corpus_schema_dev.py (CI integration job, dev secrets).
- 2026-10-25, review pass 1 patches: missing payload indexes created on the exists/409 paths; CLI one-line diagnostic for any other error; `term_ids` selects before inserting (no identity burn); `Bm25Params` b ≤ 1 and term ids int in 0..2^32-1; `chunks_page_span` CHECK; tests for limits, multi-batch upsert/scroll and the 409 race; `.env.example` Qdrant vars. Final (CI=true, pgvector 0.8.7 + Qdrant 1.19.2 in Docker): `api/tests` 636 passed / 0 skipped; root 105 passed; `eval/tests` 33 passed; OpenAPI unchanged.

## Spec Change Log

## Review Triage Log

Planning review (2026-10-25, pre-approval) — layers: coverage (C), technical feasibility (T); all folded into this draft:
- C1 `uploaded_by` is the uploader email (epics 1181/1303), not a uuid FK → `text`. C2/C3/C4 port lacked `set_lifecycle`, the AD-5 verify-only filter and payload read-back (2.2b/2.3b need them) → added. C5 plain `content_hash UNIQUE` collides with tombstones → partial unique. C6 `snapshot_status` (epics 1647) → column. C7 version grammar → 2.9a regex. C8 date format TBD → decided. C9 `SnapshotRef` shape. C10–C13 notes (FK choices, `chapter_ids`, `pages_unindexed` CHECK, embed cache out of scope). C14 CI tags pinned. C15 BM25 golden row.
- T1 `:memory:` ignores payload indexes → server-only + recording client. T2 missing-collection detection → `collection_exists`. T3 config compare fields. T4 RRF rank base pinned, order-only assertions. T5 fake = `:memory:` wrapper. T6 exception mapping, REST only. T7 `connect()` helper. T8 pure `rag/ports.py` (not `contracts.py`, not `settings` → `chunk`). T9 READ COMMITTED + two-connection test. T10 tags verified. T11 RLS checks on `public`. T12 sequence REVOKE. T13 `/readyz` poll. T14 ports outside `contracts.py`. T15 boundary allow-prefix map.

Pass 1 (2026-10-25) — layers: blind-hunter (B), edge-case-hunter (E), verification-gap (V; gap findings pre-verified):

- E1/B3 `ensure_collection` never adds missing payload indexes to an existing collection (partial failure after create, or foreign creator) — medium, verified by code (exists branch only calls `_check_config`). → patch.
- E2 existing collection with indexes of the wrong type passes — low; no producer of such a collection besides this adapter. → reject low.
- E3 CLI: Qdrant 4xx (bad key 401/403, 429) escapes as a traceback — low, verified (only `SearchIndexUnavailable`/`CollectionConfigMismatch`/`ValueError` caught); met on a wrong key. → patch.
- E4/B6 vocab `ON CONFLICT DO NOTHING` burns identity values on every known term — medium, verified (PG evaluates the identity default before the conflict check; every re-ingest re-inserts all terms). → patch (select first, insert missing).
- E5 `Bm25Params` allows `b > 1` (DB CHECK caps at 1) → zero/negative denominator — low, verified by formula. → patch (direct check).
- E6/E7 term ids not validated (jsonb keys are strings; negative ids) — low, verified; 2.2b rebuild reads `counts` jsonb directly. → patch.
- E8 SparseVector duplicate/negative/empty indices — low; `document_vector`/`query_vector` produce unique dict keys. → reject low.
- E9 empty `dense_vec` / `limit_per_leg < limit` — low; loud Qdrant 400, no caller. → reject low.
- E10 malformed payload raises bare KeyError — false: loud failure on a state no writer in this codebase produces.
- E11 partial multi-batch upsert — false as a defect: upsert is idempotent by chunk id (RETRY row); the caller retries the whole set.
- E12 prod accepts a frozen version named `live`/`dev`/`test` — low; `live` under prod is the production collection by design; frozen names validated in 2.9a (deferred entry). → reject low.
- E13 stricter `validate_collection` breaks callers — false: only `scripts/ensure_collection.py` and tests call it; `LIVE_COLLECTION_PREFIX` has no other importer (grep).
- E14 `chunks` page span unchecked — low, verified; pages are 1-based (`parse.py` enumerate start=1); 0005 not yet applied to dev. → patch (CHECK).
- B1 `set_collection_metadata` replaces instead of merging — false: probe on server 1.19.2 and local mode, `update_collection(metadata={"b":2})` after `{"a":1}` → `{'a': 1, 'b': 2}`.
- B2 null `expiry_date` unguarded / truthiness checks — false/deferred: `date` objects are always truthy; Epic 3 filter already deferred.
- B4 duplicate top-level `query_filter`, unused `fusion="none"`, no 429 retry — low/false: redundant filter is harmless; `fusion` is validated by `SearchQuery`; spec mandates 4xx propagate. → reject.
- B5 exception mapping misses other types — false: probes (spec planning T6) show timeouts/connect errors arrive as `ResponseHandlingException`; REST only.
- B7 schema gaps (domain enum, HNSW on `chunks.dense`, status index, updated_at) — reject: Qdrant serves vector search (AD-5/AD-6); others are new scope; page span handled in E14.
- B8 no REVOKE from PUBLIC — false: Supabase default privileges grant to `anon`/`authenticated`/`service_role`, not PUBLIC; tests assert both roles denied. Service-role access untested — low, reject.
- B9 flaky concurrency tests / fixture rollback — false: `is_alive` cannot be False before the holder commits; `psycopg.connect` context rolls back on exception; per-test unique prefixes.
- B10 CI: no health check / compat check off — false/low: `/readyz` poll and CI fail-not-skip exist; `check_compatibility=False` deliberate. Missing `.env.example` entries — low, verified, met in 2.2b. → patch.
- B11 OQ-2 marker test brittle, no runtime dim check, FakeEmbedder ignores normalize — reject: marker is the AC; real embedders are 3.1.
- B12 CLI path hack, redundant validation, `endswith("_")` — low; matches `scripts/` pattern; reject low.
- B13 README re-migration detail, re-export alias, integration test 401/403 vs typo — low/false: PostgREST answers 404 for an unknown table, so a typo fails. → reject.
- V1 `limit`/`limit_per_leg` never asserted — pre-verified gap. → patch.
- V2 multi-batch upsert / scroll pagination untested — pre-verified gap. → patch.
- V3 409 creation-race branch untested — pre-verified gap. → patch.
- V-other adapter does not validate names; payload KeyError — reject: naming guard lives at entry points (scripts/settings) by design; KeyError see E10.

## Design Notes

Tables (all `public`, `timestamptz`, FKs `ON DELETE CASCADE` unless noted):
- `documents(doc_id uuid PK default gen_random_uuid(), law_id text NOT NULL, source_file text, title_vi text NOT NULL, domain text NOT NULL, doc_type text NOT NULL, issued_date date NOT NULL, effective_date date NOT NULL, expiry_date date, replaced_by text, succeeds_law_id text, content_hash text NOT NULL, status text NOT NULL default 'processing' CHECK in (processing, ready, replaced), uploaded_by text (uploader email; seed uses `OPERATOR_EMAIL` — supersedes the AD ER "uuid"), uploaded_at default now(), deleted_at, pages_unindexed int NOT NULL default 0, pages_unindexed_pages int[] NOT NULL default '{}', CHECK pages_unindexed = cardinality(pages_unindexed_pages))`; `CHECK (expiry_date IS NULL OR expiry_date >= effective_date)`; partial unique `law_id WHERE status='ready' AND deleted_at IS NULL` (AD-13); partial unique `content_hash WHERE deleted_at IS NULL`. No DB check ties `replaced_by` to expiry (manifest rows may carry `replaced_by` alone; upload validation is 2.6a).
- `chunks(chunk_id uuid PK, doc_id → documents, layout CHECK in LAYOUTS, ordinal int ≥ 0, article_ids text[] NOT NULL (cardinality ≥ 1), breadcrumb text NOT NULL default '', article_title text NOT NULL default '', text NOT NULL, start_page/end_page int, merge_record jsonb, dense extensions.halfvec(1024) NOT NULL)`, `UNIQUE (doc_id, layout, ordinal)`.
- `vocab(tokenizer CHECK in (word, syllable), term text, term_id integer GENERATED ALWAYS AS IDENTITY UNIQUE, PK (tokenizer, term))` — `integer` fits Qdrant's uint32 sparse indices.
- `chunk_terms(chunk_id → chunks, tokenizer, dl int ≥ 0, counts jsonb object {term_id: tf}, PK (chunk_id, tokenizer))`.
- `corpus_versions(name, layout, tokenizer, fingerprint, k1 double default 1.2, b double default 0.75, avgdl double default 0, built_at default now(), snapshot_names/snapshot_paths/snapshot_sha256 text[], snapshot_status text, git_tag, freeze_manifest_sha256, frozen_at, PK (name, layout, tokenizer))` (AD-10 list + `snapshot_status` from 2.9b; arrays allow split snapshot parts).
- `corpus_version_docs(name text, doc_id → documents ON DELETE RESTRICT, PK (name, doc_id))` — empty. No FK on `name` (the version PK is composite); RESTRICT backs tombstoning, so 2.3b cleanup only deletes non-members.

The dimension is a literal in the SQL (migrations are static); `test_models_config` asserts the literal equals `models.yaml`, the DB test asserts `format_type` of `chunks.dense`. `CREATE EXTENSION IF NOT EXISTS … WITH SCHEMA extensions` is a no-op if `vector` already lives elsewhere — the `format_type` check catches a wrong resolution. `term_ids` must not run inside a REPEATABLE READ transaction: the re-read must see rows committed by a concurrent caller.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests` (repo root, `PYTHONUTF8=1`) -- expected: all pass; DB/server-Qdrant tests skip locally without `DATABASE_URL`/`QDRANT_URL`.
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- expected: green.
- `uv run --project api python scripts/export_openapi.py` then `git diff --exit-code api/openapi.json` -- expected: no diff.

**Manual checks:**
- With the local Qdrant secrets file (`APP_ENV=dev`): `scripts/ensure_collection.py --version dev --layout article_bc --tokenizer word` creates `dev__article_bc__word` once, a second run is a no-op, then run the server-only tests with `QDRANT_URL` set; delete the collection afterwards.
