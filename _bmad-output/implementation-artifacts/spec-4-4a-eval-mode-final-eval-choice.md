---
title: 'Story 4.4a: Eval Mode (final.eval.choice)'
type: 'feature'
created: '2026-11-18'
status: 'done'
baseline_commit: '0bb05dcfcd63199fa202bacae68376bf9524b718'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-4-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** ALQAC true/false and multiple-choice items cannot be scored by exact match: `/v1/ask` answers `eval_mode` with 400 `eval_mode_unavailable` (story 3.9 placeholder), so the runner has no structured choice to compare against `answer`.

**Approach:** Honour `eval_mode{options}` for eval-privileged callers on the one product pipeline: inject the options into the generation prompt framing, have the existing structured generation output carry an optional `choice`, and emit it as `final.eval.choice`. The runner sends `eval_mode` for true/false and multiple-choice items in its LLM plan. Baselines B_thr/B_prompt are story 4.4b (deferred-work.md).

## Boundaries & Constraints

**Always:** Same stages and same per-stage call counts with and without `eval_mode`; only generation prompt input differs. `final.eval` present only when an eval-privileged request carries `eval_mode`; `choice` is always one of the request's option keys (NFC). Options reach the prompt through `build(...)` as escaped data blocks (the loader forbids delimiter tags in bodies). The stage-cache `generate` prefix includes the eval-mode framing (prompt hash + options) so a framed draft never replays for an unframed request or vice versa. Non-privileged `eval_mode` stays silently ignored (listed in `ignored_fields`, no 4xx, no `final.eval`).

**Decisions (owner, 2026-11-18):**
- D1 Scope: `eval_mode` is sent for every `true_false`/`multiple_choice` item the plan already runs through the full pipeline (civil–family slice): 54 Dev / 116 Test, asserted from the frozen files. The PRD/epics "248" is stale; add a deferred-work entry for an owner planning sync.
- D2 Shape: `EvalMode.options: list[{key, text}]` (MC: keys `A`..`D` with choice text; TF: keys `Đúng`/`Sai`, text equal to key). `choice` = a key. Breaking schema change → bump `info.version` in the same PR.

**Never:** No second pipeline, no extra LLM call to pick the choice, no change to retrieval/rerank/gate/grounding/status logic. No edits to frozen `work/questions/eval_v2/*` files. No change to `config_hash` of existing rungs (eval framing is recorded separately, see Design Notes). No B_thr/B_prompt work.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Privileged + eval_mode | `X-Eval-Key`, MC item, options A–D | 200, normal answer events, `final.eval.choice ∈ {A,B,C,D}` | N/A |
| Privileged, no eval_mode | `X-Eval-Key`, free-text item | 200, `final.eval` absent | N/A |
| Not privileged + eval_mode | citizen JWT/guest | field ignored, in `ignored_fields`; no `final.eval` | no 4xx |
| Model returns invalid/missing choice | generator `choice` not in keys or null | `final.eval = {choice_invalid: true}` (no choice); runner counts it as a parse failure, never as a wrong answer | logged, not 5xx |
| Refused / gate stops before generate | top score below gate, or degraded refusal | `final.eval` present with no choice and `eval.reason="no_generation"` | N/A |

</frozen-after-approval>

## Code Map

- `api/app/ask_gate.py:154,167,202-230` -- `_ignored_fields` already ignores eval_mode for non-privileged; remove the 400 at L202-203 and pass `eval_mode` into the eval/admin value dicts and `ResolvedAsk`. Update module docstring L15-21.
- `api/rag/contracts.py:197,368,386,588,666-679` -- `eval_mode_unavailable` code, `EvalMode` (reshape per D2: `EvalOption{key,text}`), `AskRequest.eval_mode`, `EvalResult`, `AskEventFinal.eval`. Retire the error code (also `api/rag/messages_vi.py:65`, `api/tests/test_messages.py:29`) only if nothing else uses it.
- `api/rag/pipeline.py:128-141` (`AskInput`), `~734` (`generate_drafts`: prompt choice + `build` + `generate_structured`), `574-600` (`final_event`/`build_event`) -- add `eval_mode` to `AskInput`, pass options into `build`, put `eval` on the final event.
- `api/rag/prompts.py:160,272` -- `rung_prompt_names` (feeds `config_hash`; do not add the eval framing here), `build`, `prompt_sha256`.
- `api/prompts/` + `README.md` -- add the eval-framing prompt fragment/file and document it.
- `api/rag/pipeline_schemas.py:52` (`ClaimsOutput`) and `api/rag/stage_codecs.py` (`GenerateCodec`) -- optional `choice`; codec round-trips it.
- `api/rag/stage_keys` / generate prefix (story 4.3 Design Notes) -- add eval framing hash + options to the generate prefix only when present; update `key.golden.json` if prefix shape changes.
- `eval/runner/plan.py:62,72-131` -- `_select`, `build_plan` body dict L101-114; add `eval_mode` per item from `answer_type`/`choices` (D1/D2).
- `eval/runner/runner.py`, metrics from 4.2 -- read `final.eval.choice` for TF/MC exact match; count invalid choice as parse failure.
- Tests to flip/extend: `api/tests/test_ask_gate.py:63,144`, `api/tests/test_stream_contract.py:138,182,831,1032`, `api/tests/test_pipeline.py` (`ScriptedGenerator` L86, `run_case` L271, `generate_calls` L368), `eval/tests/test_runner_plan.py`.
- Regenerate: `api/openapi.json`, `web/lib/api-types.ts` (CI job `.github/workflows/ci.yml:129-180`).

## Tasks & Acceptance

**Execution:**
- [x] `api/app/ask_gate.py`, `api/rag/contracts.py` -- accept eval_mode for privileged callers, carry it into `ResolvedAsk`/`AskInput` -- replaces 3.9 placeholder.
- [x] `api/prompts/*`, `api/rag/prompts.py`, `api/rag/pipeline.py`, `api/rag/pipeline_schemas.py`, `api/rag/stage_codecs.py` -- framing, optional `choice`, `final.eval` -- one code path.
- [x] stage-cache generate prefix + golden -- framing in the key -- no cross-replay.
- [x] `eval/runner/plan.py`, runner/metrics -- send eval_mode for selected TF/MC items, read the choice.
- [x] tests -- I/O matrix rows; call-count parity fixture (same item with/without eval_mode: equal per-stage counts, only generate prompt text differs); plan-count test against the frozen split.
- [x] `scripts/export_openapi.py`, `web` `gen:types` -- regenerate in the same commit.

**Acceptance Criteria:**
- Given the same item run with and without `eval_mode`, when the fake provider counts calls, then per-stage counts are equal and only the generate prompt framing differs.
- Given the runner resolves a Dev plan, when items are TF/MC per D1, then exactly 54 items carry `eval_mode` and no other item does.
- Given the contract changed, when the CI contract job runs, then regenerated `openapi.json` and `api-types.ts` show no diff and `check_contract.py` passes with the `info.version` bump.
- Given a framed and an unframed request for one item with stage cache on, when the second runs, then its generate stage is a cache miss.

## Implementation Notes

- Admin JWT also honours `eval_mode` and gets `final.eval` (AD-12 lists `eval_mode` among the switches an admin JWT honours); citizen/guest keep it ignored.
- Only the primary generate call is framed; the `exceptions` call is not. `ground` prefix stays chained to the unframed generate hash (its key already hashes the drafts).
- `eval_choice.md` is in `PROMPT_NAMES` but not `PROMPT_ORDER`/`rung_prompt_names`, so `config_hash` and `key.golden.json` are unchanged.
- `SCHEMA_VERSION` 4 -> 5 (`info.version`); `eval_mode_unavailable` retired (no other user). `ARCHITECTURE-SPINE.md:269` still lists it -- owner planning sync.
- Metrics already exclude items without `eval.choice` (`choice_missing`), so `choice_invalid` and `no_generation` are never scored as wrong.
- Not done: `eval_prompt_sha256` in run-record meta (Design Notes). The stage-cache key covers correctness; recording it needs a meta-event/contract or `eval_runs` change.
- `check_contract.py` not run locally (`oasdiff` missing); CI contract job covers it.

## Spec Change Log

## Review Triage Log

| # | Finding | Verdict | Route | Evidence |
|---|---------|---------|-------|----------|
| 1 | `EvalResult` docstring says exactly one of choice/choice_invalid/reason, nothing enforces it; `choice_invalid: false` legal | low | patch | `contracts.py` EvalResult has three independent optionals, no validator. |
| 2 | Model `choice` with stray whitespace (`" B"`, `"Đúng "`) becomes choice_invalid | medium | patch | `pipeline.py` eval_result only NFC-normalizes `raw`; NfcStr does not strip; a correct answer drops out of tf_mc_exact. |
| 3 | `EvalOption.key`/`text` have no max_length | low | patch | `NonBlankStr` has min_length only; direct Field cap. |
| 4 | No metrics test feeds `{choice_invalid}` / `{reason: no_generation}` finals | medium | patch | grep: no eval/ fixture has these shapes; `answer.py` `_chosen` path unpinned for them. |
| 5 | Framing only exercised end-to-end on V0 `claims`; abstain (V5b) path untested | low | patch | `test_eval_mode.py` `_case` uses `make_config("V0")` only. |
| 6 | `ARCHITECTURE-SPINE.md:269` still lists retired `eval_mode_unavailable` | low | defer | Planning doc edit needs owner approval (AGENTS.md). |
| 7 | `EvalOption.key` not NFC; duplicate keys by Unicode form | false | reject | `NonBlankStr` = BeforeValidator(`_nfc_strip`) (`contracts.py:84`), so keys are NFC before `_unique_keys`. |
| 8 | Tests for choice_invalid/no_generation/cache-miss/escaping missing | false | reject | Present in `api/tests/test_eval_mode.py` (untracked file in the diff). |
| 9 | Framing applied by `index == 0` may hit the wrong call | false | reject | `pipeline.py:771-775`: primary is always `calls[0]`, exceptions appended after. |
| 10 | `ground` prefix chained to unframed generate allows stale reuse | false | reject | Ground key hashes the drafts; ground never reads `choice`. |
| 11 | Admin JWT honouring `eval_mode` | false | reject | AD-12 (`ARCHITECTURE-SPINE.md:132,478`) lists `eval_mode` among admin-honoured switches; spec Code Map says eval/admin dicts. |
| 12 | `no_generation` conflates stop_after / generate failure | false | reject | Matrix row maps degraded refusal to `no_generation`; plan never sends stop_after with eval_mode. |
| 13 | Run record lacks `eval_prompt_sha256` (Design Notes) | low | reject | Meta already records `git_commit`, which pins `eval_choice.md`; fix needs a contract/meta change (not trivial). Noted in Implementation Notes. |
| 14 | Metrics drop invalid/no_generation from denominator ("inflates accuracy") | false | reject | Frozen spec: never scored as wrong; items listed in `choice_missing` (report.py:175). Pinned by patch #4. |
| 15 | SCHEMA_VERSION 4->5 breaks web/stored rows | false | reject | `pipeline_log.schema_version` is a plain integer column, no CHECK; web `sse.ts` bumped in the same change, as in prior bumps. |
| 16 | `eval_mode_for` KeyError on MC item without choices | low | reject | All 71 Dev/151 Test MC items have choices A-D (checked); guard adds a branch. |
| 17 | Non-string `choice` fails the whole structured output | low | reject | Structured output schema types `choice` as string|null; rare, fix adds coercion branch. |
| 18 | Mutable list side channel, log lacks ids, import order, hard-coded plan counts, ledger/sprint keys | low | reject | Style only, no named harm; counts are required by AC. |

## Design Notes

Choice extraction rides the existing structured generate call: `ClaimsOutput` gains `choice: str | None`; the eval framing tells the model to also fill `choice` with one option key. The pipeline validates it against the request keys after NFC; invalid → `final.eval = {choice_invalid: true}` (no choice), counted as a parse failure (never as "wrong" or "unsupported", per epic structured-output rule). Gate refusal → no generate call, `final.eval = {reason: "no_generation"}`; metrics score it as no answer.

`config_hash` stays rung-only (adversarial review `reviews/review-adversarial.md:129-135`); the run record logs `eval_prompt_sha256` in meta, and the stage-cache generate prefix includes it, which is what correctness needs.

## Verification

**Commands:**
- `cd /f/RAG/api && PYTHONUTF8=1 python -m pytest -q tests/test_ask_gate.py tests/test_stream_contract.py tests/test_pipeline.py tests/test_stage_keys.py tests/test_messages.py` -- expected: pass
- `cd /f/RAG/eval && PYTHONUTF8=1 python -m pytest -q` -- expected: pass
- `cd /f/RAG && PYTHONPATH=api uv run --project api python scripts/export_openapi.py --check && (cd web && npm run gen:types) && git diff --exit-code web/lib/api-types.ts api/openapi.json && python scripts/check_contract.py --base origin/develop` -- expected: exit 0 after the regenerated files are committed
- `cd /f/RAG && PYTHONUTF8=1 python -m pytest -q tests` -- expected: pass
