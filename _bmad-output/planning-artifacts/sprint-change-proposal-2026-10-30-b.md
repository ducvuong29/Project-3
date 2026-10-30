# Sprint Change Proposal — Remove V1a, V1b and V2 (second reduction)

Date: 2026-10-30 · Requested by: Vượng (owner) · Mode: batch, owner pre-approved · Scope class: **Moderate**

## 1. Issue summary

The first reduction (`sprint-change-proposal-2026-10-30.md`) stopped *measuring* V1a, V1b and V2 on the Test Set but kept them as presets with Dev retrieval-only runs, so the work to build and maintain them did not shrink: Story 3.4 still built two extra layouts, Story 3.5 still carried a separate V2 rung, the seed still built four chunk sets, and the preset count only dropped from 17 to 14. The owner's intent was to reduce work, not only reporting.

## 2. Decision (owner)

1. **Remove V1a, V1b and V2** as presets and as measurement points, including the retrieval-only Dev runs.
2. **V3 carries their components:** per-Article chunks with breadcrumb (`article_bc`), hybrid dense + BM25 with RRF, rerank, and the question-date window (`version_select`).
3. **Ladder:** V0, V3, V4 (thesis phase), V5a, V5b. **Presets 17 → 11:** B0, V0, V3, V4, V5a, V5b, `prod`, `B_thr`, `B_prompt`, `V5a_v4`, `V5b_v4`.
4. **Chunk sets built by the seed: 4 → 2** (`fixed/word`, `article_bc/word`). `article/word` and `article_bc/syllable` are no longer built.
5. **Honest attribution:** the report states that the gain of V3 over V0 is not attributed to single components (chunking, breadcrumb, sparse leg, RRF, word segmentation, rerank, date window).
6. **Unchanged:** V5a/V5b, B0, B-thr, B-prompt, B1, AI-judge grading, product scope.

## 3. Impact

| Artifact | Change |
|---|---|
| `project-compass.md` | Evidence row, features-per-Rung row, hybrid row, protocol row, week-6 checkpoint, SM-4, change log |
| PRD | §1 evidence, UJ-3, §4 (protocol note, ladder table, features per Rung, hybrid bullets, pairs), §9.1, §7 week 6 and BM25 validation, §9.2, §12 item 8, §13, change log |
| `addendum.md` | §A1/A2, §C (protocol note, token budget V0 and V3, feature switch-on, ladder rows), §E4, §E5, change log |
| `ARCHITECTURE-SPINE.md` | AD-1 preset list and descriptions, AD-6/8/9 bindings, Ask Pipeline table, Open Issues item 3, change log |
| `epics.md` | Inventory ladder, AD-1, pipeline table, Story 3.2 (11 presets, new ACs), Story 3.4 and 3.5 rewritten and renamed, Story 4.2/4.6 wording, Story 5.x flag wording |
| `sprint-status.yaml` | Two keys renamed (backlog stories): `3-4-layout-selection-question-date-window-domain-filter`, `3-5-hybrid-retrieval-bm25-validation` |
| Code | **Not changed here.** Story 3.2 gets the first tasks: drop `B2`, `V1a`, `V1a_nofeat`, `V1b`, `V2`, `V2_syl` from the `Rung` enum and regenerate `openapi.json` and `api-types.ts`; reduce `SEED_LAYOUTS` in `api/rag/ingest/stages.py` to the two chunk sets and update `seed_corpus.py`, `freeze_corpus.py`, `restore_corpus.py` and their tests |
| Story 2.10 spec (untracked, owner is writing it) | Capacity measurement should cover 2 chunk sets, not 4. **Not edited here** |

## 4. Recommended approach

Direct adjustment. Risk: low-medium. Epic 2 code that builds four chunk sets still works and is only trimmed in Story 3.2, so nothing breaks in the meantime; the cost is a small amount of wasted indexing until then. Story estimates were re-numbered on 2026-10-30 as reasoned judgement, not measurement: 3.2 ~1.5 → ~2 days (enum and `SEED_LAYOUTS` cleanup), 3.4 ~3 → ~2.5 days, 3.5 ~2.5 → ~2 days. All other Epic 3–6 estimates are unchanged; re-check them with the week-4 measurements.

## 5. Handoff

Developer agent: Story 3.2 first tasks (enum, `SEED_LAYOUTS`), then Stories 3.4 and 3.5 in the reduced scope. Owner: update the 2.10 spec to 2 chunk sets before executing it.

Success criteria: no document lists V1a, V1b or V2 as a live preset; all documents say 11 presets, 2 chunk sets, 4 reported points; frozen eval artifacts untouched.
