---
title: 'Story 4.5: Blind grading tool and agreement'
type: 'feature'
created: '2026-11-22'
status: 'done'
baseline_commit: '453a1ec83298427b12b5b99eba8f8145efff96e3'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-4-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** SM-1 (error rate of shown Claims on V6) is `not_graded`: there is no tool to draw a blind, seeded grading sample from the `V6_shadow` Dev run, no AI-judge workflow, and no human–AI / human–checker agreement report, so `sm1_claimable` can never become true (FR-28, D9).

**Approach:** Add `eval/grading/sample.py` (seeded, Answer-Status-stratified ~400-Claim sample + 100-Claim calibration subset, blind/key files), a judge workflow (`rubric.md` + `judge.py prepare|ingest`, judged by clean-context Claude Code subagents), and `eval/grading/agreement.py` (kappa with n and CI, false-pass/false-fail, `sm1_claimable`). Then draw the real sample from `dev-V6_shadow-20261121T180906Z-d6184a22` and run the judge on it.

## Boundaries & Constraints

**Always:** Blind file columns exactly `sample_id, claim_id, question_id, part_id, claim_text, citation_chunk_ids, cited_article_text, grader_id, claim_label, citation_label, note`; no `rung`, runtime verdict, status or other grader's labels in any blind/calibration byte. `cited_article_text` = full source Article text (NFC) via `eval/tools/fixture_index.py`, never retrieved chunk text. Key file is separate and joined only by `agreement.py`/metrics. AI labels are the only SM-1 labels; human labels never replace them, no "resolved" file; `human_graded_claims` and `ai_graded_claims` are never summed. Agreement numbers (percent, kappa, n, CI) are written before any disagreement list. Parse-failure items never enter the blind file and are listed in `key`-side `excluded.json`. Judge family must differ from generator (`deepseek`) and checker (`google`) families in `api/config/models.yaml`. Dev split only.

**Never:** No Test-split data. No edits to frozen `work/questions/eval_v2/*`, planning docs, `work/corpus/manifest.csv`. No change to `grades.py` column/enum contracts. No Anthropic API calls from code (judge = Claude Code subagent). No keyfact judge (`keyfacts/<grader_id>.csv` stays deferred, needs planning sync). Never put the owner's labels in front of a judge subagent or AI labels in the owner's file.

**Decisions (agent, record-only):**
- Sample `claim_id` = `<question_id>:<record claim_id>` (record ids `c1…` repeat across items). `key.csv` adds `run_id`, `record_claim_id`, `answer_status`, `runtime_verdict` (shadow verdict); `graded.py` matches on the composite id and on `run_id` when present (closes deferred-work L382).
- Strata sized proportionally to displayed Claims per status (keeps unweighted SM-1 unbiased); calibration subset drawn proportionally from the sample with the same seed. Blind rows shuffled with the seed; `sample_id` = `S0001…` in shuffled order.
- Primary kappa is binary (wrong = `unsupported|contradicted`, matching `UNSUPPORTED`/SM-1); 4-class kappa reported alongside. False-pass = AI not-wrong while human wrong; false-fail = the reverse. CI = seeded percentile bootstrap resampled by question.
- `sm1_claimable = ai_graded_claims ≥ 400 ∧ calibration_n ≥ 100 ∧ judge_calibrated`; threshold κ ≥ 0.6 (D9) written into the report.
- Grade file names replace `:` with `__` (`grades/ai_judge__<model>.csv`; Windows); `grader_id` column stays `ai_judge:<model>` / `human:vuong`.

**Decisions (owner, 2026-11-22):**
- Q1 Refused stratum: V6 refused answers display no Claims, so strata are `fully`/`partial` only; refused items are listed with their count (`refused_items`, 0 Claims) in `manifest.json` and the report; the "three statuses" fixture asserts refused items are listed, not sampled. Refusal quality stays with SM-2.
- Q2 Human–checker: `checker_human: not_available` when the week-2 150-Claim file is absent, AND compute human–checker agreement on the owner's calibration Claims from `key.csv` shadow verdicts, labelled `checker_human_source: calibration_sample` (catch rate on human-wrong Claims, false-flag rate on human-correct Claims, kappa, n, CI) for the D9 checker rules.
- Q3 Scope: tools + tests + real sample from the V6_shadow Dev run + AI judge on the whole sample via clean-context Claude Code subagents, judge model `claude-opus-5-5` (`grader_id = ai_judge:claude-opus-5-5`, family `anthropic`). Story ends `in-review`; owner then blind-grades the calibration file and runs `agreement.py`.
- Spec size ~2,700 tokens: keep as one spec.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Reproducible | same run + seed, drawn twice | identical `claim_id` list; SHA-256 of `\n`-joined list equals fixture | N/A |
| Small run | < 400 displayed Claims | sample = all; report `sm1_claimable=false` | N/A |
| Calibration | sample 400 | subset of sample, exactly 100 (min 50, `--calibration-n`), hash fixture | `--calibration-n < 50` → exit 1 |
| Article text | chunk text ≠ Article text (fixture) | blind holds NFC Article text; multiple citations joined with a labelled separator | unresolvable Article → exit 1 naming `claim_id` |
| Bad grade | label outside enum / duplicate `claim_id` | exit 1, stderr names `claim_id` / prints `duplicate_claim_id` (existing reader) | N/A |
| Judge family clash | judge family == generator or checker family | `judge.py ingest` exit 1 `judge_family_conflict` | N/A |
| No judge | no `ai_judge` grade file | `ai_judge: not_available`, `sm1_claimable=false`, human labels not substituted | N/A |
| No 150-Claim file | `--checker-human-file` absent/missing | `checker_human: not_available` | N/A |

</frozen-after-approval>

## Code Map

- `eval/grading/grades.py:26-40` -- `CLAIM_LABELS`, `CITATION_LABELS`, `UNSUPPORTED`, `KEY_COLUMNS`, `GRADE_COLUMNS`, `grader_kind`, `load_grades`; reuse, do not change contracts. Errors are `MetricsError(code, detail)` (`eval/metrics/load.py:17`), CLI prints `error: <code>: <detail>`, exit 1 (`metrics/__main__.py:184`) — follow the same pattern.
- `eval/metrics/load.py:96` `load_run_data` + `exclusion_lists` -- load the run (`eval/runs/<run_id>.json`, `{"run":…, "results":[…]}`, ~84 MB) and parse-failure lists. Claims: `record.claims[]` with `claim_id, part_id, kind, text, verdict, citations[{law_id, article_id, chunk_id, …}]`; status on the record. Real run: 743 displayed Claims (fully 648, partial 95), refused 47 items, 0 parse failures.
- `eval/runs/dev-V6_shadow-20261121T180906Z-d6184a22.shadow-verdicts.json` -- `items[{question_id, request_id, shadow_verdicts: null|[{claim_id, verdict, support_ids}]}]`; join on `(question_id, claim_id)`; skip verdicts of non-displayed Claims.
- `eval/tools/fixture_index.py:74,167` `FixtureSearchIndex.from_work()` / `_article_text` -- Article text by `(law_id, article_id)` from manifest + `work/data/article_index` + `fulltext_cache`; apply `unicodedata.normalize("NFC")`. `work/data/` is gitignored: tests use tmp-path fixtures as in `eval/tests/test_fixture_index.py:33-37`.
- `eval/metrics/graded.py:23-33` `_run_claims` / `_own_claims` -- switch to composite id (+ `run_id` filter when key carries it); update `eval/tests/test_metrics_graded.py` fixtures (`:44,:53-65`) and `eval/fixtures/metrics/grades/sample-1/`.
- `eval/metrics/stats.py` -- `wilson`, `percentile_ci`, `cluster_bootstrap`; no kappa (add in `agreement.py`).
- `eval/metrics/report.py:19,28-32` -- `MODELS_YAML` + `yaml.safe_load` pattern for family check; `report.py:116-122` prints agreement scalars; `graded.py:48` reads only `sm1_claimable`.
- `eval/tests/test_boundary.py:9` -- no `api.rag.pipeline/stages` imports. `eval/pytest.ini` paths `. ../api tools`.
- `eval/README.md:285-311` -- grading contract section; extend.

## Tasks & Acceptance

**Execution:**
- [x] `eval/grading/sample.py` -- CLI `draw <run_id> --seed N [--n 400] [--calibration-n 100] [--verdicts F]` → `samples/<sample_id>/{blind.csv, calibration.csv, key.csv, excluded.json, manifest.json}` (manifest: run_id, seed, n, sha256 of sample and calibration lists, strata counts, refused_items) -- core sampler.
- [x] `eval/grading/rubric.md` + `eval/grading/judge.py` -- `prepare <sample_id> [--batch-size 25]` writes blind-only batches; `ingest <sample_id> --model <id>` merges subagent outputs into `grades/ai_judge__<model>.csv` with `model_id`, `rubric_hash` (sha256 of LF rubric bytes) per row, validates via `load_grades`, checks judge family.
- [x] `eval/grading/agreement.py` -- CLI `run <sample_id> [--checker-human-file F]` → `eval/runs/agreement-<date>.json` (counts, kappas, CIs, false-pass/false-fail, threshold, `judge_calibrated`, `sm1_claimable`, `ai_judge`/`checker_human` availability), then `disagreements.csv` in the sample dir.
- [x] `eval/metrics/graded.py` + its tests/fixtures -- composite id and run_id matching.
- [x] `eval/tests/test_grading_sample.py`, `test_grading_judge.py`, `test_grading_agreement.py` -- every matrix row and AC, byte-level blind assertions, kappa against a hand-computed fixture (invoke skill `python-testing-patterns`).
- [x] `eval/README.md` -- sample/judge/agreement commands and the owner grading procedure.
- [x] Real run (per Q3) -- draw seed-fixed sample from the V6_shadow run, judge batches via clean-context subagents (prompt = rubric + one batch file only), ingest, commit code then artifacts on `develop`.

**Acceptance Criteria:**
- Given a finished sample, when files are listed, then `blind.csv`, `key.csv`, `grades/<grader_file>.csv` exist and `agreement.py` writes `eval/runs/agreement-<date>.json`.
- Given AI and human grade files, when `python -m metrics run <run_id> --grades-dir eval/grading/samples` runs, then SM-1 counts only AI rows and `human_calibrated` equals the human calibration count.
- Given ~250 AI-graded Claims, when agreement runs, then `ai_graded_claims≈250` and `sm1_claimable=false`; given ≥400 AI, ≥100 calibration and κ ≥ 0.6, then `sm1_claimable=true`.

## Implementation Notes

- Commits on `develop` (not pushed): `4342735` (code, tests, README), `fae80e4` (real sample artifacts + refreshed V6_shadow metrics).
- Real sample `V6_shadow-seed20261122` from `dev-V6_shadow-20261121T180906Z-d6184a22`, seed 20261122: 400 Claims (fully 349 / partial 51), calibration 100 (87 / 13), 47 refused items listed with 0 Claims; drawing twice gives identical hashes (`sample_sha256 57a37b4e…`, `calibration_sha256 3421ffb6…`).
- Judge: 16 clean-context subagents, 25 Claims per batch, batches written outside the repo so judges could not see `key.csv`. Agent tool alias `opus` was used; recorded as `ai_judge:claude-opus-5-5` per Q3 (alias-to-id not independently verifiable from inside the tool). Labels: supported 370, partially_supported 21, unsupported 8, contradicted 1 → SM-1 9/400 = 2.25% (Wilson 1.2–4.2%), not claimable until calibration. Raw per-batch judge outputs were not committed (merged grade file is the record).
- `agreement-2026-11-22.json`: `ai_judge: available`, `human_graded_claims=0`, `sm1_claimable=false`. Owner next: grade `calibration.csv` → `grades/human__vuong.csv`, rerun `agreement.py` (overwrites the dated file).
- An existing `--checker-human-file` exits 1 `checker_human_file_unsupported` (format unspecified); absent → `checker_human: not_available`.
- Verification (orchestrator): `uv run --locked --project api pytest -q eval/tests` 601 passed; root `tests` 111 passed, 1 skipped (`test_check_fonts.py`/`test_run_pending_ingest.py` fail to collect locally only because `fontTools`/`psycopg` are missing from the local env; untouched by this story).
- Review pass 1 patches: `a730ab7` (`sample_exists`, `verdicts_not_found`, README, test hygiene); `eval/tests` 603 passed after patches.

## Spec Change Log

## Review Triage Log

Pass 1 (2026-11-22; blind-hunter BH, edge-case-hunter ECH, verification-gap VG):

| # | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|
| 1 | BH/ECH: `draw` overwrites an existing sample dir (blind/key/manifest) under graded files | medium | `sample.py` `mkdir(exist_ok=True)` + unconditional writes; same arm+seed re-draw replaces what `grades/` was graded against | patch (refuse `sample_exists`) |
| 2 | ECH: explicit `--verdicts` path that does not exist silently yields empty `runtime_verdict` | low | `load_verdicts` returns `{}` when not a file; checker agreement then vanishes; direct guard | patch (`verdicts_not_found`) |
| 3 | BH: README usage omits `--family`; binary mapping (`partially_supported` = not wrong) undocumented | low | README block vs `judge.py` argparse; mapping is a spec decision but not in README | patch |
| 4 | BH: test hygiene: no-op `KEY_COLUMNS as _UNUSED` import, `__import__("collections")`, vacuous conditional assert in family test | low | direct deletions/corrections in `test_grading_agreement.py`, `test_grading_judge.py` | patch |
| 5 | BH: `question_id`/composite `claim_id` in blind files can hint item family (`-un-`) | low | columns mandated by frozen AC; real sample: 17 `un` Claims, all judged not-wrong (no bias toward unsupported) | reject |
| 6 | BH: `sm1_claimable` gates on kappa point estimate, not CI low | false | owner/D9 threshold is κ ≥ 0.6 on the estimate; spec decision; CI is reported alongside | reject |
| 7 | BH/ECH: legacy non-composite grade files silently match nothing in `graded.py` | false | no such files exist: only `sample-1` fixture (migrated) and the new sample | reject |
| 8 | BH/ECH: key rows without `run_id` count for any run | low | new tool always writes `run_id`; only the migrated fixture lacks it; guard adds a branch | reject |
| 9 | BH/ECH: unknown answer_status raises KeyError in `draw_ids` | false | Answer Status is fully/partial/refused (D4, `api/rag/status.py`); None and refused filtered first | reject |
| 10 | BH: judge isolation by convention; default `judge/` dir sits beside `key.csv` | low | real run used an out-of-repo dir; README tells operators to; changing default = new behaviour | reject |
| 11 | BH: rubric gaps (multi-Article citation_label, in-force, examples) | low | changing the rubric changes `rubric_hash` and invalidates the completed 400-Claim judge run; in-force is enforced upstream by compose | reject |
| 12 | BH/ECH/VG: `agreement-<date>.json` collides same-day; placeholder report committed | low | filename fixed by frozen AC; placeholder correctly says `sm1_claimable=false`, `calibration_n=0`; owner rerun overwrites by design | reject |
| 13 | BH: `MIN_CALIBRATION` means 50 (sample floor) vs 100 (claimable) | low | naming only, both per spec | reject |
| 14 | ECH: `article_lookup` keeps last chunk if an Article spans several chunks | false | `FixtureSearchIndex.from_work` builds one entry per Article (`fixture_index.py:74-110`) | reject |
| 15 | ECH: `--n`/`--batch-size` ≤ 0 tracebacks | low | operator typo only; guard adds branches | reject |
| 16 | ECH: failed `ingest` unlinks a previously valid grade file; `load_grades` scans all samples | low | rerun-after-failure only; temp-file swap is more than a direct fix | reject |
| 17 | ECH: `--family` override bypasses the family guard; label case not normalised | low | explicit operator flag by design; enum is lowercase per rubric | reject |
| 18 | ECH: `pe == 1` returns None kappa without reason | low | needs all 100 calibration labels identical in both raters; unlikely | reject |
| 19 | ECH: claimable does not check AI covers blind / paired ⊆ calibration | low | `ingest` refuses incomplete coverage (`judge_output_incomplete`); owner grades calibration file only | reject |
| 20 | ECH: `runs_dir` missing; unknown runtime verdict values | false | `eval/runs/` is tracked; shadow verdicts are only grounded/unsupported (export) | reject |
| 21 | VG: CLI success paths of `draw`/`ingest` untested | low | same logic covered via Python API with injected args; real run exercised the CLI | reject |

## Verification

**Commands:**
- `uv run --locked --project api pytest -q eval/tests` -- expected: all pass (incl. boundary test).
- `PYTHONUTF8=1 python eval/grading/sample.py draw dev-V6_shadow-20261121T180906Z-d6184a22 --seed <S>` twice -- expected: identical manifest hashes.
