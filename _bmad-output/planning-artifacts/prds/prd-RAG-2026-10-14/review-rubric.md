# PRD Quality Review — Vietnamese Legal RAG with Trust Labels

## Overall verdict
This is a strong PRD for its stakes. It has a specific thesis (never show an unsupported claim, and name what is missing), a visible honest-slip plan, pre-registered metrics with counter-metrics, and a clean split between the PRD and the addendum. The main risk sits at the core differentiator: the Answer Status rules (FR-17) and the metrics that grade them (SM-2/SM-3) are not yet operationally testable, and the Ablation Ladder's "one factor per Rung" claim does not cover several features the FRs add. A handful of ambiguities (Notebook vs Shared Corpus scoping, stateless server vs stored history) will leak into UX and architecture if left as is.

## Decision-readiness — strong
Decisions are stated as decisions. The §7 slip table names what each cut gives up ("Only *in force* law is cited, so SM-6 still holds. 'Ask about old law, get old law' is not built"). The "Never cut" list and the week-4 and week-6 checkpoints are real commitments. The deciding question in FR-17 ("absent from the law, or absent from the corpus?") is a clear stance. The Open Questions are mostly genuinely open and are routed to a named owner (architecture, bake-off, epics). The weak points are that `[NOTE FOR PM]` appears once (§5.8), and only to delegate ownership. The real tensions go unflagged: the 10-week solo scope against 29 FRs, and gate-before-display latency against NFR-2.

### Findings
- **medium** Real tensions are not called out (§5.8, §7, NFR-2). The only `[NOTE FOR PM]` is a delegation to bmad-ux. FR-10 ("answer text is displayed only after the Grounding Check has finished") plus one retry (FR-16) is in direct tension with "≤ 20 s p50", and the PRD does not say so. *Fix:* add a `[NOTE FOR PM]` stating which wins if they collide, for example "latency is the trade for no unchecked text, so the p95 target is relaxed".
- **low** Some Open Questions are not questions (§11 Q1, Q9). Q1 is "Input for epics" and Q9 is "to be decided by the bake-offs". *Fix:* move them to a "Deferred to downstream" list so the open count reflects real blockers.

## Substance over theater — strong
There is no persona theater: Lan drives concrete decisions (the Điều 116 labelling, the court-fee Gap Statement, the unverified-decree Citation line), and Vượng as Operator drives the eval FRs. The Vision is specific to Vietnamese legal RAG with per-part honesty and could not be swapped into another PRD. The novelty claim is deliberately kept out of the Vision (logged decision). The NFRs mostly carry numbers (<3 s, 50 MB, 500 MB limits). The weaker items are NFR-3 and NFR-6.

### Findings
- **low** NFR-3 and NFR-6 are thin (§6). NFR-3 "runs on free tiers… plus pay-per-use model APIs" has no figure in the PRD. The 20–30 USD cap and the hard provider limits live only in addendum §B. NFR-6 "every model provider sits behind an adapter" is a design rule with no verifiable consequence. *Fix:* put the budget cap into NFR-3, and restate NFR-6 as a testable swap, for example "the generator can be swapped by config alone".
- **low** The Vision slogan "no option is perfect, only one that fits an acceptable level of risk" (§1) is decoration. The concrete risk stance is already in §7 and SM-3. *Fix:* delete it, or tie it to the 2:1 cost assumption.

## Strategic coherence — adequate
The thesis is coherent: honest, part-by-part grounding for Vietnamese law, measured by an ablation. The SMs validate the thesis (SM-1, SM-2 and SM-3 form a proper trade-off triangle), and counter-metrics exist. The MVP kind is a mix of an experiment and a product, and §7's "Never cut" list makes the floor explicit. The gap is that the Vision's bet is that a citizen can tell "at a glance" what to rely on. No metric or check validates that bet. The memlog lists user-named risks (jargon, label fatigue, false certainty from citations), but only label fatigue has a monitor (SM-C2).

### Findings
- **medium** Nothing validates that the Trust Summary is understood (§1, §10). All SMs are system-quality. There is no comprehension check, however small, of the kind "n people can say which part of an answer is unsupported". *Fix:* add one secondary SM or a small thesis-phase check (5–10 non-technical people shown 6 answers). Alternatively, state in §9.3 that comprehension is out of scope, and why.
- **medium** The "deploy to real citizens later" intent is not bounded (§1, §7, §8, §11 Q10). The Vision targets citizens and the history stores divorce-related questions, which are sensitive personal data. Data retention (Q10) is open. There are no per-user quotas against pay-per-use APIs, no upload-count limit (FR-6 has only a per-file limit), and no mention of Vietnamese personal-data rules. *Fix:* add a "Launch readiness (post-thesis)" Non-Goal or constraint listing these items, or move Q10 to a stated v1 default such as "delete account removes everything".
- **medium** The unverified-source case is not reflected in the Trust Summary (FR-8, FR-17). An answer supported only by an *unverified* upload can be ✅ *Đủ căn cứ*, with the caveat only in a "small line" on the Citation. The Citation line is a logged decision. The open point is the label semantics, which FR-17 does not cover. *Fix:* state explicitly whether an unverified-only basis can yield ✅, and if so, record it as a known limitation.
- **low** SM-3's ≤10% looks derived from SM-1's ≤5% and the 2:1 cost (§7, §10). The 2:1 figure is tagged as an assumption, but SM-3's rationale then "rests on" it, which is circular. *Fix:* say outright that 5% and 10% are chosen targets and the 2:1 figure is a rationalization.

## Done-ness clarity — adequate
Most FRs have a "Consequences (testable)" block, and many are crisp (FR-3 fingerprint, FR-5 cross-tenant test, FR-6 rejection messages, FR-16 verdict logging, FR-29 two runs). The weak spots are FR-17, FR-19, FR-20 and a few untested adjectives. FR-17 is the core differentiator and the hardest to test.

### Findings
- **high** FR-17's deciding rule cannot be executed or tested as written (§5.5 FR-17). "Only the second lowers the Answer Status" requires the system to know whether a gap is "absent from the law" or "absent from the corpus". At runtime it can only see that retrieval found nothing. The PRD does not say how the pipeline decides (Dev Set gold labels? an LLM judgement? a rule?). It also leaves undefined the case where some Claims of a Question Part pass and others are dropped. Is the status Partially grounded, and does the Gap Statement name a dropped Claim (as the Glossary says) or a whole part? *Fix:* add testable consequences, for example "for each Dev Set question the gold has an expected status", define the runtime decision rule, and add one line on the partially dropped part.
- **medium** FR-20 has no consequences, and FR-19 and FR-9 are weak (§5.7, §5.2). FR-20 is a bare sentence ("see and reopen past conversations per Notebook"). FR-19's behavior is only "answered using the last 3 turns". FR-9 is testable but omits what happens to a Notebook's history when its Documents are deleted. *Fix:* add one verifiable consequence each.
- **medium** Several metrics-bearing FRs have no bound (FR-2, FR-7, FR-11, FR-15). "tiny Clauses are merged" has no threshold. FR-7 extraction has no accuracy target ("when present"). FR-11 and FR-15 report SM-10 and SM-7 with no target (SM-7 is explicitly untargeted). *Fix:* give the merge threshold, and give FR-7 an extraction-accuracy target on the corpus metadata (for example "≥ 90% on the 41 indexed Documents"). Keep SM-7 and SM-10 as reported-only but say so in the FRs.
- **medium** NFR-2 states only a p50 and rests on an unresolved assumption (§6). With a gate-before-display design and a retry, the tail matters most to the user. *Fix:* add a p95 bound or a hard timeout behavior ("after N s show the progress message and the timeout state").
- **low** FR-14's "Every sentence stating a legal rule has at least one Citation" has no stated test method (§5.4). *Fix:* say it is verified by the Claim-extraction log, or by SM-5 on the graded sample.
- **low** Unspecified user-facing error copy (FR-16 "could not verify, please try again", FR-6 messages) is in English, though FR-21 says all UI text is Vietnamese. *Fix:* provide the Vietnamese strings, or state that bmad-ux owns them.

## Scope honesty — strong
This dimension is a standout. §8 Non-Goals are concrete, §9.2 and §9.3 carry deferrals with reasons, the known-exceptions list in FR-1 is honest, and the corpus-as-issued limitation and the BLDS 2005 and HNGĐ 2000 traps are disclosed. The Assumptions Index is complete (13 inline, 13 indexed). Open-items density is high (10 Open Questions, 13 assumptions), but it is proportionate: most are routed to architecture or to pending data review, and the stakes are academic. The exception is Q10 (data retention), which should be settled before any real deployment.

### Findings
- **low** Some `[ASSUMPTION]` tags are really decisions or delegations (FR-14, FR-15 "for UX"; FR-16 "one retry"; FR-19). That dilutes the signal of the index. *Fix:* separate "Assumptions" from "Delegated to UX/architecture".
- **low** Slip item 4 cuts automatic metadata extraction (FR-7), but UJ-2's step 2 and FR-8's Citation line depend on it (§7 vs §2.3). *Fix:* add one sentence to UJ-2 or FR-8 saying what the Citation line shows when the fields are empty.

## Downstream usability — adequate
Glossary use is mostly disciplined, and IDs are contiguous (FR-1 to FR-29, NFR-1 to NFR-7, UJ-1 to UJ-3). The addendum correctly takes the architecture depth. Gaps are in places UX and the epics would stumble.

### Findings
- **medium** Question scope outside a Notebook is ambiguous (§3 Notebook, UJ-1 entry state, FR-10, FR-20). Lan "lands in the Shared Corpus with no Notebook documents", and FR-10 allows a Question "in the Shared Corpus or a Notebook". But the Glossary says a Question "asked in a Notebook searches the Shared Corpus plus that Notebook's Documents", and FR-20 stores history "per Notebook". Where does a Shared Corpus-only conversation live? The Notebook count is an assumption. *Fix:* state whether every User has a default Notebook, or define Shared-Corpus-only conversations and where their history goes.
- **medium** FR-19 and FR-20 appear to contradict each other (§5.7). "The server keeps no conversation state" against "see and reopen past conversations", visible to the owner and presumably across devices. Addendum A says "A stateless streaming API". *Fix:* say "the answer pipeline is stateless per request; conversation history is stored as owner-scoped data".
- **medium** The Ablation Ladder does not cover every pipeline feature (§4, FR-11, FR-13, FR-15, FR-18). The Glossary says each Rung "changes exactly one factor", but question-part splitting (FR-11), Cross-reference expansion (FR-13), exception prompting (FR-15), version selection (FR-18) and the Gap Statement logic are not mapped to any Rung. V5 bundles three things (Grounding Check, Answer Status, refusal). If these arrive inside V5, V5 changes many factors and SM-9 cannot attribute them. If they exist from V0, say so. *Fix:* add a column "present from Rung" for each such feature, and add FR-13 as its own Rung or optional arm.
- **low** Journey-to-FR traceability is incomplete (UJ-1, UJ-2). UJ-1 says it realizes "FR-10 through FR-18" but also shows sign-up (FR-5), the scan-rejection edge (FR-6), history (FR-20) and the phone layout (FR-21). UJ-2 lists "FR-13", which is same-Document Cross-reference following and has no visible role in the journey, while FR-14, FR-8 and FR-18 (the unverified-decree rule) do. *Fix:* correct the "Realizes" lines.
- **low** Domain terms used but not in the Glossary: "Project 3", "thesis phase", "known-exceptions list", "degraded", "conversation". *Fix:* add one-line entries ("Project 3 = the 10-week IT3943 build; thesis phase = the 5–6 week follow-on").

## Shape fit — strong
A consumer-facing product with a research layer: UJ-1 and UJ-2 carry named protagonists, and UJ-3 is a compact, justified Operator journey (not overhead). The FR count is high for a solo 10-week build, but the slip order explicitly accounts for that. A solo/hobby project "rigor light" does not apply here, because the real-deployment intent justifies the traceability. Only the schedule feasibility is at risk, and §7 handles it honestly.

### Findings
- **medium** Success metrics are underspecified in ways that decide pass or fail (§10, FR-12, FR-27).
  - SM-2 and SM-3 do not say how they map to Answer Status. Is a correct refusal only ❌ *Refused*, or does ⚠️ on an unanswerable question count? Is a false refusal only ❌, or also a ⚠️ on a fully answerable question? This is the **high**-impact part of this finding for the thesis claim, because the labels are the product.
  - Recall@5 is "per Article" but a hit is "a Chunk… overlaps the gold Article" (FR-12). V0 chunks can span Articles and V1b can split an Article into several Chunks, so top-5 Chunks vs top-5 distinct Articles is not pinned. That changes the ablation's headline delta.
  - SM-1 and SM-5 are graded on a 50–100 answer sample (FR-28). At 50 answers, ≤5% means at most 2 failures, and the confidence interval is wide. The PRD acknowledges the problem for SM-2 but not for SM-1.
  - SM-5 is "graded at Article level" with no stated grader.
  *Fix:* add a three-row mapping table (question type x Answer Status -> counts as correct, false refusal, or neither), fix the Recall@5 dedupe unit, and add a one-line small-sample note to SM-1.

## Mechanical notes
- **Assumptions Index roundtrip:** clean. All 13 inline tags appear in §12 and vice versa.
- **IDs:** FR-1..29, NFR-1..7 and UJ-1..3 are contiguous and unique, and cross-references resolve. SM numbering is irregular: SM-3 sits under "Counter-metrics" between SM-C2 and SM-C3, and there is no SM-C1. *Fix:* rename SM-3 to SM-C1, or renumber.
- **SM-6 vs FR-4:** SM-6 says "0", while FR-4 has the exception "unless FR-18 selected that Document and showed a Version Note". *Fix:* restate the exception in SM-6.
- **SM-2 arithmetic:** the target is 16/18 but the confidence-interval note uses "15/18" (about 61–94%). For 16/18 the interval is roughly 67–97%. Also, "keep the same percentages" if the denominators change raises the bar (88.9% of 17 means 16/17). *Fix:* use 16/18 in the note and say whether the target is a rate or a count.
- **NFR-4 wording:** "roughly 1/3 of the size at 1536 full precision, which would be ~200–350 MB with HNSW" reads as if 200–350 MB is the baseline. It refers to the 1536-dimension case. *Fix:* reorder the sentence.
- **NFR-7** is an operational procedure ("woken before every demo"), not a requirement. It is fine as a constraint, but it belongs in the addendum or the runbook.
- **UJ protagonists:** UJ-1 and UJ-2 (Lan) and UJ-3 (Vượng) all have inline context. UJ-1 step 3 is knowingly stale after the thesis-phase OCR (§9.2). That is already flagged in the PRD, so no action beyond keeping the note.
- **Required sections:** present for the agreed stakes. A tail "Launch readiness" item is the only suggested addition (see Strategic coherence).
