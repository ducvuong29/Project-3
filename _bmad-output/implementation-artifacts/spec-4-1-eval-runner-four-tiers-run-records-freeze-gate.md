---
title: 'Story 4.1: Eval Runner, Four Tiers, Run Records & Freeze Gate'
type: 'feature'
created: '2026-11-15'
status: 'done'
route: 'dispatch'
baseline_commit: '674098061bf55dd89cdcee91582d4b5da9e99262'
review_loop_iteration: 0
context: ['_bmad-output/implementation-artifacts/epic-4-context.md']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Nothing runs frozen questions through the product endpoint and records the outcome. Eval numbers cannot be traced to a logged row, and nothing stops the one-shot Test tier from being run early.

**Approach:** Add an `eval/runner/` package (HTTP client of `POST /v1/ask` only) that resolves a tier into a run plan from the frozen files, enforces the gates, writes `eval_runs` and `eval_results` (new migration 0012) and a byte-reproducible artifact `eval/runs/<run_id>.json`. Test is gated and only gate-tested here; the real Test run is Story 4.6.

## Boundaries & Constraints

**Always:**
- The runner calls `POST /v1/ask` with `Authorization` JWT plus `X-Eval-Key` and parses the 10 `AskEvent` types. It never imports `api.rag.pipeline` or `api.rag.stages`; a boundary test asserts 0 such imports under `eval/`.
- Request body (canonical JSON: sorted keys, `ensure_ascii=False`, compact separators): `question`, `history`, `rung`, `corpus_version`, `question_date` (the item's own), `debug=true`, `stage_cache=false`, plus `stop_after="retrieve"` for retrieval-only items. No `domain`, no `conversation_id`.
- Plans come from `work/questions/eval_v2/`: smoke = the 24 ids of `smoke.json` (set equality; all 24 are Civil–Family and in Dev, so no override applies); dev = 527 requests; retrieval_gate = the same 527 ids, all `stop_after=retrieve`; test = 1,039 requests. Every item yields exactly one request and one `eval_results` row.
- LLM slice (decided): without override, full requests are the Civil–Family items only (domains `dan_su` + `hon_nhan_gia_dinh`: Dev 231, Test 441); the rest carry `stop_after=retrieve` (Dev 296 = 527-231, Test 598 = 1,039-441). With explicit SM-2 override the outside-slice unanswerable items are added (Dev 27, Test 39), giving 258 / 480 full requests, Dev 269 (= 527-258) retrieval-only, Test 559 (= 1,039-480), and `sm2_override=true`.
- Freeze gate (decided D1, owner-approved; deviates from epics Story 4.1 and the "tag or manifest" wording in the planning docs): tier `test` requires BOTH a tag `freeze-test-*` on HEAD's lineage (`git tag --merged HEAD --list 'freeze-test-*'`) AND every canonical-LF git-blob hash in `FREEZE.sha256` matching, by reusing `work/scripts/eval_v2/verify_freeze.py` (import and call `main(root)`, capture stdout; no second implementation). No tag: exit 1 `freeze_gate_missing` (even when hashes match). Tag present, any drift: exit 1 `freeze_manifest_mismatch`. `FREEZE.sha256` also pins `work/tools/*` and `work/scripts/eval_v2/*`, so drift there fails the gate too. On pass the row records `freeze_tag` (greatest matching tag name) and `freeze_manifest_sha256` (SHA-256 of `FREEZE.sha256` canonical-LF bytes); both are NULL for other tiers.
- Source consistency (decided): `question_set_sha256` is computed from HEAD blobs (`git show HEAD:work/<path>`, canonical LF) of the 6 files `master.json`, `dev.json`, `test.json`, `smoke.json`, `split_manifest.json`, `FREEZE.sha256`, as SHA-256 over lines `"<path>  <sha256>\n"` in sorted path order. Every tier also requires `git status --porcelain -- work/questions/eval_v2` to be empty (else exit 1 `freeze_manifest_mismatch`), so the plan read from disk equals the hashed blobs.
- Other gates exit 1 with a single stderr line containing the code: `llm_scope_requires_civil_family`, `corpus_version_required`, `eval_requires_frozen_corpus` (name must be a non-reserved `corpus_versions` name with `frozen_at` set and one distinct fingerprint). A `review_status=draft` item or a missing `question_date` exits 1 naming the `question_id` (`needs_human` is valid: Test has 7). Gates fail before the first HTTP request or DB write.
- Retrieval-only runs write `scope=all`; an LLM run with `scope=all` and no override is refused. `rung=B1` is refused (B1 is Story 4.2); `rung=B0` is refused for retrieval-only runs (nothing is retrieved).
- History (decided D2, data-driven): send `history` whenever the item has it, whatever its `question_type`. Map each gold pair `{question, answer}` to `Turn{role:"user", content:question}` then `Turn{role:"assistant", content:answer}`. The request model's limit of 3 counts Turns (`max_length=3`), not pairs: keep the last 3 Turns and drop a leading assistant Turn so history starts with a user Turn (1 pair sends 2 Turns; 2 or more pairs send only the last pair). A `follow_up` item without history runs standalone and its `record` gets `history_missing: true`. Frozen data is never modified. Counts (verified 2026-11-15): Dev has 16 follow_up, of which 5 lack history, and 1 non-follow-up item has history; Test has 33 follow_up, of which 10 lack history, and 4 non-follow-up items have history.
- `eval_results` takes `request_id` from the `meta` event, which equals the `pipeline_log` row; `parse_failures` equals that row's `usage.parse_failures`. `record` is the normalized stream output kept verbatim for offline metrics (NFR-5).
- Abort handling (decided): an HTTP failure before `meta`, or an unknown event type (`EventContractError`) mid-run, sets `eval_runs.status=failed` and exits 1. The run row is inserted first with `status=running`; each result row commits as soon as its item completes, so a failed run keeps only complete rows for the items finished before the failure, with no row for the failing item. `completed` is set only when the row count equals the plan size. A valid `error` terminal after `meta` is a stored result (`error_code` set), not an abort.
- Migration `0012` is immutable once applied; RLS enabled, no policies, `anon`/`authenticated` revoked (as `0010`).

**Never:**
- No edits to frozen eval artifacts, `work/tools/`, `work/scripts/eval_v2/` (hashed in `FREEZE.sha256`), `manifest.csv`, planning docs (other than the owner-approved epics.md AC edit already made), `api/rag/pipeline.py`, `api/rag/contracts.py` or `openapi.json`.
- No second copy of schema/verify logic, no metrics (4.2), no stage cache or off-peak pricing (4.3), no Eval Mode (4.4), no real Test run (4.6), no secret values in output or artifacts.
- No FK from `eval_results.request_id` to `pipeline_log` (a log row is anonymized, never deleted; `0010` rule).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Dev LLM run, no override | tier=dev, rung V3, frozen corpus | 527 requests: 231 full, 296 `stop_after=retrieve`; `sm2_override=false` | N/A |
| Dev LLM run, SM-2 override | same plus override | 527 requests: 258 full, 269 `stop_after=retrieve`; `sm2_override=true`; one `eval_runs` row | N/A |
| Retrieval-only | `--retrieval-only` | all items `stop_after=retrieve`, `scope=all` | N/A |
| Test, no tag, hashes match | tier=test | nothing sent | exit 1 `freeze_gate_missing` |
| Test, tag, one-byte drift in a hashed file | hashes differ from `FREEZE.sha256` | nothing sent | exit 1 `freeze_manifest_mismatch` |
| Test, tag and hashes match | clean tree | plan resolved; `freeze_tag` and `freeze_manifest_sha256` recorded | N/A |
| Unknown SSE `type` | frame `seq=k` | stop, run `failed` | `EventContractError` naming `seq`, exit 1 |
| Corpus flag | none / `live` / unfrozen name | nothing sent | `corpus_version_required` / `eval_requires_frozen_corpus` |
| Item with gold `history` | any `question_type` | body carries the mapped Turn array | N/A |
| `follow_up` without history | no `history` | sent standalone; `record.history_missing=true` | N/A |
| HTTP failure before `meta` | 4xx/5xx/connection | run `failed`, earlier rows kept | one stderr line, exit 1 |
| `error` terminal after `meta` | valid stream | row stored with `error_code`; run continues | N/A |

</frozen-after-approval>

## Code Map

- `eval/runner/` -- empty package (`.gitkeep` pinned by `tests/test_repo_layout.py`). `eval/pytest.ini` `pythonpath` is `../api tools`; add `.` so `import runner` works (checked: no top-level `runner` exists in `api/`, `eval/tools/` or the repo root pythonpath; `eval/runner/` is the only candidate).
- `eval/tools/ask_client.py` -- reuse SSE framing, `rag.contracts.validate_stream`, `X-Eval-Key` header. Do not change its behavior for existing callers; the runner pre-checks each raw frame's `type`.
- `eval/tools/week4_checkpoint.py`, `hybrid_gate.py` -- precedent for env-only secrets (`EVAL_JWT`, `EVAL_KEY`, `DATABASE_URL`) and direct psycopg (`open_db`); copy conventions, do not import.
- `eval/tools/prices.py` (`load_prices`, `cost_usd(tokens, prices, *, tier)` with tier `peak`|`off_peak`, token keys `split_*`, `generate_*`, `ground_*`) and `eval/prices.yaml` (exists) -- reuse for `cost_usd`.
- `work/tools/schema.py` (`validate_dataset`; messages start `[<id>] `; `REVIEW_STATUSES` has no `draft`, so it errors), `work/tools/verify_dates.py`, `work/scripts/eval_v2/verify_freeze.py` (`main(root)` prints OK/FAIL lines, returns 0/1; `head_hash` uses `git show HEAD:work/<path>`) -- consumed read-only via sys.path insert. Epics say these were promoted to `eval/tools/`; they were not, and `FREEZE.sha256` hashes them, so they cannot move. Checked: `schema.py` imports and validates Dev (0 errors) under Python 3.12 (eval tests run on 3.12; `work` itself pins 3.14), so no mitigation is needed; if an import ever fails, fall back to a subprocess call.
- `work/questions/eval_v2/{smoke,dev,test,master,split_manifest}.json`, `FREEZE.sha256` -- frozen; read only.
- `api/rag/contracts.py` -- `AskRequest` (L372, `extra=forbid`, `history: list[Turn]`, `MAX_HISTORY_TURNS=3`), `Rung`, `StopAfter`, event classes, `DebugChunk` (9 fields), `Usage`, `validate_stream` (~L720-790: exactly one terminal, `debug` immediately before it, no claim in a `clarify` stream). `api/app/ask_gate.py` -- eval privilege honours all fields except `eval_mode`. `api/app/ask_log.py` writes `pipeline_log.usage`. `config_hash` is read from `meta`.
- `eval/tests/fixtures/{full_answer,clarify,meta_error,stop_after_retrieve}.sse` and `eval/scripts/make_fixture.py` (constant `REQUEST_ID`), pinned in `tests/test_repo_layout.py`; `.gitattributes` already has `eval/tests/fixtures/*.sse text eol=lf`.
- `api/db/migrations/` -- next is `0012`; style from `0010_pipeline_log.sql`. `corpus_versions` (0005: PK `name, layout, tokenizer`, `fingerprint`, `frozen_at`) supplies `corpus_fingerprint`. `scripts/migrate.py` runs each file in a transaction (no `BEGIN`/`COMMIT`).
- Tests to extend: `api/tests/test_migrations.py` (`ALL_MIGRATIONS`, schema/RLS cases; module skips without `DATABASE_URL`, runs in the CI `unit` job's Postgres), `tests/test_repo_layout.py`, `api/integration_tests/` (dev project; CI `integration` job migrates dev first). CI `unit` checkout is shallow with no tags (`ci.yml` L38), so no test may depend on the real repo's tags: gate tests build a tmp git repo with a commit and tags (`git -c user.name=t -c user.email=t@t`). No CI file change; the runner is operator-run on a full clone. No `freeze-test-*` tag exists today (`git tag` is empty), so under D1 the Test tier correctly exits `freeze_gate_missing` on this repo until the tag is created before Story 4.6.

## Tasks & Acceptance

**Execution:**
- [x] `api/db/migrations/0012_eval_runs_results.sql` -- create `eval_runs`: `run_id text PK`, `tier text NOT NULL CHECK (smoke|dev|retrieval_gate|test)`, `rung text NOT NULL`, `config_hash text NOT NULL`, `git_commit text NOT NULL`, `corpus_version text NOT NULL`, `corpus_fingerprint text NOT NULL`, `question_set_sha256 text NOT NULL`, `freeze_tag text`, `freeze_manifest_sha256 text`, `run_date timestamptz NOT NULL DEFAULT now()`, `scope text NOT NULL CHECK (all|civil_family)`, `sm2_override boolean NOT NULL DEFAULT false`, `cost_usd numeric(12,6) NOT NULL DEFAULT 0`, `cache_hits jsonb NOT NULL DEFAULT '{}'`, `status text NOT NULL CHECK (running|completed|failed)`; `eval_results`: `run_id text NOT NULL REFERENCES eval_runs ON DELETE CASCADE`, `question_id text NOT NULL`, `request_id uuid NOT NULL`, `answer_status text`, `degraded boolean NOT NULL`, `parse_failures jsonb NOT NULL DEFAULT '{}'`, `error_code text`, `stop_after text`, `record jsonb NOT NULL`, `UNIQUE (run_id, question_id)` (its index leads with `run_id`, so no second run_id index), index on `request_id`; RLS enabled, no policies, `REVOKE ALL ... FROM anon, authenticated` -- skill `supabase-postgres-best-practices` consulted -- irreversible schema
- [x] `eval/runner/errors.py` -- define `EventContractError(seq, message)` (new; does not exist today) and gate error codes with exit-1 mapping
- [x] `eval/runner/plan.py` -- load frozen files, resolve tier, slice, override, scope, `stop_after`, history mapping; return an immutable plan
- [x] `eval/runner/gate.py` -- D1 freeze gate (tag, `verify_freeze.main`, clean-tree check, `question_set_sha256`), item validation via `work/tools/schema.py` (+ `verify_dates` as CI does), corpus-version check against `corpus_versions`, scope/rung rules
- [x] `eval/runner/client.py` -- per-item POST via `ask_client`, raw-frame `type` pre-check raising `EventContractError`, header and JWT from env
- [x] `eval/runner/record.py` -- normalize events into `record`: `request_id`, `schema_version`, `meta` (rung, config_hash, git_commit, corpus_version, corpus_as_of, question_date, question_date_source, observe_only), `status_steps`, `parts`, `split_fallback`, `retrieved`, `claims`, `gaps`, `clarify`, `debug_chunks` (9 fields), `final` (all `AskEventFinal` fields incl. `usage` and `eval`), `error`, `terminal`, `history_sent`, `history_missing`. Client wall-clock values such as `first_status_s` never enter `record`; server `usage.timings_ms` does (fixture values are fixed)
- [x] `eval/runner/cost.py` -- aggregate: sum `final.usage.tokens` per key over all results and price with `prices.cost_usd(..., tier="peak")` (off-peak is 4.3); sum `usage.cache_hits` per stage into the run's `cache_hits`
- [x] `eval/runner/store.py` -- psycopg: insert run (`running`), insert each result and commit, final status update, then render the artifact from stored rows after that final update: sorted keys, LF, `Decimal` as fixed 6-decimal string, timestamps as UTC ISO-8601 with `Z`
- [x] `eval/runner/runner.py` -- CLI `run` and `replay <run_id>` (re-render and compare byte for byte), exit codes, run id `<tier>-<rung>-<UTC yyyymmddThhmmssZ>-<8 hex>`
- [x] `.gitattributes` -- add `eval/fixtures/runner/*.json text eol=lf` and `eval/runs/*.json text eol=lf`
- [x] `eval/scripts/make_fixture.py`, `eval/tests/fixtures/full_answer_debug.sse`, `eval/fixtures/runner/{request-dev,record-dev,record-clarify,record-error}.json` -- one stream cannot hold all 10 types (exactly one terminal): cover the union with 3 streams: `full_answer_debug.sse` (new: `full_answer` plus a `debug` event before `final`; meta, status, parts, retrieved, claim, gap, debug, final), existing `clarify.sse` (clarify), existing `meta_error.sse` (error); a test asserts the union is all 10 types. `record-dev.json` is the golden for the first stream
- [x] `eval/tests/test_runner_*.py`, `eval/tests/test_boundary.py` -- pytest (AAA, `httpx.MockTransport`, in-memory fake store, tmp git repo with tags and committed `work/questions/eval_v2/FREEZE.sha256` plus hashed files for the gate; stdout captured from `verify_freeze.main(root)`); counts asserted from the real frozen files; skill `python-testing-patterns` consulted
- [x] `api/integration_tests/test_eval_runs_dev.py` -- dev project: 0012 tables, unique/index, RLS deny for client roles, a 527-row synthetic run joined to synthetic `pipeline_log` rows, replay byte equality; cleans its rows in `finally`
- [x] `api/tests/test_migrations.py`, `tests/test_repo_layout.py`, `eval/README.md` -- register 0012 and new paths; document CLI and env names only

**Acceptance Criteria** (run location in brackets: E = `eval/tests`, M = `api/tests/test_migrations.py` with `DATABASE_URL`, I = `api/integration_tests` on dev):
- Given the repo import graph, when the boundary test runs, then 0 modules under `eval/` import `api.rag.pipeline` or `api.rag.stages`. [E]
- Given a Dev item and a recording fake server, when the runner runs it, then the request body equals `eval/fixtures/runner/request-dev.json` byte for byte. [E]
- Given the three fake streams covering all 10 `AskEvent` types, when parsed, then the records equal `record-dev.json`, `record-clarify.json` and `record-error.json`. [E]
- Given an SSE frame with a `type` outside the union, when parsed, then the runner stops with `EventContractError` naming the frame's `seq`, exit 1, run `failed`. [E]
- Given tier `smoke`, when resolved, then the ids equal the 24 ids in `smoke.json`. [E]
- Given tier `dev` without override, then 527 retrieval requests, 231 LLM requests, 296 `stop_after=retrieve`. [E]
- Given tier `dev` with SM-2 override, then 527 retrieval requests, 258 LLM requests, 269 `stop_after=retrieve`, the 258 ids are the 231 Civil–Family ids plus 27 outside-slice unanswerable ids, and `sm2_override=true`. [E]
- Given tier `retrieval_gate`, then all 527 requests carry `stop_after=retrieve`. [E]
- Given tier `test` without override, then 1,039 retrieval and 441 LLM requests (598 `stop_after=retrieve`); with override, 1,039 and 480, the 480 ids being the 441 Civil–Family ids plus 39 outside-slice unanswerable ids. [E]
- Given tier `test` and no `freeze-test-*` tag on HEAD's lineage, with or without matching hashes, when started, then exit 1 and stderr has `freeze_gate_missing`. [E]
- Given tier `test`, a tag, and canonical-LF hashes all matching `FREEZE.sha256`, when started, then the gate passes, `question_set_sha256` is the SHA-256 of the 6 frozen files' HEAD blobs, and the row records `freeze_tag` and the SHA-256 of `FREEZE.sha256` as `freeze_manifest_sha256`. [E]
- Given tier `test`, a tag, and one byte of any file hashed in `FREEZE.sha256` changed (frozen question file, `work/tools/*` or `work/scripts/eval_v2/*`), when started, then exit 1 and stderr has `freeze_manifest_mismatch`. [E]
- Given a dirty `work/questions/eval_v2`, when any tier starts, then exit 1 `freeze_manifest_mismatch`. [E]
- Given an item with `review_status=draft` or without `question_date`, when validated through `schema.py`, then exit 1 and stderr names its `question_id`; an item with `review_status=needs_human` is accepted. [E]
- Given an LLM run with `scope=all` and no override, when started, then exit 1 `llm_scope_requires_civil_family`; a retrieval-only run writes `scope=all`. [E]
- Given an SM-2 override run on Dev, then the LLM plan holds all 43 unanswerable Dev ids and the row has `sm2_override=true`. [E]
- Given no `corpus_version`, then exit 1 `corpus_version_required`; given `corpus_version=live` or an unfrozen name, exit 1 `eval_requires_frozen_corpus`. [E]
- Given a finished `dev` run, when queried, then exactly one `eval_runs` row has `run_id`, `tier=dev`, `rung`, `config_hash`, `git_commit`, `corpus_version`, `corpus_fingerprint`, `question_set_sha256`, `run_date`, `scope`, `sm2_override`, `cost_usd`, `cache_hits`, `status`, and `eval_results` has exactly 527 rows, each with `question_id`, `request_id`, `answer_status`, `degraded`, `parse_failures`, `record`. [I with a synthetic run; the in-memory path is covered in E]
- Given an `eval_results` row, when matched to `pipeline_log`, then its `request_id` matches exactly one row and `parse_failures` equals that row's `usage.parse_failures`. [I]
- Given an item with gold `history`, whatever its `question_type`, when the request is sent, then `history` equals the mapped array (user/assistant Turns, last 3 kept, leading assistant dropped); given a `follow_up` item without history, then the body has no history and `record.history_missing` is true. [E]
- Given a retrieval-tier debug event, when stored, then each chunk has the 9 fields `chunk_id`, `file`, `law_id`, `article_ids`, `start_page`, `end_page`, `rank`, `score`, `stage`. [E]
- Given an HTTP failure mid-run, when the run aborts, then `status=failed`, rows for earlier items remain complete, and no row exists for the failing item. [E]
- Given a recorded run, when `runner.py replay <run_id>` runs, then `eval/runs/<run_id>.json` is regenerated byte for byte equal to the written file. [I]
- Given the migration, when applied, then `eval_runs` and `eval_results` exist with the columns, types and NOT NULL above, `(run_id, question_id)` is unique, an index leads with `run_id`, and client roles are denied. [M and I]

## Implementation Notes

## Spec Change Log

## Review Triage Log

Review iteration 1 (2026-11-16): blind-hunter, edge-case-hunter, verification-gap.

| Finding | Verdict | Route | Evidence |
|---|---|---|---|
| B1/E2/E3/E4 run row left `running` | medium | patch | `runner.py:128-137` — `execute` catches only `Exception`; KeyboardInterrupt or a DB error in post-steps skips `finish_run`. Unknown token key cannot raise (`prices.py` uses `.get`). |
| B2 failure text lacks item | low | patch | `runner.py:70-71` keeps only the exception class name; operator cannot find the failing item. |
| B3/E9 no retry/resume on HTTP failure | medium | defer | `client.py:41-43` aborts on any non-200; intent leaves the real Test run to 4.6, where a mid-run 429/5xx would burn the one run. |
| B4 Test "exactly once" not enforced | medium | defer | `gate.py`/`runner.py` never query prior `tier='test'` runs; intent: real Test run belongs to 4.6. |
| B5 validate on dev items / manifest optional | false | reject | Smoke ids are Dev ids (`plan.py:84-89`); `main` always passes the manifest. |
| B6/E13 `lru_cache(maxsize=1)` with two names | low | patch | `gate.py:52` reloads modules on alternate calls; one-word fix. |
| B7 `config_hash=''` placeholder | low | reject | Documented in 0012; failed rows carry `status=failed`; spec requires NOT NULL. |
| B8 extra CHECK/UNIQUE/index | low | reject | 0012 matches the spec schema; adding constraints is new schema surface. |
| B9 float cost / no price provenance | false/low | reject | Replay re-renders the stored cost, never recomputes; pricing provenance is Story 4.3. |
| B10 base-url scheme, replay env, DSN echo | low/false | reject | Replay checks only `DATABASE_URL`; tracebacks print no argument values; HTTPS warning is new behaviour. |
| B11 README `--base-url` | low | patch | README lacks the flag. Other sub-items false or covered (`history_missing` asserted in plan/client tests). |
| B11 untracked `bm25-validate` artifact | low | reject | Pre-existing file unrelated to 4.1; stage by name when committing. |
| VG1 config_hash change untested | gap | patch | No test drives `runner.py:60-61`. |
| VG2 verify_dates gate untested | gap | patch | Tests never pass `manifest_path`; `gate.py:138-141` unexercised. |
| VG3 CLI/env exit 2 untested | gap | patch | No test for `main`, `build_parser`, missing env. |
| VG4 scope=all + override untested | gap | patch | `check_scope` allow path untested. |
| VGo2/E11 override records scope civil_family | low | reject | `sm2_override` column preserves the information. |
| VGo3 integration replay same store | low | reject | Matches the AC (jsonb round-trip determinism). |
| E1 body not validated before HTTP | false | reject | Frozen data max lengths 766/559 are far below limits; no blanks. |
| E5 clarify/error cost not counted | low | reject | Clarify/error events carry no `usage` (contracts.py:653,681); spec sums `final.usage`. |
| E6 parse_failures default for non-final | low | reject | Needs a non-zero parse failure on a clarify; rare; events carry no usage. |
| E7 meta corpus/rung not cross-checked | false | reject | Server honours every eval field with a valid key; a bad key returns 403. |
| E8 all-error run marked completed | low | reject | Spec: a valid `error` terminal is a stored result; `error_code` is visible per row. |
| E10/E19 rung outside enum after DB write | low | patch | `check_rung` (`gate.py:150-154`) skips enum check; first request 422s after `insert_run`. |
| E12 problems sliced to 5 | low | reject | Each kept message names its `[id]`; reordering adds logic. |
| E14 malformed item traceback | low | reject | Frozen, hash-checked data; fix reorders gates. |
| E15 duplicate smoke id | false | reject | `smoke.json` has 24 unique ids. |
| E16 trailing user Turn | low | reject | 0 blank answers in Dev/Test. |
| E17 DSN in traceback | false | reject | libpq errors carry no password; tracebacks print source, not values. |
| E18 test deletes pipeline_log rows | false | reject | Same synthetic cleanup exists in `test_conversations_dev.py` and `test_migrations.py`. |

## Design Notes

- Plan shape: every item becomes one request; only the LLM items run the full pipeline. Counts were verified against the frozen files on 2026-11-15: smoke 24; dev 527 (231 Civil–Family; 43 unanswerable, 27 outside); test 1,039 (441; 63 unanswerable, 39 outside); no missing `question_date`; no `draft` status in any file (Test has 7 `needs_human`, also `pending`, `ai_verified`).
- DB-backed ACs live where a database exists (CI `unit` Postgres for schema, dev project for the 527-row, join and replay checks); eval tests use an in-memory store with the same interface, so `eval/pytest.ini` needs no `integration` marker.
- Credentials (`EVAL_JWT`, `EVAL_KEY`, `DATABASE_URL`) come from `os.environ` only and never appear in output, records or artifacts.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q eval/tests` -- expected: all pass, boundary test reports 0 forbidden imports
- `uv run --locked --project api pytest -q api/tests tests` -- expected: pass; migration tests skip without `DATABASE_URL`
- `PYTHONUTF8=1 python scripts/eval_v2/verify_freeze.py` (from `work/`) -- expected: exit 0, frozen files untouched (`git status` shows none changed)
- `uv run --locked --project api python scripts/migrate.py --dir api/db/migrations` against a scratch DB -- expected: `applied 0012_eval_runs_results.sql`

**Manual checks (if no CLI):**
- Dev-project integration run only after owner approval (shared dev project, migration is irreversible).
