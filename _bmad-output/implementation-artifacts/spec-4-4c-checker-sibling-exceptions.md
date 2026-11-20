---
title: 'Story 4.4c: Checker accepts exceptions stated by a sibling claim; measure checker effect on Dev'
type: 'bugfix'
created: '2026-11-19'
status: 'done'
baseline_commit: '93c861c96f8c0db2c957c337089bb0348b6955c8'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-4-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** On Dev, V5b refuses 16 answerable items that B_thr/B_prompt answer. In 13 of them the checker (`api/prompts/ground.md` v3, "Exceptions are mandatory elements") marks every `answer` claim `unsupported` for omitting an exception that a sibling `exception` claim of the same Part already states and that is itself `grounded`; AD-4 counts only `answer` claims, so the Part becomes `refused` while a correct cited claim is still shown. The owner also wants to know how much the checker changes results overall, fearing false rejections.

**Approach:** Bump `ground.md` to v4: when judging an `answer` claim, an exception or condition counts as stated if another claim in the same batch with the same `part_id` and `kind=exception` states it and is itself grounded; every other rule stays strict. Then measure on Dev: V5a (observe = checker does not drop) vs V5b (enforce) with the old and the new prompt, plus a checker false-rejection proxy, and rerun the baselines report against the new V5b.

## Boundaries & Constraints

**Always:** Dev only. One pipeline; no code change to `status.py`/AD-4, `compose.py` or `ground.py` logic. Prompt change is versioned (v4) and hash-covered, so V5a/V5b `config_hash` change; fixtures pinned to the ground prompt are updated. The old-prompt V5a run is made before the prompt edit (stage cache: zero LLM cost). Pairs compared: V5a-vs-V5b (pre-registered) for each prompt; V5b-old vs V5b-new is descriptive only. Every reported number is regenerable from run records. Secrets only via inherited env; nothing printed. Stop and report on any unavailable service; never fabricate numbers.

**Never:** No Test-split item in any run. No edits to frozen `work/questions/eval_v2/*` or planning docs. No change to V0/V3/B_thr/B_prompt presets. Do not relax number/reference/article rules or the "different/wider exception" rule. No other prompt edits.

**Decisions (owner, 2026-11-19):**
- Q1 Baselines file: keep `baselines-dev-2026-11-19.json`; write the new report as `baselines-dev-2026-11-19-ground-v4.json` via a new optional `--suffix` flag on `metrics baselines`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Sibling covers exception | Part p1: c1 `answer` "rule", c2 `exception` "rule, trừ X" grounded | v4 prompt instructs c1 may be grounded | N/A |
| Sibling ungrounded | c2 `exception` unsupported | c1 still needs the exception itself | N/A |
| Different Part | exception only in p2 | does not cover p1's answer claim | N/A |
| Proxy tool, gold article | V5a answerable item, `answer` claim verdict `unsupported`/`contradicted` citing a gold (law_id, article_id) | counted as probable false rejection, item id listed | N/A |
| Proxy tool, non-V5a run | run rung ≠ V5a or tier ≠ dev | exit 1, stderr `wrong_run`, no file | no output |

</frozen-after-approval>

## Code Map

- `api/prompts/ground.md` -- v3→v4. Checker already receives `claim_id`, `part_id`, `kind`, `text` of every claim in one batch (`api/rag/stages/ground.py:61-71`); only the wording changes. Edit the "Exceptions are mandatory elements" rule and decision-procedure step 3 to admit a grounded same-Part `exception` sibling.
- `api/prompts/README.md` -- note ground v4 and why.
- `api/tests/test_prompts.py:50` -- `"ground": 3` → 4. Run `api/tests/test_config_hash.py`, `test_rung_config.py`, `test_stage_keys.py`, `test_ground_pipeline.py`; regenerate only fixtures that pin the real ground prompt hash (B_thr golden does not consume `ground`; must stay unchanged).
- `api/rag/stage_keys.py:226-230` -- ground key includes the ground prompt hash: new prompt → new ground calls; generate cache reused. V5b replays V5a verdicts (`test_stage_keys.py:138`). Read only.
- `eval/metrics/__main__.py:143-151` -- reuse `compare` (V5a vs V5b) and `baselines` (add optional `--suffix`, appended to the file name as `-<suffix>`; default unchanged).
- `eval/tools/checker_rejections.py` (new) + `eval/tests/test_checker_rejections.py` -- input: one or two completed V5a Dev run ids (old, new). Output `eval/runs/checker-rejections-<date>.json`: per run, counts of `answer`/`exception` claims by verdict on answerable items, probable false rejections (rejected `answer` claim citing a gold article), item ids; with two runs, claims whose verdict flipped (ids + texts) for owner spot-check. Load runs with `metrics.load.load_run_data`, gold with `load_gold`, answerability with `metrics.compare.gold_answerability`.
- `eval/README.md` -- short "Checker effect" section: commands below.

## Tasks & Acceptance

**Execution:**
- [x] Real run (before any edit; done from a baseline worktree, see notes) -- V5a Dev `--sm2-override --stage-cache --corpus-version v1.0` with ground v3 (expected 0 LLM calls) -- old-prompt observe arm.
- [x] `api/prompts/ground.md`, `README.md`, `api/tests/test_prompts.py` (+ pinned fixtures) -- v4 wording -- root-cause fix.
- [x] `eval/tools/checker_rejections.py` + tests -- proxy + flip list -- answers the owner's false-positive question.
- [x] Real runs -- V5a Dev then V5b Dev with ground v4; `compare` V5a-vs-V5b for v3 and v4; `checker_rejections` on both V5a runs; `baselines` with new V5b, B_thr/B_prompt runs reused -- the measurement.
- [x] `eval/README.md` -- document the sequence.
- [x] Commit code, then run artifacts (`f191559`, `03a6cb7`, `dbf2862`; the failed 401 artifact `eab50487` is left uncommitted).

**Acceptance Criteria:**
- Given ground v4, when api and eval test suites run with credentials stripped, then all pass and the B_thr golden hash is unchanged.
- Given the four Dev runs, when compared, then a table of SM-2, SM-C1, SM-11, SM-12 (diff + 95% CI) for V5a-vs-V5b under v3 and v4 and the false-rejection proxy for both prompts is reported to the owner, whatever the direction.
- Given the 13 group-A items, when V5b v4 runs, then how many are no longer `refused` is reported (no target is enforced).

## Design Notes

V5a is the "no checker" arm with identical drafts: observe mode drops nothing on verdicts (`compose.py:84-86`), so V5a-vs-V5b isolates the checker. SM-1 (the checker's benefit) still needs Story 4.5 grades; this story measures the cost side and lists newly accepted claims so the owner can spot-check that v4 did not admit unsupported content.

## Verification

**Commands:**
- `cd /f/RAG && env -u DATABASE_URL -u EVAL_KEY PYTHONUTF8=1 uv run --locked --project api pytest -q api/tests` -- expected: pass
- `cd /f/RAG && env -u DATABASE_URL -u EVAL_KEY PYTHONUTF8=1 uv run --locked --project api pytest -q eval/tests` -- expected: pass
- `cd /f/RAG && PYTHONUTF8=1 python -m pytest -q tests` -- expected: pass

## Implementation Notes

- Code committed in `f191559` and a follow-up commit (prompt-wording test covering matrix rows 1-3, unused import removed). No fixture pins the ground prompt hash; the B_thr golden is unchanged.
- The prompt edit was committed before the old-prompt V5a run. That run must therefore use a checkout of baseline `93c861c` (ground v3), e.g. a git worktree.
- Real runs: the owner authorized (2026-11-20) running them from this session through a scratchpad script that sources the env file inside the process and prints only variable names plus set/MISSING.
- First V5a v3 attempt `dev-V5a-20261120T115836Z-eab50487`: `failed` with 0 results, `http 401 from /v1/ask`. Cause: `SUPABASE_ANON_KEY` was missing, so the runner fell back to the stale static `EVAL_JWT`. Fix: `SUPABASE_URL == SUPABASE_DEV_URL`, so the script exports `SUPABASE_DEV_ANON_KEY` as `SUPABASE_ANON_KEY` and the runner logs in itself.
- V5a v3 `dev-V5a-20261120T115939Z-da90ba5f`: `completed`, 527 results, 527/527 HTTP 200, `cost_usd` 0.000000. Cache hits: embed 527, generate 258, ground 236, rerank 258, retrieve 527, split 527. Backend from worktree `/f/RAG-wt-4-4c-v3` at the baseline, ground prompt v3.
- V5b v3 = the story 4.4b run `dev-V5b-20261119T051244Z-9a993d20`. Compare file: `eval/runs/dev-V5a-20261120T115939Z-da90ba5f__dev-V5b-20261119T051244Z-9a993d20.compare.json`. Results (V5b − V5a):
  - SM-2: +0.0000 [0, 0], n=43.
  - SM-C1: +0.0700 [+0.035, +0.110], n=200, 14 items refused only by V5b.
  - SM-11: −0.0250 [−0.050, −0.005], n=200.
  - SM-12: −0.0391 [−0.066, −0.017], n=160.
- V5a v4 `dev-V5a-20261120T122514Z-139ed4d5`: `completed`, 527 results, `cost_usd` 0.078504, 236 new ground calls (ground cache hits 0; generate cache hits 258).
- V5b v4 `dev-V5b-20261120T130728Z-53744ef2`: `completed`, 527 results, `cost_usd` 0, replays the V5a verdicts (ground cache hits 236). All 1054 requests returned HTTP 200.
- Compare V5a vs V5b under v4 (V5b − V5a):
  - SM-2: +0.0000 [0, 0], n=43.
  - SM-C1: +0.0200 [+0.005, +0.040], n=200, 4 items refused only by V5b.
  - SM-11: −0.0350 [−0.065, −0.010], n=200.
  - SM-12: −0.0152 [−0.036, 0.000], n=160.
- Proxy `eval/runs/checker-rejections-2026-11-20.json` (answerable items):
  - v3: 54 of 461 `answer` claims rejected; 44 probable false rejections across 30 items.
  - v4: 19 of 445 rejected; 15 probable false rejections across 8 items.
  - 35 claims flipped verdict: answer unsupported→grounded 22, exception unsupported→grounded 10, answer grounded→unsupported 2, exception grounded→unsupported 1.
  - Exception flips are checker variance, since the rule did not change for `exception` claims.
  - Claim counts differ between the two V5a records on 37 items, although the drafts come from the generate cache. The record lists only the claims the run surfaces, so the proxy covers recorded claims only.
- Baselines `eval/runs/baselines-dev-2026-11-19-ground-v4.json` (V5b v4 − baseline, all strata):
  - vs B_thr: SM-2 +0.279 [+0.163, +0.419]; SM-C1 0.000 [−0.025, +0.025]; SM-11 +0.020 [+0.005, +0.040]; SM-12 +0.030 [+0.011, +0.054].
  - vs B_prompt: SM-2 +0.372 [+0.233, +0.512]; SM-C1 +0.015 [−0.015, +0.045]; SM-11 +0.025 [−0.005, +0.060]; SM-12 +0.052 [+0.016, +0.094].
- 16 answerable items were refused by V5b v3 but answered by B_thr and B_prompt; 13 of them are no longer refused under V5b v4.
  - Group A is re-derived from the run records: every `answer` claim of a Part is rejected while a grounded same-Part `exception` exists. This gives 11 items, not the 13 of the original analysis; 10 of the 11 are no longer refused. The one still refused is alqac_1016.
  - Script: scratchpad `group_a.py`; the logic is in this note.
- Descriptive, V5b v3 → V5b v4: answerable refusals 16 → 4; newly refused alqac_0380.
- Owner spot-check: civ-un-003 (unanswerable). V5b v3 refused it with a `part_not_found` gap. V5b v4 answers `fully` with one `grounded` claim, "Các tài liệu được cung cấp không quy định mức thu lệ phí trước bạ…". That is a "not regulated" statement shown as an answer, not an exception case.

## Spec Change Log

## Review Triage Log

Layers: blind-hunter, edge-case-hunter, verification-gap (no gaps). Diff since baseline, excluding `eval/runs/*.json` data artifacts.

| # | Source | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|---|
| 1 | BH, ECH | Flip list silently omits claims missing in one run or with changed text | medium | 37 items differ in recorded claims between the two V5a runs; compose keeps only claims with in-window citations, which come from checker support ids | patch (fixed `ef8566c`; real pair: 31 only-in-old, 15 only-in-new, 0 changed) |
| 2 | BH | README step 1 ordering ("before the prompt edit") cannot be followed once v4 is committed | low | v4 committed in `f191559`; the v3 run used a baseline worktree; the fix is a one-sentence correction | patch (fixed `ef8566c`) |
| 3 | ECH | civ-un-003 (unanswerable) answered `fully` under v4 with a grounded "documents do not regulate" claim | maybe-false | The v3 record has no claims (the checker gave no in-window support) and v4 has one grounded claim. Whether this is v4 wording or checker variance is open; settle by re-running ground v3/v4 on the item several times | defer |
| 4 | ECH | A grounded sibling exception may be dropped in enforce (no in-window citation) while the answer it covers is shown | maybe-false | Not observed: all 22 answer flips to grounded keep the same claim set in V5a and V5b v4. Settle by scanning enforce runs for answer claims covered only by a dropped sibling | defer |
| 5 | ECH | The sibling's verdict is produced in the same call, so the answer verdict depends on it | maybe-false | The prompt does not say to judge exception claims first. Settle by checking for answer claims marked grounded via a sibling that the same call marked unsupported | defer |
| 6 | BH, ECH | Sibling not tied to the specific omitted exception | false | Wording: "states that exception", and the "different or wider exception" rule is kept | reject |
| 7 | BH, ECH | Prompt test checks wording only | low | A deterministic test cannot pin LLM behavior; the measured runs are the behavioral evidence | reject |
| 8 | BH | Proxy overstates false rejections (counts correct rejections citing gold) | low | The proxy is defined so by the spec and documented as a spot-check proxy, not a grade | reject |
| 9 | BH | No guard against sibling-exception gaming / false acceptances | false | The flip list with texts exists exactly for that spot-check | reject |
| 10 | BH, ECH | KeyError on malformed claims; unknown verdict values | low | Records are schema-produced (`Verdict`: grounded/unsupported/contradicted/unchecked); `unchecked` is not produced in enforce/observe runs with a checker | reject |
| 11 | ECH | Same run id twice / argument order not validated | low | Operator CLI; the fix adds guards | reject |
| 12 | BH, ECH | `--suffix` unvalidated (path separators), overwrite | low | Operator CLI; the unsuffixed default overwrites the same way (pre-existing) | reject |
| 13 | ECH | `--date` / I/O errors give a traceback | low | Same pattern as the existing metrics CLI | reject |
| 14 | BH | Golden hashes not updated | false | B_thr golden unchanged; the api suite passed (2019 passed) | reject |
| 15 | ECH | "exception or condition" vs other claim kinds | false | `ClaimKind` has only `answer` and `exception` | reject |
| 16 | ECH | `claim_counts` includes other kinds | false | Only the two kinds exist | reject |
| 17 | ECH | 13 vs 11 group-A figures inconsistent | low | The fix edits this spec; the notes already explain the re-derivation | reject |
| 18 | BH | README placeholders `$DATE`, `<frozen>` | low | Pre-existing README convention | reject |
| 19 | BH | Untracked spec / run artifacts not in the diff | false | Run artifacts committed in `dbf2862`; data JSON excluded from the review diff on purpose | reject |
