# Epic 4 Context: Evaluation Harness & Ablation Evidence

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Give the Operator (the thesis author) a harness that runs any evaluation question through the exact `POST /v1/ask` endpoint the UI uses, at every Rung (V0, V3, V5a, V5b, V6, V6_shadow) and Baseline Arm (B0, B1 manual case study, B_thr, B_prompt). It produces paired metrics with 95% CIs across four tiers under cost control, blind AI-judge grading calibrated by a human sample, and the single confirmatory Test run behind the thesis claim. Production is `V6` (V3 + abstain prompt + deterministic Citation resolution, `grounding=off`); the Grounding Check runs offline only (eval and monitoring) and never changes a shown answer (sprint change 2026-11-21). V5a/V5b remain as an ablation documenting the cost of claim removal. Every reported number must be regenerable from a logged run record.

## Stories

- Story 4.1: Eval Runner, Four Tiers, Run Records & Freeze Gate
- Story 4.2: Metrics Suite, Paired Comparisons & Evidence Report
- Story 4.3: Stage Cache, Cost Control & Per-Arm Latency
- Story 4.4: Eval Mode & Refusal Baselines B_thr / B_prompt
- Story 4.4d: V6 Preset, `prod` -> V6, Shadow Checker
- Story 4.5: Blind Grading Tool & Agreement
- Story 4.6: Confirmatory Test Run
- Story 4.7: Week-6 Capacity, Demo Readiness & Optional Eval Dashboard (current focus: 4.7a demo readiness, NFR-7)

## Requirements & Constraints

- No private eval path: evaluation never re-implements chunking, retrieval or generation. Each run returns a structured record (answer, Parts, Claims, status, Citations, retrieved chunks, config, commit, corpus version, question date, degraded flag, timings, tokens).
- Runs need an explicit frozen `corpus_version` (`live` is rejected with `eval_requires_frozen_corpus`). Every run logs rung, full config (temperature 0), commit, corpus version, tier, per-question `question_date`, stage timings, tokens, cache hits and `cost_usd`.
- Four tiers: smoke (24 Dev ids), dev (527), retrieval gate (Dev ids, retrieval only), test (1,039, run once). LLM runs cover only the Civil-Family slice (Dev 231, Test 441; else `llm_scope_requires_civil_family`), plus the all-domain unanswerable set via `sm2_override=true` (Dev +27, Test +39). So Dev = 527 retrieval / 258 LLM; Test = 1,039 / 480.
- Frozen eval sets are never modified; items with `review_status=draft` or missing `question_date` are rejected. Reference law date 2025-06-01.
- Test protection: needs a `freeze-test-*` git tag on HEAD lineage (`freeze_gate_missing`), frozen files matching `FREEZE.sha256` (`freeze_manifest_mismatch`), a frozen corpus version with all 49 members (`corpus_not_frozen`), and no prior finished Test run for the config (`test_already_run`). Tune on Dev only; Test retrieval does not run before the confirmatory run. The run is labelled `corpus v1` / `project3-confirmatory`. Configs: B0, V0, V3, V6, V5a, V5b, B_thr, B_prompt, plus V6_shadow (reuses V6 drafts, adds one checker pass).
- Metrics: Recall@k and MRR at (law_id, article_id) level with Wilson CIs; true/false and multiple-choice exact match; 3x3 refusal confusion matrix; key-fact correctness (script first, AI judge decides on disagreement; `human:*` shown alongside as `human_resolved`, never replacing the AI value); citation correctness; effective-status correctness computed from dates, never `role`; SM-1 (error rate of shown claims on V6), SM-2, SM-C1, SM-10, SM-11, SM-12.
- Statistics: paired differences with bootstrap CIs resampled by question (by Article cluster for retrieval) or McNemar; rule of three for zero events; per-stratum results descriptive only (`descriptive=true`, no ranking).
- Pre-registered pairs only: V6 vs B_prompt, V6 vs B_thr, V6 vs V5b, V5b vs V5a, the ladder V0 -> V3 -> V6, and each of V0/V3/V6 vs B0. Reported whichever way they go. Checker-vs-human agreement is a diagnostic, not a system comparison. n=43 unanswerable items cannot firmly rank B_prompt vs B_thr.
- Grading: the AI judge (a different model family, clean-context subagent) grades about 400 Claims; the owner blind-grades a seeded, status-stratified calibration sample of 50-100 (floor 50). Reports say "AI-judged, human-calibrated on n Claims"; the judge is never called human. Cohen's kappa target >= 0.6 (else AI-graded claims are not used), with false-pass/false-fail split. SM-1 is claimed only with about 400 Claims, >= 100 calibration Claims and kappa met.
- Pre-fixed decision rules for the checker (diagnostic on V6): SM-1 < ~5% means no checker is worth adding; > ~15% with the checker not catching them means invest in generator/prompt; an async advisory checker is reconsidered only if it catches >= 60% of human-wrong claims with < 10% false flags on human-correct claims.
- Parse failures are never counted as "unsupported"; they are listed apart from SM-1/SM-2/SM-C1 and the rate is reported per run.
- Cost: about 27-33 USD optimized (60-75 unoptimized). Batch APIs only for judge/RAGAS calls; RAGAS only at milestones with a model different from the Grounding Check model. Cadence: retrieval-only on every change, LLM smoke on generation/prompt changes, full Dev at comparison points, Test once.
- Latency: p50/p95 over >= 30 sequential requests per arm on the deployed backend, stage cache off; cold start separate; failed/degraded excluded. Production now has no checker call per answer.
- Demo availability (NFR-7, Story 4.7a focus): before every demo, wake the Supabase project (free tier auto-pauses after 7 idle days), confirm the Qdrant Cloud cluster is active (suspended after 1 week idle, deleted after 4 weeks), and set Cloud Run `min-instances=1`. Fallbacks are a recorded demo and a local snapshot. The whole checklist is rehearsed 24 h before the demo (T-24h): every item PASS, timestamp saved, any FAIL fixed and rerun. Demo rehearsal is never cut.
- Rebuildable index (NFR-8) underpins recovery: Qdrant can be rebuilt from Supabase at any time without re-embedding; after a rebuild the sync check must report zero differences between Supabase Chunks and index points.
- Capacity (NFR-4) is re-measured at week 6 on the 49-Document corpus (moved here from the old Story 2.10): Supabase DB total for chunks, chunk_terms and vocab against 500 MB, Qdrant RAM/disk and per-collection point counts matching Supabase, no leftover `tmp__*` collections, report with PASS/FAIL, headroom and provenance.
- Slip order: RAGAS/calibration volume is slip #7; B_thr/B_prompt baselines slip #8 (only after 1-7); Eval dashboard optional. Freeze gate, Eval Mode, 4.4d and demo rehearsal are never cut.

## Technical Decisions

- `eval/` talks to the API over HTTP with `X-Eval-Key`, never importing `api.rag.pipeline` or `api.rag.stages` (boundary test). It parses the 10 `AskEvent` types; an unknown type raises `EventContractError`.
- Eval-only request fields (honored only with `X-Eval-Key` or admin JWT): `rung`, `corpus_version`, `question_date`, `debug`, `eval_mode`, `stop_after` (retrieve, rerank, context), `stage_cache`. They add data or cut work, never change pipeline logic.
- Persistence: `eval_runs` and `eval_results` (referencing `pipeline_log.request_id`); every ask writes one `pipeline_log` row.
- Stage cache: table `stage_cache` keyed by SHA-256 of stage, prefix config hash, question id, corpus fingerprint and (from retrieve on) resolved `question_date`. Prefix hash covers only fields consumed up to that stage. Off for prod and latency runs. A retrieval-only run makes no LLM call.
- Presets are configs of the one pipeline (`api/config/rungs.yaml`, 13 Project 3 presets, 14 with thesis-phase `V6_v4`). Baselines have grounding off, are never `prod`, and are reachable only with `X-Eval-Key`. B_thr tunes its threshold on Dev only (max refusal F1 over cached top rerank scores, lower threshold on ties), committed and hash-covered; it reuses V3's cache. B_prompt uses a new prompt hash, so only generation is repaid.
- `grounding` enum: `off | observe | shadow | enforce`. `shadow` runs the checker and logs verdicts without altering claims, citations or the stream (eval-only; checker failure after one retry is logged and the run continues). `prod` = alias of `V6` with `grounding=off`, `abstain_prompt=true`, claims `verdict=unchecked`, and `grounding_unavailable` never emitted.
- Citations under `off`/`shadow`: the generator's `cited_chunk_ids` are kept only if the chunk was retrieved in the request and the Document is in force at `question_date` (`source=generator`). A Claim with no resolvable Citation is not emitted; a Part left with no `answer` Claim gets a `part_not_found` Gap.
- Answer Status is deterministic: fully = no abstention, every Part has an `answer` Claim with resolvable Citation; partial = at least one Part has a Gap; refused = abstained for all Parts or empty retrieval (no generator call). Single-part questions are only fully or refused.
- Eval Mode (248 ALQAC true/false and multiple-choice items) changes only input framing and adds `final.eval.choice`; contract changes regenerate `openapi.json` and `web/lib/api-types.ts` in the same PR.
- Models sit behind adapters (NFR-6); the judge model id and rubric hash are logged per verdict. Existing tooling is promoted into `eval/tools/`, not forked. Layout: `eval/` with runner.py, metrics.py, cost_latency.py, latency.py, prices.yaml, grading/, questions/, runs/.
- Production UI/backend strings change (4.4d): progress step 2 becomes "Dang soan cau tra loi"; status line "Dua tren N dieu luat duoc trich"; the checked-claims wording is gone and a scope note states that the check mark means cited text was found, not that the legal conclusion is guaranteed (exact Vietnamese wording lives in the story, `web/lib/strings.ts`, `api/rag/messages_vi.py`).

### Demo readiness, deploy and recovery (Story 4.7a)

- Topology: Next.js on Vercel Hobby (UI only), FastAPI service plus ingest job on Cloud Run (one region near Singapore, assumption), one Supabase project (source of truth: Postgres, Storage, Auth), one Qdrant Cloud free cluster (derived, disposable search index). Dev uses a second free Supabase project and the same Qdrant cluster with `dev__` and `test__` collection prefixes, so dev work never touches live data. CORS allows only the Vercel origin and local dev.
- `scripts/wake_services.py` (created in 1.2, completed in 4.7a) is the NFR-7 entry point. One PASS/FAIL line per dependency (Supabase, Qdrant cluster, Cloud Run `/healthz`); non-zero exit if any line fails. If the Qdrant cluster is suspended or gone it recreates the cluster, runs `rebuild_index.py`, then `sync_check.py`, and records all three steps in the report. `/healthz` is public liveness and also wakes the instance.
- Recovery path: Supabase holds text, embeddings, term counts, vocabulary and metadata; Qdrant payload has filter fields and ids only. `rebuild_index.py` recreates any collection from Supabase with no embedding call; `sync_check.py` diffs ids and payload and also purges orphan Storage objects (`--purge-orphans`). Snapshots on the free cluster are manual via API and live on the cluster, so a deleted cluster takes them along; rebuild plus fingerprint match is the durable route, and a corpus-version snapshot file is also kept in Supabase Storage (50 MB per-file limit; compress or split).
- Keep-alive vs min-instances: a Cloud Scheduler job pings `/healthz` about every 5 minutes at all times (near-zero cost, keeps the scale-to-zero instance warm in practice, not guaranteed). `min-instances=1` is reserved for the demo window (guaranteed warm, about 2 USD/day above free tier); the owner picks the switch-on date shortly before the demo and it is switched off afterwards. Evidence to save: on/off dates and `gcloud run services describe` output.
- Local snapshot (Supabase Free has no point-in-time backup): `pg_dump` of metadata, Storage PDFs and `corpus/manifest.csv`, with checksums. Restore drill goes into the dev Supabase project plus a `test__` collection; pass = `sync_check` exit 0 and one smoke question answered. Git-held `manifest.csv` plus Storage PDFs form the recovery set.
- Production answer path has no checker call (V6), so a Grounding Check outage cannot degrade the demo; a missing-corpus or empty-retrieval case yields the refusal text, not an error.

## UX & Interaction Patterns

- No per-claim trust badges; each Claim shows only its clickable Citation. The answer-level label carries a scope note for the check mark.
- The only other UI is the optional read-only `/eval` dashboard over the eval tables; it must never block the epic.

## Cross-Story Dependencies

- Epic 4 depends on Epic 3 (the `/v1/ask` endpoint, presets, status, grounding, contracts) and Epic 2 (frozen corpus versions).
- Within the epic: 4.1 is the base for all. 4.2, 4.3, 4.5, 4.7 need 4.1; 4.4 needs 4.1 and 4.2; 4.4d needs 4.4; 4.5 needs 4.4d (grades the `V6_shadow` Dev run, whose Claims are V6's shown claims, with checker verdicts in the key file); 4.6 needs 4.1-4.5 and corpus freeze 2.9b. 4.4d's Dev runs of V6 and V6_shadow reuse the B_prompt cache for retrieval and generation.
- 4.4's original V5b-vs-baselines comparison is superseded by the D8 pairs above; code for V5a/V5b is kept as an ablation.
- Story 2.10 (capacity measurement) moved into 4.7. Epic 3 owns the week-4 latency measurement and article-mode Recall scorer; Epic 4 adds per-arm percentiles, cold start and remaining metrics.
- Epics 5 and 6 (thesis phase) reuse this harness and grading tool; `V6_v4` is added in 4.4d but used only there. The corpus v2 Test experiment is separate from the 4.6 confirmatory run.
