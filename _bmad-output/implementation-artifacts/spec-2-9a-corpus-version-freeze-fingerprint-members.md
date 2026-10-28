---
title: "Story 2.9a: Corpus Version Freeze: Fingerprint & Members"
type: feature
created: 2026-10-28
status: done
baseline_commit: 92d52cd6b6538d01538415d652dd94c8aaae9ba6
route: dispatch
review_loop_iteration: 0
context: _bmad-output/implementation-artifacts/epic-2-context.md
---

<frozen-after-approval>

## Intent

**Problem:** The live corpus has no immutable identity: `corpus_versions.fingerprint` is never written, `corpus_version_docs` has no writer, and nothing proves an eval run or rebuild addresses the same 49 Documents.

**Approach:** Add `scripts/freeze_corpus.py <name>` and a reusable `api/rag/freeze.py`. It validates the run (name, clean repo, unique name, quiet window, exactly the 49 manifest Documents ready, every required live collection present), computes a deterministic SHA-256 fingerprint from the members plus the chunking config hash, writes the fingerprint into each required collection's metadata, then one `corpus_versions` row per `(layout, tokenizer)` and the member rows, and writes a minimal `freeze_manifest.json`. Snapshot, restore and git tag stay in Story 2.9b, which extends the manifest.

## Boundaries & Constraints

**Always:**

- Reuse `rag.ports.VERSION_RE` (`^[a-z0-9][a-z0-9._-]{2,63}$`); a bad name exits 1 and stderr names the regex. Reject the reserved slots `live`, `dev`, `test`.
- Members are `documents.status='ready' AND deleted_at IS NULL`. Normalize law ids with `rag.text.norm_law_id`; require exactly the manifest's 49 law ids; report missing, not-ready and unexpected ids, then exit 1.
- Fingerprint = SHA-256 over canonical JSON of `{chunking_config_hash, members}`; `members` sorted by `doc_id`, each `{doc_id, content_hash (lowercase), metadata}`, metadata exactly `law_id, title_vi, domain, doc_type, issued_date, effective_date, expiry_date, replaced_by, succeeds_law_id`. Canonical JSON: `ensure_ascii=False`, `sort_keys=True`, `separators=(",", ":")`, strings NFC (`rag.text.nfc`), dates ISO (`YYYY-MM-DD`), `null` kept.
- Chunking hash = SHA-256 over canonical JSON of the six `ChunkConfig` thresholds, keyed by field name; any threshold change changes the fingerprint.
- Required collections are the four `SEED_LAYOUTS` pairs as `live__{layout}__{tokenizer}`. Missing → exit 3 `layout_unavailable` naming the pair, nothing written.
- Copy `k1`, `b`, `avgdl` from the matching `name='live'` rows; a missing row or `avgdl=0` exits 1. Set `frozen_at=now()`; leave snapshot, git-tag and manifest columns NULL.
- Write `{"fingerprint": <hex>}` via `set_collection_metadata` on every required collection. `NotImplementedError` means unsupported: the freeze still succeeds and reports `metadata_unavailable=true`.
- Every business failure precedes any version-row, member-row, metadata or manifest write. Errors are one stderr line `freeze_corpus: <code>: <message>`; success prints one JSON object. No line starts with `event:` or `data:`.
- Infrastructure failure (DB or Qdrant unreachable) before any write exits 4 `unavailable`.
- Success writes four `corpus_versions` rows (same fingerprint) and 49 `corpus_version_docs` rows in one transaction, then writes `freeze_manifest.json` at the repo root with exactly `{name, fingerprint, metadata_unavailable}` (UTF-8, sorted keys); `metadata_unavailable` is `true` when the metadata step reported unsupported.

**Never:**

- No snapshot, restore, git tag, Storage upload or manifest fields beyond the three keys above (Story 2.9b), or `--members` (Story 6.1).
- No document/chunk mutation; no collection creation, deletion or reconfiguration; no migration; no API/contract change.
- Exit codes: 0 success, 1 invalid input/precondition, 2 quiet window, 3 layout unavailable, 4 infrastructure unavailable.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected |
|---|---|---|
| Success | Valid name, clean repo, no jobs, 49 ready members, four collections | Exit 0; JSON `{name, fingerprint, members: 49, collections, metadata_unavailable}`; four version rows, 49 member rows, metadata and `freeze_manifest.json` written |
| Bad name / reserved | Fails regex; or `live`/`dev`/`test` | Exit 1; stderr names the regex or reserved slot; no writes |
| Duplicate name | Any `corpus_versions` row with the name | Exit 1; stderr names the version; no writes |
| Dirty repo | `git status --porcelain` non-empty | Exit 1; stderr says repo dirty; no writes |
| Quiet window | Any `ingest_jobs` row `queued` or `running` | Exit 2; stderr says quiet window violated; no writes |
| Member mismatch | Manifest id missing, not ready, tombstoned, or extra ready Document | Exit 1; stderr lists ids by category; no writes |
| Live params missing | No `name='live'` row for a pair, or `avgdl=0` | Exit 1; stderr names the pair; no writes |
| Collection missing | A required `live__{layout}__{tokenizer}` absent | Exit 3 `layout_unavailable`; stderr names the pair; no writes |
| Metadata unsupported | `set_collection_metadata` raises `NotImplementedError` | Exit 0; rows written; `metadata_unavailable=true` reported and recorded in `freeze_manifest.json` |
| Infrastructure unavailable | DB or Qdrant unreachable before any write | Exit 4 `unavailable`; stderr one line; no writes |
| Manifest write fails | Disk error after the DB commit | Exit 4 `unavailable`; committed rows stay (they are authoritative); stderr one line |

</frozen-after-approval>

## Code Map

- `api/rag/freeze.py` — new. Canonical JSON/NFC/ISO helpers, `chunking_config_hash`, `compute_fingerprint`, member/manifest checks, live-parameter lookup, metadata write, transactional inserts, minimal manifest write. Reuse `rag.ports.VERSION_RE`, `LIVE_VERSION`, `NON_PROD_VERSIONS`, `collection_name`; `rag.text.nfc`, `norm_law_id`; `rag.ingest.chunk.ChunkConfig`; `rag.ingest.stages.SEED_LAYOUTS`. Raise `FreezeError` like `rag.index_sync.SyncError`.
- `api/rag/ports.py` — add `collection_exists(collection: str) -> bool` to the `SearchIndex` protocol (next to `collection_metadata`, lines 266–268).
- `api/adapters/search_index/qdrant.py` — implement it via `self._client.collection_exists(name)` (near lines 281–288).
- `scripts/freeze_corpus.py` — new. Positional `<name>`, `--manifest` default `corpus/manifest.csv`, injection seams `environ`, `open_db`, `make_index`, `git_status`; clean-repo check via `git -C <root> status --porcelain`; exit 4 classification for connection failures; one-line errors; JSON stdout.
- `api/tests/test_freeze_corpus.py` — new. Golden pinned hex, threshold/metadata change, every matrix row, exit codes, no SSE, no writes on failure.
- `api/tests/test_search_index.py` — add `collection_exists` true/false for the fake and the real Qdrant.

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/ports.py` + `api/adapters/search_index/qdrant.py` — add/implement `collection_exists` — detect a missing layout without creating it.
- [x] `api/rag/freeze.py` — fingerprint, checks, metadata, transactional writes — one testable seam.
- [x] `scripts/freeze_corpus.py` — CLI, clean-repo check, error classification, JSON summary.
- [x] `api/tests/test_freeze_corpus.py` + `api/tests/test_search_index.py` — golden hash and the matrix.
- [x] Run verification; record manual checks or their absence.

**Acceptance Criteria:**
- Given fixed fixture members and the default chunking config, when the golden test runs, then the fingerprint equals the pinned hex; changing one metadata field or threshold changes it.
- Given any rejected precondition, when the CLI exits, then version tables and collection metadata are unchanged and stderr is one line.
- Given an adapter without metadata support, when the freeze completes, then exit is 0, the rows exist, and `metadata_unavailable=true` is reported and recorded in `freeze_manifest.json`.
- Given a successful freeze, when it returns, then `freeze_manifest.json` at the repo root has exactly `name`, `fingerprint`, `metadata_unavailable` and no other keys.

## Implementation Notes

## Spec Change Log

## Review Triage Log

Verdicts were rendered after checking each claim at the cited code. Rejected findings state the ground; patches are grouped by root cause under Routing.

| ID | Finding | Verdict | Evidence and disposition |
|---|---|---|---|
| BH1 | Collection metadata is written before the authoritative commit | low | `api/rag/freeze.py:526-528` does write metadata before `_write_rows` commits, so a failed commit can leave a fingerprint with no version row. Rejected: the approved Intent orders metadata before rows (changing it edits the spec), a compensating write adds untested complexity, no consumer reads collection metadata yet, and a retry overwrites it. |
| BH2 | `write_metadata` collapses per-collection outcomes | low | Verified at `api/rag/freeze.py:429-437`. A mixed supported/unsupported outcome cannot occur because one `QdrantIndex` serves all four collections; the mid-loop infrastructure case is BH1's transient state. Rejected with BH1. |
| BH3 | Duplicate and quiet-window checks are not locks | low | No advisory lock exists in `api/rag` or `api/adapters`; the check-then-act window is real. Rejected: the quiet-window check is the approved control, concurrent operator runs are not everyday use, and the fix needs worker-side locking outside this story. |
| BH4 | Every `psycopg.Error`, including `IntegrityError`, exits 4 | low | Verified in `classify` (`api/rag/freeze.py:91-101`); an `IntegrityError` race mislabels a precondition as an outage. Patch: map `psycopg.IntegrityError` to exit 1 before the generic branch. The catch-all for unexpected types is the intended one-line shield. |
| BH5 | The freeze record does not persist per-member hashes or the chunking hash | low | Verified: `corpus_version_docs` has only `(name, doc_id)`; `corpus_versions` stores only the 64-hex fingerprint. Rejected out of scope: the Intent's Never forbids migrations; manifest fields belong to 2.9b. |
| BH6 | `freeze()` accepts arbitrary collection names | low | Verified: only the list length is checked. Rejected: the only caller (the CLI) passes `settings.validate_collection` live names; a guard for a caller that does not exist is complexity. |
| BH7 | Manifest non-ID metadata is never compared with `documents` | low | Verified: `load_manifest_law_ids` reads `law_id` only. Rejected out of scope: the Intent requires exactly the manifest's 49 law ids and freezes metadata from `documents` by design. |
| BH8 | `replaced_by` is normalized differently from `succeeds_law_id` | low | Verified: `_text_optional` applies NFC only, while law ids use `norm_law_id`; `api/rag/ingest/stages.py:1186` writes `document.law_id` into `replaced_by`, and upload does not normalize it. Patch: use `_law_id_optional` for `replaced_by` in both payload builders. |
| BH9 | `freeze_manifest.json` dirties the clean-repo gate | low | Verified: no `.gitignore` entry. Rejected out of scope: the Intent leaves the manifest's fate to 2.9b, and Design Notes already document the operator commit/remove step. |
| BH10 | The manifest write is not atomic | low | Verified: `Path.write_text` truncates in place. Patch: write a sibling temp file and `os.replace`. |
| BH11 | A post-commit manifest failure reports a generic outage with no repair path | low | Verified: `OSError` classifies as exit 4 `unavailable`. Rejected: the matrix pins exactly that outcome with the committed rows staying; a distinct code or repair command edits the approved spec and is 2.9b work. |
| BH12 | Argparse bypasses the exit-code and one-line contract | medium | Confirmed: `python scripts/freeze_corpus.py` exits 2 (the quiet-window code) with multi-line usage. Patch: parser subclass that raises `FreezeError`, plus a test. |
| BH13 | The clean-repo gate decodes with the platform locale and can crash | low | Verified: `text=True` uses locale (cp1252 here). Git quotes non-ASCII paths by default, so the crash needs `core.quotePath=false`; still, explicit UTF-8 is the direct correction. Patch: `encoding="utf-8", errors="replace"`. |
| BH14 | The database half of the freeze suite can silently skip in CI | false | The skip branches run only on a pre-populated database. No module commits `public.documents` before `test_freeze_corpus` in the alphabetical CI order (corpus-schema tests roll back; admin tests clean up), and the full run executed every freeze/search-index test with zero skips (147 after the review patches). |
| BH15 | The golden test never varies `content_hash`/`doc_id`; `nulled` is misnamed | low | The pinned golden hex includes a specific `content_hash` and `doc_id`, so changing either normalization changes the pinned value and fails; the variable name is cosmetic, and null-vs-absent is defined by `.get`. Rejected: no behavioral defect. |
| BH16 | Dead constants and a duplicated contract | low | Verified: `MEMBER_METADATA_KEYS`, `FREEZE_MANIFEST_KEYS` and `EXIT_OK` are never read. Patch: delete the new dead constants. |
| BH17 | The protocol method breaks the surrounding style | false | `count` and `scan_payloads` already end with a docstring and no `...`; `QdrantIndex` does not inherit the Protocol, so no no-op is inherited. |
| BH18 | The real-server metadata merge contract is unverified | false | Probed the running Qdrant v1.19.2: after writing `{"a": 1}` then `{"fingerprint": "x"}`, metadata is `{"a": 1, "fingerprint": "x"}`. The merge docstring is accurate. |
| BH19 | The spec and sprint-status disagree | false | Transient by design: step-05 syncs `sprint-status.yaml` to `review` after the spec reaches `done`. |
| BH20 | Frontmatter lacks `story_key`; Implementation Notes is empty | low | Verified, but rejected: the fix edits this build's spec. |
| BH21 | The I/O matrix omits argument/env/git/mid-write failure rows | low | Rejected: the fix would edit the frozen I/O matrix. |
| BH22 | No dry run and no real-collection end-to-end exercise | low | Rejected out of scope: a dry run was not requested, and the 49-Document seed needed for an end-to-end freeze does not exist (recorded in Verification). |
| EC1 | Argparse usage error bypasses error handling | medium | Same defect as BH12; patched with it. |
| EC2 | A failed write leaves collections advertising a fingerprint | low | Same root as BH1/BH2; rejected with them. |
| EC3 | A `ChunkConfig` mapping missing a key raises `KeyError` classified as exit 4 | false | The CLI always passes `load_chunk_config()`'s dataclass; the `Mapping` branch has no production caller, and a malformed mapping is programmer misuse, not an operator state. |
| EC4 | A non-decodable git output or non-`FreezeError` seam crash escapes `main` | low | Same root as BH13; the decode half is patched with it. An injected seam raising an arbitrary exception is test-code misuse. |
| EC5 | An autocommit connection splits the two inserts | low | No caller passes an autocommit connection (`psycopg.connect(dsn)` is transactional); the CLI owns the connection. Rejected: a guard for a nonexistent caller is complexity. |
| EC6 | Concurrent freezes pass the duplicate check and hit the primary key | low | Same root as BH3; rejected with it. |
| EC7 | The default connection has no timeout | medium | Verified: `psycopg.connect` without `connect_timeout` can block when a host accepts TCP but never completes startup, instead of exiting 4. Patch: module-level default with `connect_timeout=10`, plus a test. |
| EC8 | Missing or non-ISO required dates hash as `'None'`/raw strings | false | `public.documents.issued_date` and `effective_date` are `date NOT NULL` (`0005_corpus_schema.sql:23-24`); the CLI path passes `date` objects. String inputs exist only in test fixtures. |
| VG1 | The production `_git_status` is never executed by a test | medium | Pre-verified: every test injects `git_status`; returning `result.stderr` would keep the suite green. Patch: real clean/dirty repository and non-repository tests. |
| VG2 | The database-row-to-member mapping is never asserted | medium | Pre-verified: the golden test bypasses `_read_members`; swapping SELECT columns would still produce a 64-hex fingerprint. Patch: fixed-value Document -> expected `member_payload` test. |
| VG3 | A non-`NotImplementedError` metadata failure is untested | medium | Pre-verified: only `NotImplementedError` is covered. Patch: `SearchIndexUnavailable` from `set_collection_metadata` exits 4 with no rows and no manifest. |

**Routing:** no `intent_gap` or `bad_spec` entries; no deferrals. Patch groups applied in full: BH4; BH8; BH10; BH12+EC1; BH13+EC4; BH16; EC7; VG1; VG2; VG3. Re-verification after patching: targeted `147 passed` (0 skips), API `1253 passed`, root `125 passed`.

## Design Notes

- Pinned payload shape:
  ```json
  {"chunking_config_hash":"<hex>","members":[{"content_hash":"<hex>","doc_id":"<uuid>","metadata":{"domain":"dan_su","doc_type":"luat","effective_date":"2017-01-01","expiry_date":null,"issued_date":"2015-11-24","law_id":"91/2015/QH13","replaced_by":null,"succeeds_law_id":null,"title_vi":"Bộ luật Dân sự"}}]}
  ```
  The name is excluded: the same corpus keeps one identity under any version name.
- Order: name → repo → duplicate → quiet window → members → live params → collections → fingerprint → metadata → DB transaction → manifest. Every check precedes every write; the manifest follows the commit because the rows are authoritative and a manifest claiming a freeze that never committed is worse than none.
- `freeze_manifest.json` sits at the repo root and is untracked in 2.9a, so the next freeze's clean-repo gate needs the operator to commit or remove it; Story 2.9b decides whether it joins the tag commit.
- `collection_exists` is the smallest port addition: `ensure_collection` creates, and `collection_metadata` raises an adapter-specific 404.
- Collection names go through `load_settings(env).validate_collection`, so a non-prod `APP_ENV` exits 1 before the collection check (`live__` is prod-only).
- Reserved names are rejected because the name is also the collection version slot; `live` also collides with seeded rows, `dev`/`test` do not.
- `corpus_version_docs` has one row per `(name, doc_id)`, not per collection. Tests must delete member rows before their fixture Documents (`ON DELETE RESTRICT`) and use unique names/prefixes.

## Verification

**Commands:**
- `uv run --project api python -m pytest -q api/tests/test_freeze_corpus.py api/tests/test_search_index.py` — expected: pass (CI supplies `DATABASE_URL`/`QDRANT_URL`).
- `uv run --project api python -m pytest -q api/tests` — expected: pass.
- `python -m pytest -q tests` from the repo root — expected: pass.

**Manual checks:**
- None planned: the script targets the production `live` corpus, and the 49-Document seed is not yet in the real database.

**Results (2026-10-28, after the review patches, disposable Postgres pgvector 0.8.7-pg16 on host port 55432, Qdrant v1.19.2):**
- Targeted: `147 passed`, no skips — every matrix-covering test ran (7 added by the review patches).
- API suite: `1253 passed`.
- Root suite, CI-equivalent command (`.github/workflows/ci.yml:68`): `125 passed`.
- Bare `python -m pytest -q tests` cannot collect locally (`ModuleNotFoundError: No module named 'psycopg'` in the system interpreter); environment gap, not a code failure — the CI-equivalent `uv` command is the authoritative run.
