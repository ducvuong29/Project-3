---
title: 'DeepSeek generator: thinking mode off, with a retrieval quality check'
type: 'feature'
created: '2026-11-07'
status: 'done'
route: 'dispatch'
baseline_commit: '112d96981f400c1c7669a976d33363b27ed96ca3'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `deepseek-flash` (served as DeepSeek-V4.1-Flash-1017) thinks by default. The adapter never turns thinking off, so about 91% of completion tokens are hidden reasoning. That makes generate and split take ~57 s of model time per item (`eval/runs/latency-diagnostic-2026-11-07.md`), and V0 end-to-end time p50 67 s / p95 188 s.

**Approach:** Add an explicit generator `thinking` setting to `models.yaml`, shipped as `disabled`. The DeepSeek adapter sends it, and it is hashed into `config_hash`. Then measure live on Dev:
- that retrieval quality holds, because split also uses the generator;
- that end-to-end latency drops.
Owner decision 2026-11-07: turn thinking off. Revisit only if quality drops clearly.

## Boundaries & Constraints

**Always:**
- Behavior comes from `models.yaml`, never from code constants or the rung name.
- The setting is generator-only, with values `enabled` or `disabled`.
  - It is absent in every other role; the strict loader rejects it there.
  - When absent from the generator, the adapter sends no `thinking` field, which is today's behavior.
- The value is part of `config_hash`, so every run artifact shows which mode produced it. All presets' hashes change once; that is expected.
- `models.yaml` changes, so a new selection record `model-selection-2026-11-07` is generated through `scripts/bakeoff.py` (the same path as 3.6), and `selection_id` moves to it. The 2026-11-06 record stays untouched.
- Live runs are Dev only, sequential, and stop on any failure except one JWT re-mint plus `--resume` on HTTP 401. They use the stage cache off and `GIT_COMMIT` set to the commit under test. Check secrets by name only (AGENTS.md).
- No 2026-11-06 or 2026-11-07 artifact is overwritten.

**Never:**
- No change to prompts, `max_tokens`, temperature, reranker (4B stays) or checker.
- No `reasoning_effort` tuning, no claims/exceptions merge, no parallel generation. Those are separate deferred work.
- No Test split.
- No planning-doc edits. Thinking mode appears in none of them (grep, 2026-11-07).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Shipped config | generator `thinking: disabled` | request body has `"thinking": {"type": "disabled"}` | N/A |
| Enabled | generator `thinking: enabled` | body has `"thinking": {"type": "enabled"}` | N/A |
| Absent | generator has no `thinking` key | body has no `thinking` field | N/A |
| Bad value | `thinking: off` or a non-string | — | `ConfigError` naming role and key |
| Wrong role | `thinking` under checker/reranker/embedding | — | `ConfigError` (unknown key) |
| Hash | same config, thinking enabled vs disabled | different `config_hash` | N/A |

**Decision (owner, 2026-11-07): quality acceptance rule.** Thinking-off is accepted when, on n=484 paired Dev items against `hybrid-gate-v3-rerank-2026-11-06.json`:
- MRR mean delta ≥ −0.01;
- Recall@5 mean delta ≥ −0.01;
- 0 failed and 0 degraded items.
Otherwise the outcome is `owner_decision_quality`, and the shipped config stays as committed until the owner decides. The tolerance absorbs DeepSeek's run-to-run variance at temperature 0; a drop of 0.01 or more counts as a clear drop.

**Decision (owner, 2026-11-07): spec size.** Keep the full spec (~1,900 tokens) as one goal; no split.

</frozen-after-approval>

## Code Map

- `api/config/models.py`
  - `_SELECTION_KEYS` and the allowed-key check in `load_model_roles` (`:124-150`).
  - `RoleConfig` (`:38`) is a frozen dataclass. Add an optional `thinking: str | None = None`, validated for generator only.
- `api/config/models.yaml`, generator section: add `thinking: disabled`, and set `selection_id` to the new record id in every role.
- `api/adapters/llm/deepseek.py` `_one` (`:105`): payload build. Add the field only when configured.
- `api/rag/config.py`:
  - `ModelIds` (`:66`) holds the model per role and is hashed into `config_hash` (`:428`).
  - Add a generator-thinking field there. Set it in `build_*` from `roles.generator.thinking` (`:328-333`).
- `scripts/bakeoff.py` with `eval/model-selection-2026-11-06.json` as the template: create `eval/model-selection-2026-11-07.json`, then generate `eval/runs/model-selection-2026-11-07.{json,md}`.
  - The record's rationale cites the latency diagnostic and this spec.
  - `api/tests/test_bakeoff.py:563` reads the record path. Point it at the new record.
- Tests:
  - `api/tests/test_models_config.py`: loader rows.
  - `api/tests/test_deepseek*`/`test_adapter*`: payload rows.
  - `api/tests/test_rung_config.py`: hash row.
  - Update any test that hard-codes a config hash or the full `ModelIds`.
- `eval/tools/hybrid_gate.py`:
  - `run` names its file `hybrid-gate-{rung}{suffix}-{date}.json` (`:83`). Add `--tag` so the file becomes `hybrid-gate-v3-rerank-<tag>-<date>.json`.
  - Add `compare-paired --baseline <path> --candidate <path> --name <name>`. Reuse `compare_rerank`'s pairing and source checks, but give no 4B/0.6B rule labels. It writes `eval/runs/<name>.{json,md}`: per-metric mean delta and W/L/T, p50/p95 of `rerank_ms` and `llm_tokens`, and the acceptance outcome.
- `eval/tools/week4_checkpoint.py` `latency` subcommand: reuse as-is for the end-to-end check, with V0 and the 30-item fixture. Pass any needed output-name flag if one exists; otherwise add a minimal `--tag`.
- Do not touch `compare_rerank`, `compare`, or the frozen eval artifacts.

## Tasks & Acceptance

**Execution:**
- [x] `api/config/models.py`, `api/config/models.yaml`, `api/adapters/llm/deepseek.py`, `api/rag/config.py`: the setting, validation, request field and hash input.
- [x] Tests for every I/O matrix row, plus updates to hash- and ModelIds-dependent tests.
- [x] `eval/model-selection-2026-11-07.json` and the generated record; the `test_bakeoff` path.
- [x] `eval/tools/hybrid_gate.py` (`--tag`, `compare-paired`) and `week4_checkpoint.py` (tag only if needed), with tests in `eval/tests/`.
- [x] Commit the code before any live run.
- [x] Live, Dev. The implementation agent stops after the code commit; the orchestrator runs these through its session launcher, which keeps secrets inside the local process:
  1. V3 `--stop-after rerank --tag nothink --limit 20` smoke: 0 failed, 0 degraded.
  2. Full 484 items with the same flags.
  3. `compare-paired --baseline eval/runs/hybrid-gate-v3-rerank-2026-11-06.json --candidate <full run> --name thinking-off-retrieval-2026-11-07`.
  4. Week-4 `latency` at V0, 30 items, with tag `nothink`.
- [x] Record the commands, numbers and the acceptance outcome in Implementation Notes, then commit the artifacts.

**Acceptance Criteria:**
- Given the shipped config, when any preset is built, then its `config_hash` differs from the 2026-11-06 value and its resolved config shows generator thinking `disabled`.
- Given the full live run, when `compare-paired` runs, then its report states n=484 paired, the deltas, W/L/T and the outcome under the decided acceptance rule.
- Given the latency run, when it finishes, then generate p50/p95 and total p50/p95 are reported next to the week-4 values (67 s / 188 s total).
- Given the api, eval and root suites, when run, then they pass. `git diff -- api/openapi.json web/lib/api-types.ts` is empty, and `verify_freeze.py` is OK.

## Implementation Notes

Code commit `d5128e98158b1074b07427d45e34e60940a78f17`. All live runs used a local backend (`APP_ENV=prod`, `GIT_COMMIT` = that commit) against the Dev cloud project, launched through the orchestrator's session launcher; no 401, no resume needed.

**Retrieval (V3, 4B, `stop_after=rerank`, Dev):**
- Smoke: `hybrid_gate.py run --rung V3 --stop-after rerank --tag nothink --limit 20 --date 2026-11-07` → 20 scored, 0 failed, 0 degraded.
- Full: same flags without `--limit` → 484 scored, 0 failed, 0 degraded (19:32–20:31, 58 min). `config_hash` 6cbe8d9e….
- `compare-paired --baseline eval/runs/hybrid-gate-v3-rerank-2026-11-06.json --candidate eval/runs/hybrid-gate-v3-rerank-nothink-2026-11-07.json --name thinking-off-retrieval-2026-11-07` → **accepted**.

| Metric | Mean delta | W/L/T |
|---|---:|---|
| Recall@5 | +0.0055 | 8/5/471 |
| MRR | −0.0023 | 6/6/472 |

| Run | rerank_ms p50 / p95 | llm_tokens p50 / p95 | llm_tokens total |
|---|---|---|---:|
| thinking on (2026-11-06) | 2676 / 7788 | 644 / 3362 | 511,950 |
| thinking off | 2832 / 8951 | 396 / 618 | 203,020 |

Rerank time is DeepInfra-side and independent of thinking; the small rise is read as provider/network variance.

**End-to-end latency (V0, 30-item fixture, `live__fixed__word`, stage cache off):** `week4_checkpoint.py latency --tag nothink --date 2026-11-07` → 30 usable, 0 failed, 0 degraded (`eval/runs/week4-latency-nothink-2026-11-07.json`).

| Stage (ms) | week 4, thinking on (2026-11-03) p50 / p95 | thinking off p50 / p95 |
|---|---|---|
| total | 67068 / 188453 | 6928 / 11329 |
| generate | 62684 / 178752 | 3779 / 7955 |
| generate TTFT | 20834 / 96040 | 870 / 1177 |
| split | 2521 / 14669 | 1134 / 1803 |

V0 has no rerank; a V3+ request adds about 2.8 s (p50) of rerank on top.

## Spec Change Log

## Review Triage Log

| # | Finding (layer) | Verdict | Route | Evidence |
|---|---|---|---|---|
| R1 | Recall clause of the `compare_paired` rule has no test (VG) | medium | patch | Pre-verified gap: `paired_runs` perturbs only MRR; deleting the recall clause leaves the suite green. |
| R2 | Most `compare_paired` eligibility guards, `corpus_as_of` and baseline-side checks have no rejecting test (VG, BH) | medium | patch | Pre-verified gap: parametrization covers 6 keys, candidate only. |
| R3 | `PAIRED_TOLERANCE` comment says −0.01 is a clear drop, code accepts ≥ −0.01 (BH, ECH, VG) | low | patch | Code matches the frozen owner rule (delta ≥ −0.01 accepted); only the comment is wrong. |
| R4 | `week4_checkpoint latency --tag` is not validated (BH, ECH, VG) | low | reject | Owner-run CLI; a traversal or empty tag needs a deliberately odd value, and the fix adds a guard. |
| R5 | `compare-paired --name` can overwrite an existing artifact (ECH) | low | reject | Requires typing an existing artifact stem as the report name; fix adds a guard. |
| R6 | Same-file / same-config pair or untagged candidate is reported `accepted` (BH, ECH, VG) | low | reject | Operator error only; the report prints both `config_hash` values for audit (6cbe8d9e… vs af6d6327… in the real run); fix adds guards. |
| R7 | Non-numeric `per_query` metrics or non-dict item rows escape as tracebacks (ECH) | low | reject | Artifacts are written by `run_gate` itself; a loud crash on a hand-corrupted file is acceptable. |
| R8 | `thinking` set with a non-DeepSeek generator would be ignored but hashed (ECH) | low | reject | The generator is DeepSeek; no other generator adapter exists in the shipped config; fix adds a provider guard. |
| R9 | Unquoted YAML `off` parses as `False` (ECH) | false | reject | It is still rejected with `ConfigError` naming role and key (test row `off`). |
| R10 | `generator_thinking=None` hashes as `null`, changing hashes of thinking-absent configs (BH, ECH) | false | reject | Spec states all hashes change once; recorded hashes are strings in artifacts and no tool recomputes historical hashes (grep of `eval/tools`). |
| R11 | `models.yaml` header still says "All keys are required" (BH, ECH) | low | reject | Cosmetic; the header is part of the selection record's yaml snapshot, so the fix means regenerating the record. |
| R12 | `rerank-gate-<date>.md` placeholder in the new record (BH, ECH) | low | reject | Text carried verbatim from the 2026-11-06 record; the real file is `eval/runs/rerank-gate-2026-11-06.md`; fixing needs a record regeneration. |
| R13 | New `selection_id` on all four roles (BH, ECH) | false | reject | Required by the spec: `selection_id` moves to the new record in every role; the loader enforces one id across roles. |
| R14 | Two copies of the selection record (BH) | false | reject | Existing bakeoff pattern (`eval/` input, `eval/runs/` output), same as 2026-11-06. |
| R15 | Evidence is retrieval-only; rule gates means only; label covers degraded too (BH) | false | reject | Owner decisions in the frozen block; answer-level grading does not exist yet (Design Notes); the latency diagnostic exists (commit a44e5af); no planning doc mentions thinking. |
| R16 | `compare_paired` duplicates `compare_rerank`'s checks instead of sharing them (BH, ECH) | low | reject | Possible future drift only; the fix is a refactor of an untouched function. |
| R17 | CLI test mocks `compare_paired` (BH) | false | reject | The real CLI path ran end to end in the live check and wrote `thinking-off-retrieval-2026-11-07.{json,md}`. |

## Design Notes

Explicit pin over provider default: DeepSeek's default changed between releases (V4 thinks by default). Pinning the value makes runs reproducible and auditable through `config_hash`.

Answer-level quality cannot be measured yet. Claims and exceptions are graded only from Story 3.7 (grounding) and Epic 4 (grading). Retrieval through split is the only quality signal available now, so this change is accepted on retrieval and latency, and the answer-level effect is re-checked when grading exists.

Cost: retrieval run about 0.30 USD; latency run (30 generations without thinking) about 0.05 USD.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests eval/tests` (provider keys cleared) — expected: all pass.
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` — expected: all pass.
- `cd work && python scripts/eval_v2/verify_freeze.py` — expected: OK.
- `git diff --stat -- api/openapi.json web/lib/api-types.ts` — expected: empty.
