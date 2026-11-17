---
title: 'Story 4.2a: Scripted Metrics & Pre-registered Paired Comparisons'
type: 'feature'
created: '2026-11-16'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'f9f8796381ca85b6acb7350b4eafb149743a7202'
context: ['_bmad-output/implementation-artifacts/epic-4-context.md']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Story 4.1 stores one `record` per question, but nothing turns stored runs into thesis numbers. No metric has a CI, no comparison is paired, and nothing stops a pair from being added after the results are seen.

**Approach:**
- Add an offline package `eval/metrics/`. It is a package, not the single `eval/metrics.py` named in the epics; this is intentional.
- It computes every script-scorable FR-27 metric from stored records plus the frozen gold files, and runs pre-registered paired comparisons.
- It writes `eval/runs/<run_id>.metrics.json` and `eval/runs/<a>__<b>.compare.json`.
- The debug event keeps every stage the pipeline already has, so retrieval is reported per stage.
- Split 2026-11-16: graded metrics, RAGAS, B1 and the Markdown report are Story 4.2b. Dense and sparse legs are Story 4.3.

## Boundaries & Constraints

**Always — inputs, reuse, output:**
- Offline: 0 HTTP calls and 0 model calls.
- Input: a `completed` run, read through the 4.1 `Store` or from `eval/runs/<run_id>.json`, plus `work/questions/eval_v2/{dev,test}.json`. A run in any other state exits 1 `run_not_completed`.
- Output is byte-reproducible: sorted keys, LF, seed 0.
- Bootstrap fixture values are pinned under the Python version that `eval/tests` uses (3.12 per `api` lock). This is noted in the fixture.
- Imports: `retrieval_metrics`, `paired_bootstrap` and `mcnemar` come from `eval/tools/eval_retrieval.py`; a test asserts identity. `effective_status_at`, `norm_law_id` and `norm_article_id` come from `rag`. Nothing under `eval/` imports `rag.pipeline` or `rag.stages`.
- `metrics.json` is `{"rows": [...], "lists": {...}}`.
  - Every row has exactly `metric, arm, tier, stratum, numerator, denominator, value, ci_low, ci_high, descriptive`.
  - Flags are `|`-separated tags in `stratum`, for example `all|baseline` or `all|preregistered=false`.
  - `lists` holds the per-item exclusions: `retrieval_only`, `parse_failures` (by stage), `errors` (by `error.code`), `choice_missing`, `exception_fact_unmapped` and `stage_missing`.
  - `format_proportion(num, den)` renders `"k/N"`, or for zero events `"0/N, upper bound ≈ 3/N"`. It never renders `= 0`. It is used for every printed proportion.

**Always — debug event (`api/rag/pipeline.py`):**
- With `debug=true`, the single debug event carries these lists, in this order:
  - `retrieve`: the full list, as today.
  - `rerank`: the top 20, when rerank runs.
  - `context`: the top 20, when context runs. Score is the chunk's rerank (or retrieve) score.
- Ranks are 1-based per stage. There is no contract change and no `SCHEMA_VERSION` bump.
- `stop_after=rerank` and the gate-refusal path emit `retrieve` plus `rerank`.

**Always — retrieval metrics:**
- Metrics are hit@5 (Wilson CI), Recall@5 and MRR@5. Recall@5 and MRR@5 get a single-arm cluster-bootstrap percentile CI.
- They are computed per stage. The stage label is `fused` for debug stage `retrieve`, then `rerank` and `context`.
- The stage denominator is items with gold evidence that carry that stage. Unanswerable items and items lacking the stage are excluded, and the excluded items are listed. Each stage's n is reported. `dense` and `sparse` are always `stage_missing`.
- Per-`question_type` rows are descriptive.
- `retrieval_metrics` is always called with an explicit `stage`.

**Always — answer metrics:**
- Item exclusions:
  - Items with null `answer_status` (`stop_after` items) are excluded from every answer metric and listed `retrieval_only`.
  - Items with non-empty `parse_failures` or an `error` terminal are excluded from the 3×3 matrix, SM-2, SM-C1, SM-8, SM-11 and SM-12, and are listed.
- Gold answerability comes from `question_type`: `unanswerable` → unanswerable, `partial` → partial, anything else → answerable.
- The 3×3 matrix crosses gold answerability with `fully`/`partial`/`refused`, after the exclusions above:
  - SM-2 = unanswerable×refused over the unanswerable row.
  - Leakage = the other two cells of the unanswerable row.
  - SM-C1 = answerable×refused over the answerable row.
  - partial×refused is its own row.
- "Displayed Claims" means every `claim` event in the record, whatever its verdict or `kind`. V5b has already dropped flagged Claims; V5a (`observe_only`) shows the drafts.
- Key-fact matcher:
  - Normalization:
    - Apply NFC and casefold to both sides.
    - Numbers match `\d+(?:[.,]\d+)*`; strip leading zeros from the integer part only (`06` → `6`, `0,5` unchanged). Article numbers count as numbers.
    - Tokens are the unique `\w+` tokens that are not numbers. There is no stopword list and no number-word conversion.
  - A fact is covered when all of its numbers, and at least 60% of its tokens, appear in the concatenated text of the displayed Claims.
- SM-8: an item is correct when all of its item-level `key_facts` are covered.
  - Scope: answerable or partial gold items with non-empty `key_facts`.
  - Reported overall and per `answer_status` bucket; refused items count as incorrect in their bucket.
  - Descriptive.
- SM-12 = covered facts / facts, over item-level `key_facts` of answerable and partial gold items (unanswerable excluded).
  - `--v5a-run` passes the pairing checks below.
  - V5a and V5b are reported side by side on the same item intersection.
- SM-11 (decided at item level for 4.2a): an answerable non-partial gold item counts as a false gap when any `gap.kind == part_not_found`.
  - `claim_dropped` gaps are counted in a separate row.
  - Part-level SM-11 on partial items needs the SM-10 part mapping and moves to 4.2b.
- SM-C2 is the partial share of all answers with a status. SM-C3 is the NFC character count of the concatenated Claim text plus the Claim count (mean and median). Both are descriptive.
- TF/MC: `final.eval.choice` equals the gold `answer` after NFC and casefold. Gold true/false values are `đúng`/`sai`; multiple choice is a letter.
  - Records without `eval.choice` are `choice_missing`, excluded from the numerator and the denominator, and listed.
  - Until Story 4.4 every real record is `choice_missing`, so this is fixture-tested only.

**Always — Citation metrics:**
- Gold and record ids are normalized with `norm_law_id` and `norm_article_id`.
- Citation precision (script) = Citations whose `(law_id, article_id)` is in the item's gold set / Citations, over answerable and partial items. Unanswerable items are excluded.
- Citation recall = gold Articles cited / gold Articles.
- SM-6:
  - The unit is the Citation instance.
  - A Citation counts when `effective_status_at(date.fromisoformat(effective_date), expiry, date.fromisoformat(meta.question_date)) != in_force` and its `version_note` is null. A date `ValueError` is a hard error naming the question id.
  - The manifest `role` column is never read.
  - The version stratum is a descriptive row: Citations that hit `distractor_evidence`.
- SM-7 is computed over exception items with status `fully` or `partial`.
  - An item counts as omitted when no displayed Claim cites `exception_article` and none covers the item's exception key fact.
  - The exception key fact is the first casefolded fact that starts with `ngoại lệ`. Otherwise it is the first fact matching `điều\s+<article_id>(?!\d)`. Otherwise the item is listed `exception_fact_unmapped` and scored on citation only.
  - Rows are tagged `baseline`.

**Always — statistics and comparisons:**
- Wilson 95% (z = 1.96) is used for binary proportions.
- Bootstrap uses 10,000 resamples and seed 0, by question. Retrieval metrics resample by `cluster_id` (one per item). The cluster bootstrap and its percentile helper are new code in `stats.py`; a test proves they equal `paired_bootstrap` when every cluster is a singleton.
- McNemar reports `(a_only, b_only)` as its statistic, plus the exact p.
- Pre-registered pairs are a code constant: (V0,V3), (V3,V5a), (V5a,V5b), (V0,B0), (V3,B0), (V5a,B0), (V5b,B0), (V5b,B_thr), (V5b,B_prompt).
  - Arguments in either order are normalized to the registered order; diff = second − first.
- Two runs pair only when both are `completed` and have equal tier, `corpus_version`, `question_set_sha256`, `scope`, `sm2_override` and question ids. Otherwise exit 1 `runs_not_paired`.
- Each metric is compared on the intersection of items valid in both runs, and `n_dropped` is reported.
- On tier `test`, an unlisted pair exits 1 `pair_not_preregistered`. On other tiers it runs, tagged `preregistered=false`.
- Metric list per pair:
  - Ladder pairs: retrieval metrics (skipped when either arm is B0) and answer metrics.
  - (V5b,B_thr) and (V5b,B_prompt): exactly SM-1, SM-2, SM-C1, SM-11, SM-12. SM-1 has null numerator, denominator and value, tagged `not_graded`, until 4.2b.

**Never:**
- No edits to frozen eval files, `work/tools/`, `work/scripts/eval_v2/`, `manifest.csv`, planning docs, `api/rag/contracts.py` or `openapi.json`. No migration.
- None of the following in this story:
  - grade files, SM-1 values, SM-10, part-level SM-11, `human_resolved`, RAGAS, B1, Markdown report (all Story 4.2b);
  - dense/sparse legs (Story 4.3);
  - AI-judge or sampling code (Story 4.5);
  - the Eval Mode request path (Story 4.4).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Completed Dev run | run id | `metrics.json`; 0 HTTP | N/A |
| Run `running`/`failed` | run id | nothing written | exit 1 `run_not_completed` |
| Unlisted pair on Test | (V3,V5b) | nothing written | exit 1 `pair_not_preregistered` |
| Unlisted pair on Dev | (V3,V5b) | rows tagged `preregistered=false` | N/A |
| Different corpus/question set/scope/override | two runs | nothing written | exit 1 `runs_not_paired` |
| Mixed run (civil_family LLM + retrieve-only rest) | one Dev run | answer metrics on LLM items only; others in `retrieval_only` | N/A |
| Parse failure / error terminal | `{"ground":1}` / `error.code` | excluded from answer metrics, listed | N/A |
| Gate-refused item | no `context` list | excluded from the `context` stage n | N/A |
| No out-of-force Citation | N Citations | `"0/N, upper bound ≈ 3/N"` | N/A |
| Bad date in a Citation | expiry < effective | nothing written | exit 1 naming question id |

</frozen-after-approval>

## Code Map

- `eval/tools/eval_retrieval.py`:
  - `retrieval_metrics` (L296; k truncates, so MRR is MRR@5; a missing qid scores 0, so pass only items carrying the stage).
  - `paired_bootstrap` (L315; diff CI only), `mcnemar` (L335), `filter_run_stage` (L219; raises on mixed stages without `stage`), `load_qrels(mode="article")`.
- `eval/runner/store.py` (`Store.get_run`/`results`, `render_artifact`). `eval/runner/record.py`: record shape, ISO-string dates, and `parse_failures={}` when there is no `final`. `eval/runner/plan.py:62-69`: mixed `stop_after` within one run.
- `api/rag/effective.py:33`: `effective_status_at(effective_date, expiry_date, d)` takes `date` objects and raises when expiry < effective.
- `api/rag/pipeline.py`:
  - `:300-316` `_debug_chunks`; `:920` and `:941` overwrite each other, change them to accumulate.
  - Gate-refusal path `:946-956`; context selection `:962-977`; `retrieved` event `:979`.
  - `retrieve_top_k=100` (`api/config/rungs.yaml:24`).
- Tests pinned to today's single-stage debug, to update:
  - `api/tests/test_pipeline.py:760`, `:1841` (`stop_after=rerank`), `:1907-1909` (full V3 run, reranked list only).
  - Re-check `api/tests/test_stream_contract.py:1084-1098` and `:1458`.
  - Unaffected: 4.1 goldens `eval/fixtures/runner/record-*.json` and `eval/tests/fixtures/*.sse` are hand-written single-stage fixtures; `week4_checkpoint` filters by stage.
- Gold facts (verified 2026-11-16):
  - Dev: true_false 93, multiple_choice 71, unanswerable 43; 213 items with non-empty `key_facts` (596 facts); 25 partial; 19 exception (`ngoại lệ` fact in 17); 20 with `distractor_evidence`.
  - Test: 442 items with key facts (1,107 facts); 27 exception (21 with a `ngoại lệ` fact).
  - Each item has one `cluster_id`; the largest cluster has 18 items in Dev and 42 in Test, so cluster CIs are wide.
- Tests and repo: `eval/tests/` (`eval/pytest.ini` pythonpath includes `../api`), `test_boundary.py`, `tests/test_repo_layout.py`, `.gitattributes` (add `eval/fixtures/metrics/*.json text eol=lf`).

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/pipeline.py` -- accumulate per-stage debug lists (retrieve full; rerank and context top 20)
- [x] `api/tests/test_pipeline.py`, `api/tests/test_stream_contract.py` -- update the pinned tests; add gate-refusal and `stop_after=rerank` cases
- [x] `eval/metrics/load.py` -- load run plus gold; status check; exclusion lists
- [x] `eval/metrics/stats.py` -- `wilson`, `format_proportion`, cluster bootstrap with percentile helper; re-export reused functions
- [x] `eval/metrics/retrieval.py` -- per-stage and per-type hit@5, Recall@5 and MRR@5
- [x] `eval/metrics/answer.py` -- 3×3, SM-2, leakage, SM-C1, TF/MC, key-fact matcher, SM-8, SM-11 (item level), SM-12, SM-C2, SM-C3
- [x] `eval/metrics/citations.py` -- precision, recall, SM-6, version stratum, SM-7
- [x] `eval/metrics/compare.py` -- pair constant, pairing checks, intersection, per-pair metric list
- [x] `eval/metrics/__main__.py` -- CLI `run <run_id> [--v5a-run ID]`, `compare <a> <b>`; exit codes; JSON writers
- [x] `eval/fixtures/metrics/*.json`, `eval/tests/test_metrics_*.py` -- one fixture per AC (skill `python-testing-patterns`)
- [x] `tests/test_repo_layout.py`, `.gitattributes`, `eval/README.md` -- register paths, document the CLI

**Acceptance Criteria** (`eval/tests` unless marked [A] = `api/tests`):
- Given `eval.metrics`, when imported, then its `retrieval_metrics` is the `eval_retrieval` object.
- Given one chunk holding two gold Articles, then Recall@5 counts each once and equals `merged-article.json`. Given an unanswerable item, then it is in neither numerator nor denominator.
- Given a V3 run with `debug=true`, then the debug event holds `retrieve`, then `rerank` (≤ 20), then `context` (≤ 20), with 1-based ranks per stage [A]. Given a gate refusal or `stop_after=rerank`, then only `retrieve` and `rerank` are present [A].
- Given records with stages, then the report has hit@5, Recall@5 and MRR@5 per stage with that stage's n, and `stage_missing` for `dense` and `sparse`.
- Given 11/400, then the Wilson 95% upper bound rounds to 4.9%.
- Bootstrap and McNemar:
  - Given two arms, when the bootstrap runs twice with seed 0, then both CIs equal the pinned values.
  - Given a retrieval pair, then resampling is by cluster and equals the cluster fixture.
  - Given singleton clusters, then the cluster bootstrap equals `paired_bootstrap`.
  - Given a paired hit@5 table, then McNemar equals the fixture.
- Given the 3×3 fixture with one parse-failure item and one retrieve-only item, then the 9 cells, SM-2, leakage and SM-C1 equal the fixture, both items are listed and not counted, and partial×refused is its own row.
- Given TF/MC records, one without `eval.choice`, then numerator and denominator equal the fixture and the missing one is listed.
- Given key facts `"06 tháng"`, `"0,5 tháng lương"` and `"Điều 46"` against Claims, then coverage equals the fixture.
- Citations:
  - Given a Citation outside the gold set, then it lowers precision.
  - Given a Citation to an expired Document whose manifest `role` is `core`, then SM-6 counts it.
  - Given zero out-of-force Citations, then the text is `"0/N, upper bound ≈ 3/N"`.
- Given the SM-7 fixture (a `ngoại lệ` fact, a `Điều 37` fact that must not match `Điều 3`, and an unmapped item), then the omissions and the list equal the fixture.
- Given an answerable item with `part_not_found`, then SM-11 counts it and `claim_dropped` is a separate row. Given V5a and V5b runs, then SM-12 shows both values on the same items.
- Comparisons:
  - Given the comparison plan, then it equals the 9 pairs.
  - Given `compare V3 V0`, then it is normalized to (V0,V3).
  - Given (V5b,B_thr), then exactly SM-1 (`not_graded`), SM-2, SM-C1, SM-11 and SM-12 are reported.
  - Given runs with different `sm2_override`, then exit 1 `runs_not_paired`.
- Given a stored run and a transport that fails on any request, when `metrics run` executes, then it succeeds and `metrics.json` equals the golden file byte for byte, with exactly the 10 keys per row.

## Implementation Notes

## Spec Change Log

## Review Triage Log

Review iteration 0 (2026-11-16, spec review before approval): one adversarial reviewer, 20 findings. All were accepted and folded into the spec:
- Item-level SM-11.
- `rows`/`lists` encoding and `format_proportion`.
- `retrieval_only` exclusion and the per-stage n.
- Intersection pairing that also checks `scope` and `sm2_override`.
- Cluster-bootstrap CI for Recall and MRR, and the MRR@5 name.
- `choice_missing` treated as fixture-only.
- Pinned matcher regexes.
- Definitions of "displayed" and of the SM-8, SM-12 and SM-C3 formulas.
- Citation precision and recall units.
- Corrected exception counts (Test 21/27) and the regex.
- Errors listed by code.
- Date parsing.
- The full list of affected tests.
- Debug list caps (retrieve full; rerank and context top 20).
- McNemar statistic, package name and cluster facts.

Review iteration 1 (2026-11-17, code review: blind-hunter BH, edge-case-hunter EC, verification-gap VG). Route in brackets.

| # | Finding | Verdict | Evidence / route |
|---|---|---|---|
| 1 | EC/BH: compare hit@5 CI uses per-item `paired_bootstrap`, not cluster resampling | medium | Spec: "Retrieval metrics resample by `cluster_id`"; `compare.py` kind `binary` for hit@5. [patch] |
| 2 | VG: no test asserts `retrieve`→`context` debug order on a no-rerank rung or `stop_after=context` | medium | Gap filed pre-verified; moving the append would pass every test. [patch] |
| 3 | VG: cap test checks counts/ranks only, not which 20 chunks are kept | medium | Gap filed pre-verified; `[-20:]` slice passes. [patch] |
| 4 | EC/VG: `--v5a-run` never checks arms are V5a/V5b | low | `build_metrics` calls only `check_paired`; wrong rung silently labelled. Direct guard. [patch] |
| 5 | BH: TF/MC loop duplicates `choice_outcome` | low | Two copies in `answer.py` can drift; direct reuse. [patch] |
| 6 | VG: compare `numerator`=discordant count undocumented | low | README silent on compare row semantics. [patch] |
| 7 | BH: no multiplicity / primary-metric designation across 9 pairs × many metrics | medium (unverified scope) | Not caused by this diff; pre-registration of a primary metric per pair is a planning decision. [defer] |
| 8 | BH/EC: matcher treats `10.000` vs `10000` (thousand separators) as different numbers | maybe-false→medium | Regex is spec-pinned; real impact needs a scan of gold facts vs Claims for separator mismatches. [defer] |
| 9 | BH/EC: context debug list misses expanded chunks / wrong order | false | `select_context` (`pipeline.py:965-977`) iterates `hydrated_hits` and selects a subset in order; no expansion. |
| 10 | BH: `debug_chunks +=` aliases a cached list | false | `pipeline.py:923` rebinds to a fresh list from `_debug_chunks`. |
| 11 | EC: `debug_chunks` NameError when debug off | false | Always assigned at `:923`. |
| 12 | BH: debug payload contract / web types not updated | false | Same `DebugChunk` fields; web ignores debug (`web/lib/citizen/use-ask.ts:227`); spec forbids contract change. |
| 13 | EC/BH: unknown `answer_status` KeyError in matrix | false | `AnswerStatus` enum has exactly fully/partial/refused (`contracts.py:134`). |
| 14 | EC: null `effective_date` aborts SM-6 | false | `Citation.effective_date: date` is required (`contracts.py:422`). |
| 15 | EC: empty-string `version_note` | low, rejected | Never produced in practice; spec says null. |
| 16 | EC: empty/punctuation key fact vacuously covered | false | 0 such facts in dev+test gold (scanned). |
| 17 | BH/EC: SM-7 regex mishandles lettered article ids; first `ngoại lệ` fact chosen | rejected | Behaviour is spec-pinned (`(?!\d)`, first fact); fix would edit the spec. |
| 18 | EC: SM-7 includes parse-failure items; unmapped scored on citation only | false | Matches spec exclusion list and "scored on citation only". |
| 19 | BH: citation metrics include parse-failure items | false | Spec excludes parse failures only from matrix, SM-2, SM-C1, SM-8, SM-11, SM-12. |
| 20 | EC: errored items with debug chunks enter stage n | false | Spec: stage n = items with gold evidence that carry the stage. |
| 21 | EC/VG: `filter_run_stage` ValueError / missing `rank` key | false | Every `DebugChunk` carries `stage` and `rank`. |
| 22 | BH/EC: CLI catches only `MetricsError`; malformed artifact/gold tracebacks | low, rejected | Artifacts come from the 4.1 runner; loud failure is acceptable. |
| 23 | BH: matcher ignores negation; 0.6 uncalibrated | rejected | Spec-pinned matcher; script/judge disagreements are human-resolved in 4.2b. |
| 24 | BH: `sys.path` mutation in `metrics/__init__` | low, rejected | Same paths as `eval/pytest.ini`; no named shadowing module. |
| 25 | BH: unregistered rows keep `descriptive=False` | rejected | Spec mandates the `preregistered=false` tag; only possible on non-test tiers. |
| 26 | BH: `stage_missing` mixes `"all"` and id lists | low, rejected | Cosmetic; consumer is 4.2b. |
| 27 | BH/EC: `check_paired` ignores git SHA/config; self-pair allowed | rejected | Spec defines the pairing fields; self-pair on Dev is tagged unregistered. |
| 28 | BH: path traversal via run id; non-atomic write | low, rejected | Local operator CLI. |
| 29 | EC: `00,5`, `3a` number edge cases | low, rejected | Not present in gold; spec-pinned regex. |
| 30 | EC: `load_gold` on wrong dir gives misleading `gold_missing` | low, rejected | Still exits 1 with a code. |
| 31 | EC: `format_proportion` not used in outputs | low, rejected | No proportion is printed in 4.2a; the 4.2b report renders text. |
| 32 | VG: `store=` branch of `load_run_data` untested | low, rejected | Spec allows Store or file; CLI uses file. |
| 33 | BH: magic `8` in rerank-stop test | low, rejected | Fixture-derived constant. |

## Design Notes

- The epic-4 context line "AI judge wins script disagreements" contradicts FR-27 and the epics AC, where the human decides. Story 4.2b follows FR-27 and corrects that context line.
- Debug caps: `retrieve` stays full because existing tools read it at depth. `rerank` and `context` are capped at 20, so a V3 record grows by at most about 40 chunks instead of roughly doubling. This matters for the 500 MB Supabase limit (NFR-4).
- Story order: 4.2b needs the 4.5 grade files, so it runs after 4.5 and before 4.6.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q eval/tests` -- expected: all pass; boundary test 0 forbidden imports
- `uv run --locked --project api pytest -q api/tests tests` -- expected: pass
- `PYTHONUTF8=1 python scripts/eval_v2/verify_freeze.py` (from `work/`) -- expected: exit 0
