# Epic 4 Context: Evaluation Harness & Ablation Evidence

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Give the Operator (the thesis author) a harness that runs any evaluation question through the exact `POST /v1/ask` endpoint the UI uses, at every Rung (V0, V3, V5a, V5b) and Baseline Arm (B0, B1 manual case study, B_thr, B_prompt). The harness produces paired metrics with 95% CIs across four tiers under cost control, blind AI-judge grading calibrated by a human sample, and the single confirmatory Test run that supports the thesis claim. It also covers the week-6 capacity check and demo readiness. Every reported number must be regenerable from a logged run record.

## Stories

- Story 4.1: Eval Runner, Four Tiers, Run Records & Freeze Gate
- Story 4.2: Metrics Suite, Paired Comparisons & Evidence Report
- Story 4.3: Stage Cache, Cost Control & Per-Arm Latency
- Story 4.4: Eval Mode & Refusal Baselines B_thr / B_prompt
- Story 4.5: Blind Grading Tool & Agreement
- Story 4.6: Confirmatory Test Run
- Story 4.7: Week-6 Capacity, Demo Readiness & Optional Eval Dashboard

## Requirements & Constraints

- No private eval path. Evaluation never re-implements chunking, retrieval or generation. Each run returns a structured record: answer, Parts, Claims with verdicts, status, Citations, retrieved chunks, config, commit, corpus version, question date, degraded flag, timings and tokens.
- The runner needs an explicit frozen `corpus_version` (`corpus_version_required`; `live` is rejected with `eval_requires_frozen_corpus`). Every run is logged with rung, full config (temperature 0), commit, corpus version, run date, tier, per-question `question_date`, stage timings, tokens, cache hits and `cost_usd`.
- Four tiers: smoke (24 Dev ids, frozen), dev (527), retrieval gate (the Dev ids, retrieval only), test (1,039, run once). LLM runs cover only the Civil–Family slice (Dev 231, Test 441) and fail with `llm_scope_requires_civil_family` otherwise. The one exception is the unanswerable set of all domains (Dev 43, Test 63; SM-2 override, `sm2_override=true`), which adds the unanswerable items outside the slice. So the Dev plan is 527 retrieval and 258 LLM requests (231 + 27), and the Test plan is 1,039 retrieval and 480 LLM requests (441 + 39). Retrieval-only runs use `scope=all`.
- Frozen sets must never be modified. Items with `review_status=draft` or a missing `question_date` are rejected. Evaluation runs only against a frozen, named corpus version, never `live`. The reference law date is 2025-06-01.
- Test protection: the Test tier requires both a `freeze-test-*` git tag on the HEAD lineage and frozen files matching `FREEZE.sha256` (owner decision 2026-11-16). A missing tag exits with `freeze_gate_missing` even if hashes match, and a byte drift exits with `freeze_manifest_mismatch`. The SHA-256 of the 6 frozen files is recorded in `eval_runs`. A Test run also needs a frozen corpus version with all 49 members (`corpus_not_frozen` otherwise), and a finished Test run for a config blocks re-running it (`test_already_run`). All tuning uses Dev only. Test retrieval does not run before the confirmatory run, which covers 7 pre-registered configs: B0, V0, V3, V5a, V5b, B_thr, B_prompt. It is labelled `corpus v1` / `project3-confirmatory`.
- Metrics:
  - Recall@k and MRR at (law_id, article_id) level on answerable items, with Wilson CIs.
  - True/false and multiple-choice exact match.
  - The 3×3 refusal confusion matrix.
  - Key-fact correctness: the script scores first; where script and AI judge disagree the AI judge decides. A `human:*` value on a calibration item is shown alongside and counted as `human_resolved`, never replacing the AI value (PRD `prd.md:465`).
  - Citation correctness.
  - SM-6 effective-status correctness, computed from dates and never from `role`.
  - Per-Part metrics SM-10 and SM-11, plus SM-12 and SM-C1.
- Statistics: differences are paired, with bootstrap CIs resampled by question (by Article cluster for retrieval) or McNemar. Zero-event results use the rule of three. Per-stratum results are descriptive only.
- Pre-registered comparison pairs only: adjacent Rungs in V0→V3→V5a→V5b, each of V0/V3/V5a/V5b against B0, and V5b against B_thr and B_prompt. The outcome is reported whichever way it goes.
- Grading has two graders. The AI judge, from a third model family, grades about 400 Claims. Vượng grades a blind calibration sample of 50–100 Claims (floor 50). The sample is seeded and stratified by Answer Status. Reports say "AI-judged, human-calibrated on n Claims" and never call the judge human grading. Cohen's kappa is reported (target ≥ 0.6) with a false-pass/false-fail split, plus human vs Grounding Check agreement. SM-1 ≤ 5% is claimed only with about 400 Claims, at least 100 calibration Claims and the threshold met. AI labels are never replaced by human ones.
- Structured-output robustness: a parse failure is never counted as "unsupported". Affected items are listed apart from the SM-1, SM-2 and SM-C1 counts, and the parse-failure rate is reported per run.
- Cost: the optimized plan is about 27–33 USD against 60–75 USD unoptimized. Runs go off-peak where pricing allows. Batch APIs are used only for judge and RAGAS calls. RAGAS runs only at milestones, with a model different from the Grounding Check model. Cadence: retrieval-only on every change, LLM smoke only when generation, grounding or prompts change, full Dev at comparison points, Test once.
- Latency: p50 and p95 over at least 30 sequential requests per arm on the deployed backend, stage cache off. Cold start is reported separately. Failed and degraded requests are excluded from the percentiles.
- Demo availability: wake Supabase, check Qdrant, set Cloud Run min-instances=1, keep a recorded demo and local snapshot, and rehearse 24 h before. Capacity (DB and Qdrant size against free tiers) is re-measured at week 6.
- Slip order: RAGAS and calibration volume are slip #7. The B_thr/B_prompt baselines are slip #8, and only after items 1–7. The Eval dashboard is optional. The freeze gate, Eval Mode and demo rehearsal are never cut.

## Technical Decisions

- `eval/` talks to the API over HTTP using contracts and text only. It never imports `api.rag.pipeline` or `api.rag.stages`, and a boundary test enforces this. The runner sends `X-Eval-Key` and parses the 10 `AskEvent` types. An unknown event type raises `EventContractError`.
- Eval-only request fields, honored only with `X-Eval-Key` or an admin JWT: `rung`, `corpus_version`, `question_date`, `debug`, `eval_mode`, `stop_after` (retrieve, rerank or context) and `stage_cache`. Each adds data or cuts work and never changes pipeline logic. `debug` appends one event with retrieved chunk ids per stage.
- Persistence: `eval_runs` (tier, rung, config_hash, git_commit, corpus_version and fingerprint, question_set_sha256, scope, sm2_override, cost_usd, cache_hits, status) and `eval_results` (per question, referencing `pipeline_log.request_id`). Every ask writes one `pipeline_log` row.
- Stage cache: table `stage_cache` keyed by SHA-256 of stage, prefix config hash, question id, corpus fingerprint and (from retrieve on) the resolved `question_date`. The prefix hash covers only the fields consumed up to that stage, not the global `config_hash`. Cached payloads are the Part split, query embeddings, retrieval legs, rerank order, the draft and Grounding verdicts. A retrieval-only run makes no LLM call. V5b replays V5a verdicts at no model cost. The cache is off for prod and for latency runs.
- Baselines are presets of the one pipeline, not second pipelines. They have grounding off, are rejected for `prod`, and are reachable only with `X-Eval-Key`. B_thr tunes its threshold on Dev only: it maximizes refusal F1 over cached top rerank scores, and the value is committed and hash-covered. B_thr reuses V3's cache. B_prompt uses a new prompt hash, so only generation is repaid.
- Eval Mode (248 ALQAC true/false and multiple-choice items) changes only input framing and adds `final.eval.choice`.
- Models sit behind adapters (NFR-6). The AI judge's model id and rubric hash are logged with every verdict. Existing tooling is promoted and reused (`eval/tools/`: schema, verify_split, verify_dates, eval_retrieval), not forked.
- Layout: `eval/` holds runner.py, metrics.py, cost_latency.py, latency.py, prices.yaml, grading/ (sample, agreement), questions/ and runs/.

## UX & Interaction Patterns

- The only UI is the optional read-only `/eval` dashboard (UX-DR18) over the eval tables. It must never block the epic.

## Cross-Story Dependencies

- Epic 4 depends on Epic 3 (the `/v1/ask` endpoint, rung presets, status, grounding and contracts) and on Epic 2 (frozen corpus versions via 2.9a/2.9b).
- Within the epic: 4.1 is the base for all other stories. 4.2 needs 4.1. 4.3 needs 4.1. 4.4 needs 4.1 and 4.2. 4.5 needs 4.1. 4.6 needs 4.1–4.5 and corpus freeze 2.9b. 4.7 needs 4.1. No story depends on a later one.
- Story 2.10 (capacity measurement) moved into 4.7.
- Epic 3 owns the week-4 latency measurement (30 requests) and the article-mode Recall scorer. Epic 4 adds per-arm percentiles, cold start and the remaining metrics.
- Epics 5 and 6 (thesis phase) reuse this harness and the grading tool. The thesis-phase Test experiment on corpus v2 is separate from the 4.6 confirmatory run.
