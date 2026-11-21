---
title: 'Story 4.4d: V6 preset, prod -> V6, shadow checker'
type: 'feature'
created: '2026-11-21'
status: 'done'
baseline_commit: 'cce459ec6ee4e4a2a2d57ec2173246f1cd58412d'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-4-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/sprint-change-proposal-2026-11-21.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `prod` is an alias of V5b, so the Grounding Check sits on the answer path; sprint change 2026-11-21 (D1–D9) moves production to V6 (V3 + `abstain_prompt`, `grounding=off`, deterministic citations, D4 status) and runs the checker offline only. Code still hard-locks `prod`→V5b, has no `shadow` mode, no V6 presets, no verdict log, and UI copy still claims a check.

**Approach:** Add `grounding=shadow` (checker runs, verdicts logged to `pipeline_log`, stream byte-identical to V6), presets `V6`, `V6_shadow`, `V6_v4`, retarget `prod` to V6, update contract/tests/copy, then make one Dev run each of V6 and V6_shadow via the stage cache and the D8 comparison report.

## Boundaries & Constraints

**Always:** One pipeline; V5a/V5b code and behaviour unchanged (ablation). `shadow` and `V6_shadow` are eval-only (X-Eval-Key gate); `V6_v4` is thesis-phase. `prod` never calls the checker and never emits `grounding_unavailable`. Shadow verdicts never change claims, gaps, status, `observe_only`, `claims_checked` or emitted steps. Dev split only; secrets via inherited env, never printed; stop and report on any unavailable service, never fabricate numbers. Regenerate `api/openapi.json` + `web/lib/api-types.ts` when `Rung` changes; CI contract diff must stay clean (adding enum members is additive).

**Never:** No Test-split run. No edits to frozen `work/questions/eval_v2/*`, planning docs or `work/corpus/manifest.csv`. No per-claim trust badge. No change to B0/V0/V3/B_thr/B_prompt/V5a/V5b preset rows.

**Decisions (owner, 2026-11-21):**
- Q1 V6 ≡ B_prompt by construction (same RungConfig, same `config_hash`, compose already applies the citation rule in every mode): accept. B_prompt is not changed; the report states "V6 ≡ B_prompt by construction (same config_hash); citation resolution was already in B_prompt" and keeps the V6-vs-B_prompt pair as a degenerate row.
- Q2 Status line: replace only the second segment → "Đã tra X điều luật · Dựa trên N điều luật được trích" (X = retrieved articles as today, N = distinct cited Articles).
- Spec size ~2,900 tokens: keep as one spec (story is never-cut; runs depend on code).
- (2026-11-22) Shadow byte-equality excludes `final.usage` (timings, cache hits and checker tokens are operational telemetry); every other field of `claim`/`gap`/`final` must be equal, except `meta.rung`/`config_hash`. Checker tokens stay in `usage` so the run record shows the shadow cost.
- (2026-11-22) Do not apply migration 0014 to the dev DB from this session.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Resolvable citation | `off`/`shadow`, claim cites a context chunk whose Document is in force at `question_date` | claim emitted, `verdict=unchecked`, citation `source=generator` | N/A |
| Unresolvable | cited chunk not in context, or Document not in force | citation dropped; claim with no citation left is not emitted | N/A |
| Part emptied | every `answer` claim of a Part dropped | Part gets `gap{kind:part_not_found}` with canonical gap text; checker fake gets 0 calls | N/A |
| Status | all Parts covered / ≥1 gap / model refuses all / empty retrieval | ✅ fully / ⚠️ partial / ❌ refused / ❌ refused (no generator call); one-Part question only ✅ or ❌ | N/A |
| Shadow | `V6_shadow` request, same draft as V6 | checker called; verdicts in `pipeline_log.shadow_verdicts`; `claim`/`gap`/`final` events byte-equal to V6 except `meta.rung`/`config_hash` | checker fails after one retry → logged, verdicts null, answer unchanged |
| prod checker outage | `prod`, fake checker raises/timeouts | answer unchanged, no `grounding_unavailable` | N/A |

</frozen-after-approval>

## Code Map

- `api/rag/config.py:47` `Grounding` Literal → add `shadow`. `:367-389` alias check: hard-coded target `V5b` (`:374-377`) → `V6`; drop the `grounding != "enforce"` rejection (`:383-387`); new invariant: `prod` target has `grounding=off` and `abstain_prompt=true`. `:321-329` yaml names must equal `Rung` members.
- `api/rag/contracts.py:94-105` `Rung` enum → add `V6`, `V6_shadow`, `V6_v4` (14 members incl. `prod`). `CitationSource`/`Verdict.unchecked`/`GapKind` already exist (`:114-149`, `:214-216`); `SCHEMA_VERSION` unchanged unless a test demands it.
- `api/config/rungs.yaml` -- add V6 (copy B_prompt flags), V6_shadow (+`grounding: shadow`), V6_v4 (`thesis_phase: true`, V4 flags + `abstain_prompt: true`, `grounding: off`), each with `description`; `prod: alias_of: V6`.
- `api/app/ask_gate.py:72-75` -- `V6_shadow` into the eval-only set, `V6_v4` into `THESIS_PRESETS`.
- `api/rag/prompts.py:163-188` -- `ground` prompt added when `grounding != "off"`: keep, so V6_shadow's `config_hash` differs from V6.
- `api/rag/pipeline.py:1192-1235` grounding branch; `:661` `observe_only`. Shadow: call `check_verdicts` (cached) after rows are built, keep verdicts on `PipelineResult.verdicts` (`:212`), emit no `Step.check`, keep `claims_checked=0`, skip the checker-citation rebuild and `grounding_unavailable`; compose with `mode="off"`.
- `api/rag/stages/compose.py:58-122` -- already: in-force filter (`:75-84`), uncited claim rejected (`:85`), `part_not_found` (`:102-103`); widen `mode` type to accept off-equivalent for shadow (pass `"off"`).
- `api/rag/stages/ground.py:77-122` `select_verdicts` modes observe/enforce: unchanged.
- `api/rag/status.py:7-21` -- already D4; verify with new fixtures only.
- `api/db/migrations/0014_pipeline_log_shadow_verdicts.sql` (new) -- `ALTER TABLE public.pipeline_log ADD COLUMN IF NOT EXISTS shadow_verdicts jsonb;` (nullable, no RLS change). `api/app/ask_log.py:44-55,126` -- write `[{claim_id, verdict, support_ids}]` for shadow, else NULL. Story 4.5 joins via `eval_results.request_id`.
- `api/rag/messages_vi.py:114` ✅ sentence → "Mỗi ý dưới đây kèm điều luật được trích để bạn tự đối chiếu." (this is the ✅ scope note; no new component).
- `web/lib/strings.ts:246` `phases.check` → "Đang soạn câu trả lời"; `:309-310` `ANSWER_CARD.statusLine` second segment → `Dựa trên ${n} điều luật được trích` (Q2). `web/lib/citizen/use-ask.ts:153` -- phase 1 on `step === "generate"` or `"check"`. `web/lib/citizen/answer.ts:35-49` -- N = distinct cited Article ids from claim citations (no contract field).
- Tests to update: `api/tests/test_rung_config.py` (`:84,:96,:163,:252,:270,:282` → AD-2 test), fixture `api/tests/fixtures/rungs-conformance.json`, `config-hash.golden.json` (`test_config_hash.py:68` → prod == V6), `test_stream_contract.py` (`:240,:764,:1460,:1850`), `test_ground_pipeline.py` (`:32,:145`), `test_ask_gate.py` (`:210-226`), `test_stage_keys.py` (`:138,:226`), `test_prompts.py:218`, `test_messages.py:15`, `test_pipeline.py:1169`; web: `tests/citizen/answer.test.ts`, `answer-card.test.tsx`, `ask.test.tsx`, `state-matrix.md` + test, `e2e/citizen-ask.spec.ts:80,136`, `citizen-a11y.spec.ts:359`, `e2e/fake-backend.mjs:209`, copy-lint.
- `eval/metrics/compare.py:14-20` `BASELINE_PAIRS`/`PAIRS` -- add D8 pairs (V6,B_prompt), (V6,B_thr), (V6,V5b), (V5b,V5a) as pre-registered with the SM-1/2/C1/11/12 set. `eval/metrics/__main__.py:45,100,148-151` -- generalise the V5b-only `baselines` subcommand to a `--v6` arm (keep V5b path working).
- Runner: `python eval/runner/runner.py run --tier dev --rung <R> --corpus-version v1.0 --sm2-override --stage-cache`. Reuse B_prompt `dev-B_prompt-20261119T051108Z-3a3a05c1`, B_thr `dev-B_thr-20261119T082804Z-712f5136`, V5b v4 `dev-V5b-20261120T130728Z-53744ef2`. Env names in `eval/README.md`; wake services with `scripts/wake_services.py`.

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/contracts.py`, `config.py`, `api/config/rungs.yaml`, `ask_gate.py` + config/gate tests -- enum, presets, alias retarget, AD-2 invariant test (prod: `grounding=off`, `abstain_prompt=true`), preset-set test (14 names) -- config layer first.
- [x] `api/rag/pipeline.py`, `stages/compose.py` + tests -- shadow branch; fixtures for every I/O-matrix row incl. byte-equal V6 vs V6_shadow stream and prod checker outage.
- [x] `api/db/migrations/0014_*.sql`, `api/app/ask_log.py` + test -- shadow verdict column (invoke skill `supabase-postgres-best-practices`).
- [x] `api/openapi.json`, `web/lib/api-types.ts` -- regenerate (`scripts/export_openapi.py`, `npm run gen:types`); `scripts/check_contract.py --base` clean.
- [x] `api/rag/messages_vi.py`, `web/lib/strings.ts`, `use-ask.ts`, `answer.ts` + web tests -- copy and phase trigger (invoke skill `frontend-design` only if layout changes; none expected).
- [x] `eval/metrics/compare.py`, `__main__.py` + tests -- D8 pairs.
- [x] Real runs -- V6 Dev (expect 0 new generate calls), V6_shadow Dev (only checker calls); `metrics run` both; D8 report to `eval/runs/` stating n=43 unanswerable cannot firmly rank B_prompt vs B_thr; SM-1 rows `not_graded` until Story 4.5.
- [x] `eval/README.md` -- V6/V6_shadow commands. Commit code, then run artifacts, on `develop`.

**Acceptance Criteria:**
- Given rungs.yaml, when config loads, then exactly 14 presets load, each with `description`, and V0–V3, B_thr, B_prompt, V5a, V5b, V6_shadow cannot be `prod`'s target.
- Given an anonymous or citizen caller, when requesting `V6_shadow` or `V6_v4`, then it is forced/refused exactly like other eval-only/thesis presets.
- Given the two Dev runs, when inspected, then V6 used 0 new generate calls, V6_shadow paid only checker calls, `config_hash` differs, `corpus_fingerprint` is equal.
- Given the answer card with ✅, when rendered, then the new scope sentence shows and no claim carries a trust badge.

## Implementation Notes

- Code commits: `46a2cc7` (feature), `ebf371f` (README), `fb6e2a6` (matrix tests, `answer.ts` had a raw NUL byte + CRLF from the first commit), `934e958` (review patches). Pushed to `origin/develop` on owner request so CI applies migration 0014 to dev.
- Generated `supabase/` and `scripts/local_eval.sh` belong to the owner's local eval stack; left untouched and uncommitted.
- Real runs (owner 2026-11-22): against the local Supabase stack via `scripts/local_eval.sh` (cloud egress limit). Local DB already had migrations 0001–0014, corpus v1.0 (fingerprint `b8254a3c…`) and the stage cache (generate 516 rows incl. B_prompt's 258). Backend: `APP_ENV=prod bash scripts/local_eval.sh bash -c 'cd api && uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000'`.
  - V6 `dev-V6-20261121T180004Z-51d8ba9c`: completed, 527 results, 0 errors, cost 0, generate hits 258/258, `config_hash` = B_prompt's (`68922a99…`), same answer-status distribution as B_prompt.
  - V6_shadow `dev-V6_shadow-20261121T180906Z-d6184a22`: completed, 527 results, 0 errors, cost 0.070276, ground hits 0 (checker only), `config_hash` `c3928d3e…`, same fingerprint. All 527 records equal V6's except `meta`, `request_id`, `final.usage`. `pipeline_log.shadow_verdicts` filled for 222 requests (778 verdicts: 668 grounded, 110 unsupported), 0 parse failures. These rows live in the LOCAL database only; exported to `eval/runs/dev-V6_shadow-20261121T180906Z-d6184a22.shadow-verdicts.json` (527 rows keyed by question_id/request_id, 222 with verdicts) for Story 4.5.
  - D8: `eval/runs/baselines-dev-2026-11-22.json` + `report-d8-dev-2026-11-22.md`. V6 SM-2 0.93; B_thr − V6 SM-2 −9.3 pp [−18.6, −2.3]; V5b − V6 SM-2 −37.2 pp [−51.2, −23.3]; V6 vs B_prompt all zeros (degenerate by construction).
- Owner question 2026-11-22 (embeddings identical in Supabase and Qdrant): checked all 5 collections read-only. Not byte-identical (e.g. `v1.0__article_bc__word` 135/5176 exact) because Supabase stores `halfvec(1024)` (norms 0.99982–1.00013) and Qdrant Cosine normalizes on insert; normalized(Supabase) vs Qdrant max |diff| 7.45e-8 (≈1 float32 ulp), min cosine 0.99999988. Same direction, ranking unaffected; deferred (design change).

## Spec Change Log

## Review Triage Log

Pass 1 (2026-11-22; blind-hunter BH, edge-case-hunter ECH, verification-gap VG):

| # | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|
| 1 | VG: `api/tests/test_migrations.py` still expects 13 migrations / 31 `pipeline_log` columns; 0014 unverified on real Postgres | high | `test_migrations.py:47,131-132,489`; CI runs it with `DATABASE_URL` | patch |
| 2 | BH: shadow test compares lists of the literal `"status"`, not steps | low | test builds `[e.type ...]` filtered on type | patch |
| 3 | BH: pipeline shadow comment says "the stream cannot change" though `final.usage` changes | low | comment vs `test_shadow_checker_parse_failure_changes_only_final_usage` | patch |
| 4 | BH: shadow fills `result.verdicts`, breaking the off-mode `verdicts == {}` invariant | low | `pipeline.py` shadow branch assigns `verdicts`; no non-test reader | patch (delete line) |
| 5 | BH: `prompts.py:177` docstring says only `B_prompt` consumes `abstain` | low | V6/V6_shadow/V6_v4/prod also do | patch |
| 6 | BH: `test_compose_stage.py` single-value parametrize, name mentions a second claim | low | direct correction | patch |
| 7 | ECH: `metrics baselines --v5b ... --v5b-run X` silently ignores `--v5b-run` | low | `__main__.py` reads `v5b_run` only under `--v6` | patch |
| 8 | BH/ECH: `shadow_verdicts` NULL ambiguous (no claims / checker raised / parse failure) | false | derivable: empty `claims` column means no checker call; `usage.parse_failures.ground` marks parse failure; otherwise checker raised | reject |
| 9 | ECH: grounded verdict with only foreign support logged as grounded | false | logged `support_ids` are filtered to context ids (`ground.py:93-101`); empty list identifies the enforce no_support case | reject |
| 10 | BH/ECH: status line "Dựa trên 0 điều luật" on a non-refused answer | false | compose rejects uncited claims in every mode (`compose.py:85`); fully/partial need a covered Part with a cited answer claim | reject |
| 11 | BH: V6-vs-B_prompt degenerate pair is misleading | false | owner decision Q1 keeps it as a labelled degenerate row | reject |
| 12 | BH: V6 and B_prompt share `config_hash` | false | owner decision Q1; asserted in `test_config_hash.py` and README | reject |
| 13 | ECH: stream not byte-identical (usage) | false | owner decision 2026-11-22 excludes `final.usage` | reject |
| 14 | BH: duplicated ground block in shadow vs observe/enforce | low | drift only changes cache rows, not results; fix is a refactor | reject |
| 15 | BH: `except Exception` too broad in shadow | low | spec requires run continues on checker failure; tests assert verdicts so bugs surface | reject |
| 16 | BH: prod removed from enforce mixed-drops test without off equivalent | low | off path covered by new V6/prod tests; new expectations = more than direct correction | reject |
| 17 | BH: `V6_shadow` in a set named `BASELINE_PRESETS` | low | naming only; rename touches several call sites | reject |
| 18 | BH: `phases.check` key name stale | low | cosmetic | reject |
| 19 | BH: migration lacks CHECK / COMMENT ON COLUMN | low | nice-to-have; nullable jsonb written only by `ask_log.py` | reject |

## Design Notes

Shadow is "V6 plus a side effect": build rows and compose exactly as `off`, then (eval only) call the cached checker on the same rows and attach verdicts to the log. Putting the checker after compose inputs are fixed guarantees byte-identity by construction rather than by test luck. The ground stage key chains on the generate key, so V6_shadow reuses B_prompt/V6 drafts and pays only checker calls.

## Verification

**Commands:**
- `cd api && uv run pytest -q` -- expected: all pass.
- `python -m pytest -q tests` (repo root) -- expected: all pass.
- `cd web && npm test && npm run lint && npx tsc --noEmit` -- expected: pass; Playwright e2e as CI runs it.
- `PYTHONPATH=api uv run --project api python scripts/export_openapi.py && cd web && npm run gen:types && git diff --exit-code -- api/openapi.json web/lib/api-types.ts` after commit -- expected: no diff.
- `cd eval && python -m pytest -q` -- expected: pass.
