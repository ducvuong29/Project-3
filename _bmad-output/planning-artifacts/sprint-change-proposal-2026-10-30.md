# Sprint Change Proposal — Reduce the evaluation protocol to four comparison points

Date: 2026-10-30 · Requested by: Vượng (owner) · Mode: batch, owner pre-approved ("sửa ngay đi") · Scope class: **Moderate** (planning-doc replan, no code built yet in the affected epics)

## 1. Issue summary

The cumulative Ablation Ladder (V0 → V1a → V1b → V2 → V3 → V5a/V5b) plus extra arms (B2, `V2_syl`, `V1a_nofeat`) spends evaluation time on attributing small gains to single techniques. With 63 Test unanswerable items (CI ≈ ±9) adjacent-rung differences cannot be resolved, and the effects of hybrid search, RRF and reranking are already documented in the literature. The thesis claim is V5 (per-claim Grounding Check), not retrieval ablation.

Evidence: Epics 3 and 4 are fully in `backlog` (sprint-status.yaml, 2026-10-28); Epic 2 is finished apart from Story 2.10 (measurement spec only). No ladder code is built.

## 2. Decision (owner)

1. **Four reported comparison points on the Test Set:** B0 (closed-book), V0 (basic RAG: fixed chunks, dense only), V3 (advanced retrieval: per-Article chunks with breadcrumb + hybrid dense+BM25 with RRF + rerank), V5 (V5a observe, V5b enforce). Plus the two cheap refusal baselines B-thr and B-prompt, and the manual commercial case study B1.
2. **V1a, V1b, V2 stay as presets but become Dev-only retrieval-only diagnostics.** They are descriptive, run without any LLM call, are not Test-run, and are not pre-registered pairs. The retrieval gate already exists, so the cost is near zero.
3. **Removed:** `V2_syl`, `V1a_nofeat` and `B2` (preset, arm, runs, comparisons, `b2_generator`). Presets: 17 → 14.
4. **Unchanged:** V5a/V5b and SM-1 grading, B-thr, B-prompt, B1, all FR/NFR product behavior, the UI scope, FR-13/FR-18 pre-cuts (2026-10-22), RAGAS policy (milestones only, slip #7).
5. **No new feature.** The "tap a claim to see the exact cited Clause" experience is already in scope (Story 3.12, UX-DR7, FR-14); it is not added again.

## 3. Impact

| Artifact | Impact |
|---|---|
| `project-compass.md` | Evidence table row, decision rows (ladder, baselines, V2), never-cut list, glossary, new decision row |
| PRD (`prd.md`) | §3 glossary (Baseline Arm), §4 ladder (tags, B2, `V2_syl`, comparison pairs, feature runs), §7 never-cut, SM-9, FR-27 refs, §12 resolved notes, change log |
| `addendum.md` | §A2 `V2_syl` mentions, §C ladder rows and pairs, §E cost note, change log |
| `ARCHITECTURE-SPINE.md` | AD-1 preset list, Ask-pipeline table, `V2_syl` open-issue text, change log |
| `epics.md` | Requirement inventory (SM-9, ladder, pairs, never-cut), AD-1, pipeline table, Stories 3.2, 3.4, 3.5, 3.6 note, 4.2, 4.3, 4.6, coverage line |
| `sprint-status.yaml` | No story added or removed; no key change |
| UX docs | None |
| **Code** | `api/rag/contracts.py` `Rung` enum (Story 1.3, done) still lists `B2`, `V1a_nofeat`, `V2_syl`; generated `api/openapi.json` and `web/lib/api-types.ts` mirror it. **Not changed in this proposal.** Story 3.2 gets an AC and a first task to remove the three members and regenerate (CI contract diff) |

Epic impact: Epic 3 (presets, V1a/V1b/V2 stories shrink), Epic 4 (comparison plan, cost table, Test plan 13 → 7 configurations). Epics 1, 2, 5, 6 unaffected.

## 4. Recommended approach

Direct adjustment of planning documents. Names of presets that remain are not changed (no `V3` → `Advanced` rename), to keep the 200+ references in `epics.md` valid. The budget table in addendum §E5 is **not recomputed**: the new configuration count is stated, and the figures are marked to be re-estimated at the week-4 checkpoint (OQ10), because no measured token cost exists yet.

Risk: low. Effort: documents only. Timeline: saves the V2_syl / V1a_nofeat / B2 runs and their grading on the schedule; Test run drops from 13 to 7 configurations.

## 5. Handoff

Moderate scope → Developer agent for the doc edits (done in this run) and Story 3.2 for the enum cleanup. Success criteria: no document lists B2, `V2_syl` or `V1a_nofeat` as a live arm; all documents agree on "four comparison points" and "14 presets"; `verify_freeze.py` and the root test suite unaffected (no frozen eval artifact is touched).
