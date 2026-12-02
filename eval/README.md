# eval/

Evaluation harness for the Vietnamese legal RAG system. `tools/` holds the
promoted copies of `work/tools/` (never duplicates) and `runner/` calls
`POST /v1/ask` only, never the pipeline.

| Path | Holds |
| --- | --- |
| `runner/` | Tier runner against the product endpoint (`runner.py run` / `replay`, Story 4.1) |
| `tools/eval_retrieval.py` | Promoted scorer; `retrieval_metrics(run, gold, k=5)` scores article mode, pdf mode is diagnostic only |
| `tools/fixture_index.py` | In-memory BM25 fixture over `work/data/fulltext_cache` + `work/data/article_index` for Dev trials |
| `tools/` (later) | `build_split.py`, `verify_split.py` |
| `grading/` | Grading sample and agreement tooling |
| `runs/` | Run records and results; `model-selection-<date>.{md,json}` holds the pinned model selection |
| `questions/` | Question sets and split manifests |

Tests run with `uv run --locked --project api pytest -q eval/tests`. The
Story 3.1 selection record is `eval/runs/model-selection-2026-11-06.md`; pin
`api/config/models.yaml` from it with `python scripts/bakeoff.py --pin`.

## Week-4 checkpoint runbook (Story 3.3c)

`tools/week4_checkpoint.py` scores V0 only through `POST /v1/ask`
(`debug=true`, `stage_cache=false`) and reuses `eval_retrieval.py`; page mode is
`"pdf (diagnostic)"` and is never Recall@k. `fixtures/` holds the checked-in
Dev id lists; `runs/` receives the four JSON artifacts plus the markdown report.

**Preconditions (owner-approved):** the cloud project has migrations applied and
the 49-document seed done; `.env` has `DATABASE_URL`, `QDRANT_URL`,
`QDRANT_API_KEY` and `EVAL_KEY`; a Supabase user JWT is available (the route
requires a user; pass `--jwt` or set `EVAL_JWT`); the local backend runs with
`APP_ENV=prod` and reads `live__fixed__word`. The owner pauses the runbook before
(1) migrations + seed, (2) the paid runs, (3) the collection drop. The scripts
read `os.environ` and never source `.env`: export the values in the shell first
(`set -a; source .env; set +a`) and export `EVAL_JWT` by hand because
`.env.example` does not include it. The backend process also needs
`APP_ENV=prod`, `SUPABASE_URL` and the model provider keys it reads
(`OPENAI_API_KEY`, `DEEPSEEK_API_KEY`, `DEEPINFRA_API_KEY`; see
`api/config/models.yaml`).

Run from the repository root with `PYTHONUTF8=1`. Choose one date and reuse it
everywhere: `export DATE=$(date +%F)`; every artifact and the report carry that
suffix. Each HTTP step defaults to `--base-url http://127.0.0.1:8000` and
`--collection live__fixed__word`; `--jwt`/`--eval-key` override
`EVAL_JWT`/`EVAL_KEY`. **Stop the runbook at the first non-zero exit code** and
fix that step before continuing.

| # | Step | Command | Expected exit |
|---:|---|---|---:|
| 0 | Start backend | `cd api && uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000` (own shell; leave running), then `curl -fsS http://127.0.0.1:8000/healthz` | 0 (`{"status":"ok"}`) |
| 1 | Rebuild fixed | `uv run --locked --project api python scripts/rebuild_index.py --version live --layout fixed --tokenizer word` | 0 (1 diff, 2 precondition, 4 unavailable, 5 fingerprint) |
| 2 | Write fixtures | `uv run --locked --project api python eval/tools/week4_checkpoint.py make-fixtures` | 0 (no network) |
| 3 | Dev-527 gate | `uv run --locked --project api python eval/tools/week4_checkpoint.py gate --jwt "$EVAL_JWT" --date "$DATE"` | 0 |
| 4 | No-diacritics slice | `uv run --locked --project api python eval/tools/week4_checkpoint.py nodiacritics --jwt "$EVAL_JWT" --date "$DATE"` | 0 |
| 5 | Dev-20 end to end | `uv run --locked --project api python eval/tools/week4_checkpoint.py dev20 --jwt "$EVAL_JWT" --date "$DATE"` | 0 |
| 6 | Latency | `uv run --locked --project api python eval/tools/week4_checkpoint.py latency --jwt "$EVAL_JWT" --date "$DATE"` | 0, or **1** when a client first `status` took >= 3000 ms (artifact still written, offending ids in `slow_ids`) |
| 7 | Report | `uv run --locked --project api python eval/tools/week4_checkpoint.py report --date "$DATE"` | 0 (2 when a run artifact is missing) |
| 8 | Drop fixed | `uv run --locked --project api python scripts/drop_collection.py --version live --layout fixed --tokenizer word` | 0 (already absent is a no-op; 2 refuses a non-fixed layout before any contact; 4 unavailable) |

The report is step 7 but must record the step-1 and step-8 exit codes. Run it
again after the drop with the observed codes, e.g.
`... report --date "$DATE" --build-exit 0 --drop-exit 0`; the second run
overwrites `runs/week4-report-<date>.md`.

`gate` and `nodiacritics` are retrieval-only (`stop_after=retrieve`, all 527
Dev items / the self-written stripped slice). `dev20` and `latency` are full V0
LLM runs on the Civil-Family scope (`dan_su`, `hon_nhan_gia_dinh`). The gate
still makes V0's split call on every item; token totals are recorded because
0-LLM retrieval-only runs wait for Story 4.3's stage cache. Latency runs 30
sequential requests with one warm-up excluded (owner 2026-11-03: reduced from
100 — the run must fit in one Supabase session-token lifetime); failed and
degraded requests are counted but excluded from the percentiles. The latency
artifact records the owner-approved deviation: a local backend against the
single cloud
Supabase/Qdrant project, not the deployed service.

The no-diacritics fixture is the only checked-in file with question text: it is
diacritic-stripped text of self-written Dev items with `-nd` ids and the
original gold. `dev20.json` and `latency30.json` carry Dev ids only (FR-30).

## Hybrid gate & BM25 validation runbook (Story 3.5)

Phase A is offline code, tests and the generated `fixtures/bm25-queries.json`
id list. Phase B is this owner-run live session. Phase A alone leaves the story
at **review**; it is **done** only after the three final artifacts below are
committed. No test or fixture generation command calls a model or the cloud.

Use the week-4 preconditions above: exported `.env` values, `EVAL_JWT`, the
local backend running with `APP_ENV=prod`, and the seed already built. Both
`live__article_bc__word` and `live__fixed__word` must still exist. **Run this
before the week-4 “drop fixed” step**; drop fixed only after both 3.3c and 3.5
have finished. Do not rebuild, upload, delete or retire documents during this
session: IDF uses all collection points, and the DB snapshot and Qdrant are not
one transaction. Set the backend's `GIT_COMMIT` to the actual implementation
commit (`git rev-parse HEAD`) before starting it. The comparison refuses
`git_commit=unknown`. Keep the same date for validation and both gate runs.

PowerShell examples below run from the repository root after environment
export; the tools never source `.env`. The backend must receive `GIT_COMMIT`
and `APP_ENV=prod` in its own shell too:

```powershell
$env:PYTHONUTF8 = '1'
$DATE = Get-Date -Format 'yyyy-MM-dd'
$env:GIT_COMMIT = git rev-parse HEAD
uv run --locked --project api python scripts/validate_bm25.py make-fixture
```

The deterministic fixture holds exactly 100 distinct Dev ids, selected from
all Dev items sorted by id, round-robin across `question_type`, taking the
first 100. It records the canonical-LF source blob SHA and contains no question
text. The validator resolves the ids against Dev and checks this SHA.

**Owner pause before the live validation step.** This step reads only: DB
SELECTs, Qdrant `count` and `search`; no embedding, split or other model call.
The session is read-only in Postgres. The validator records collection point
counts (`count_all`, `count_ready`) and loaded chunk row count. It refuses
before any search unless all three agree (at least 10 chunks), preventing
staging or retired points from silently changing IDF. Do not remove points to
make this condition pass without investigating the ingest state.

```powershell
uv run --locked --project api python scripts/validate_bm25.py validate --collection live__article_bc__word --date $DATE
$BM25_EXIT = $LASTEXITCODE
```

Exit **0** means agreement passes; **1** means below criterion, with the JSON
still written. Record either exit and inspect the result before continuing.
Exit **2** is a precondition/input failure and **4** means unavailable: stop,
fix the problem and repeat the read-only validation. The artifact is
`runs/bm25-validate-<date>.json`, with all 100 fixture ids, per-query agreement,
overall mean, pass flag, the registered criterion text, stored k1/b/avgdl and
recomputed avgdl, both rankings/scores on each diverging query, and tie flags.

Registered criterion: per query = share of positions 1–10 holding the same
chunk id in Qdrant and bm25s; overall = mean over scored queries; pass iff
overall ≥ 0.95. Diff rows flag positions whose bm25s scores tie within 1e-6
relative, but ties still count as disagreement. All-OOV queries are counted in
`n_skipped_oov` and excluded from the mean; if none are scored, the result
cannot pass. Missing top-10 positions count as disagreements. The reference
is real `bm25s==0.3.13`, `method="lucene"`, no stemming/stopword removal, over
stored term counts expanded to integer token ids. Query terms are unique ids
weighted by Lucene IDF from Supabase ready-chunk statistics, built by the same code, tokenizer
and SELECT-only lookups as the pipeline (the collection has no Qdrant IDF modifier).
No domain or date filter is applied; the mandatory ready filter remains.
Stored avgdl can drift after uploads; it is reported separately from bm25s's
recomputed value and is never updated by validation. No parameter is tuned.

**Owner pause before the paid V3 run.** The run pays for the split pass and
query embeddings. It uses all answerable Dev items across all domains; items
without article gold are counted as unanswerable and skipped by the shared
week-4 scorer. Test items are never loaded.

```powershell
uv run --locked --project api python eval/tools/hybrid_gate.py run --rung V3 --date $DATE
$V3_EXIT = $LASTEXITCODE
```

Inspect `runs/hybrid-gate-v3-<date>.json`, including failed ids, point count,
source SHA and git commit. **Owner pause again before the paid V0 re-run.**
V0 must run in this same session; do not reuse the week-4 artifact. The V0
split pass adds approximately 470k DeepSeek tokens, plus query embeddings.

```powershell
uv run --locked --project api python eval/tools/hybrid_gate.py run --rung V0 --date $DATE
$V0_EXIT = $LASTEXITCODE
uv run --locked --project api python eval/tools/hybrid_gate.py compare --date $DATE
```

`run`/`compare`: exit **0** success, **2** invalid input/missing or incompatible
artifacts, **4** unavailable. Failed requests are recorded separately; inspect
`n_failed` even on exit 0. A `run` stops after 10 consecutive failed items,
still writes its artifact (`"aborted": "10 consecutive failures"`, otherwise
`null`) and exits **4**; do not `compare` an aborted artifact. On exit 4 mint a
fresh JWT and rerun the same command with `--resume`: it requests only failed or
never-requested ids, never re-sends scored ones, refuses (exit 2) if the backend
`git_commit`/`config_hash`/`corpus_as_of` differ, and merges into the same
artifact (`sittings` counts the sittings). Repeat until `n_failed` is 0 or the
remaining failures are genuine. Each run sends `POST /v1/ask` with its named rung,
`stop_after=retrieve`, `debug=true`, `stage_cache=false`, scope all, no domain
narrowing. Article-mode `retrieval_metrics(k=5)` is the scorer. The report
records Recall@5/MRR, point count and total sparse non-zeros from `chunk_terms`,
and nearest-rank p50/p95 of `final.usage.timings_ms.qdrant` (includes the 3.4
collection-existence check). Paired V3-minus-V0 deltas use shared successfully
scored item ids and report mean ΔRecall@5/ΔMRR and win/loss/tie counts; unpaired
ids remain visible. There is no significance test and no SM-4 gate.

V3 bundles article_bc chunking, breadcrumb, BM25 sparse leg, RRF, word
segmentation and the date window; no gain is attributed to any single
component. Segmentation is not isolated (`V2_syl` removed 2026-10-30); rerank is
not measured at `stop_after=retrieve`. Defaults k1=1.2, b=0.75, rrf_k=60 are
recorded, with no tuning in this story.

Review and commit `runs/bm25-validate-<date>.json` and
`runs/hybrid-gate-<date>.{json,md}` with the real git commits and the same date
(retain the two per-rung inputs for reproducibility). Record the live step exit
codes in the implementation record. Only then may the week-4 “drop fixed” step
run, with its own owner pause.

## Local eval database (no Supabase egress)

Eval runs read and write the database heavily (hydrate, `stage_cache`, `eval_results`), which
exhausted the Free-plan egress quota on 2026-11-21. Run them against the local stack in
`supabase/` (Postgres 17 + Auth + gateway only); Qdrant and the model providers stay as they
are. The local copy holds the same chunk ids and checksummed content as the cloud project.

One-time setup (Docker Desktop running):

```
supabase start
DATABASE_URL="$(supabase status -o json | python -c 'import sys,json;print(json.load(sys.stdin)["DB_URL"])')" \
  uv run --locked --project api python scripts/migrate.py --dir api/db/migrations
set -a; source .env; set +a   # DATABASE_URL = cloud source, read once (~50 MB egress)
uv run --locked --project api python scripts/local_eval_seed.py
```

Every eval command, backend included, then goes through `scripts/local_eval.sh`, which
points `DATABASE_URL`, `SUPABASE_URL`, the Supabase keys and `EVAL_EMAIL`/`EVAL_PASSWORD` at the local
stack and refuses to run when the database is not on localhost:

```
bash scripts/local_eval.sh bash -c 'cd api && uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000'
bash scripts/local_eval.sh uv run --locked --project api python eval/runner/runner.py run --tier smoke ...
```

Run records land in the local `eval_runs`/`eval_results`; the `eval/runs/<run_id>.json`
artifacts are the durable copy. `supabase/signing_keys.json` is generated locally
(`supabase gen signing-key --algorithm ES256`) and gitignored.

## Tier runner (Story 4.1)

`runner/runner.py` runs a frozen tier through `POST /v1/ask` only (never the
pipeline), writes `eval_runs` / `eval_results` (migration 0012) and a byte-reproducible
`eval/runs/<run_id>.json`. Credentials come from the environment only: `EVAL_KEY`, `DATABASE_URL` and either
`EVAL_JWT` (static, about 1 h life) or `EVAL_EMAIL` + `EVAL_PASSWORD` + `SUPABASE_URL` +
`SUPABASE_ANON_KEY`. With the login set the runner signs in itself, refreshes the access token
when it is within 5 minutes of expiry (falling back to a fresh login), and retries an item
once after a 401, so multi-hour runs survive token expiry. Names only here; never put values
in output or artifacts.

```
python eval/runner/runner.py run --tier {smoke,dev,retrieval_gate,test} --rung V3     --corpus-version <frozen name> [--retrieval-only] [--sm2-override] [--scope civil_family|all]
python eval/runner/runner.py replay <run_id>
```

`--base-url` (default `http://127.0.0.1:8000`) points the runner at the backend.
Run from a full clone. Gates exit 1 with one stderr line holding the code:
`corpus_version_required`, `eval_requires_frozen_corpus`, `llm_scope_requires_civil_family`,
`freeze_gate_missing` (tier `test` needs a `freeze-test-*` tag on HEAD's lineage),
`freeze_manifest_mismatch` (a hash in `FREEZE.sha256` differs, or `work/questions/eval_v2`
is dirty), `invalid_item` (draft status or missing `question_date`), `rung_not_supported`
(B1, or B0 for retrieval-only). `runner.py replay` re-renders the artifact from the stored
rows and compares it byte for byte. Tests: `uv run --locked --project api pytest -q eval/tests`.


## Scripted metrics & paired comparisons (Story 4.2a)

`eval/metrics/` turns a stored `completed` run into thesis numbers, offline (0 HTTP, 0 model
calls). Run from `eval/` (`uv run --locked --project api python -m metrics ...`).

```
python -m metrics run <run_id> [--v5a-run <V5a run_id>]   # writes eval/runs/<run_id>.metrics.json
python -m metrics compare <run_a> <run_b>                  # writes eval/runs/<first>__<second>.compare.json
```

Options `--runs-dir` and `--questions-dir` come before the subcommand. Inputs are
`eval/runs/<run_id>.json` plus the frozen `work/questions/eval_v2/{dev,test}.json`. Output is
byte-reproducible (sorted keys, LF, bootstrap seed 0, 10,000 resamples). `metrics.json` is
`{"rows": [...], "lists": {...}}`; every row has exactly `metric, arm, tier, stratum, numerator,
denominator, value, ci_low, ci_high, descriptive`, and `lists` holds the per-item exclusions
(`retrieval_only`, `parse_failures`, `errors`, `choice_missing`, `exception_fact_unmapped`,
`stage_missing`). Retrieval is reported per stage (`fused`, `rerank`, `context`); `dense` and
`sparse` are always `stage_missing` until Story 4.3. `compare` takes run ids, orders them by
rung into the registered pair (diff = second - first) and requires equal tier, corpus version,
question set, scope, `sm2_override` and question ids.

Compare rows: `value` = second - first; for binary metrics `numerator` = discordant pairs
(`a_only` + `b_only`) and `denominator` = intersection size; `n_dropped` = items valid in only one run.

Exit 1 prints one stderr line with the code: `run_not_completed`, `run_not_found`,
`runs_not_paired`, `pair_not_preregistered` (unlisted pair on tier `test`; on other tiers the
rows are tagged `preregistered=false`), `bad_date` (names the question id), `gold_missing`.
Graded metrics, SM-1, RAGAS, B1 and the Markdown report are Story 4.2b (below). Tests:
`uv run --locked --project api pytest -q eval/tests`.

## Graded metrics & evidence report (Story 4.2b)

```
python -m metrics run <run_id> [--grades-dir eval/grading/samples] [--agreement F]
python -m metrics compare <run_a> <run_b> [--grades-dir DIR]     # SM-1 paired for V5b vs B_thr / B_prompt
python -m metrics report --metrics A.metrics.json [B...] [--compare X.compare.json ...]
       [--agreement F] [--b1 eval/b1/case-study.csv] [--milestone --ragas-model M] [--out PATH]
```

- Grade files (Story 4.5 format, reader `eval/grading/grades.py`): `eval/grading/samples/<sample_id>/key.csv`
  (`sample_id, claim_id, question_id, rung, runtime_verdict`), `grades/<grader_id>.csv` (`claim_id, grader_id,
  claim_label, citation_label, note`; `grader_id` is `ai_judge:<model>` or `human:<name>`, taken from the column,
  not the file name) and optional `keyfacts/<grader_id>.csv` (`question_id, fact_index, covered`; the file name
  starts with `ai_judge` or `human`). `eval/runs/agreement-<date>.json` (newest is used) must hold `sm1_claimable`.
  Without grading files `run` writes no SM-1 rows and `compare` keeps the `not_graded` SM-1 row.
- SM-1 uses AI labels only; `claimed` (in `lists.sm1`) = `sm1_claimable` and Wilson upper bound <= 5%. The row
  stratum is `all|ai_graded_claims=<n>|human_calibrated=<m>`; AI and human counts are never summed.
- Key-fact judge: where script and AI judge disagree the judge decides; `|judge` SM-8/SM-12 rows sit next to the
  script rows, plus `keyfact_disagreements` and `keyfact_human_resolved` (human value shown, never replacing).
- SM-10 / part-level SM-11 (`SM-10_split`, `SM-10_attribution`, `SM-11_part`) cover gold items with `parts`;
  `lists.sm10_alignment` is the table for the human check (overlap coefficient >= 0.3, greedy one-to-one).
- `report` reads stored JSON only (provenance from `<runs-dir>/<run_id>.json`), makes no HTTP or model call, and is
  byte-reproducible. It always prints `ragas: moved_to_thesis_phase`; with `--milestone --ragas-model M` it exits 1
  `ragas_model_is_checker` when M is the checker in `api/config/models.yaml`. `eval/b1/case-study.csv`
  (`question_id, asked_on, assistant, answer_summary, screenshot, note`; 20-30 rows, screenshots under `eval/b1/`)
  gives a descriptive B1 section, otherwise `b1: not_available`.
- Extra exit-1 codes: `bad_grade_label` (names the `claim_id`), `duplicate_claim_id`, `bad_grader_id`,
  `bad_grade_file`, `bad_keyfact_label`, `duplicate_keyfact`, `ragas_model_is_checker`, `b1_count_out_of_range`,
  `b1_screenshot_missing`, `b1_bad_columns`.


## Blind grading sample, AI judge and agreement (Story 4.5)

```
python eval/grading/sample.py draw <run_id> --seed N [--n 400] [--calibration-n 100] [--verdicts F]
python eval/grading/judge.py prepare <sample_id> [--batch-size 25] [--out-dir DIR]
python eval/grading/judge.py ingest <sample_id> --model claude-opus-5-5 [--family F] [--in-dir DIR]
python eval/grading/agreement.py run <sample_id> [--checker-human-file F]
```

Run with `PYTHONUTF8=1`. `draw` writes `eval/grading/samples/<rung>-seed<N>/`: `blind.csv` (the whole sample, for
the AI judge), `calibration.csv` (subset for the owner), `key.csv` (never shown to a grader), `excluded.json`
(parse-failure/error items), `manifest.json` (seed, sha256 of the sorted claim-id lists, strata, refused items).

- Sample = displayed Claims of `fully`/`partial` items, sized proportionally per status; refused items show no Claims and
  are only listed (`refused_items`). `claim_id` is `<question_id>:<record claim_id>`. `cited_article_text` is the full
  Article text (NFC) from `work/data`, never the retrieved chunk. Blind files hold no rung, verdict or status.
- Judge: `prepare` writes `judge/batch-NNN.csv`; give a clean-context Claude Code subagent `rubric.md` plus one batch
  and nothing else, and have it write `batch-NNN.out.csv` (`claim_id,claim_label,citation_label,note`). Prefer an
  `--out-dir` outside the sample folder so the subagent cannot see `key.csv`. `ingest` checks the judge family differs
  from the generator and checker families in `api/config/models.yaml` (`judge_family_conflict`) and writes
  `grades/ai_judge__<model>.csv` with `model_id` and `rubric_hash`. Keyfact judging stays deferred.
- Owner procedure: open `calibration.csv` only (never the judge output or `key.csv`), fill `grader_id` (`human:vuong`),
  `claim_label`, `citation_label`, `note`, save the filled file as `eval/grading/samples/<sample_id>/grades/human__vuong.csv`
  (the blind columns are accepted as they are), then run `agreement.py`.
- `agreement.py` writes `eval/runs/agreement-<date>.json` (kappa binary and 4-class with n and a seeded bootstrap CI by
  question, false-pass/false-fail, `judge_calibrated`, `sm1_claimable`) before `disagreements.csv`.
  `sm1_claimable` = AI-graded >= 400 and calibration >= 100 and binary kappa >= 0.6. Human-checker agreement is
  computed on the calibration Claims (`checker_human_source: calibration_sample`); `checker_human` is `not_available`
  without the week-2 150-Claim file (its format is unspecified, so a given file exits 1 `checker_human_file_unsupported`).
- Binary kappa, false-pass and false-fail treat `unsupported|contradicted` as wrong and
  `supported|partially_supported` as not wrong.
- Exit-1 codes added: `sample_exists`, `verdicts_not_found`, `calibration_too_small`, `article_unresolvable`, `judge_family_conflict`,
  `judge_family_unknown`, `judge_output_incomplete`.

## Refusal baselines B_thr / B_prompt (Story 4.4b)

Dev only; the Test split never enters tuning. Sequence (same preconditions as above: backend with `APP_ENV=prod`, `EVAL_JWT`, `EVAL_KEY`, `DATABASE_URL`, a frozen corpus version):

1. Sweep: `python eval/runner/runner.py run --tier dev --rung V3 --corpus-version <frozen> --stop-after rerank --stage-cache`. Retrieval-only, scope all (527 items); every record carries `rerank_top_score`, the gate input (max over Parts).
2. Tune: `python eval/tools/tune_refusal_threshold.py --run <sweep run_id> --date $DATE` writes `eval/runs/threshold-tune-$DATE.json` (candidates, chosen threshold, split-manifest hash, source run). Positives are Dev `unanswerable`, negatives answerable, `partial` and degraded excluded; refuse iff `score < threshold`; ties go to the lower threshold. A Test id in the run exits 1 with `test_items_forbidden`.
3. Commit: set `B_thr.refusal_threshold` and `tuned: true` in `api/config/rungs.yaml`, then update `api/tests/fixtures/config-hash-b-thr.golden.json` and `rungs-conformance.json` (the threshold is hash-covered).
4. Run: Dev `--sm2-override --stage-cache` runs for V5b, B_thr and B_prompt (B_thr reuses the V3 cache; B_prompt repays generation only).
5. Report: `cd eval && python -m metrics baselines --v5b <id> --b-thr <id> --b-prompt <id>` writes `eval/runs/baselines-dev-<date>.json` (SM-1, SM-2, SM-C1, SM-11, SM-12 per pair; SM-1 is `not_graded` until 4.5 grades exist). With no baseline run it writes `cheap_refusal_baselines: "not_run"` (slip #8).

## Checker effect (Story 4.4c)

Dev only. Measures what the Grounding Check changes: V5a (observe, drops nothing) against V5b (enforce) with the same drafts, once per `ground` prompt version, plus a false-rejection proxy. The old-prompt V5a run must be made before the prompt edit (stage cache, no LLM cost).

1. Old prompt: `python eval/runner/runner.py run --tier dev --rung V5a --corpus-version <frozen> --sm2-override --stage-cache` (ground v3). Once v4 is committed, run this step from a checkout of the pre-v4 commit `93c861c` (e.g. `git worktree add`), starting the backend from that checkout; the stage cache lives in Supabase, so it still costs nothing.
2. New prompt (ground v4): the same command for V5a, then for V5b (V5b replays the V5a verdicts).
3. Compare each pair (V5a first): `cd eval && python -m metrics compare <v5a> <v5b>` for v3 and for v4 (SM-2, SM-C1, SM-11, SM-12 with 95% CIs). V5b-old against V5b-new is descriptive only.
4. Proxy: `python eval/tools/checker_rejections.py <v5a_v3> <v5a_v4> --date $DATE` writes `eval/runs/checker-rejections-$DATE.json`: claim counts by kind and verdict on answerable items, probable false rejections (a rejected `answer` claim citing a gold article; a proxy for the owner to spot-check, not a grade) and the claims whose verdict flipped, with texts. Exit 1 `wrong_run` unless both runs are completed V5a Dev runs.
5. Baselines against the new V5b: `cd eval && python -m metrics baselines --v5b <v5b_v4> --b-thr <id> --b-prompt <id> --suffix ground-v4` writes `baselines-dev-<date>-ground-v4.json`; the earlier file is kept.

## V6 and V6_shadow Dev runs (Story 4.4d)

Dev only, same preconditions as above, plus migration `0014_pipeline_log_shadow_verdicts.sql` applied to the target database. `prod` is an alias of `V6` (V3 + abstain prompt, `grounding=off`); `V6 == B_prompt` by construction (same `config_hash`), so the V6-vs-B_prompt pair is a degenerate row. `V6_shadow` (eval-only) adds `grounding=shadow`: the checker runs and its verdicts go to `pipeline_log.shadow_verdicts`, the stream equals V6's. `V6_v4` is thesis-phase and refused until Epic 5.

1. `python eval/runner/runner.py run --tier dev --rung V6 --corpus-version v1.0 --sm2-override --stage-cache` (expect 0 new generate calls: it reuses the B_prompt cache).
2. `python eval/runner/runner.py run --tier dev --rung V6_shadow --corpus-version v1.0 --sm2-override --stage-cache` (only checker calls are paid; the ground key chains on the generate key).
3. `cd eval && python -m metrics run <V6 run_id>` and `python -m metrics run <V6_shadow run_id>`.
4. D8 report: `python -m metrics baselines --v6 <V6 id> --b-thr dev-B_thr-20261119T082804Z-712f5136 --b-prompt dev-B_prompt-20261119T051108Z-3a3a05c1 --v5b-run dev-V5b-20261120T130728Z-53744ef2 --date <DATE>`. SM-1 rows stay `not_graded` until Story 4.5; n=43 unanswerable items cannot firmly rank B_prompt vs B_thr.

## Confirmatory Test run: gate, resume, `run-test` (Story 4.6a)

The Test split runs once per config (FR-29), on the local Supabase stack only (`scripts/local_eval.sh`). Migration `0015_eval_runs_frozen_files.sql` must be applied first: it adds `eval_runs.frozen_files_sha256` (the six frozen-file hashes, stored for every tier), `eval_runs.price_tier` (`peak` or `off_peak`, the tier the run started in; a resume prices all rows at the stored tier) and a partial unique index that allows one `tier='test'` row per `(rung, corpus_version)`.

**Tag.** Create `freeze-test-<date>` on a commit whose `work/questions/eval_v2/` is clean and matches `FREEZE.sha256` (`python scripts/eval_v2/verify_freeze.py` from `work/` exits 0). The tag must be on HEAD's lineage.

**Preflight (all refuse with exit 1 before any `/v1/ask` call).** `freeze_gate_missing` (no tag), `freeze_manifest_mismatch` (hash drift or a dirty frozen path), `split_check_failed` (`verify_split.py` exits non-zero), `corpus_not_frozen` (the version is not frozen, or its `corpus_version_docs` count differs from the rows of `work/corpus/manifest.csv`, 49), `invalid_item` (schema or `verify_dates`), `test_already_run` (a completed Test row or `eval/runs/test-<rung>-*.json` exists), `test_run_incomplete` (an unfinished Test row exists: resume it, never restart).

**Plan check.** No request is sent:

```
bash scripts/local_eval.sh uv run --locked --project api python eval/runner/runner.py run-test --tier test --corpus-version v1.0 --dry-run
```

It lists the 9 configs in the fixed order `B_prompt, V6, V6_shadow, V3, B_thr, V0, V5a, V5b, B0` (cache producers first) with `total=1039 llm=480` each (Dev: `527` / `258`). Every config runs `sm2_override`, `scope=civil_family`, `debug=true` and `stage_cache=true`; B0 also gets all items (its retrieve-only items return empty records).

**Run.** Same command without `--dry-run`. All gates for all 9 configs pass before the first call. A Test config is not started inside the DeepSeek peak window (`peak_hours`, exit 1); earlier configs stay completed. Each result row commits on its own; a 429, 5xx, timeout or dropped connection is retried up to 3 times (2, 4, 8 s) and then aborts the run as `failed`, resumable.

**Resume.** `run-test --tier test --corpus-version v1.0 --resume` skips completed configs, continues each unfinished one under its own `run_id` and starts the remaining ones. A single config: `runner.py run --tier test --rung V6 --corpus-version v1.0 --sm2-override --stage-cache --resume <run_id>` (works for any tier). Resume re-runs the gates and refuses with `resume_mismatch` unless the stored `git_commit`, `question_set_sha256`, `corpus_fingerprint`, `scope`, `sm2_override` and (at the first call) `config_hash` equal the current ones, so the commit must not change between a Test start and its resume (`run-test --resume` also checks the same three fields of every completed config it skips). `run-test --resume` is Test only; resume a Dev run with `run --resume <run_id>`. A single `run --tier test` is refused in the peak window like `run-test`. Questions already stored are skipped; cost and cache hits are recomputed from all stored rows and the run file is re-rendered from the database.

**Dev rehearsal.** `run-test --tier dev --corpus-version v1.0` runs the same plan on Dev (no peak rule, no uniqueness rule), which also gives B0, V0 and V3-LLM their first Dev runs. A warm Dev cache understates Test time and cost.

## Test report and Phase B runbook (Story 4.6b)

```
cd eval && python -m metrics test-report --tier dev|test --runs <9 run ids> [--agreement F] [--grades-dir DIR] [--out-dir DIR] [--date YYYY-MM-DD]
python eval/scripts/export_shadow_verdicts.py <V6_shadow run_id> --source TEXT      # needs DATABASE_URL (local stack)
python eval/grading/sample.py draw <run_id> --seed N --sample-id test-V6_shadow-seed<N>
python eval/scripts/test_strata_by_type.py --runs-dir eval/runs --gold work/questions/eval_v2/test.json --sample-dir eval/grading/samples/test-V6_shadow-seed20261201 --out-dir eval/runs/test-2026-12-02   # descriptive per-question-type tables
```

**Test run files are stored gzipped.** Each Test run file is 120-165 MB, above GitHub's 100 MB limit, so git holds `eval/runs/test-<rung>-*.json.gz` (`gzip -9 -n`) and ignores the raw `.json`. Before `test-report`, `sample.py` or the strata script on a fresh clone: `gunzip -k eval/runs/test-*.json.gz`, then `cd eval/runs && sha256sum -c test-2026-12-02/run-files.sha256`.

`test-report` reads run files only (offline) and writes `report.md` + `metrics.json` (default `eval/runs/dev-report-<date>/` or `eval/runs/test-<date>/`). It reuses `metrics run/compare` rows; the 9 runs must be one per config (`B_prompt, V6, V6_shadow, V3, B_thr, V0, V5a, V5b, B0`), all completed, same tier, corpus version and question-set hash.

- Exit 1: `report_incomplete_runs` (fewer than 9, a duplicate arm, a non-completed run), `report_provenance_mismatch` (arms differ in tier, `corpus_version` or `question_set_sha256`; on tier test also a second `git_commit` or a null/second `freeze_tag`), `pair_not_preregistered` (on tier test only the 9 `compare.D8_TEST_PAIRS` are allowed; the other `PAIRS` stay for Dev).
- Primary table: one metric per D8 pair, Holm family of 8 at alpha 0.05 (`compare.PRIMARY_METRIC`: V6 vs B_thr SM-2; V6 vs V5b SM-12; V5b vs V5a SM-C1; V0 to V3 SM-12; V3 to V6 SM-2; V0/V3/V6 vs B0 SM-12). p-values: exact McNemar for SM-2/SM-C1, `stats.bootstrap_p` for SM-12 (2 x min(P(d<=0), P(d>=0)) over the 10,000 seed-0 draws, floored at 1/10001). V6 vs B_prompt is an identity check outside Holm (0 discordant Answer Statuses, warning otherwise). CIs are unadjusted. Everything else is labelled exploratory; strata are descriptive.
- Every D8 pair is shown on SM-1, SM-2, SM-C1, SM-11, SM-12 (`compare_runs(..., d8_view=True)`); SM-1 is `not_graded` where an arm has no AI-graded Claims. SM-2 is reported on all unanswerable items, on the Civil-Family stratum (`domain=civil_family`, descriptive) and with leakage. SM-4 = article Recall@5 and SM-5 = citation precision (labels only).
- SM-1 is graded on the V6_shadow run (records equal V6's except meta). Without an agreement file, or with 0 human grades, the report prints `sm1_claimable=false` and "human calibration pending"; re-render with `--agreement agreement-<date>.json` once the owner has graded (no re-run). `test-report` never picks an agreement file by itself.
- Cost: addendum E5 rows F and BL quoted (pre-V6 figures, not recomputed) against the summed `cost_usd`, with the delta. On Dev it is a format check only.
- `run_date` is the run's `started_at` (UTC); the price tier is the stored `eval_runs.price_tier`, else derived from `run_date`.

**Phase B (after the owner checkpoint: Dev report and rehearsal reviewed, primary table synced into compass/PRD/addendum/ADs, tag `freeze-test-<date>` created, owner wrote "chạy Test").** No commit and no dirty tree from the first Test call until all 9 configs are completed.

1. Off-peak start. `bash scripts/local_eval.sh uv run --locked --project api python eval/runner/runner.py run-test --tier test --corpus-version v1.0 --dry-run`, then the same without `--dry-run`; on an abort or `peak_hours` continue with `--resume`.
2. `bash scripts/local_eval.sh uv run --locked --project api python eval/scripts/export_shadow_verdicts.py <V6_shadow test run_id> --source "local Supabase pipeline_log.shadow_verdicts (<date>)"`.
3. `python eval/grading/sample.py draw <V6_shadow run_id> --seed N --n 400 --calibration-n 100 --sample-id test-V6_shadow-seed<N>` (distinct from the Dev `V6_shadow-seed<N>` folder).
4. `python eval/grading/judge.py prepare test-V6_shadow-seed<N>` (400 Claims, 16 batches of 25); one clean-context subagent per batch with `rubric.md` plus the batch; assert the rubric hash equals the one in the Dev `ai_judge` grades file; `judge.py ingest ... --model claude-opus-5-5` (400 rows).
5. `python eval/grading/agreement.py run test-V6_shadow-seed<N>` (0 human grades for now).
6. `cd eval && python -m metrics test-report --tier test --runs <9 run ids> --out-dir runs/test-<date>`, then commit the artifacts.
