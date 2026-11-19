---
title: 'Story 4.4b: Refusal baselines B_thr / B_prompt'
type: 'feature'
created: '2026-11-19'
status: 'in-review'
baseline_commit: 'b5f3988e90be058d35eb0676cb6c4d7963834ddb'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-4-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The pre-registered pairs V5b-vs-B_thr and V5b-vs-B_prompt (FR-38) cannot be filled: B_thr ships `refusal_threshold: 0.0` (`tuned: false`), nothing exposes the gate's top rerank score to tune it, and no tool produces the baselines evidence artifact.

**Approach:** Expose the gate score in the eval-only `debug` event, add a Dev-only `eval/tools/tune_refusal_threshold.py` (refusal F1 sweep over that score), commit the tuned threshold into preset B_thr (hash-covered, `tuned=true`), and add a baselines report that writes `eval/runs/baselines-dev-<date>.json` from the existing `compare` pairs. B_prompt keeps the existing finished `abstain.md`; only regression tests are added for it.

## Boundaries & Constraints

**Always:** One pipeline; baselines stay presets (`grounding=off`, never `prod`, `X-Eval-Key` only). The tuner's score is exactly the gate's `top_score` (max over all Parts, `stages/rerank.py:75`); refuse iff `score < threshold` as in `stages/gate.py`. Positive class = Dev `question_type=="unanswerable"`, negative = Dev answerable; `question_type=="partial"` excluded from both; items with null score (degraded) excluded and counted. One candidate row per distinct score; ties on F1 → lower threshold; output deterministic. Any Test id in the input → exit 1, stderr `test_items_forbidden`, no file written. Test ids come from `split_manifest.json` (`split=="test"`).

**Decisions (owner, 2026-11-19):**
- D2 Tuning population: all 527 Dev items (scope=all) minus `partial`; positives = all 43 Dev unanswerable.
- Scope: keep the full spec (over the token budget, accepted).
- D1 Execution: the implementing agent prepares the environment and runs everything: (a) V3 Dev `stop_after=rerank` sweep → tune → commit the real threshold; (b) Dev LLM runs (sm2_override) for V5b, B_thr (tuned) and B_prompt with stage cache on, then `baselines-dev-<date>.json`. Real USD cost accepted. Environment prep: `scripts/wake_services.py`, local backend per `eval/README.md:50` + `/healthz`, a frozen corpus version. Secrets are consumed by local processes only, never printed. If a service or key is unavailable, stop and report; never fabricate numbers.

**Never:** No second pipeline or eval-side reimplementation of rerank/gate. No Test-split data in tuning or runs. No edits to frozen `work/questions/eval_v2/*`. No change to V0/V3/V5a/V5b presets or their `config_hash`. No planning-doc edits.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Tune happy path | V3 Dev run, `stop_after=rerank`, 12 distinct scores | `threshold-tune-<date>.json`: 12 candidate rows `{threshold, f1, tp, fp, fn}`, chosen threshold, split-manifest hash, source run id, excluded counts | N/A |
| F1 tie | two thresholds with equal F1 | lower threshold chosen | N/A |
| Test id in input | any result whose id has `split=="test"` | exit 1, stderr `test_items_forbidden` | no output file |
| Degraded item | `rerank_top_score: null` | excluded, counted in `excluded.degraded` | N/A |
| B_thr gate refusal + `stop_after=context` | score below threshold | valid stream: refused `final` with `stopped_after` null | fixes deferred-work.md:294 |
| Baselines cut (slip #8) | B_thr/B_prompt runs absent | report writes `cheap_refusal_baselines: "not_run"` | exit 0 |

</frozen-after-approval>

## Code Map

- `api/rag/contracts.py:710` (`AskEventDebug`) -- add optional `rerank_top_score: float | None = None` (additive → no `SCHEMA_VERSION` bump; `check_contract.py` treats only breaking changes as needing one).
- `api/rag/pipeline.py:271` (`emitter.debug`), `:1095-1119` (rerank → gate) -- pass `outcome.top_score` into the debug event; gate-refusal finish at `:1116-1118` must not set `stopped_after` (helper `stopped_after` `:295`, used by `final_event` `:635`; `validate_stream` `contracts.py:822-826`).
- `api/rag/stages/gate.py:8-19`, `stages/rerank.py:54-90` -- source of truth for score and comparison; read, don't change.
- `api/config/rungs.yaml:123-143` -- B_thr `refusal_threshold`, `tuned` (metadata, `config.py:182`); B_prompt unchanged.
- `api/tests/fixtures/config-hash.golden.json` + `test_config_hash.py:94,107` -- add a B_thr-preset golden hash; `fixtures/rungs-conformance.json:150-185`, `test_rung_config.py:117-122` -- update threshold/`tuned`.
- `api/rag/stage_keys.py:63-68` -- threshold affects only `gate` key; B_thr reuses V3 cache; no change.
- `api/prompts/abstain.md`, `pipeline.py:812-849,888-889`, `stages/compose.py:85,102-103` -- B_prompt path (part_not_found gap, `unchecked`, checker skipped) already exists; test only.
- `eval/runner/plan.py:82-140`, `runner.py:185-195` -- add `--stop-after rerank` (all plan items get `stop_after=rerank`, no `eval_mode`).
- `eval/runner/record.py:19-64` -- store `rerank_top_score` from the debug event in the record.
- `eval/runner/gate.py:23-27,93-101` -- reuse git-blob hashing for the split-manifest hash.
- `eval/metrics/compare.py:14-19,121-135` -- `BASELINE_PAIRS`/`BASELINE_METRICS` exist; SM-1 is `not_graded` without 4.5 grades. Reuse `compare_runs`, add a `baselines` subcommand in `eval/metrics/__main__.py`.
- Tests: `api/tests/test_pipeline.py` (B_thr ~1856-2006), `test_ask_gate.py:209-222`, `test_stream_contract.py:1517`, `eval/tests/test_runner_plan.py`, `test_metrics_compare.py`.

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/contracts.py`, `api/rag/pipeline.py` -- `debug.rerank_top_score`; drop `stopped_after` on gate-refusal finish -- tuner input + deferred bug.
- [x] `api/openapi.json`, `web/lib/api-types.ts` -- regenerate.
- [x] `eval/runner/plan.py`, `runner.py`, `record.py` -- `--stop-after rerank` plan; record the score.
- [x] `eval/tools/tune_refusal_threshold.py` -- sweep, F1, tie rule, `test_items_forbidden`, artifact.
- [ ] `api/config/rungs.yaml` + fixtures/tests -- commit threshold (per Q1), `tuned: true`, B_thr golden hash.
- [x] `eval/metrics/__main__.py` (+ small module if needed) -- `baselines` subcommand writing `baselines-dev-<date>.json` (SM-1, SM-2, SM-C1, SM-11, SM-12 for both pairs) or `not_run`.
- [ ] Real runs (D1, after all tests pass) -- env prep; V3 Dev rerank sweep → tune → commit threshold; V5b/B_thr/B_prompt Dev LLM runs; `baselines` report; commit the run artifacts.
- [x] `eval/README.md` -- document the tune → commit → run → report sequence.
- [x] tests -- matrix rows; tuner fixture (12 scores, F1 values, tie, determinism); max-over-Parts fixture comparing debug score to gate input; B_prompt `insufficient` → one `part_not_found` gap, all claims `unchecked`, checker 0 calls; B_thr generate count = items with score ≥ threshold; B_prompt generate called for every item.

**Acceptance Criteria:**
- Given B_thr before and after the threshold commit, when `config_hash` is computed, then it changes and matches the new golden.
- Given a successful tune, when the artifact is written, then it contains candidates, chosen threshold, split-manifest hash and source run id, and two runs on the same input choose the same threshold.
- Given both presets, when loaded and routed, then `grounding=off`, `prod` alias rejected, admin JWT gets 409 (3.2/3.9 regressions pass).

## Design Notes

The gate score is not recoverable from `debug_chunks` (merged union, truncated to `DEBUG_STAGE_LIMIT`, not sorted across Parts), so it is emitted explicitly. Sweep: candidates = sorted distinct scores; at threshold `t`, predicted refusal = `score < t`; F1 over the positive (unanswerable) class; pick max F1, then min `t`.

## Verification

**Commands:**
- `cd /f/RAG && PYTHONUTF8=1 uv run --locked --project api pytest -q api/tests` -- expected: pass
- `cd /f/RAG && PYTHONUTF8=1 uv run --locked --project api pytest -q eval/tests` -- expected: pass
- `cd /f/RAG && PYTHONPATH=api uv run --project api python scripts/export_openapi.py --check && (cd web && npm run gen:types) && git diff --exit-code web/lib/api-types.ts api/openapi.json` -- expected: exit 0 after regenerated files are committed
- `cd /f/RAG && PYTHONUTF8=1 python -m pytest -q tests` -- expected: pass
