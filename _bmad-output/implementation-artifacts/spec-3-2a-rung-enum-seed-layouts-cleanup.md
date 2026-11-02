---
title: 'Story 3.2a — Rung Enum & Seed Layouts Cleanup'
type: 'refactor'
created: '2026-11-01'
status: 'done'
baseline_commit: d7305d1c7973429b3ce16b3975f4251d240a1282
route: 'dispatch'
review_loop_iteration: 1
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The 2026-10-30 ladder cut (17 → 11 presets, 4 → 2 chunk sets) is not in the code: `Rung` still lists `B2, V1a, V1a_nofeat, V1b, V2, V2_syl`, `SEED_LAYOUTS` still builds `article/word` and `article_bc/syllable`, and the live environment still holds those retired collections, rows and snapshots, which makes `capacity_report.py` FAIL once the code is trimmed.

**Approach:** Trim `Rung` to the 11 preset names and regenerate the contract; trim `SEED_LAYOUTS` to `fixed/word` + `article_bc/word` and fix its consumers; add a dry-run-by-default `scripts/drop_retired_layouts.py` that the owner runs to delete the retired data, then records the 4 → 2 capacity for Story 2.10.

## Boundaries & Constraints

**Always:** `Rung` members == `{B0, V0, V3, V4, V5a, V5b, prod, B_thr, B_prompt, V5a_v4, V5b_v4}` (a test asserts it). `api/openapi.json` and `web/lib/api-types.ts` are regenerated in the same change. The retired set is an explicit constant `RETIRED_LAYOUTS = (("article","word"), ("article_bc","syllable"))`, never "anything not in `SEED_LAYOUTS`". Retired collections are found by listing Qdrant and parsing every name with `parse_collection_name(name, "prod")` — any version (live, dev, test, frozen, orphan rehearsal versions) whose pair is retired; other out-of-set names (`tmp__*`, unparseable) are only printed as warnings, never deleted. Retired snapshot objects are found by listing `corpus_versions/<name>/` for every version prefix and filtering `<layout>__<tokenizer>.snapshot*` of retired pairs (catches leftovers of failed freezes), not only from `snapshot_paths`. The script defaults to dry-run (prints the exact plan, changes nothing); only `--apply` deletes, in this order: Qdrant collections, Storage snapshot objects, then one DB transaction (`chunk_terms` syllable → `vocab` syllable → `chunks` article → retired `corpus_versions` rows). Every delete is idempotent (already-gone collection/object is a no-op; a rerun after a partial failure finishes the job). DB enum CHECKs and `LAYOUTS`/`TOKENIZERS` in `api/rag/ports.py:20-21` stay unchanged (`article`/`syllable` remain legal values; spine AD-1/AD-9). Env: `DATABASE_URL`, `QDRANT_URL` (+ optional `QDRANT_API_KEY`), `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`; the script does not depend on `APP_ENV` (parses as `prod` like `capacity_report.py:684`). Restoring a frozen version that was frozen with 4 pairs still works (restore reads only `SEED_LAYOUTS` rows).

**Never:** No migration, no `RungConfig`/presets/prompts/gate (Story 3.2b), no deletion of `fixed/word` or `article_bc/word` data, no deletion of `documents`, `corpus_version_docs`, freeze manifests or git tags, no automatic run of `--apply` by the agent.

**Decisions (owner, 2026-11-01):** split Story 3.2 into 3.2a (this) and 3.2b; retired data is removed by a dry-run-first script the owner runs (option 3b).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error handling |
|---|---|---|---|
| Dry run | default flags | plan: collections (existing only), snapshot paths, row counts per table; exit 0; zero writes | — |
| Apply | `--apply` | retired collections dropped; snapshot objects removed; rows deleted; summary JSON | — |
| Rerun | `--apply` after success | empty plan, exit 0 | — |
| Qdrant failure | drop fails mid-way | stop before Storage/DB, exit 4 | rerun completes |
| Storage failure | remove fails | stop before DB, no DB change, exit 4 | rerun completes |
| DB failure | error inside the transaction | rolled back, exit 4 | rerun completes |
| Orphan versions | `week6__article__word`, `old__article_bc__syllable` with no `corpus_versions` row | included in plan and dropped | — |
| Out-of-set names | `tmp__x`, `junk` | warning line only, never dropped | — |
| Missing env | any required var unset | — | exit 2, one stderr line |
| Kept data | `fixed/word`, `article_bc/word` rows/collections | untouched (asserted) | — |

</frozen-after-approval>

## Code Map

- `api/rag/contracts.py:92` `Rung` -- drop six members; in-module users: `AskRequest.rung` default `prod`, `AskEventMeta.rung`. Enum-value removal is a breaking change: bump `SCHEMA_VERSION` 1 -> 2 (procedure at `contracts.py:8-19`; CI `ci.yml:179-180` fails otherwise) and rebuild ALL `eval/tests/fixtures/*.sse` in the same change.
- `eval/scripts/make_fixture.py:130` uses `Rung.V2` → switch to `Rung.V3`; regenerate ALL FOUR `eval/tests/fixtures/*.sse` files with the script (each carries `schema_version` 1 → 2 after the bump); `eval/tests/test_contract.py:58-59` compares fixture bytes to the generator.
- `scripts/export_openapi.py`, `web/package.json` `gen:types` -- regen; CI `ci.yml:130-154` already fails on diff.
- `api/tests/test_stream_contract.py` -- add the exact-member assertion here (contract tests live here).
- `api/rag/ingest/stages.py:97` `SEED_LAYOUTS` -- trim; `DEFAULT_LAYOUTS` unchanged.
- Consumers derive from the constant; fix literals/prose only: `api/rag/freeze.py` (`:134` docstring, error text near `:543`), `scripts/seed_corpus.py` (`:12`, `:21` "four", `:832` `/4`), `scripts/freeze_corpus.py`, `scripts/restore_corpus.py`, `scripts/capacity_report.py`, `eval/tools/fixture_index.py`.
- Test literals: `api/tests/test_freeze_corpus.py` (4-pair params dict `:53-55`, hardcoded 4 at `:109-113`, `:865`, `:942`, `:945`, `article_bc/syllable` in expected error text `:1078`, `:1095`); `api/tests/test_seed_corpus.py` (`:733`, `:772`, `:1004` "4"/"4/4 cặp"). `test_capacity_report.py` and `test_restore_corpus.py` derive from the constant (OK). Drop the tautological `assert len(REQUIRED) == len(SEED_LAYOUTS)` (`REQUIRED` derives from `SEED_LAYOUTS`; the literal two-pair pin lives in `test_stages_chunk.py`).
- `scripts/drop_retired_layouts.py` plan details: skip every listed name starting with `tmp__` BEFORE parsing (a well-formed `tmp__article__word` parses as version `tmp` and would otherwise be dropped; test it). Snapshot version prefixes = DISTINCT `corpus_versions.name` ∪ parsed collection versions ∪ parents of retired `snapshot_paths` with the `corpus_versions/` prefix stripped (stored paths already start with it — never double it). Row counts must equal what `--apply` removes: the `chunk_terms` count includes the term rows of `layout='article'` chunks (the chunks DELETE cascades them), not only syllable rows. The collection split's `remaining` return is unused — the summary's `remaining_collections` = listed - dropped is the one definition.
- `scripts/drop_retired_layouts.py` connection selection: dry-run opens `index_sync.open_readonly`, `--apply` opens `psycopg.connect` and the `with`-exit commits. Tests must assert both WITHOUT injecting `open_db` (monkeypatch both constructors); a regression inverting the ternary or losing the commit must fail.
- Restore of a version frozen with 4 rows: `scripts/restore_corpus.py:131` reads only `SEED_LAYOUTS` rows; `capacity_report.py:635-639` accepts a row superset — add a test pinning both.
- Retired data (`api/db/migrations/0005_corpus_schema.sql`): `chunks` where `layout='article'` (cascades `chunk_terms`); `chunk_terms` where `tokenizer='syllable'`; `vocab` where `tokenizer='syllable'`; `corpus_versions` rows for the two retired pairs (all names); their `snapshot_paths` under `corpus_versions/<name>/<layout>__<tokenizer>.snapshot*` (`api/rag/freeze.py:561`).
- FK order verified safe: `chunk_terms` cascades from `chunks`; `corpus_version_docs` has no FK to `corpus_versions`; nothing else references `chunks`.
- `api/rag/ports.py:44` `parse_collection_name`, `:237` `SearchIndex` -- has neither list nor drop; add `list_collections()` and `drop_collection(name)` (no-op when absent) to the port, `api/adapters/search_index/qdrant.py` (inside `_mapped_errors`) and `api/adapters/search_index/fake.py`. `ensure_collection` keeps "never drops". `scripts/capacity_report.py:959` `_list_collections` is the raw-HTTP precedent; do not reuse it from `api/`.
- `ObjectStore.list(prefix)` (`ports.py:281`) returns direct files only; `remove` raises on store errors — wrap so an already-gone object is a no-op.
- `scripts/restore_corpus.py:25-110` -- pattern to copy: sys.path bootstrap, `_ArgumentParser`, `_require_env`, `connect_qdrant`, `connect_store`, exit codes 0/2/4 + one stderr line.

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/contracts.py`, `api/openapi.json`, `web/lib/api-types.ts`, `api/tests/test_stream_contract.py` -- trim, bump `SCHEMA_VERSION` to 2, regenerate, assert exact members.
- [x] `eval/scripts/make_fixture.py`, `eval/tests/fixtures/*.sse` -- `Rung.V3`, regenerate ALL FOUR fixtures with the script (`schema_version` 2).
- [x] `api/rag/ingest/stages.py` + consumers/test literals above -- 2 seed sets; add the 4-row-version restore/capacity test.
- [x] `api/rag/ports.py`, `api/adapters/search_index/qdrant.py`, `api/adapters/search_index/fake.py`, `api/tests/test_search_index.py` -- `list_collections`, `drop_collection` + unit tests (FakeSearchIndex runs Qdrant local mode).
- [x] `scripts/drop_retired_layouts.py` -- plan/apply as in the matrix; summary JSON lists dropped items, warnings and the remaining collections; `tmp__*` guard before parsing; snapshot prefixes without doubling; row counts include the chunks-DELETE cascade; dry-run/`--apply` connection selection as in the Code Map.
- [x] `api/tests/test_drop_retired_layouts.py` -- matrix rows with fake index/store; DB rows via the `test_restore_sql.py` fixtures (`DATABASE_URL` guard: skip locally, fail in CI); plus the `tmp__*` guard, cascade-aware counts and the connection-selection tests.
- [x] `api/integration_tests/` -- one dry-run test against dev (no `--apply`).

**Acceptance Criteria:**
- Given `Rung`, then its members equal the 11 preset names, `SCHEMA_VERSION` is 2, and the regenerated contract files are committed.
- Given the trimmed `SEED_LAYOUTS`, when seed/freeze/restore/capacity tests run, then they pass with 2 pairs.
- Given a dry run, then no Qdrant, Storage or DB call that writes is made (fakes record zero writes).
- Given `--apply` on a state holding both retired and kept data, then only retired data is gone and a rerun is a no-op.

## Design Notes

Skills to load before coding (AGENTS.md): `supabase-postgres-best-practices` (delete SQL/transaction), `qdrant-search-quality` (collection ops), `python-testing-patterns` (tests).

Owner actions after implementation (the agent never runs `--apply`): (1) `python scripts/drop_retired_layouts.py` against dev, read the plan; (2) rerun with `--apply`; (3) rerun `scripts/capacity_report.py` and keep its report as the 4 → 2 record for Story 2.10; (4) repeat on prod only if prod was ever seeded with 4 pairs. Old freeze manifests keep listing 4 pairs; they are historical records and are not rewritten.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests` -- all pass
- `uv run --locked --project api pytest -q eval/tests` -- all pass
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- all pass
- `PYTHONPATH=api uv run --locked --project api python scripts/export_openapi.py`, then `npm run gen:types` in `web/` -- `git status` shows no further diff
- `python scripts/eval_v2/verify_freeze.py` (from `work/`) -- unchanged
- `scripts/check_contract.py` (CI contract job, `ci.yml:179-180`) -- passes: the breaking-change list shows only the `Rung` trim and `info.version` went 1 -> 2

## Review Triage Log

- **edge-case-hunter / verification-gap (grouped)** — `api/rag/contracts.py:58` — removing six `Rung` members is an enum-value removal, a breaking change, but `SCHEMA_VERSION` stays 1. `contracts.py:12-14` mandates the bump; `check_contract.py:114-123,149-151,188-193` fails the CI contract job without it. Verified by running `structural_breaking` on the two `openapi.json` versions: `Rung: enum value(s) removed: ['B2', 'V1a', 'V1a_nofeat', 'V1b', 'V2', 'V2_syl']` with base 1, head 1. Verdict: **high** — route: **bad_spec** (the spec's Code Map/Tasks/Verification never required the documented bump procedure).
- **blind-hunter** — `scripts/drop_retired_layouts.py:133-147` — `tmp__article__word` parses (`VERSION_RE` accepts `tmp`, prod grammar has no version restriction) and would be dropped, violating the frozen "`tmp__*` ... only printed as warnings, never deleted". The only tmp test uses the unparseable `tmp__x`. Verdict: **medium** — route: **patch** (guard `tmp__*` before parsing; test a well-formed name).
- **blind-hunter / verification-gap (grouped)** — `scripts/drop_retired_layouts.py:265-272` — the dry-run/`--apply` connection selection and the connection-context commit are never exercised: every test injects `open_db`. An inverted ternary or a lost commit would ship green while the owner's `--apply` silently writes nothing. Verdict: **medium** — route: **patch** (assert dry-run picks `index_sync.open_readonly` and `--apply` picks `psycopg.connect` with a clean `__exit__`, constructors monkeypatched, `open_db` omitted).
- **blind-hunter** — `scripts/drop_retired_layouts.py:66-77` — `COUNT_SQL`/`DELETE_SQL` delete every `tokenizer='syllable'` row and every `layout='article'` chunk, not only the retired pairs. Verdict: **false** — the frozen block and Code Map prescribe exactly these clauses; the only pair that could be over-deleted (`article/syllable`) was never seeded by `SEED_LAYOUTS`, and the kept pairs' rows are untouched.
- **blind-hunter / edge-case-hunter (grouped)** — `scripts/drop_retired_layouts.py:177-198` — a failed freeze that uploaded snapshots and died before committing rows leaves `corpus_versions/<name>/` with no DB row and no collection, so no prefix is derived and the objects survive `--apply`. Verdict: **low** — rejected: requires a historical freeze failure in the upload-to-commit window whose name was never reused; impact is a few orphaned storage objects; the fix needs folder enumeration (new port surface), more than a direct correction.
- **blind-hunter / edge-case-hunter (grouped)** — `scripts/drop_retired_layouts.py:183-187` — `path.rsplit("/", 1)[0]` on a stored path yields `corpus_versions/v2026`, then `SNAPSHOT_PREFIX` is prepended again: the doubled `corpus_versions/corpus_versions/` listing always returns nothing, and the line is redundant anyway (DISTINCT names covers every version with rows). Verdict: **low** — route: **patch** (strip the prefix or drop the line).
- **blind-hunter / verification-gap (grouped)** — `scripts/drop_retired_layouts.py:216-221` — `_delete_rows` reports per-statement `rowcount`s, but the chunks DELETE cascades the `article/word` term rows after the syllable delete, so the summary under-reports (the real-DB test shows 6 inserted, 3 reported, 4 removed). Verdict: **low** — route: **patch** (the `chunk_terms` DELETE/count must include the term rows of `layout='article'` chunks so the plan equals what `--apply` removes).
- **blind-hunter** — `scripts/drop_retired_layouts.py:201-213` — the spec asks to wrap `remove` so an already-gone object is a no-op; re-listing plus intersect leaves a list-to-remove race. Verdict: **low** — rejected: the rerun no-op (the matrix's requirement) is satisfied by the re-list, a concurrent remover during the owner's one-time apply is unlikely, and the failure still obeys the matrix contract (exit 4, rerun completes); wrapping needs the storage client's missing-object exception, which is speculative.
- **blind-hunter** — `scripts/drop_retired_layouts.py:134-156` — `_collection_plan` builds a `remaining` list that `_plan` discards and recomputes differently (seed pairs only vs `listed - dropped`). Verdict: **low** — route: **patch** (drop the unused return; the summary's partition is the one definition).
- **blind-hunter** — `scripts/drop_retired_layouts.py:167-174` — the plan reports only row counts, not which version names lose `corpus_versions` rows. Verdict: **false** — the frozen matrix specifies "row counts per table"; every affected version name is already visible through the dropped collection names and snapshot paths.
- **blind-hunter** — `scripts/drop_retired_layouts.py:92-109` — `_classify` duplicates `freeze.classify` and maps `psycopg.IntegrityError` to exit 4 while freeze maps it to exit 2. Verdict: **false** — the frozen matrix mandates "DB failure ... inside the transaction ... exit 4"; the spec also directs copying the `restore_corpus.py` pattern.
- **blind-hunter** — `api/tests/test_freeze_corpus.py:108-112` — `assert len(REQUIRED) == len(SEED_LAYOUTS)` is a tautology (`REQUIRED` derives from `SEED_LAYOUTS`); the old literal `== 4` pin is gone. Verdict: **low** — route: **patch** (drop the tautological line; the literal two-pair pin lives in `test_stages_chunk.py`).
- **blind-hunter** — `api/integration_tests/test_drop_retired_layouts_dev.py:69-79` — the dev dry-run test passes vacuously when the plan is empty and never checks Storage. Verdict: **low** — rejected: after the owner's cleanup dev is legitimately empty and the test must still pass; the planner is covered by the unit matrix in the same CI run; a non-empty precondition would break CI post-cleanup.
- **blind-hunter** — `api/rag/freeze.py:6,12`, `scripts/seed_corpus.py:12` — docstrings still hardcode "the two live collections", "verify all" (lost its noun), "two (layout, tokenizer) chunk sets" while the same change removed count literals elsewhere. Verdict: **low** — route: **patch** (reword to "one per seed pair", "verify all snapshots", "the `SEED_LAYOUTS` chunk sets").
- **blind-hunter** — `spec-3-2b-...md` — "defaults + 11 explicit presets + prod alias" implies 12 presets vs "exactly 11", and three line citations drift after the 3.2a trim. Verdict: rejected — the fix edits a different spec, whose own note says its step-02 re-checks it against the 3.2a result.
- **blind-hunter** — this spec's Code Map says `fake.py` gains the two methods and the DB tests use `test_restore_sql.py` fixtures; in fact `FakeSearchIndex` inherits them from `QdrantIndex` and the tests reuse the same fixture chain `test_restore_sql.py` itself imports. Verdict: rejected — the fix would edit this build's spec, and the intent (fake supports the ops; real-schema DB test with the guard) is satisfied.
- **blind-hunter** — `deferred-work.md:214` — the entry calls 3.2b a "draft" while its spec says `ready-for-dev`. Verdict: route **defer** — pre-existing working-tree change, not caused by this story.

Loop 2 rows:

- **blind-hunter / edge-case-hunter (grouped, carried)** — `scripts/drop_retired_layouts.py:184-197` — same claim as the loop-1 failed-freeze row (surviving snapshot objects from a freeze that died before row commit). Carried: verdict **low** — rejected; never patched or deferred again.
- **blind-hunter (carried)** — `scripts/drop_retired_layouts.py:58-87` — same claim as the loop-1 axis-SQL row (`tokenizer='syllable'`/`layout='article'` deletes vs the retired-pair phrasing). Carried: verdict **false** — rejected; never patched or deferred again.
- **blind-hunter (carried)** — `spec-3-2b-...md:76` — same claim as the loop-1 "12 vs 11 presets" row. Carried: rejected — the fix edits a different spec whose step-02 re-checks it.
- **blind-hunter (carried)** — `spec-3-2b-...md:56` — same claim as the loop-1 stale-line-citations row. Carried: rejected — the fix edits a different spec whose step-02 re-checks it.
- **blind-hunter (carried)** — this spec's Code Map `fake.py`/`test_restore_sql.py` wording — same claim as the loop-1 row. Carried: rejected — the fix would edit this build's spec.
- **blind-hunter (carried)** — `deferred-work.md:214` "draft" vs `ready-for-dev` — carried from loop 1: route **defer**, executed now (the loop-1 loopback left it unprocessed).
- **blind-hunter** — `api/rag/freeze.py:659` — `_write_rows` still documents "Four version rows"; it writes one per seed pair. Verified. Verdict: **low** — route: **patch** (reword to "one version row per seed pair").
- **blind-hunter / verification-gap (grouped)** — `api/rag/contracts.py:163,185` — the "(additive; `SCHEMA_VERSION` stays 1)" comments are now false with `SCHEMA_VERSION` = 2. Verified. Verdict: **low** — route: **patch** (reword as historical notes).
- **blind-hunter** — `api/integration_tests/test_drop_retired_layouts_dev.py:66` — `remaining_collections` is only checked for sortedness; the partition invariant is asserted only in the unit tests. Verdict: **low** — route: **patch** (add the disjoint/partition assertion; a direct one-line correction).
- **blind-hunter** — `scripts/drop_retired_layouts.py:22-25` — the success-shape notation implies all keys are always present, but dry-run and `--apply` emit different key sets. Verdict: **low** — route: **patch** (spell out both shapes in the docstring).
- **blind-hunter** — `scripts/drop_retired_layouts.py:224-229` — `_delete_rows` reports the pre-deletion plan as `deleted_rows`; the SQL test asserts the return against its own argument. Verdict: **low** — rejected: the plan counts are proven equal to actual removal by the SQL test's post-delete state checks, and post-change no process can produce new retired rows between plan and delete; capturing cascade-aware real rowcounts is more than a direct correction.
- **blind-hunter** — this spec's drifted line anchors (`ports.py:237`, `:281`, `freeze.py:134`, `:543`, `capacity_report.py:684`). Verdict: rejected — the fix would edit this build's spec.
- **blind-hunter** — no `deferred-work.md` entry for the rejected failed-freeze gap. Verdict: **false** — the gap and its rejection rationale are already recorded in this triage log, and the carried row closes the defer route; no ledger entry is owed for a rejected-low finding.

## Spec Change Log

- **Loop 1 (2026-11-02)** — Trigger: high finding (edge-case-hunter / verification-gap): the `Rung` trim removes enum values, so `check_contract.py` fails in CI while `SCHEMA_VERSION` stays 1; the spec never required the documented bump. Amended (non-frozen): the Code Map and task 1 now require bumping `SCHEMA_VERSION` to 2 and rebuilding all four `eval/tests/fixtures/*.sse`; the acceptance criterion pins `SCHEMA_VERSION` = 2; Verification adds the contract gate. The review's patch findings were folded in as Code Map/task clarifications (the `tmp__*` guard, non-doubled snapshot prefixes, cascade-aware row counts, the dropped tautological assertion, the connection-selection tests, the prose rewording). Known-bad state avoided: a change that cannot pass the CI contract job. KEEP: the exact 11-member `Rung` set and its assertion; `SEED_LAYOUTS` = fixed/word + article_bc/word with `DEFAULT_LAYOUTS` untouched; the SearchIndex `list_collections`/`drop_collection` port additions (sorted list, absent = no-op, lost-race 404 swallowed; fake inherits via `QdrantIndex`); the `drop_retired_layouts.py` shape (explicit `RETIRED_LAYOUTS`, dry-run default, Qdrant → Storage → one DB transaction in that order, idempotent, exit 0/2/4 with one stderr line, summary JSON with plan/dropped/remaining/warnings, prod grammar, never `APP_ENV`); the V2→V3 eval fixture switch; the full fake-based matrix tests, the real-Postgres SQL test with the `DATABASE_URL` guard and the dev integration dry-run test.
