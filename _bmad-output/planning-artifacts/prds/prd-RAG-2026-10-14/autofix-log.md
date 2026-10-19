# Autofix log (2026-10-15)

Scope: mechanical fixes to `prd.md` and `addendum.md`. Review IDs refer to `review-edge-consistency.md` (E-n) and `review-rubric.md` (R-). FR/section numbers were checked against the current PRD (§8 Compliance, §10 Non-Goals, §11 Success Metrics, §12 Open Questions, §13 Assumptions Index).

## Fixes applied: prd.md

| ID | Change |
|---|---|
| E-22 | FR-2: "Everything after chunking is identical" replaced by shared code path for Retrieval/generation/Grounding Check, with Effective Status, Cross-reference following and version handling Legal-Document-only |
| E-24 | FR-23 retitled "Degraded mode when reranking is unavailable"; says the flag appears in the run record (FR-24) |
| E-26 | §7: added "Known limitation, missing exceptions" bullet (mitigations FR-2/13/15, measured by SM-7) |
| E-29 | FR-24 record now includes per-step timings and token counts (needed for SM-9) |
| E-50 | FR-24: runs go "against the frozen Shared Corpus" |
| E-35 | UJ-1 "Realizes FR-5, FR-6, FR-10 through FR-18, FR-20 and FR-21" |
| E-36 | SM-3 renamed SM-C1 (counter-metrics, FR-17 "Measured by", §7 asymmetric-cost bullet) |
| E-38 | §9.3: removed pointer to the memlog ("tradeoffs were recorded on 2026-10-14") |
| E-39 | Glossary discipline: UJ-3 "rung" to "Rung" (x2); §2.2 "scanned or image-only documents" to "PDFs"; §5.2 "In-force status" to "Effective Status"; §9.2 "scanned corpus files" to "scanned Shared Corpus Documents" |
| E-40 | Glossary: Shared Corpus "(41 indexed, 6 scanned and not yet indexed, FR-1)"; added Project 3 / Thesis phase, Known-exceptions list, Degraded, Document detail page, Conversation (also R "domain terms not in Glossary") |
| E-41 | Glossary: Document no longer circular ("one Shared Corpus file or one uploaded file") |
| E-42 / R NFR-4 | NFR-4 baseline sentence reordered (1024-dim halfvec is about one third of the 200-350 MB for 1536-dim) |
| E-43 | FR-10 Coverage: added "except when the Grounding Check is unavailable (FR-16)" |
| E-44 | §9.2: contextual retrieval limited to "only if error analysis after V3 shows missing context (addendum §C)" |
| E-53 | FR-27 computed list: added share of Partially grounded answers, answer length and Claim count (SM-C2, SM-C3) |
| R SM-6 | SM-6 restates the FR-4 exception (selected by FR-18 with a Version Note) |
| R NFR-3 | NFR-3 now carries the 20-30 USD budget and hard provider cap (value from addendum §B) |
| R NFR-6 | NFR-6 made testable ("generator can be swapped by configuration alone") |
| R SM-C1 | Rationale reworded: 10% is a chosen target, 2:1 is its rationale, not a measurement |
| R FR-14 | Added test method (Claim log; SM-5 on the graded sample) |
| R error copy | FR-21: Vietnamese user-facing strings owned by `bmad-ux` |

## Fixes applied: addendum.md

| ID | Change |
|---|---|
| Task 2a | §C rewritten: cumulative ladder; V5a (observe-only) / V5b; Baseline Arm B0; per-Rung factor table (primary change, secondary factors, production features); fixed token budget across V0-V1b; paired-test method (McNemar for binary, paired bootstrap for continuous, pairs fixed in advance). "Candidate extra arms" and contextual-retrieval paragraph kept |
| Task 2b | Removed "Each Rung changes exactly one factor" |
| Task 2b | §B eval judge: LLM judge from a third family (different from generator and Grounding Check); Vuong is primary human grader with an optional second grader on a 20% overlap (was "only human grader", which contradicted FR-28); RAGAS model rule added |
| E-46 | §A Python line updated (contract in §E, Python parse worker is a gated thesis option) |
| E-47 | §E record fields add Question Parts (with Part attribution) and degraded flag |
| E-48 | §G: added "Source reports:" lead-in |
| sweep | §D "47 corpus PDFs" changed to "41 indexed corpus PDFs" |

Checked in addendum: no "run twice" Test Set wording and no stale FR numbers were present (FR-6, FR-10, FR-27, FR-28 references are correct), so no change was needed there.

## Skipped: already resolved by the rewrite

E-3 (FR-18 unverified/Basic Mode and slip row), E-4 (FR-19 ref in §4), E-12 (corpus vs Searchable Documents), E-13 (UJ-2 Realizes), E-14 (FR-15 point 3), E-20 (stateless vs history), E-28 (SM-2 16/18 CI), E-32 (judge family), E-34 (§4 pointer), E-37 (OQ1), E-51 (assumptions: inline tags and §13 index match both directions, 20 tags/20 index lines). Rubric: FR-17 testability, SM-2/SM-3 status mapping, Recall@5 dedupe, SM-1 small sample, FR-19/FR-20 contradiction, Notebook-less history scope, unverified Trust Summary, ladder feature coverage, comprehension check, launch readiness, SM-2 arithmetic, "Open Question" references (none exist).

## Needs a decision (not changed)

1. E-24: should the *degraded* flag be shown to Users, or stay run-record only? (FR-23 old title said "transparency".)
2. Addendum §C feature matrix: FR-11/13/15/18 are off on B0-V4 and switched on together at V5a (proposed default, so V3 vs V5a measures the four features together). Confirm or choose per-feature Rungs.
3. E-31 / R slip row 2: Citation line when metadata fields are empty (slip item 2 leaves them blank).
4. E-30: does the Non-Goal "no review of a User's own contract" need runtime enforcement beyond the FR-15 reminder?
5. E-17: classification rule and User override for Legal vs Basic Mode detection.
6. E-18: Shared Corpus Effective Status changes over time and a "not yet in force" value.
7. E-19 / E-49: maximum Question length, maximum Question Parts, and fallback when the Question-part split fails.
8. R: p95/timeout for NFR-2 and a [NOTE FOR PM] on gate-before-display latency tension; FR-7 extraction accuracy target; FR-2 tiny-Clause merge threshold.

Also open (lower priority): E-45 (NFR-3 hosting terms note), E-52 (model ID naming `deepseek-flash` vs `deepseek-v4-pro`), E-54 (title uses "Trust Labels"), R Vision slogan (delete or tie to 2:1), R "Open Questions that are not questions", R separate Assumptions from Delegated-to-UX, R SM-5 grader not stated, E-33 (third-party processing in NFR-1; largely covered by FR-23a and §8), E-21 UJ-1 Resolution dependence on FR-20 / slip row 5, E-25 (memlog note on UJ-1 Q3), E-9/E-7 style items already in the rewrite.
