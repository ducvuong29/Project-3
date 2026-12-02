---
title: 'Story 4.6b: Test report tooling and the confirmatory Test run'
type: 'feature'
created: '2026-11-24'
status: 'review'
baseline_commit: '8ad8f28f54edbfcb5c41263a8d264670bba8b40f'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-4-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-4-6a-test-gate-resume-run-plan.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Story 4.6a can run the once-only Test plan, but nothing turns 9 Test runs into the report the epic requires: no `test-report` command, no Civil-Family SM-2 stratum, no primary-metric/Holm handling of the D8 pairs, no `freeze_tag`, labels or estimate-vs-actual cost, a sample id that collides across tiers (`sample.py:173`), and shadow verdicts that are exported only by hand. The Test run itself has not happened.

**Approach:** Phase A builds the report path and rehearses it end to end on the 9 Dev runs from 4.6a. Then an owner checkpoint. Phase B runs `run-test --tier test`, exports V6_shadow verdicts, draws and judges the 400-Claim V6 sample, and writes `eval/runs/test-<date>/report.md` + `metrics.json`.

## Boundaries & Constraints

**Always:** Report from run files only (offline, NFR-5), reusing `metrics run/compare` rows and `stats.py`; no second implementation. Only the 9 D8 pairs: V6 vs B_prompt, V6 vs B_thr, V6 vs V5b, V5b vs V5a, V0→V3, V3→V6, V0 vs B0, V3 vs B0, V6 vs B0 (new `compare.D8_TEST_PAIRS`, which the test-tier guard uses instead of `PAIRS`; the other `PAIRS` stay for Dev), each shown on the five metrics SM-1, SM-2, SM-C1, SM-11, SM-12 (SM-1 `not_graded` where an arm has no graded Claims); every metric outside the primary table is labelled exploratory; strata `descriptive=true`. SM-2 on all 63 Test unanswerable items, Civil-Family stratum (24) separate, leakage separate. Zero events print "0/N, upper bound ≈ 3/N". Parse failures listed per stage and arm and excluded from SM-1/SM-2/SM-C1. Provenance per arm: `config_hash`, `git_commit`, `corpus_version`, `question_set_sha256`, `freeze_tag`, `run_date` (UTC, = `started_at`) and price tier; on tier test a single `git_commit` and a non-null single `freeze_tag` across the 9 runs (else `report_provenance_mismatch`); on tier dev `freeze_tag` may be null. Labels `corpus v1` and `project3-confirmatory`, plus the sentence that the corpus v2 experiment is a separate thesis-phase experiment. Cost section: addendum §E5 row F + row BL estimate (pre-V6 figures, quoted, labelled as such) vs summed actual `cost_usd`, with delta; on Dev the section is a format check only (warm cache). Judge `claude-opus-5-5`, rubric hash equal to the one recorded in the Dev `ai_judge` grades file (asserted before ingest). Local Supabase stack only.

**Never:** No Test-tier call before the owner checkpoint below. No edits to frozen `work/questions/eval_v2/*`, `manifest.csv`, or planning docs (the agent drafts doc edits; the owner applies or approves them). No re-run of a completed Test config; an abort is continued with `--resume` only. No tuning after any Test number is seen. No commit and no dirty tree from the first Test call until all 9 Test configs are completed (`resume_mismatch` compares `git_commit`); all Phase A code is committed before the tag. No Test config starts inside the peak window; a printed peak warning means stop and continue later with `--resume`.

**Checkpoint (owner decision 1b, 2026-11-24):** Phase B starts only after (1) the owner has reviewed the 4.6a Dev rehearsal and the Phase A Dev report, (2) the primary-metric table (Decisions below) is synced into compass/PRD/addendum/ADs, (3) the owner created tag `freeze-test-<date>`, and (4) the owner wrote "chạy Test".

**Decisions (owner, 2026-11-24):**
- Spec kept whole (not split further).
- Primary metric per D8 pair, Holm family of 8 at α=0.05, everything else exploratory: V6 vs B_thr → SM-2; V6 vs V5b → SM-12; V5b vs V5a → SM-C1; V0→V3 → SM-12; V3→V6 → SM-2; V0/V3/V6 vs B0 → SM-12; V6 vs B_prompt → identity check outside Holm. The agent drafts the matching compass/PRD/addendum/AD edits for owner approval at the checkpoint.
- Calibration: the owner has not blind-graded yet; the Test run is not blocked on it. The owner grades later in one session. Until an agreement file with human grades exists, the Test report shows SM-1 with CI, `sm1_claimable=false` and "human calibration pending"; once it exists, `test-report` is re-rendered with `--agreement` (no re-run).

**Decisions (agent, record-only):** `sample.py draw --sample-id` (default keeps today's `<arm>-seed<seed>`); Test sample id `test-V6_shadow-seed<seed>`. `eval/scripts/export_shadow_verdicts.py <run_id>` reads `pipeline_log.shadow_verdicts` via the local stack and writes the existing `<run_id>.shadow-verdicts.json` format. Holm p-values: McNemar exact two-sided for SM-2, SM-C1 (binary per question); for SM-12 a new `stats.bootstrap_p` = 2·min(P(d≤0), P(d≥0)) over the same 10,000 paired draws (seed 0, per-item weights as in the existing ratio branch), floored at 1/(B+1). CIs stay unadjusted 95% and say so. V6 vs B_prompt is an identity check outside Holm: it asserts 0 discordant items and prints a warning otherwise. The SM-1 sample is drawn on the V6_shadow Test run (records equal V6's except meta, as verified on Dev in 4.4d; that is where `draw` finds `<run_id>.shadow-verdicts.json`); the report states this equivalence. `export_shadow_verdicts.py` uses `store.PgStore` (psycopg), never imports `api.rag`, and takes `--source` text; its check against the 2026-11-21 file compares `items` only. The Dev rehearsal shows SM-1 `not_graded` (existing grades belong to the 2026-11-21 run); that is expected.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Dev rehearsal | 9 completed Dev runs | `eval/runs/dev-report-<date>/report.md` + `metrics.json`, all sections | — |
| Missing arm | fewer than 9 runs or a non-completed run | exit 1, nothing written | `report_incomplete_runs` |
| Mixed provenance | arms differ in corpus_version or question_set_sha256 | exit 1 | `report_provenance_mismatch` |
| Unregistered pair | pair not in `PAIRS` on test tier | exit 1 | existing `pair_not_preregistered` |
| No kappa | agreement missing or kappa < 0.6 | SM-1 printed with CI, `sm1_claimable=false`, no ≤5% claim | — |
| Mixed Test commit | Test runs differ in git_commit or freeze_tag null | exit 1 | `report_provenance_mismatch` |
| Non-D8 pair | V3→V5a requested on tier test | exit 1 | `pair_not_preregistered` |
| Holm | 8 primary p-values | adjusted p and reject flag per row, monotone; identity row excluded | — |
| SM-2 strata | 63 unanswerable, 24 Civil-Family | all-63 row + Civil-Family row (`descriptive=true`) + leakage count | — |
| Zero event | SM-6 0/N | "0/N, upper bound ≈ 3/N" | — |
| Parse failure | one generate parse failure in V5b | listed under V5b/generate, excluded from SM-1/SM-2/SM-C1 denominators | — |
| Sample collision | Test draw with same seed as Dev | distinct id via `--sample-id` | existing `sample_exists` if reused |

</frozen-after-approval>

## Code Map

- `eval/metrics/__main__.py:150-176` -- subcommands `run`, `compare`, `baselines`, `report`; add `test-report --tier dev|test --runs <9 run ids> --agreement F --grades DIR --out-dir`. `build_metrics` (`:37`) is the per-run entry.
- `eval/metrics/compare.py:14-34,130` -- `PAIRS`, `BASELINE_METRICS` (the D8 five), test-tier guard; add the primary table + Holm here, not a new module.
- `eval/metrics/stats.py:16,27-31` -- Wilson, rule of three, bootstrap (seed 0, 10,000), McNemar; add `holm()`.
- `eval/metrics/answer.py:83-180` -- 3x3 matrix, SM-2, leakage, SM-C1; add a Civil-Family stratum (use `plan.CIVIL_FAMILY_DOMAINS`, `descriptive=true`).
- `eval/metrics/report.py:22,99,165-178,215` -- provenance columns (add `freeze_tag`), descriptive note, exclusions, SM-6 table; SM-4 = article Recall@5, SM-5 = citation precision (rename labels in the test report).
- `eval/metrics/graded.py:38-52`, `eval/grading/agreement.py:28-30,115` -- SM-1, `sm1_claimable`, kappa thresholds.
- `eval/grading/sample.py:90-106,173-175` -- stratified draw, hardcoded id; `judge.py` prepare/ingest (subagent batches of 25).
- `eval/runs/dev-V6_shadow-20261121T180906Z-d6184a22.shadow-verdicts.json`, `spec-4-4d-…md:90` -- export format to reproduce.
- `_bmad-output/planning-artifacts/prds/prd-RAG-2026-10-14/addendum.md:327-342` -- §E5 row F (5.6 opt / 9.7 unopt) and BL (0.7 / 1.3), pre-V6 numbers; quote, do not recompute.
- `eval/README.md:286-350,380-400` -- report, grading and Test runbook sections to extend.
- `eval/runner/runner.py run-test` -- Phase B entry (4.6a); `eval/runs/report-d8-dev-2026-11-22.md` -- prior D8 report style.

## Tasks & Acceptance

**Execution (Phase A):**
- [x] `eval/metrics/stats.py` -- `holm()`, `bootstrap_p()`.
- [x] `eval/metrics/compare.py` -- `D8_TEST_PAIRS`, the five metrics for every D8 pair, primary column + Holm, identity check; test-tier guard on `D8_TEST_PAIRS`.
- [x] `eval/metrics/answer.py`, `report.py`, `__main__.py` -- Civil-Family SM-2 stratum, SM-4/SM-5 labels, `test-report`, labels + v2 sentence, provenance incl. `freeze_tag`/`run_date`/price tier, cost section, parse failures per stage and arm.
- [x] `eval/grading/sample.py` -- `--sample-id`.
- [x] `eval/scripts/export_shadow_verdicts.py` -- verdict export; reproduce the 2026-11-21 file byte-for-byte on the same run.
- [x] `eval/tests/test_metrics_*.py`, `test_grading_sample.py`, `test_export_shadow_verdicts.py` -- every matrix row (invoke `python-testing-patterns`).
- [x] `eval/README.md` -- Test report + Phase B runbook.
- [x] Dev rehearsal report from the 9 4.6a Dev runs, plus the drafted planning-doc edits for the primary table and the pre-run cost estimate; HALT for the owner checkpoint.

**Execution (Phase B, after checkpoint):**
- [x] Off-peak start: `run-test --tier test --dry-run`, then the real run (`--resume` on abort, no commits meanwhile); export V6_shadow verdicts; `draw --sample-id test-V6_shadow-seed<seed>` (400 AI + 100 calibration); 16 judge batches of 25 via clean-context subagents; `judge.py ingest --model claude-opus-5-5` (400 rows); `agreement.py run` (0 human grades for now); `test-report --tier test` into `eval/runs/test-<date>/`; then commit the artifacts.

**Acceptance Criteria:**
- Given Phase B finishes, when `eval_runs` is read, then 9 completed `tier=test` runs exist with 1,039 results / 480 LLM each.
- Given a resumed Test config, when `eval_results` is read, then each `(config, question_id)` has exactly one row.
- Given the Test report, when read, then it shows `corpus v1`, `project3-confirmatory`, the corpus v2 sentence, `sm1_claimable` with n and CI, estimate vs actual cost with delta, and `run_date` UTC per arm with no peak tier.
- Given the Test report, when read, then it has SM-1, SM-2, SM-4, SM-5, SM-6 with CIs, the 3x3 matrix, SM-C1, SM-12, the D8 pairs on the five metrics with the primary column and Holm result, and every other comparison marked exploratory.

## Spec Change Log

## Review Triage Log

Spec review (2026-11-24, one adversarial subagent, before approval):

| # | Finding | Verdict | Route |
|---|---|---|---|
| 1 | `PAIRS` has 15 entries incl. non-D8 (V3→V5a, V5b vs B_thr/B_prompt, V5a/V5b vs B0); test guard allows them | high | spec: `D8_TEST_PAIRS` (9) + guard + matrix row |
| 2 | non-baseline pairs do not emit the five D8 metrics | high | spec: five metrics for every D8 pair, SM-1 `not_graded` where ungraded |
| 3 | no bootstrap p in `stats.py`; 4 of 8 Holm tests are SM-12 | high | spec: `bootstrap_p` task with definition |
| 4 | SM-1 named in p-value sentence but not in Holm family | low | spec |
| 5 | `started_at` UTC + no peak warning not covered | medium | spec: off-peak start, `run_date`/tier in report |
| 6 | commits between Test configs break `--resume` | medium | spec: commit freeze in Phase B |
| 7 | epic ACs not covered as ACs/matrix rows | medium | spec: 6 matrix rows + 2 ACs |
| 8 | `freeze_tag` null on Dev runs | low | spec: null OK on dev, error on test |
| 9 | byte-for-byte export check includes dated `source` | medium | spec: compare `items`, `--source`, PgStore, no `api.rag` |
| 10 | which run the SM-1 sample is drawn from | medium | spec: V6_shadow Test run, equivalence stated |
| 11 | Dev rehearsal SM-1 will be `not_graded` | low | spec: noted as expected |
| 12 | judge steps/rubric hash unpinned | low | spec: hash asserted, step counts |
| 13 | §E5 figures pre-V6; Dev cost meaningless | low | spec: labelled; estimate in pre-checkpoint report |
| 14 | identity check undefined | low | spec: 0 discordant |
| 15 | mixed git_commit across Test runs | low | spec: single commit + tag on test |
| 16 | reviewer counted 11 D8 pairs | false | compass D8 lists 9 pairs (incl. 3 vs B0) |

Code review pass 1 (2026-11-25; blind-hunter BH, edge-case-hunter ECH, verification-gap VG):

| # | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|
| 1 | VG/ECH: `load_report_runs` duplicate arm, unexpected arm, wrong-tier run untested | medium | no test passes these; `found != {tier}` is the only mixed-tier guard | patch (tests) |
| 2 | VG/BH/ECH: `_price_tier` derivation untested; naive `run_date` read as local time | low | `stage()` always sets `price_tier`; `astimezone` on naive dt | patch (UTC for naive + test) |
| 3 | VG: primary table metric-per-pair, exact `bootstrap_p`, graded SM-1 branch of `test-report` weakly asserted | medium | tests assert only len/monotone/`0<p<=1`; no grades in any test-report test | patch (tests) |
| 4 | ECH: NULL `request_id` exported as "None" | low | `str(r["request_id"])` | patch |
| 5 | BH: f-string without placeholder in sample test | low | `f"V6_shadow-seed7"` | patch |
| 6 | VG: `PgStore.shadow_verdicts` SQL only run against a fake store | medium | grep: only fake callers; byte check was manual | defer (integration case) |
| 7 | BH: `baselines` refused on test for V5b vs B_thr/B_prompt | false | intended: on Test only D8 pairs (spec Always); `test-report` replaces `baselines` there |
| 8 | BH/ECH: `test-report` overwrites `test-<date>/` | false | re-render with `--agreement` after owner grading is the designed path (owner decision) |
| 9 | BH: `sample_id` shifts positional signature | false | inserted before `*`; `runs_dir`, `out_root`, `index` were already keyword-only |
| 10 | BH/ECH: `sample_id` path traversal | low | operator-only CLI; guard adds a branch | reject |
| 11 | BH/ECH: `bootstrap_p` zero-weight / empty division | false | `fact_scope` keeps only items with key facts (weight >= 1); D8 pairs share all items (`check_paired`) |
| 12 | BH: missing p treated as 1 in Holm | low | unreachable on paired runs (see 11); conservative | reject |
| 13 | ECH: `primary_table` StopIteration if primary row absent | false | `d8_view` always appends all five metrics |
| 14 | BH/ECH: all-null corpus_version/question_set passes; dev commits not checked | low | runner always writes both; dev mixes commits by design (4.6a rehearsal) | reject |
| 15 | BH: cost delta compares unlike quantities | false | spec: E5 F+BL quoted and labelled pre-V6; report says so |
| 16 | ECH: missing `cost_usd` counts 0 | low | completed runs always carry `cost_usd` | reject |
| 17 | ECH: Civil-Family stratum may be empty silently | false | Test gold: 12 dan_su + 12 hon_nhan_gia_dinh unanswerable = 24; Dev report 16 |
| 18 | BH/ECH: metrics imports `runner.plan` | low | one constant, single source of truth preferred over a copy | reject |
| 19 | BH/ECH: export writes despite all-null verdicts / overwrites file | low | Dev export reproduced byte for byte; runbook step is supervised | reject |
| 20 | ECH: SM-1 never paired in D8 tables | false | spec: SM-1 `not_graded` where an arm has no graded Claims; only V6 (via V6_shadow) is graded |
| 21 | ECH: identity check KeyError on differing items | false | `identity_check` calls `check_paired` first, which refuses differing item sets |
| 22 | ECH: mixed status labels in pair tables | false | spec: primary, identity check outside Holm, strata descriptive |
| 23 | BH/ECH: `--agreement` not tied to the run; grades-dir typo silent; README manual steps | low | owner-supervised Phase B; extra validation = new surface | reject |
| 24 | ECH: dirty tree at tag time | false | README + spec Never: Phase A committed before the tag |

## Verification

**Commands:**
- `uv run --locked --project api pytest -q eval/tests` -- expected: all pass.
- `python scripts/eval_v2/verify_freeze.py` from `work/` -- expected: exit 0.
- `python -m metrics test-report --tier dev ...` on the 9 Dev runs -- expected: report + metrics.json written, exit 0.

## Implementation Notes

Phase A done (2026-11-25); Phase B NOT started (HALT for the owner checkpoint). No Test-tier call, no commit, no tag.

**What changed:** `stats.holm/bootstrap_p`; `compare.D8_TEST_PAIRS/PRIMARY_METRIC/primary_table/identity_check` and `compare_runs(d8_view=)` (test-tier guard now uses the 9 D8 pairs; SM-12 rows now carry a bootstrap p in every compare); SM-2 `domain=civil_family` row in `answer.py` (golden fixtures regenerated: +1 row each); `report.render_test_report`; `metrics test-report`; `sample.py draw --sample-id`; `PgStore.shadow_verdicts` + `eval/scripts/export_shadow_verdicts.py`; README section; tests (`eval/tests` 674 passed; `verify_freeze.py` exit 0).

**Checks:** the export reproduced `dev-V6_shadow-20261121T180906Z-d6184a22.shadow-verdicts.json` byte for byte (including `source`) from the local stack. Dev report: `eval/runs/dev-report-2026-11-25/{report.md,metrics.json}`; V6 vs B_prompt identity 0/527 discordant; SM-1 `not_graded`, as expected; the 9 rehearsal rows predate `price_tier`, so the tier is derived from `run_date` (B_prompt, V6 started in peak).

**Decisions made here (record-only):** identity check = items whose Answer Status differs; `test-report` never auto-picks an agreement file (the newest in `eval/runs` is a Dev one); SM-4 label is put on every `recall@5` stage row; Dev report prints both labels with a "not a confirmatory result" note; `d8_view` is a flag so Dev `compare` output for V0/V3 etc. keeps its retrieval rows.

**Pre-run cost estimate for the owner (quoted, pre-V6, not recomputed):** addendum E5 row F 5.6 USD optimized / 9.7 unoptimized, row BL 0.7 / 1.3; F + BL = 6.3 / 11.0 USD. Dev rehearsal actual (warm cache) 0.64 USD, mostly V0 cold.

**Drafted planning-doc edits (for owner approval; nothing applied):**
- compass (decision log, next to D8), PRD (statistics section) and addendum (E-section on tests), ADs (AD on evaluation): "Test primary metrics (owner 2026-11-24). Holm family of 8 at alpha 0.05, everything else exploratory: V6 vs B_thr SM-2; V6 vs V5b SM-12; V5b vs V5a SM-C1; V0 to V3 SM-12; V3 to V6 SM-2; V0, V3, V6 each vs B0 SM-12. V6 vs B_prompt is an identity check outside Holm (0 discordant Answer Statuses). p-values: exact McNemar (SM-2, SM-C1), paired bootstrap p (SM-12). CIs unadjusted 95%. SM-1 is claimed only with kappa >= 0.6, >= 100 calibration Claims and ~400 AI-graded Claims; until the owner has graded, the report shows SM-1 with CI and `sm1_claimable=false`."
- addendum E5: add a line "Pre-run Test estimate: rows F + BL = 6.3 USD optimized / 11.0 unoptimized (pre-V6 figures); the Test report compares it with the summed `cost_usd`."

**Status 2026-11-25:** Phase A implemented, reviewed (pass 1: 5 patches applied, 1 deferred) and committed; `eval/tests` 680 passed, `verify_freeze.py` exit 0; root `tests/` shows the same 14 environment failures as the baseline (WinError 6 subprocess handles, web pin check, gitignore checks), none in touched files. Spec stays `in-progress`: resume at Phase B only after the owner checkpoint.

**Owner checkpoint 2026-12-01:** (1) Dev rehearsal + Phase A Dev report reviewed by two independent agents (Opus, Sonnet; both READY WITH FIXES, all recomputed numbers matched) on the owner's behalf; (2) primary table synced into compass/PRD/addendum/AD-19 with owner-approved wording fixes (Holm family named "confirmatory pairwise tests" so PRD Primary labels stay; SM-1 claim needs >= 100 calibration Claims; FR-28 Test sample from the V6_shadow Test run; V6 vs B_prompt described as an identity check since both presets share flags and config hash); (3) tag `freeze-test-2026-12-01`; (4) owner gave the go ("chốt tag rồi chạy test đi"). Small report fixes (CI-vs-McNemar note, "V5b vs V5a" label) not applied before the tag.

**Risks:** README says tag/commit must stay fixed from the first Test call; Phase A changes are uncommitted and must be committed before the owner creates `freeze-test-<date>`. The `test-report` run takes about 40 s per tier.

**Phase B done 2026-12-02 (executed while the owner slept, by delegation):** 9 Test configs completed, 1039 results each, all `off_peak`, single `git_commit` c92b31e and `freeze_tag` freeze-test-2026-12-01 (16:33-~23:40 UTC 2026-12-01). One resume: the first runner process exited after B_prompt completed, at the V6 gate, with `RuntimeError: git tag failed:` (empty stderr, transient `git tag --merged` subprocess failure); `run-test --resume` at 19:05 UTC finished V6..B0 in one pass. Sample `test-V6_shadow-seed20261201` (400 AI + 100 calibration), 16 judge batches by clean-context Opus subagents, rubric hash equal to Dev (b8f8185b...9212, LF-normalised). Report: `eval/runs/test-2026-12-02/`. Results: 7 of 8 Holm tests reject (V0 vs B0 SM-12 does not, p=0.50); SM-1 (AI-judged) 2/400 = 0.5% [0.1%, 1.8%], `sm1_claimable=false` until the owner grades `calibration.csv`, then re-render with `--agreement` (no re-run). Actual cost ~2.8 USD vs estimate 6.3 / 11.0. **Open for the owner:** the identity check V6 vs B_prompt shows 4 discordant items of 1039 (alqac_0995, alqac_1029, v2-para-015, v2-para-016), not 0; SM-2 identical (0/0 discordant). Likely cache misses regenerated in V6 (V6 cost 0.007 USD > 0), not investigated; nothing was tuned or re-run. **Resolved 2026-12-02:** all 4 are `error_code=internal` items in the B_prompt run (no answer, excluded as invalid; B_prompt has 476 valid LLM items); V6 regenerated them on cache miss and answered. The presets did not behave differently; the identity check counts errored items as discordant. Also added: `eval/runs/test-2026-12-02/strata-by-type.md` (descriptive per-question-type tables, totals equal the report); Test run files are committed gzipped (GitHub 100 MB limit), raw sha256 in `run-files.sha256`.
