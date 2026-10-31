---
title: 'Story 2.10 — Week-6 Capacity Measurement'
type: 'feature'
created: '2026-10-28'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '5243f4c97b3e2b385ef34a039f2369935d91e643'
context:
  - '_bmad-output/implementation-artifacts/epic-2-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** NFR-4 needs proof that the 49-document corpus fits Supabase's 500 MB database and the shared Qdrant cluster's 1 GB RAM / 4 GB disk at the week-6 checkpoint, in a repeatable report the thesis can cite. Retrieval in every environment runs on Qdrant (dense + sparse BM25); Supabase cannot serve BM25, so the named corpus-version collections used for Dev/Test accuracy must be measured and verified, not only `live__`.

**Approach:** Add `scripts/capacity_report.py`: a read-only measurement of the prod database, the dev database, and every allowed collection on the shared Qdrant cluster; PASS/FAIL against pinned free-tier limits; report `reports/capacity-week6.md` plus one JSON summary. No product code changes. Story 2.10 now; Story 4.7 keeps demo readiness and the optional dashboard.

## Boundaries & Constraints

**Always:**
- Read-only: `index_sync.open_readonly` on prod (`DATABASE_URL`) and dev (`DEV_DATABASE_URL`) when non-prod collections exist; Qdrant only `GET /collections`, exact `count`, `scan_payloads`, `index_sync.diff`; no writes, rebuilds, snapshots or temp collections.
- Limits: DB 500 MiB; Qdrant RAM 1 GiB, disk 4 GiB. DB PASS requires the AC2 three-table sum and `pg_database_size` both ≤ 500 MiB; whole DB is the binding platform guard. 3072-dim = `3 * dense_bytes`, an estimate.
- RAM/disk from `reports/qdrant-console-capture.json` (`captured_at`, `ram_used_bytes`, `disk_used_bytes`, `source`); missing/malformed/older than 24 h → exit 2.
- Article from `load_expectations()` only: 49 rows, 4,887 expected, 4,885 actual, exceptions `33/2005/QH11`, `283/2026/NĐ-CP`; never from chunk rows; CSV mismatch → exit 2.
- Allowed: `{version}__{layout}__{tokenizer}` with a `SEED_LAYOUTS` pair; version `live`, `dev`, `test`, or a fully frozen `corpus_versions` name (one row per `SEED_LAYOUTS` pair with `frozen_at` set). `tmp__*`, unknown/non-SEED/unparseable names → FAIL.
- Required (owner 2026-11-01, derive from `SEED_LAYOUTS`): one collection per `SEED_LAYOUTS` pair — the `live__` set and the same pairs of the latest frozen version (the Dev/Test accuracy index); today four pairs, two after Story 3.2 trims the seed, with no script change; missing or zero expected → exit 2. `live` expected = prod eligible rows (`deleted_at IS NOT NULL OR status='ready'`); frozen expected = member-owned `corpus_version_docs` chunks. Every frozen collection found is gated the same way.
- `dev__`/`test__`: when present, expected from the same predicate on `DEV_DATABASE_URL`; count and `diff` must match, else FAIL; no DSN → exit 2. Absence is reported; the accuracy index is the frozen version above. `test__` is also the CI fixture namespace, where CI `sync_check` stays primary.
- Any count mismatch, diff drift or overage is FAIL; `dev`/`test` counts are never `n/a`.
- Provenance: generated_at UTC ISO-Z, git HEAD, frozen name + fingerprint (`--corpus-version`, else latest `frozen_at`), capture timestamp.
- Report UTF-8/LF with parents; default `reports/capacity-week6.md` (gitignored), `--output`; FAIL records `Owner decision` from `--owner-decision`, else pending.
- Exit 0 PASS, 1 FAIL, 2 invalid/precondition, 4 unavailable; 0/1 print one JSON (`passed`), 2/4 one stderr line `capacity_report: <code>: <message>`.
- Preconditions (exit 2): `APP_ENV=prod`, `DATABASE_URL`, `QDRANT_URL` (optional key), a frozen version, required collections, no `processing` docs or `ingest_jobs` queued/running on prod, `DEV_DATABASE_URL` when needed. Validate with `parse_collection_name(name,'prod')`; never call `load_settings` (prod needs `SUPABASE_URL`).

**Never:**
- No `api/` product module, port/adapter, migration, `web/` or SearchIndex port changes; collection enumeration is raw REST like `scripts/wake_services.py:69-73`.
- No temp collections, rebuilds, snapshots, restores, seeding, deletes or vacuums.
- No new CI job or secrets; the report is not committed.
- Do not derive RAM/disk from document counts; do not compare dense/sparse vectors byte-for-byte (Supabase is the source; `rebuild_index.py` derives vectors deterministically; NFR-8 parity is ids, payload and counts).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| HAPPY_PATH | healthy prod/dev DBs, fresh capture, counts match, diffs clean | report written; JSON `passed: true`; exit 0 | N/A |
| DB_OVER | three-table sum or `pg_database_size` > 500 MiB | DB FAIL + overage; exit 1 | report written |
| QDRANT_OVER | RAM > 1 GiB or disk > 4 GiB | Qdrant FAIL + overage; exit 1 | report written |
| COUNT_MISMATCH | live/frozen/dev/test count ≠ expected, or diff not clean | row FAIL with expected/actual; exit 1 | list mismatches |
| DEV_TEST | `dev__`/`test__` present or absent | present: gated against `DEV_DATABASE_URL`; absent: reported, no exit change | present without DSN → exit 2 |
| OUT_OF_SET | `tmp__*`, unknown version, non-SEED pair, unparseable | FAIL and name it; exit 1 | report written |
| MISSING_PRECONDITION | capture bad/stale; CSV pin mismatch; no frozen version; required collection missing/empty; processing or queued jobs; dev DSN missing when needed | no report | stderr; exit 2 |
| UNAVAILABLE | DB or Qdrant unreachable | no report | stderr; exit 4 |

## Open Questions

None. The 500 MB gate is resolved as both the AC2 three-table sum and the whole-database size; no planning-document edit is required.

</frozen-after-approval>

## Code Map

- `scripts/capacity_report.py` — NEW; the whole story.
- `scripts/sync_check.py:46-92` — injectable `main(argv, environ, make_index, open_db, make_store, now)`; `require_env`/`classify` live in `api/rag/index_sync.py`.
- `scripts/seed_corpus.py:679,694-704,848-852` — `_git_commit`, markdown render, UTF-8/LF writer with parents.
- `scripts/wake_services.py:69-73` — raw `GET {QDRANT_URL}/collections` with `api-key`.
- `api/rag/index_sync.py:65-78,88-97,136-141,144-174,214-234` — `classify`, `open_readonly`, `processing_doc_ids`, `expected_points`, `diff`.
- `api/rag/ports.py:20-31,44-66,69-74` — `parse_collection_name`, `collection_name`, `LAYOUTS`/`TOKENIZERS`.
- `api/rag/ingest/stages.py:95-102` — `SEED_LAYOUTS` pairs.
- `api/rag/ingest/expectations.py:40-81` — `load_expectations`.
- `api/adapters/search_index/qdrant.py:42-46,234-239,259-275` — `connect`, exact `count`, `scan_payloads`.
- `api/rag/freeze.py:136-140,309-322,632-645` — `required_collections`, quiet-window SQL, `version_members`.
- `api/db/migrations/0005:17-34,55-93,98-129`, `0006:10-25`, `0009:22-24` — documents, chunks, vocab, chunk_terms, corpus_versions, corpus_version_docs, `ingest_jobs.state`, `file_name`.
- `api/tests/test_freeze_corpus.py:62-70` — importlib script loading; `tests/test_repo_layout.py:51+` — `REQUIRED_FILES`.
- `corpus/expectations/article_counts.csv` — pinned article counts.
- `config/settings.py:120-145` — `load_settings`; never call it (prod needs `SUPABASE_URL`).

## Tasks & Acceptance

**Execution:**
- [x] `scripts/capacity_report.py` — NEW: argparse (`--capture`, `--output`, `--corpus-version`, `--owner-decision`), prod/dev read-only measurement, collection gate, PASS/FAIL, markdown + JSON, exits 0/1/2/4.
- [x] `api/tests/test_capacity_report.py` — NEW: stub DB cursor, fake index, injected listing/capture/clock; cover every matrix row; one `DATABASE_URL`-gated pinned-SQL test.
- [x] `tests/test_repo_layout.py` — add `scripts/capacity_report.py` to `REQUIRED_FILES`.

**Acceptance Criteria:**
- Given a healthy prod/dev state and a fresh capture, when the script runs, then the report carries article 49/4,887/4,885 plus exceptions, the prod DB physical and logical breakdown, the 3× 3072-dim estimate, every live/frozen/dev/test collection expected/actual/status, live/dev/test diffs, RAM/disk with headroom and provenance, and it exits 0 with one JSON.
- Given an overage, count mismatch, diff drift or out-of-set name, when the script runs, then the offending row is FAIL with its evidence columns (expected/actual for counts and diffs; limit/used for overages), the report is written and the script exits 1; `dev`/`test` counts are never `n/a`.
- Given `dev__`/`test__` without `DEV_DATABASE_URL`, or a required collection missing or empty, when the script runs, then it exits 2 without a report.
- Given the same commit and corpus twice, when the script runs twice, then DB bytes, article counts and point counts are identical; RAM/disk may differ.
- Given `--output tmp/new/dir/report.md`, when the report is written, then it is UTF-8 with LF endings and parent directories exist.

## Implementation Notes

- Implemented 2026-11-01: `scripts/capacity_report.py` (1,097 lines) + `api/tests/test_capacity_report.py` (967 lines) + one `REQUIRED_FILES` entry. Pinned SQL split into four explicit logical-sum queries (`text`, `dense`, `counts`, `term`) — the Design Notes block expressed two queries plus comments. Qdrant listing is raw `GET /collections` via `urllib` like `wake_services.py`; dev/test expected counts reuse `index_sync.expected_points` against `DEV_DATABASE_URL`. Verified: 36 passed + 1 skipped without `DATABASE_URL` (pinned-SQL test); 37 passed with a real pgvector container; root suite 126 passed. Live week-6 run still needs an operator-placed same-day capture + prod/dev credentials.

## Review Triage Log

- low (patch) BH1: Article counts section hardcodes `Status: **PASS** — pinned ...` so a FAIL run prints PASS in a section under a FAIL header. Confirmed in `_markdown_lines`; both existing tests miss the contradiction.
- medium (patch) BH2: `_validate_capture` rejects only `age > CAPTURE_MAX_AGE`; a future-dated `captured_at` passes and the report cites a future timestamp. Confirmed in diff; duplicated by EC2.
- medium (patch) BH3: `_measure_database` sums whatever `SQL_TABLE_SIZES` returns; a missing relation silently undercounts the AC2 gate while still passing. Confirmed; the relation set is never checked at runtime.
- medium (patch) BH4: the pinned-SQL test only proves the queries parse on empty tables (`isinstance(int) and >= 0`); `pg_column_size` over a real halfvec/TOAST row is never exercised. Grouped with VG5.
- medium (patch) BH5: `_list_collections` (the only code that talks to Qdrant Cloud) is never executed by any test. Grouped with VG1.
- low (rejected) BH6: `main(["--help"])` raises SystemExit after printing help — standard argparse behavior shared by every script in `scripts/`; unlikely met; the "fix" (override `exit()`) adds semantics, not a direct correction.
- low (patch) BH7: provenance copies the fingerprint from `corpus_versions` without noting it is not re-verified (unlike the rebuild path). Confirmed; honest labeling is a direct correction.
- low (patch) BH8: `FrozenVersion.frozen_at` is used for selection then dropped from both JSON and markdown provenance. Confirmed in `to_json`/`_markdown_lines`.
- low (patch) BH9: provenance records neither the Qdrant endpoint nor the capture age, so a report cannot identify the measured cluster or freshness. Confirmed; direct addition.
- low (patch) BH10: `_load_counts` checks aggregates + exception set only; compensating per-row edits (+2/−2) pass. Confirmed; add the per-row `actual == expected` invariant.
- low (patch) BH11: Parity does not state that frozen expected counts derive from current `chunks` joined to `corpus_version_docs`, making a frozen FAIL indistinguishable from index drift. Confirmed; one clarifying sentence.
- medium (patch) BH12: the dev/test gate expression duplicates the live one and has no payload-drift test. Grouped with VG4.
- low (rejected) BH13: `diff` recomputes `expected_points` internally (index_sync.py:218) — a perf nit on a 49-document corpus with no user-visible harm; the fix is a signature refactor, not a direct correction.
- low (rejected) BH14: `_git_head` has no injection seam and the test pins 40 chars — the suite runs inside the repo everywhere it runs; `"unknown"` is graceful degradation; a new seam is added surface, unlikely to be met.
- false BH15: the markdown is a pure function of the Report fields the determinism test already compares (db, articles, collection expected/actual/status); generated_at and capture rows are legitimately excluded by AC4 ("RAM/disk may differ").
- false BH16: `_STUB_SQL` creates only `auth.*` (test_migrations.py:46-54) and migrate runs into the unique ledger schema that the `migrated` fixture drops; no public tables are left behind — the isolated-ledger pattern matches `test_freeze_corpus.py`.
- false BH17: the 3× projection is owner-pinned in the frozen block ("3072-dim = 3 * dense_bytes, an estimate"); the pinned SQL is the owner's Design Notes; the 1024 dimension is pinned equal to the migration by an existing models-config test.
- medium (patch) BH18: `_frozen_versions` raises `invalid_version` for ANY name with mismatched fingerprints, aborting the run on a version nobody requested. Confirmed at the `len(fingerprints) != 1` raise. Grouped with VG6.
- false BH19: `## Mốc dữ liệu` is the owner-pinned skeleton heading (frozen Design Notes); Vietnamese inside that section is intentional; status tokens are the report's defined vocabulary.
- medium (patch) EC1: `_read_capture` catches OSError/JSONDecodeError only; a non-UTF-8 file raises `UnicodeDecodeError`, which escapes `main`'s narrow first try (SyncError only) as a traceback exit 1 — breaking the one-line exit-2 contract. Confirmed in the diff.
- medium (patch) EC2: duplicate of BH2 (future-dated capture passes the staleness gate).
- low (rejected) EC3: the frozen block scopes the quiet window to prod ("on prod"); a transient dev-DB ingest during a deliberate week-6 checkpoint is unlikely; adding a dev quiet-window guard goes beyond the line the intent drew.
- medium (patch) VG1: `_list_collections` request/parse/error path never executed; the layer demonstrated the suite stays green under a broken URL/header. Pre-verified.
- medium (patch) VG2: the frozen `empty_expected` precondition is unreachable in tests (the live loop raises first over the same SEED_LAYOUTS order; `frozen_counts` hook unused; no frozen-collection-removal test). Pre-verified.
- medium (patch) VG3: `_read_capture` success path and `main`'s `--capture` wiring never exercised (every test injects `capture_reader`). Pre-verified.
- medium (patch) VG4: the dev/test rows' diff gate is never asserted (equal counts + drifted payload). Pre-verified.
- medium (patch) VG5: `SQL_FROZEN_CHUNKS`/`SQL_QUIET_WINDOW` predicates unverified (empty-table assertions only). Pre-verified.
- medium (patch) VG6: `_frozen_versions` qualification filters unexercised (partial pairs, `frozen_at=None`, differing fingerprints). Pre-verified.

## Design Notes

Pinned SQL (read-only):
```sql
SELECT pg_database_size(current_database());
SELECT c.oid::regclass AS relation, pg_total_relation_size(c.oid) AS total,
       pg_relation_size(c.oid) AS heap,
       pg_total_relation_size(c.oid) - pg_table_size(c.oid) AS indexes,
       pg_table_size(c.oid) - pg_relation_size(c.oid) AS toast_fsm_vm,
       COALESCE(pg_total_relation_size(NULLIF(c.reltoastrelid, 0)), 0) AS toast
FROM pg_class c
WHERE c.oid IN ('public.chunks'::regclass, 'public.chunk_terms'::regclass, 'public.vocab'::regclass);
SELECT COALESCE(sum(pg_column_size(text)), 0) FROM public.chunks;          -- same over dense
SELECT COALESCE(sum(pg_column_size(counts)), 0) FROM public.chunk_terms;  -- vocab: over term
```

Physical buckets are additive (`total = heap + indexes + toast_fsm_vm`; `toast` is inside `toast_fsm_vm`); column sums are logical and not additive, so report separately with no residual. Headroom = `(limit - used) / limit * 100`, one decimal. The 3072-dim figure is `3 * dense_bytes` because 3072 = 3 × the pinned 1024 dimension (exact for halfvec) — a bake-off projection, labeled estimate, never a measurement.

Expected counts: `live` via `index_sync.expected_points` on prod; `dev`/`test` on `DEV_DATABASE_URL`; frozen via `chunks` joined to `corpus_version_docs`. `diff` runs for live/dev/test; frozen uses the member count because rebuilds are deterministic. One cluster hosts all versions, so console RAM/disk is cluster-wide and every collection shares headroom. Capture shape `{"captured_at": "...Z", "ram_used_bytes": N, "disk_used_bytes": N, "source": "..."}`, captured the same day, archived outside git. Rerun determinism: the three-table physical buckets and the article/point counts are deterministic; `pg_database_size` covers the whole project DB (auth/storage schemas, autovacuum) and may drift between runs — report it, and gate the two-run equality on the three-table sum.

Frozen selection: `--corpus-version` names a version explicitly; if that version lacks one `corpus_versions` row per required pair, any `frozen_at`, or a fingerprint, exit 2 (`invalid_version`) — no silent fallback, so a typo cannot mislabel provenance. Without the flag, select the latest `max(frozen_at)` qualifying name. Every frozen collection found is gated; only the selected version is required.

Report skeleton: `# Capacity report — week 6`; `## Article counts`, `## Supabase database`, `## Qdrant cluster`, `## Collections` (live/frozen/dev/test), `## Parity`, `## Provenance`, `## Mốc dữ liệu`. JSON carries `passed`, per-area verdicts (DB/Qdrant rows with limit/used/headroom), the collections table (expected/actual/status per row) and provenance; on FAIL it also carries `owner_decision` (`--owner-decision` value or `pending`).

## Verification

**Commands:**
- `PYTHONUTF8=1 uv run --project api python -m pytest -q api/tests/test_capacity_report.py` — pass.
- `PYTHONUTF8=1 python -m pytest -q tests` — pass.
- `PYTHONUTF8=1 uv run --project api python scripts/capacity_report.py --capture reports/qdrant-console-capture.json` — exit 0/1, report at `reports/capacity-week6.md`; set `DEV_DATABASE_URL` when dev/test collections exist; rerun and diff DB/article/point counts only.
- `git status --porcelain` — no tracked report changes (`reports/` is ignored).
