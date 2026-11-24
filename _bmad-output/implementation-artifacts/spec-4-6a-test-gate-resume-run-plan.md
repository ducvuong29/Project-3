---
title: 'Story 4.6a: Test gate, resume and 9-config run plan'
type: 'feature'
created: '2026-11-24'
status: 'done'
baseline_commit: 'e6637ccd9257e979646fd87bbc36621095f98cda'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-4-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The once-only confirmatory Test run (FR-29) cannot be run safely: the runner does not refuse a second Test run, does not check a 49-member frozen corpus or run `verify_split.py`, stores no per-file frozen hashes, aborts unrecoverably on one transient error, and runs one config per invocation, so the 9 configs could start with mixed preconditions.

**Approach:** Harden the `tier=test` gate, add bounded retry and `--resume`, and add a `run-test` command that gates all 9 configs before the first call and runs them in cache-dependency order. Rehearse it on the Dev tier, which also gives B0, V0 and V3-LLM their first Dev runs.

## Boundaries & Constraints

**Always:** Configs exactly `B_prompt, V6, V6_shadow, V3, B_thr, V0, V5a, V5b, B0`, run in that order (cache producers first). Per config: 1,039 Test records with `debug=true`, 480 LLM (441 Civil-Family + 39 unanswerable, `scope=civil_family`, `sm2_override=true`); on Dev the same plan gives 527/258. B0 also gets all items (its `stop_after=retrieve` records are empty, `pipeline.py:897-901`), so the epic count holds without forking `plan.py`. `run-test` always sets `stage_cache=true` and passes the manifest so `verify_dates` runs. Every gate check for all 9 configs passes before any `/v1/ask` call. Exactly one `eval_results` row per `(config, question_id)`, also across resume. Local Supabase stack only (`scripts/local_eval.sh`).

**Never:** No Test-tier call in this story: the rehearsal is Dev only, and `run-test --tier test` is exercised only through `--dry-run` and tests. No edits to frozen `work/questions/eval_v2/*`, `work/corpus/manifest.csv` or planning docs. No cloud Supabase. No metrics/report changes (Story 4.6b).

**Decisions (owner, 2026-11-24):** Story 4.6 is split into 4.6a (this) and 4.6b (report, then the real run). The agent runs the real Test run in 4.6b only after an owner checkpoint on this story's Dev rehearsal (1b). Dev runs for B0, V0 and V3-LLM happen before Test (3a), as part of the rehearsal here.

**Decisions (agent, record-only):**
- `test_already_run`: refuse when `eval_runs` has a `tier=test` row for the same `(rung, corpus_version)` with status `completed` (or an `eval/runs/test-<rung>-*.json` completed file exists); a `running`/`failed` row cannot be restarted fresh (`test_run_incomplete`). Migration `0015` backs this with a partial unique index on `(rung, corpus_version) WHERE tier='test'`.
- `--resume <run_id>` keeps the `run_id`, skips stored `question_id`s, re-runs the gate, and refuses (`resume_mismatch`) unless stored `git_commit`, `question_set_sha256`, `corpus_fingerprint` and `config_hash` equal the current ones. The run file is re-rendered from the DB at the end; cost and cache hits are recomputed from all stored rows.
- `corpus_not_frozen` replaces `eval_requires_frozen_corpus` for Test: every `corpus_versions` row for the name is frozen and `corpus_version_docs` has as many members as `work/corpus/manifest.csv` rows (49).
- Migration `0015` also adds `eval_runs.frozen_files_sha256 jsonb` (master, dev, test, smoke, split_manifest, `FREEZE.sha256`), written for every tier; `run_date` (UTC) is `started_at`, also in the run file header. `RUN_COLUMNS`/`render_artifact` stay readable for old artifacts (`replay` unchanged).
- Retry: new `Transient` subclass for 429/5xx; up to 3 retries with exponential backoff (today 2, none for 429/5xx), then a resumable `failed` abort.
- Peak (`eval/prices.yaml:7-10`): for Test, each config start is checked; inside the window the plan stops before that config (`peak_hours`) and is continued later. A config that crosses into peak mid-run is priced at its start tier; the tier is recorded per config.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| No tag | no `freeze-test-*` on HEAD lineage | exit 1, no call | `freeze_gate_missing` |
| Corpus | not frozen or ≠ 49 members | exit 1, no call | `corpus_not_frozen` |
| Split leak | `verify_split.py` exits ≠ 0 | exit 1, no call | `split_check_failed` |
| Date check | `verify_dates` fails on an item | exit 1, no call | existing `validate_items` code |
| Resume drift | `--resume` after a new commit or config change | exit 1, no call | `resume_mismatch` |
| Already run | completed Test row for any of the 9 | exit 1, no config starts | `test_already_run` |
| Abort at item 900 | `running` row, 899 results | `--resume` ends with 1,039 rows, one per question, same `run_id` | fresh start → `test_run_incomplete` |
| Transient 503 | one 503 then 200 | item stored once | 3 failures → resumable abort |
| Peak hour | next Test config would start in peak window | stop before it; earlier configs stay completed | `peak_hours` |

</frozen-after-approval>

## Code Map

- `eval/runner/gate.py:93-188` -- tag + `verify_freeze` checks, `question_set_sha256`, `eval_requires_frozen_corpus`; add the new checks here. `eval/runner/errors.py:9` -- error codes.
- `eval/runner/runner.py:40-42,146,209-236` -- fresh `run_id` per run, peak warning call, `--rung` CLI, `validate_items` with manifest (runs `verify_dates`); add `--resume`, `run-test [--tier dev|test] [--dry-run]`.
- `eval/runner/plan.py:10-127` -- tiers, `CIVIL_FAMILY_DOMAINS`, `stop_after=retrieve` for non-LLM items, `debug=True`; reuse, do not fork. `build_plan` defaults `stage_cache=False`.
- `eval/runner/client.py:~46` -- `TRANSIENT_RETRIES=2`, 429/5xx → `RunAborted`; add `Transient` subclass + backoff.
- `eval/runner/store.py:15,99-109` -- `RUN_COLUMNS`, `PgStore.insert_run`, `corpus_rows`, `render_artifact`; add `member_count(name)` to the Store Protocol, `PgStore` and test fakes. Members: `corpus_version_docs(name, doc_id)` (`0005:119`).
- `eval/runner/runner.py:~83,~92,~156,~165` -- `config_hash` from first record, completed iff `done == len(items)`, interrupt path, start-time price tier.
- `eval/runner/cost.py:25-30` -- peak window.
- `api/rag/pipeline.py:897-901` -- B0 `stop_after=retrieve` returns empty at once.
- Migration bookkeeping: `tests/test_repo_layout.py:205`, `api/tests/test_migrations.py:47,132`, `scripts/migrate.py`, `scripts/check_contract.py`, CI `integration` job.
- `work/scripts/eval_v2/verify_split.py` -- call it, do not copy it.
- `api/db/migrations/0012_eval_runs_results.sql` -- `eval_runs` schema, `UNIQUE(run_id, question_id)`; migrations immutable, fix forward.
- `eval/tests/test_runner_run.py:246-334` -- gate and peak tests to extend.
- Dev reference runs: `eval/runs/dev-*` all use `--corpus-version v1.0`; V6/B_prompt share `config_hash 68922a99…`; command shape in `eval/README.md:223,355-378`.

## Tasks & Acceptance

**Execution:**
- [x] `api/db/migrations/0015_eval_runs_frozen_files.sql` -- column + partial unique index (invoke `supabase-postgres-best-practices`); register in the layout/migration tests, apply to the local stack via `scripts/migrate.py`, keep `check_contract` and CI `integration` green.
- [x] `eval/runner/gate.py`, `errors.py` -- Test checks from the matrix + per-file hashes.
- [x] `eval/runner/client.py` -- bounded retry.
- [x] `eval/runner/runner.py`, `store.py` -- `--resume`, `run-test` (all gates first, fixed order, `--dry-run` prints plan and counts).
- [x] `eval/tests/test_runner_*.py` -- every matrix row and AC (invoke `python-testing-patterns`).
- [x] `eval/README.md` -- Test runbook: tag, preflight, `run-test`, resume.
- [x] Rehearsal -- `run-test --tier dev --corpus-version v1.0` on the local stack; record per-config counts, parse failures, cost and cache hits in Implementation Notes for the owner checkpoint, noting that warm Dev cache understates Test time and cost.

**Acceptance Criteria:**
- Given all preconditions, when `run-test --tier test --dry-run` runs, then it lists the 9 configs in order with 1,039/480 per config, exits 0 and makes no `/v1/ask` call.
- Given the Dev rehearsal, when it finishes, then 9 completed `tier=dev` runs exist with 527 results each, 258 LLM each, and `eval_runs` has no `tier=test` row.
- Given a completed run, when `eval_runs` is read, then `frozen_files_sha256` holds 6 hashes matching `verify_freeze.py`.

## Implementation Notes

Dev rehearsal (2026-11-24, local Supabase stack, `--corpus-version v1.0`, all 9 configs, 527 results / 258 LLM each, 0 parse failures, status `completed`). B_prompt and V6 ran first via `run-test --tier dev`, which was then killed by the OS under memory pressure; the other 7 were run one by one with `run --tier dev --stage-cache --sm2-override` (same flags `run-test` uses for Dev).

| config | run_id | cost_usd | cache hits (stages) | price tier |
|---|---|---|---|---|
| B_prompt | dev-B_prompt-20261124T085041Z-c70394a4 | 0.000000 | retrieve 527, generate 258, rerank 258 | peak (Tue 08:50) |
| V6 | dev-V6-20261124T085924Z-5ce58129 | 0.000000 | same as B_prompt (shared config_hash 68922a99...) | peak (Tue 08:59) |
| V6_shadow | dev-V6_shadow-20261124T124726Z-d943f9b1 | 0.000000 | + ground 222 | off_peak |
| V3 | dev-V3-20261124T125551Z-77fe733f | 0.000000 | retrieve 527, generate 258 | off_peak |
| B_thr | dev-B_thr-20261124T130419Z-59eac51b | 0.000000 | generate 220 | off_peak |
| V0 | dev-V0-20261124T131255Z-4c36a54c | 0.559208 | embed 527, split 527 (retrieve 0, generate 0) | off_peak |
| V5a | dev-V5a-20261124T134226Z-8510dcf6 | 0.000000 | + ground 236 | off_peak |
| V5b | dev-V5b-20261124T135105Z-105c620c | 0.000000 | + ground 236 | off_peak |
| B0 | dev-B0-20261124T135933Z-3cdeeafd | 0.084637 | split 527 (generate 0) | off_peak |

Checks: every Dev run holds 6 `frozen_files_sha256` hashes equal to `verify_freeze.py`'s HEAD hashes (0 mismatches, `verify_freeze.py` exit 0); `eval_runs` has no `tier=test` row.

Caveats for the owner checkpoint:
- A warm Dev cache understates Test time and cost. Eight configs were nearly all cache hits (cost 0.000000); only V0 (cold: about 30 min, 0.56 USD) and B0 (0.08 USD) paid for model calls. V0 is the better guide to Test wall-clock for an uncached config: Test is about 2x Dev items.
- Peak runner memory (sampled working set of the runner process, which includes rendering the run file at the end of each config): 216 MB (B0) to 489 MB (V3); V6_shadow 396, B_thr 382, V0 370, V5a 485, V5b 399. The render step itself was not sampled separately. B_prompt and V6 were not sampled.
- Price tier: since review pass 1 it is stored in `eval_runs.price_tier` (0015) and reused on resume; the 9 rehearsal rows predate the column and hold NULL.
- `run-test --tier test` was exercised only through tests (a real `--dry-run` refuses with `freeze_gate_missing` as no `freeze-test-*` tag exists, by design).

- Review pass 1 patches applied (triage rows 1-10); verification after patches: `eval/tests` 650 passed; `tests/test_repo_layout.py` 13 passed, 1 failed (`test_web_manifest_and_lockfile_hold_exact_pins`, fails on the baseline too); `verify_freeze.py` exit 0; `api/tests/test_migrations.py` 39 passed, 1 failed (`test_history_tables_have_the_frozen_columns`, duplicate `_columns` helper present on the baseline); new DB-backed PgStore test passed once against the local stack.

## Spec Change Log

## Review Triage Log

Spec review (2026-11-24, one adversarial subagent, before approval):

| # | Finding | Verdict | Route |
|---|---|---|---|
| 1 | B0 480-only contradicts epic 1,039 and needs a plan fork | high | spec: B0 gets all items (empty retrieve records) |
| 2 | `run-test` did not force `stage_cache=true` | high | spec: Always |
| 3 | resume did not re-validate commit/config/hashes | high | spec: `resume_mismatch` + matrix row |
| 4 | `test_already_run` app-only SELECT, racy, lost on db reset | high | spec: partial unique index + run-file check |
| 5 | peak checked only at plan start; long run crosses peak | high | spec: per-config check, stop before config |
| 6 | `verify_dates` row, error-code naming, hashes for all tiers | medium | spec |
| 7 | migration bookkeeping tasks missing (tests, migrate, contract, CI, `RUN_COLUMNS`) | medium | spec: task + Code Map |
| 8 | resume "appends" wording wrong | medium | spec: re-render from DB |
| 9 | retry wording ambiguous; 429/5xx not Transient today | medium | spec |
| 10 | 49-member check has no Store method | medium | spec: `member_count`, derive 49 from manifest |
| 11 | run order, `verify_split` cwd, rehearsal cost (< ~2 USD) | false | verified OK; warm-cache note added |

Code review pass 1 (2026-11-24; blind-hunter BH, edge-case-hunter ECH, verification-gap VG, plus orchestrator read of the diff):

| # | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|
| 1 | Orchestrator: `reopen_run` body pasted into the `Store` Protocol; `PgStore` lacked it, so a real `--resume` raised AttributeError | high | `store.py:34-36` before fix; tests use `MemoryStore` | patch (fixed by orchestrator, moved into `PgStore`) |
| 2 | Orchestrator: single `run --tier test` never refuses the peak window (only `run_test` checks) | medium | `runner.py:238` calls `peak_warning` only; check exists only at `runner.py:357`; spec Decisions require it for every Test config start | patch |
| 3 | BH/ECH: `_check_resume` ignores stored `scope`/`sm2_override`; `run --resume` with other flags mixes item sets in one run | medium | `_check_resume` compares tier/rung/corpus_version + drift only; both columns are stored in `eval_runs` | patch |
| 4 | BH: `run-test --resume` skips completed configs without comparing their commit/question set/fingerprint, so one Test result set can span commits | medium | `run_test` resume branch reads only `status`; `test_runs` selects `run_id, status` | patch |
| 5 | Spec deviation: price tier is only printed, not recorded per config; resume reprices all rows at the resume start tier | medium | `_execute_and_close` prints `price_tier`; no column; Decisions say "the tier is recorded per config" | patch (adds `price_tier` to uncommitted, local-only 0015; owner informed) |
| 6 | VG: `PgStore.member_count`/`test_runs`/`reopen_run` SQL and the `frozen_files_sha256` round trip run only against `MemoryStore` | medium | grep: no DB-backed caller besides the dev integration test, which does not assert them | patch |
| 7 | VG/ECH/BH: `run-test` CLI path (`main`) untested; `manifest_path=None` silently skips the 49-member check | medium | `prepare`: `expected = None` without manifest; only parser test for `run-test` | patch (Test tier requires the manifest + `main` dispatch test) |
| 8 | BH/ECH: `run-test --resume --tier dev` silently starts 9 duplicate runs | low | `existing = [] if tier != 'test'` | patch (refuse) |
| 9 | BH/VG: 429/5xx test only asserts `issubclass`; split test asserts `sys.executable` | low | test bodies | patch |
| 10 | BH: README does not say the commit must not change between a Test start and its resume | low | `resume_mismatch` on `git_commit`; runbook silent | patch |
| 11 | BH/ECH: retrieval-only Test row would take the once-only slot | false | FR-29 forbids any Test retrieval before the confirmatory run; corpus v2 experiment uses another `corpus_version`, so another key | reject |
| 12 | BH/ECH: peak checked only at config start, not per item | false | spec Decision: per config start, crossing priced at start tier | reject |
| 13 | BH/ECH: concurrent resume of a `running` row | low | single operator; a guard on `status<>'running'` would block the legitimate resume after a hard kill (today's OOM left the process dead) | reject |
| 14 | BH/ECH: DB without 0015 fails with undefined column | low | runbook and CI `integration` apply migrations first; extra schema probe = new guard | reject |
| 15 | BH/ECH: `Retry-After` ignored; 14 s total backoff | low | local API; an abort is resumable | reject |
| 16 | BH/ECH: `split_gate` has no timeout, passes full env, drops stderr | low | own repo script, ~0.7 s; guard adds branches | reject |
| 17 | ECH: unique-violation race surfaces as a traceback | low | needs two concurrent operators | reject |
| 18 | BH: `_completed_test_file` fails open on a corrupt file and loads the whole file | low | DB unique index is the primary guard; file is read only when a DB row is missing | reject |
| 19 | BH: README hardcodes 49 / 1039 / 527 | low | values are the frozen-set facts; code derives them | reject |
| 20 | BH: `run_date` now client-supplied | false | spec Decision: `run_date` is `started_at` | reject |

## Verification

**Commands:**
- `uv run --locked --project api pytest -q eval/tests` -- expected: all pass incl. boundary test.
- `python -m pytest -q tests` from repo root -- expected: pass.
- `python scripts/eval_v2/verify_freeze.py` from `work/` -- expected: exit 0.
