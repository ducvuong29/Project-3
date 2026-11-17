---
title: 'Story 4.2b: Graded Metrics, SM-10/Part-level SM-11 & Evidence Report'
type: 'feature'
created: '2026-11-17'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'e6c213d57d51213eba060f265b647074ab9e8253'
context: ['_bmad-output/implementation-artifacts/epic-4-context.md', '_bmad-output/implementation-artifacts/spec-4-2a-scripted-metrics-paired-comparisons.md']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Story 4.2a produces script-only numbers. SM-1 is a `not_graded` placeholder, SM-10 and part-level SM-11 are missing, nothing guards RAGAS, B1 has no place to go, and no human-readable evidence report exists.

**Approach:**
- Extend the offline package `eval/metrics/`. It reads the Story 4.5 grading files: `eval/grading/samples/<sample_id>/key.csv`, `grades/<grader_id>.csv` and `eval/runs/agreement-<date>.json`, using the column set and enums pinned in the epics Story 4.5 ACs.
- It adds SM-1 (single arm and paired), SM-10, part-level SM-11, the RAGAS guard and the B1 section.
- It renders a Markdown evidence report from existing `*.metrics.json` and `*.compare.json` files.
- This also closes the two deferred 4.2b entries in `deferred-work.md` (lines 360-370).

## Boundaries & Constraints

**Always:**
- Everything 4.2a requires still holds:
  - Offline: 0 HTTP and 0 model calls.
  - Byte-reproducible output: sorted keys, LF, seed 0.
  - The 10-key row via `stats.make_row`.
  - `format_proportion` for every printed proportion.
  - Exit 1 with a `MetricsError` code.
  - No imports of `rag.pipeline` or `rag.stages`.
- Grade reader:
  - `claim_label` must be one of `supported|partially_supported|unsupported|contradicted`.
  - `citation_label` must be one of `correct|incorrect|not_applicable`.
  - A label outside the enum exits 1 `bad_grade_label`, naming the `claim_id`. A repeated `claim_id` exits 1 `duplicate_claim_id`.
  - `ai_judge:*` rows and `human:*` rows are never mixed or summed.
- SM-1 = AI-graded Claims labelled `unsupported` or `contradicted` / AI-graded Claims, per arm, using `rung` from `key.csv`.
  - Wilson CI.
  - Parse-failure items are excluded and listed.
  - The row stratum carries `ai_graded_claims=<n>|human_calibrated=<m>`.
  - `claimed` = `agreement.sm1_claimable` AND Wilson upper bound ≤ 5% (owner decision 2026-11-16). 400 Claims with 11 unsupported gives claimed, upper bound 4.9%. 250 Claims gives not claimed.
  - Missing grading files give `sm1: not_graded`.
  - Human labels never replace AI labels.
- Paired SM-1 for (V5b,B_thr) and (V5b,B_prompt) replaces the 4.2a `not_graded` row. It uses a ratio-of-sums question bootstrap on questions graded in both arms, and reports `n_dropped`.
- SM-10:
  - Scope: every gold item that has `parts` (Dev 25, Test 37). There is no extra sampling, because this set is the ~50-answer sample.
  - Alignment is greedy one-to-one, using the 4.2a key-fact tokenizer overlap of the gold part `text` + `key_facts` against the system Part `text`. A pair counts only when overlap ≥ 0.3.
  - split = gold parts matched to exactly one system Part / gold parts.
  - attribution = Claims whose `part_id` is the system Part mapped to the gold part whose `key_facts` they cover / Claims that cover any gold part fact.
  - The alignment table goes in `lists.sm10_alignment` for the human check. Rows are tagged `descriptive`.
- Part-level SM-11:
  - Numerator: gold parts with `answerable=true` whose mapped system Part has a `part_not_found` gap.
  - Denominator: mapped answerable gold parts.
  - Unmapped parts are listed. `claim_dropped` gets a separate row.
- RAGAS guard:
  - Without `--milestone`: 0 calls.
  - With `--milestone --ragas-model <id>`: if `<id>` is the checker model in `api/config/models.yaml`, exit 1 `ragas_model_is_checker`.
  - Either way, the report states `ragas: moved_to_thesis_phase` (slip #7, owner decision 2026-11-16). No RAGAS dependency is added.
- B1:
  - Optional file `eval/b1/case-study.csv` with columns `question_id,asked_on,assistant,answer_summary,screenshot,note`.
  - The row count must be 20–30, otherwise exit 1 `b1_count_out_of_range`. Every screenshot path must exist under `eval/b1/`, otherwise `b1_screenshot_missing`.
  - The report shows a descriptive section only: ids, dates and summaries, never ALQAC question text (FR-30). B1 gets no metric or compare row.
  - A missing file gives `b1: not_available`.
- Report:
  - Command: `python -m metrics report --metrics … --compare … [--agreement F] [--b1 F] [--milestone --ragas-model M] --out PATH`. The default output is `eval/runs/report-<YYYY-MM-DD>.md`.
  - Sections: provenance (run ids, tier, corpus_version, config_hash, git_commit, question_set_sha256); retrieval per stage; answer 3×3; SM-1; key facts; Citations / SM-6 / SM-7; parts (SM-10/11/12); paired comparisons; grading; RAGAS; B1; exclusions.
  - Wording: "AI-judged, human-calibrated on n Claims"; descriptive rows marked; `human_graded_claims` and `ai_graded_claims` printed separately.
- Key-fact judge (owner decision 2026-11-17, follows PRD `prd.md:465`, `addendum.md:280`):
  - Optional input `eval/grading/samples/<sample_id>/keyfacts/<grader_id>.csv` with columns `question_id,fact_index,covered` (`covered` ∈ `true|false`; `fact_index` 0-based into item-level `key_facts`).
  - When script and AI judge disagree, the AI judge decides. Report `keyfact_disagreements` (k/N facts). Report `human_resolved` = disagreements reviewed in a `human:*` keyfacts file on calibration-sample items; the human value is shown alongside and never replaces the AI value.
  - Judge-resolved SM-8/SM-12 are added next to the script rows (stratum `|judge`). The script rows stay.
  - Absent file → `keyfact_judge: not_available`, script rows only. A bad `covered` value or duplicate `(question_id,fact_index)` exits 1 `bad_keyfact_label` / `duplicate_keyfact`.
- Sequencing (owner decision 2026-11-17): built now against fixtures in the epics-pinned Story 4.5 file format; the reader lives in `eval/grading/grades.py` and Story 4.5 must reuse it and write exactly this format (including the `keyfacts/` file, added to 4.5's judge scope).
- Fix the epic-4 context line "AI judge wins script disagreements" to the PRD rule above, and correct the 4.2a Design Note claim that FR-27 says "human decides" via a note in this spec (implementation artifacts, not planning docs). The epics AC (`epics.md:3936`) and the 4.5 judge-scope change are flagged to the owner for a planning sync; this story does not edit planning docs.

**Never:**
- No edits to frozen eval files, `work/tools/`, `work/scripts/eval_v2/`, `manifest.csv`, planning docs, `api/` code or contracts. No migration.
- None of the following in this story:
  - the sampler, blind/key writers, the AI judge or kappa computation (Story 4.5);
  - a RAGAS implementation (thesis phase);
  - dense/sparse legs (Story 4.3);
  - a multiplicity or primary-metric policy (deferred, owner decision before 4.6).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Grades present | 400 AI Claims, 11 bad, sm1_claimable | SM-1 row, claimed, upper bound 4.9% | N/A |
| Few grades | 250 AI Claims | SM-1 with CI, not claimed | N/A |
| No grading files | metrics only | `sm1: not_graded` in the report | N/A |
| Bad label | `claim_label=maybe` | nothing written | exit 1 `bad_grade_label` naming the claim_id |
| Duplicate | same claim_id twice | nothing written | exit 1 `duplicate_claim_id` |
| RAGAS on checker | `--milestone --ragas-model <checker>` | nothing written | exit 1 `ragas_model_is_checker` |
| B1 17 rows | csv | nothing written | exit 1 `b1_count_out_of_range` |
| No B1 file | — | `b1: not_available` | N/A |
| Gold part unmatched | overlap < 0.3 | listed in `sm10_alignment`, excluded from part-level SM-11 | N/A |
| Script ≠ judge on a fact | keyfacts file | judge value used in `|judge` rows; counted in `keyfact_disagreements` | N/A |
| No keyfacts file | grades only | `keyfact_judge: not_available`; script rows only | N/A |

</frozen-after-approval>

## Code Map

- `eval/metrics/stats.py`:
  - `make_row` (L78) and `proportion_row` (L88) build the 10-key row; reuse them.
  - `wilson` (L16), `format_proportion` (L27), `cluster_bootstrap` (L43), `percentile_ci` (L34).
- `eval/metrics/load.py`:
  - `MetricsError(code, detail)` (L17).
  - `RunData` (L55, `.arm`, `.tier`), `Gold` (L69), `load_run_data` (L96), `load_gold` (L110), `exclusion_lists` (L125), `RUNS_DIR` / `QUESTIONS_DIR` (L13-14).
- `eval/metrics/answer.py`:
  - Key-fact tokenizer and matcher: reuse them for SM-10 overlap.
  - Item-level SM-11 is at L161-165. Add part-level SM-11 next to it; do not change the item-level rows.
  - `sm12_rows` (L108).
- `eval/metrics/compare.py`:
  - The SM-1 placeholder at L134-135 is to be replaced. Gap test at L63; `BASELINE_METRICS` at L19; `check_paired` at L40.
- `eval/metrics/__main__.py`:
  - argparse with global `--runs-dir` / `--questions-dir`; `render()` (L23); `_write()` (L41); `main()` (L77) catches `MetricsError`.
  - Add a `report` subcommand. `compare` gains `--grades-dir`.
- Record (`eval/runner/record.py:121`):
  - Claims have `claim_id`, `part_id`, `text`, `verdict`, `kind` and `citations`. Parts have `part_id` and `text`. Gaps have `part_id` (nullable) and `kind`.
- Gold `parts`: only `subtype=answerable_plus_gap`, Dev 25 items (65 parts), Test 37. Each part has `part_id`, `text`, `answerable`, `answer`, `key_facts` and `evidence`.
- `api/config/models.yaml`: checker `google/gemma-4-31B-it-turbo` (L25-28), generator `deepseek-flash` (L17-20). Read the checker id from the file; never hard-code it.
- `eval/grading/` holds only `.gitkeep`. No week-2 150-Claim file exists (4.5 handles `checker_human: not_available`).
- `tests/test_repo_layout.py`: dirs L35-41, files L194-247 (metrics modules L223-230, fixtures L231-236). `eval/README.md` metrics section L222-250. `.gitattributes`: fixtures are `eol=lf`.

## Tasks & Acceptance

**Execution:**
- [x] `eval/grading/grades.py` -- read `key.csv`, `grades/*.csv`, `keyfacts/*.csv` and `agreement-*.json`; validate enums and duplicates
- [x] `eval/metrics/graded.py` -- SM-1 rows plus the `claimed` rule; key-fact judge disagreement, `human_resolved` and `|judge` SM-8/SM-12 rows
- [x] `eval/metrics/parts.py` -- SM-10 alignment, split/attribution and part-level SM-11
- [x] `eval/metrics/compare.py` -- paired SM-1 for V5b vs B_thr/B_prompt
- [x] `eval/metrics/report.py` -- Markdown renderer, RAGAS guard and B1 loader
- [x] `eval/metrics/__main__.py` -- `run --grades-dir`, `compare --grades-dir`, `report` subcommand
- [x] `eval/fixtures/metrics/{grades/,parts.json,b1/,report.golden.md}`, `eval/tests/test_metrics_{graded,parts,report}.py` -- one fixture per AC (skill `python-testing-patterns`)
- [x] `tests/test_repo_layout.py`, `.gitattributes`, `eval/README.md`, `_bmad-output/implementation-artifacts/epic-4-context.md` -- register the new paths, document the CLI, fix the context line

**Acceptance Criteria** (`eval/tests`):
- Given an SM-1 fixture with 250 and with 400 AI Claims, then the rows and `claimed` match the fixture, and the strata show `ai_graded_claims` and `human_calibrated` separately.
- Given human and AI labels that disagree on a calibration Claim, then SM-1 uses the AI label.
- Given a keyfacts fixture where script and judge disagree on 3 facts, 1 of them also reviewed in a `human:*` file, then `keyfact_disagreements` = 3, `human_resolved` = 1, the `|judge` SM-8/SM-12 rows use the judge values, and the script rows are unchanged.
- Given (V5b,B_thr) with grades, then SM-1 has a paired bootstrap CI and no `not_graded` tag.
- Given the parts fixture (one exact match, one gold part split across two system Parts, one unmatched), then split, attribution, part-level SM-11 and `sm10_alignment` match the fixture.
- Given a stored run and a transport that fails on any request, when `report` runs, then 0 requests are sent and the output equals `report.golden.md` byte for byte, including `ragas: moved_to_thesis_phase` and `b1: not_available`.
- Given a 25-row B1 file, then the report has a B1 section with ids and dates, and no compare row names B1.

## Design Notes

- SM-1 `claimed` reuses 4.5's `sm1_claimable` (≈400 AI, ≥100 calibration, kappa ≥ 0.6) and adds only the Wilson ≤ 5% check, so the rule lives in one place.
- The overlap threshold of 0.3 is lower than the key-fact 0.6 threshold because Part texts are paraphrased questions. The human check of `sm10_alignment` covers misalignment.
- The report reads JSON outputs, not runs, so 4.6 can reuse it with `--out eval/runs/test-<date>/report.md`.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q eval/tests` -- expected: all pass; boundary test shows 0 forbidden imports
- `uv run --locked --project api pytest -q tests` -- expected: pass
- `PYTHONUTF8=1 python scripts/eval_v2/verify_freeze.py` (from `work/`) -- expected: exit 0

## Implementation Notes

- Correction to the 4.2a Design Note: FR-27 does not say "human decides" on key-fact disagreements. The PRD rule (`prd.md:465`, `addendum.md:280`) is that the AI judge decides and the human value is shown alongside (`human_resolved`). Epics AC `epics.md:3936` and the 4.5 judge scope (add the `keyfacts/<grader_id>.csv` file) need a planning sync by the owner; this story does not edit planning docs.
- File format for Story 4.5 (reader: `eval/grading/grades.py`): `key.csv` has `sample_id, claim_id, question_id, rung, runtime_verdict`; grade rows are classified by the `grader_id` column, key-fact files by a file name starting `ai_judge` or `human` (`:` is not legal in Windows names); `agreement-<date>.json` must carry boolean `sm1_claimable`.

## Spec Change Log

## Review Triage Log

Review iteration 1 (2026-11-17, code review: blind-hunter BH, edge-case-hunter EC, verification-gap VG). Route in brackets.

| # | Finding | Verdict | Evidence / route |
|---|---|---|---|
| 1 | EC/VG/BH: key-fact verdicts keyed only by `(question_id, fact_index)`; two samples (arms) sharing a question collide or cross-apply | medium | `grades.py` `_read_keyfacts` merges all samples; a 4.5 sample is per run (epics 4.5 AC "một run và một seed"), so the sample identifies the arm. [patch: key by sample, arm from the sample's key rung] |
| 2 | BH/EC: SM-1 picks graded Claims by rung only; a Dev sample feeds a Test run of the same rung | medium | `sm1_rows` uses `grades.claims("ai", data.arm)` with no run filter. [patch: keep only `(question_id, claim_id)` present in the run's records] |
| 3 | BH/EC/VG: paired SM-1 skips the parse-failure exclusion | medium | `paired_sm1` uses all graded questions; spec excludes parse-failure items from SM-1. [patch] |
| 4 | BH/EC: `bool(sm1_claimable)` turns `"false"` into claimed | medium | `graded.py` `bool((agreement or {}).get(...))`. [patch: `is True`] |
| 5 | EC (claim): SM-10 split counts `candidates==1` even when the greedy map left the part unmapped | medium | Two gold parts sharing one system Part both count as split-correct. [patch: also require a mapping] |
| 6 | VG: report rendering of SM-1/`claimed`, SM-10 rows and alignment, `|judge` rows untested | medium | Golden is built without grades or parts; grading test checks only Grading substrings. [patch: graded report test] |
| 7 | BH/EC: judge `fact_index` out of range silently ignored | medium | `keyfact_rows` `.get((qid, index))` only for in-range indexes; a judge typo changes nothing and raises nothing. [patch: `bad_keyfact_label`] |
| 8 | EC: judge rows emitted for an arm with no sampled questions, hiding `keyfact_judge: not_available` | low | `keyfact_rows` checks only that any AI keyfact exists. Direct fix with #1. [patch] |
| 9 | BH/EC: `grader_kind` accepts `humanoid`, `ai_judgeX` | low | Prefix match without `:`. Direct correction for grade rows. [patch] |
| 10 | BH: `--b1` default is None though the spec names `eval/b1/case-study.csv` | low | A file at the documented path is ignored. Direct default. [patch] |
| 11 | BH: report prints value as decimal and CI as % for recall/MRR; Python `True` in grading section | low | Visible in `report.golden.md`; direct formatting fix. [patch] |
| 12 | EC: `--out` parent dir not created | low | 4.6 uses `eval/runs/test-<date>/report.md` (new dir). Direct `mkdir`. [patch] |
| 13 | BH: re-runs of the same rung and tier still share graded Claims (claim ids are per-record, e.g. LLM-made) | medium (unverified scope) | Needs `run_id` in `key.csv`, a 4.5 format change. [defer] |
| 14 | BH: overlap coefficient lets a short system Part match any gold part | maybe-false→medium | Settle by human-checking `sm10_alignment` on a real Dev run. [defer] |
| 15 | BH: planning sync for the PRD key-fact rule not tracked | medium | Fix is an owner planning edit (`epics.md:3936`, 4.5 judge scope). [defer] |
| 16 | EC: `fact_scope` reorders facts so the judge index is wrong | false | `answer.py:103-105` passes `g["key_facts"]` unchanged. |
| 17 | EC: `part_not_found` gaps with null `part_id` undercount | false | `compose.py:103` always sets `part.part_id` on `part_not_found`. |
| 18 | EC: payload `arm` key overwrites rung | false | `metrics.json` holds only `rows`/`lists`. |
| 19 | EC: PyYAML missing breaks `run`/`compare` | false | PyYAML is an `api` dependency; eval runs under `--project api`. |
| 20 | BH/EC: malformed agreement/metrics JSON, models.yaml shape, missing key.csv give tracebacks | low, rejected | Inputs come from our own tools; loud failure acceptable (same as 4.2a #22). |
| 21 | BH/EC/VG: B1 boundary 20/30, duplicate ids, `../` path, ISO date, FR-30 text in summaries untested/unguarded | low, rejected | Operator-written file; screenshot escape already guarded. |
| 22 | BH: `0/1, upper bound ≈ 3/1` exceeds 100% | rejected | `format_proportion` is spec-pinned in 4.2a. |
| 23 | BH: `eval/` on `sys.path` can shadow root `tests` | low, rejected | Root and eval suites pass; no import of `tests` from metrics. |
| 24 | BH/EC: RAGAS id normalization; `--milestone` without model | low, rejected | Spec-literal guard. |
| 25 | BH: report does not check tier/corpus consistency across inputs; does not name agreement file | low, rejected | Provenance table shows each run's tier and corpus. |
| 26 | BH: `.gitattributes` b1 fixture rule without dir; no LF rule for real samples | low, rejected | Cosmetic. |
| 27 | BH: `keyfact_disagreements` list not rendered; `assert` under `-O` | low, rejected | List is in `metrics.json`; assert guards an internal call. |
