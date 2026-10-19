# Polish log: prd.md (bmad-review lenses: structure, prose)

Purpose read: this PRD exists to help the builder, thesis reviewers and downstream BMad workflows agree on what the product must do and how success is measured. Model: Strategic/Context (Pyramid). The document is already well organized; both passes found little that is safe to change.

## Structure lens
Applied: 0 (no safe structural fix needed).
Skipped (would change meaning, require renumbering, or delete content):
1. FR-10a sits before FR-10 in section 5.2 but concerns asking; moving it needs renumbering.
2. Section 3 "Shared Corpus" states the 6 scanned, unindexed files twice (in the lead line and a bullet); merging would delete content.
3. FR-20 has no "Consequences (testable)" block and FR-1 has no lead sentence; adding them would add content.
4. UJ-3 uses a flat bullet shape, unlike the labeled shape of UJ-1 and UJ-2; relabeling would add content.
5. Section 13 index lists items in a different order from the document (FR-10 after FR-10a); left as is.

## Prose lens
Applied: 2
1. Section 7, asymmetric error cost: "treated as costing about twice as much as a refusal" became "treated as about twice as costly as a refusal" (concision; the 2:1 ratio is unchanged).
2. Section 11 targets: "labelled" became "labeled" (US spelling, consistent with the rest of the document).
Skipped:
1. SM-2 Context (RGB, [R3]): the clause "judged leniently by ChatGPT ... by 2023-era models ... answering alone" is ambiguous; a rewrite would have to guess the meaning. Needs the author.
2. FR-18 `[ASSUMPTION: citation behaviour]` uses UK spelling inside an ASSUMPTION tag; tags are not to be edited.
3. FR-16 quotes an English UI message ("could not verify, please try again") while FR-21 says UI text is Vietnamese; FR-21 says exact strings are owned by bmad-ux, so left as is.
