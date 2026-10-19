# Edge-case and consistency review: prd.md + addendum.md vs .memlog.md

Reviewed 2026-10-14. Read-only review; nothing outside this file was changed.
Legend: **[M]** = safe mechanical autofix (wording/reference fix with no product decision). **[J]** = needs a product decision first. Fix text is quoted so it can be pasted.

Totals: 54 findings. Critical 2, high 10, medium 21, low 21. Mechanical autofixes 28.

Section (e) result: the Assumptions Index (§12) and the inline `[ASSUMPTION]` tags match in both directions (13 tags, 13 index lines; the 14th grep hit is the §0 sentence). Finding 51 lists assumptions that the fixes below will add.

---

## CRITICAL

**1. [J] Citation can point to a different Chunk than the one the Grounding Check verified.**
Location: FR-14, FR-16.
Issue: FR-16 logs "supporting Chunk IDs" per Claim, but nothing requires the displayed Citation to be derived from them. A generator-written Citation (Article X) can sit next to a Claim that the checker passed against Chunk Y. SM-1 grades "supported by its cited source", so the runtime would not enforce what the metric measures. This breaks the core promise.
Fix: add to FR-16 consequences: "The Citation shown after a Grounded Claim is built from the Chunk IDs the Grounding Check returned as support for that Claim, never from the generator's own reference. If the generator's cited Article is not among the supporting Chunks, the Citation is replaced by the supporting one; if the check returns no supporting Chunk, the Claim is dropped." Add to FR-14: "Citation precision (SM-5) is measured on the displayed Citation."

**2. [J] Answer Status is undefined when a Claim is dropped inside an otherwise answered part, and for single-part Questions.**
Location: §5.5 description, FR-17, FR-10, glossary "Gap Statement".
Issue: the core rule says a failing Claim is removed and a Gap Statement names it ("a Question Part, or a dropped Claim"). FR-17 defines Partially grounded only by Question Parts ("at least one Question Part is answered, and at least one has no supporting provision"). A part with 3 Claims, 1 dropped, is "answered by Grounded Claims", so the status would be Fully grounded next to a Gap Statement. With a single-part Question, Partial cannot occur at all. The Refused definition ("no relevant provision is found") also misses the case where provisions are found but every Claim fails.
Fix, replace the three FR-17 bullets with:
- "**Fully grounded:** every Question Part is answered by Grounded Claims and no Gap Statement is shown (a part where the law itself leaves the matter to agreement or the court counts as answered if that rule is cited, e.g. Điều 116)."
- "**Partially grounded:** at least one Grounded Claim is shown and at least one Gap Statement is shown, whether for a whole Question Part or for a dropped Claim."
- "**Refused:** no Grounded Claim remains for any Question Part, whether because nothing relevant was retrieved or because every Claim failed the Grounding Check."
- Add: "A single-part Question is one Question Part, so its status is Fully grounded, Partially grounded (a Claim was dropped) or Refused."
Also add "dropped Claim" to the SM-2 definition of correct refusal: a partial answer to an unanswerable Question does not count as a correct refusal.

---

## HIGH

**3. [M] FR-18 "only in force" contradicts FR-8 and UJ-2 (unverified uploads and Basic Mode have no in-force status).**
Location: FR-18 bullet 1; §7 slip row 2.
Issue: "Without a time signal, only *in force* Documents are cited." An uploaded decree is *unverified* (FR-8) and is cited in UJ-2. Basic Mode Documents have no Effective Status at all.
Fix FR-18 bullet 1: "Without a time signal, no *repealed/replaced* Document is cited. *In force* and *unverified* Documents may be cited, and Basic Mode Documents are outside Effective Status rules."
Fix slip row 2, "What remains": "No *repealed/replaced* Document is cited, so SM-6 still holds. ..."

**4. [M] Broken reference: follow-up handling points to FR-18.**
Location: §4, last paragraph.
Issue: "follow-up questions use the minimal handling in FR-18". Follow-ups are FR-19; FR-18 is law version handling.
Fix: "...use the minimal handling in FR-19."

**5. [J] Deleting a Document that is cited in past conversation history.**
Location: FR-9, FR-14, FR-20.
Issue: FR-9 says a deleted Document "no longer appears in retrieval or Citations" (hard delete), but FR-20 lets Users reopen past conversations that contain those Citations, and FR-14 says opening a Citation shows the Article text. The Chunks are gone, so the Citations dangle.
Fix, add to FR-9: "Past answers keep their text and Trust Summary. A Citation to a deleted Document is shown as 'Tài liệu đã bị xóa' and cannot be opened. `[ASSUMPTION: history keeps the answer text]`" (Alternative: delete the answers that cite it. Decide, and add the choice to §12.)

**6. [J] Empty or irrelevant retrieval; how "no relevant provision" is decided.**
Location: FR-17 Refused, FR-12, addendum §C (retrieval floor is only a candidate arm).
Issue: vector search always returns top-k, so "no relevant provision is found" has no operational test. Behaviour for zero candidates, for gibberish, and for a Question made only of stopwords is unspecified.
Fix, add to FR-17: "If retrieval returns no candidate, or generation produces no Claim, the answer is Refused without calling the generator. If candidates exist, relevance is decided by the Grounding Check alone: Refused means no Grounded Claim remains. (A pre-LLM similarity floor is an optional Rung.)"

**7. [J] Concurrent uploads and storage limits (NFR-4) have no behaviour.**
Location: FR-6, NFR-4, OQ4.
Issue: NFR-4 is a capacity note, not a requirement. There is no per-User or global quota, no rule for what happens at ~500 MB database / storage, and no atomic check, so two parallel 50 MB uploads can both pass and exceed the limit. A failed run could also leave partial Chunks.
Fix, add to FR-6 consequences: "Each User has an upload quota `[ASSUMPTION: e.g. 3 Documents or 100 MB per User]`. Before processing starts, the system reserves the space needed. If the reserve would push storage above the global cap, the upload is rejected with a message that the system is full, and the Shared Corpus keeps reserved headroom. A *failed* upload leaves no Document, file or Chunks behind. Concurrent uploads by one User are processed one at a time." Add an NFR for upload processing time (see finding 33 of addendum §D) and link OQ4 to this quota.

**8. [J] Question mixing a Shared Corpus law with an uploaded unverified version of the same law.**
Location: FR-18 bullet 4, FR-8, FR-17, UJ-2.
Issue: FR-18 only says the unverified upload is "never treated as the current version". It does not say how "the same law" is recognised (document number extracted by FR-7 may be wrong), which text is used, whether both are cited, or what the Trust Summary says. Addendum §F rejects "showing both versions", so the intent seems to be one version. A Claim supported only by an unverified Document also shows ✅ *Đủ căn cứ*, which overstates the basis.
Fix, add to FR-18: "Two Documents are the same law when their extracted document numbers match (after any User edit). In that case retrieval prefers the Shared Corpus text. The uploaded copy may be cited only if the Shared Corpus text lacks the provision, and then carries the *unverified* line." Add to FR-17: "When any displayed Citation comes from an *unverified* Document, the Trust Summary appends '(có căn cứ từ tài liệu chưa xác minh hiệu lực)'. The Answer Status itself does not change." Add the assumption to §12.

**9. [J] Upload that is half scanned, half text.**
Location: FR-6.
Issue: FR-6 rejects "a scanned or image-only PDF", so a mixed PDF (typical: text body plus scanned stamped or appendix pages) passes silently. Its image pages are never indexed, so a Gap Statement "no applicable provision was found" would be false for content that exists in the file.
Fix, FR-6: "A PDF is rejected when fewer than `[ASSUMPTION: 90%]` of its non-blank pages have an extractable text layer. Otherwise it is accepted, the detail page lists the pages that were not indexed, and an answer that draws on that Document and ends in a Gap Statement adds 'N trang của tài liệu này chưa được lập chỉ mục'."

**10. [J] Follow-up after a Refused answer, and how the retrieval query is built before V4.**
Location: FR-19.
Issue: "answered using the last 3 turns as context, without a dedicated rewrite step" does not say (a) whether retrieval sees the history or only the new Question ("And the fee?" retrieves nothing), or (b) that a previous answer, including a Refused one or a Gap Statement, is never evidence. Prior answer text must not be used to ground a new Claim.
Fix, FR-19 add: "For retrieval, the current Question is concatenated with the previous User Questions in the last 3 turns, not with earlier answers. Earlier answers are never a source for the Grounding Check. A follow-up to a Refused answer is treated as a new Question: it is re-retrieved and may be Refused again."

**11. [J] Non-Vietnamese Questions and Vietnamese typed without diacritics.**
Location: FR-10, FR-21, addendum §A (`unaccent` unsafe).
Issue: "free-text Question in Vietnamese" is the only language rule. English Questions, Vietnamese without tones ("ly hon con 5 tuoi", very common on phones), and mixed text have no defined behaviour, and both affect SM-2 (is it a refusal?).
Fix, FR-10: "If the Question is not Vietnamese, the system replies in Vietnamese that only Vietnamese is supported, with no Answer Status and no retrieval. Vietnamese typed without diacritics is accepted; its retrieval quality is reported on the Dev Set. `[ASSUMPTION]`"

**12. [M] "corpus" in FR-17 is ambiguous: Shared Corpus only, or Shared Corpus plus the Notebook.**
Location: FR-17 "the missing piece *absent from the law*, or *absent from the corpus*"; "no supporting provision in the indexed corpus".
Issue: lower-case "corpus" is the deciding term for the Answer Status. For a Notebook Question, the searchable set includes the Notebook Documents.
Fix: replace with "absent from the searchable Documents (the Shared Corpus plus the current Notebook)" in both places. Use the same wording in §1 ("a shared, verified legal corpus" -> "the Shared Corpus"), §2.2 ("The corpus holds statutes" -> "The Shared Corpus holds statutes") and FR-15 ("The corpus holds legal texts" -> "The Shared Corpus holds legal texts").

---

## MEDIUM

**13. [M] UJ-2 realizes the wrong FR.**
Location: UJ-2, last line. "Realizes FR-5 through FR-9 and FR-13." FR-13 is same-Document Cross-reference following; UJ-2 needs multi-Document retrieval, the unverified-citation line and version handling.
Fix: "Realizes FR-5 through FR-9, FR-12, FR-14 and FR-18."

**14. [M] §7 says the UI reminder covers "not legal advice", but FR-15 does not contain it.**
Location: §7 first bullet "the UI says so (FR-15 reminder)"; FR-15 reminder lists only (1) exceptions/lawyer and (2) corpus as issued.
Fix: add a third point to FR-15's reminder list: "The product explains what the law says. It does not assess a User's own contracts or agreements."

**15. [J] Basic Mode Documents and the Trust Summary.**
Location: §3 Basic Mode, FR-2, FR-8, FR-16, FR-17.
Issue: Basic Mode has "no Effective Status rules", yet a ✅ *Đủ căn cứ* on a handbook Claim looks like legal authority. It is undefined whether the Grounding Check and Answer Status apply (FR-2 says "everything after chunking is identical", which implies yes), and whether the *unverified* line is shown.
Fix, add to FR-8: "Answers from Basic Mode Documents use the same Grounding Check and Answer Status. Their Citations name the Document and page/section, carry no *unverified* line, and the Trust Summary appends '(từ tài liệu không phải văn bản pháp luật)' when no Citation comes from a Legal Document."

**16. [J] Duplicate uploads.**
Location: FR-6, FR-1 (re-ingest only covers the Shared Corpus).
Issue: the same file uploaded twice doubles Chunks, doubles retrieval hits and Citations, and uses storage. Uploading a law that already is in the Shared Corpus creates two copies.
Fix, FR-6: "A file whose content hash matches a Document already in the same Notebook is not stored again; the User is shown the existing Document. A file whose hash matches a Shared Corpus Document is not indexed; the User is told that the Shared Corpus already has it."

**17. [J] Legal Document misdetected as non-legal, or the reverse.**
Location: §3 Legal Document, FR-2, FR-8.
Issue: no rule says how a Document is classified. FR-8 says the detail page "says so" but offers no correction. A decree classified as Basic Mode loses Article structure and Effective Status; a handbook classified as legal violates FR-2 (every Chunk maps to an Article).
Fix: FR-2/FR-8 add "A Document is a Legal Document when it has a Vietnamese document number pattern and at least `[ASSUMPTION: 3]` 'Điều N' headings. The detail page shows the detected type and lets the User switch it and reprocess."

**18. [J] Effective Status changing over time in the Shared Corpus.**
Location: FR-3, FR-4, §3 Effective Status, §3 Shared Corpus.
Issue: the Shared Corpus is "frozen" and "read-only", but laws get repealed and new ones take effect. The Operator would have to change `manifest.csv`, which changes the corpus fingerprint and fails every evaluation run. There is no "not yet in force" value either. Past answers cited laws that were in force then.
Fix, FR-3 add: "The Operator may update Effective Status in a new manifest version. That creates a new fingerprint; the Test Set is only run on the fingerprint registered at each of its two runs. Past answers are not re-evaluated." Add a fourth Effective Status value *chưa có hiệu lực* (not yet in force), or state `[ASSUMPTION: future-dated laws are not in the manifest]`.

**19. [J] Very long Questions.**
Location: FR-10, FR-11.
Issue: no maximum length or maximum number of Question Parts; a pasted contract or paragraph runs up cost, time (NFR-2) and the splitter.
Fix, FR-10: "A Question longer than `[ASSUMPTION: 1,000 characters]` is not processed; the User is asked to shorten it. A Question splits into at most `[ASSUMPTION: 5]` Question Parts; extra parts get a Gap Statement saying they were not processed."

**20. [M] "Server keeps no conversation state" contradicts persisted history.**
Location: FR-19 vs FR-20 and NFR-1.
Fix FR-19 bullet 1: "The client sends the last 3 turns with each Question, and the answering pipeline keeps no conversation state. Stored history (FR-20) is for display only."

**21. [J] History for Questions asked outside a Notebook.**
Location: FR-20 ("per Notebook"), FR-10 ("in the Shared Corpus or a Notebook"), UJ-1 (Lan has no Notebook documents). Slip row 5 ("Only the current conversation is kept") also makes UJ-1's "Resolution: her conversation history stays in her account" false when it fires.
Fix: FR-20 "...past conversations, per Notebook or in the Shared Corpus." Mark UJ-1 Resolution: "(requires FR-20; see slip row 5)".

**22. [M] FR-2 overstates: "Everything after chunking is identical for Legal Documents and Basic Mode Documents."**
Contradicts §3 Basic Mode (no Effective Status rules, no legal-structure features) and FR-13/FR-18, which are legal-only.
Fix: "Retrieval, generation and the Grounding Check use the same code path for Legal Documents and Basic Mode Documents. Effective Status, Cross-reference following and version handling apply to Legal Documents only."

**23. [J] Practical tips, Gap Statements and Version Notes versus "every sentence ... has a Citation" and "every displayed Claim passed the check".**
Location: FR-14, FR-16, FR-17 bullet 4.
Issue: "ask a lawyer for an estimate" is not a Claim from a Chunk and would fail the check or violate FR-14.
Fix, add to glossary: "**Advice Line** — a suggestion or notice that is not a statement of law (a practical tip, a Gap Statement, a Version Note). It is not a Claim and is exempt from the Grounding Check and from Citation." FR-14: "Every sentence stating a legal rule..." stays. FR-17 bullet 4: "A practical suggestion is an Advice Line; it may accompany any status and never lowers it."

**24. [M] FR-23 title promises transparency, but the only consequence is an internal flag.**
Fix: retitle "FR-23: Degraded mode when reranking is unavailable" and add "The *degraded* flag appears in the run record (FR-24) and is not shown to Users."

**25. [J] UJ-1 Q3 changed from the memlog's journey and the change is not logged.**
Location: UJ-1 step 3 vs memlog "(decision) E": Q3 was "court filing fee (refused, suggest asking court)". The PRD now has a combined custody + fee Question rated Partial, so no UJ shows a ❌ Refused answer.
Fix: add to memlog "(change) UJ-1 Q3 merged with custody Question to show Partially grounded; Refused no longer shown in a journey". Either keep, or add a Refused example to UJ-1 or UJ-3. §9.2 already says the thesis phase adds a "❌ / ⚠️ example".

**26. [M] Memlog decision D asks to record the missing-exception risk as a limitation; PRD has no such statement.**
Location: §7 (no Limitations item).
Fix: add a bullet to §7: "**Known limitation, missing exceptions:** an answer can state a correct rule and omit an exception from an Article that was not retrieved, with every sentence still grounded. Mitigations are FR-2, FR-13 and FR-15; the residual rate is measured by SM-7 and reported, not eliminated."

**27. [J] Where the Question-part split lives in the Ladder.**
Location: §4, FR-11, FR-17, "Each Rung changes exactly one factor".
Issue: FR-11 (LLM split) runs in Project 3, but V4 (query rewrite) is thesis-phase and the Answer Status exists only at V5. Rungs V0 to V3 either do not split or do split without a stated rule, so comparisons may confound the split with the rung.
Fix, add under the §4 table: "The Question-part split (FR-11) is part of V5 (the product pipeline) and is not used on V0 to V3, which retrieve with the whole Question. Production Users always get V5 on top of the best earlier rung."

**28. [M] SM-2 confidence-interval sentence refers to 15/18, but the target is 16/18.**
Fix: "the 95% confidence interval of 16/18 is about 67-97%". (Wilson interval of 16/18 is 67-97%; 15/18 is 61-94%.)

**29. [M] SM-9 needs latency and token cost; FR-24 and FR-26 do not require them.**
Fix FR-24: "...config, degraded flag, per-step timings and token counts."

**30. [J] A User uploads their own contract and asks about it (Non-Goal).**
Location: §8 "No review of a User's own contracts", FR-6, FR-8.
Issue: any non-legal PDF is accepted into Basic Mode, so the Non-Goal is not enforced and the product can give legal-advice-shaped answers about a private agreement.
Fix: state that this is a policy via the reminder (finding 14) only, or add to FR-8 "If a Question asks whether a User's own Document is valid or legal, the answer states the product does not assess it and cites only the law." Decide which.

**31. [J] Slip row 4 leaves metadata empty, but FR-8 and FR-18 depend on it.**
Location: §7 slip row 4 vs FR-8 citation line, FR-18 same-law matching (finding 8).
Fix: row 4 "What remains": add "...fields empty for the User to fill. Until filled, a Citation to that Document omits the date and shows only 'tình trạng hiệu lực chưa xác minh'."

**32. [M] Judge family rule differs between FR-27 and addendum §B / SM-1.**
Location: FR-27 "The judge comes from a different model family than the generator"; addendum §B: "different family than the generator and the checker".
Fix FR-27: "...from a different model family than both the generator and the Grounding Check model."

**33. [J] Third-party processing of private uploads is not disclosed.**
Location: NFR-1, UJ-2 Resolution, OQ10, addendum §B.
Issue: NFR-1 and UJ-2 promise only the owner can access a Notebook, but the Documents' text is sent to external model APIs (generator, checker, embeddings).
Fix: add to NFR-1: "Uploaded text and Questions are sent to the model providers listed in the addendum; the upload screen says so before the first upload." Add to OQ10 the providers' retention terms.

---

## LOW

**34. [M]** §4 "Mechanics, models and fixed factors are in `addendum.md` §C." Models are in §B. Fix: "Mechanics and fixed factors are in `addendum.md` §C; models are in §B."

**35. [M]** UJ-1 "Realizes FR-10 through FR-18" omits sign-up (FR-5), the scanned-upload edge case (FR-6), history (FR-20) and UI (FR-21). Fix: "Realizes FR-5, FR-6, FR-10 through FR-18, FR-20 and FR-21."

**36. [M]** SM naming: SM-3 is a counter-metric, listed after SM-1..SM-10 under "Counter-metrics" with SM-C2 and SM-C3 but no SM-C1. Fix: rename SM-3 -> SM-C1 in §10 (definition), FR-17 and §7 ("capped (SM-C1)").

**37. [M]** OQ1 text "weeks 8-9 were planned for UI alone" is stale now that the slip order and checkpoints are decided in §7. Fix: "**Schedule detail:** the slip order and checkpoints are decided in §7; epics should map work to weeks."

**38. [M]** §9.3 "The tradeoffs were recorded on 2026-10-14" points to the memlog, which downstream readers lack. Fix: delete the sentence, keep "URLs carry the most risk (SSRF, JS-rendered pages, snapshotting, site terms)."

**39. [M]** Glossary discipline, lower-case "document": §2.1 "a legal document the system does not yet have", §5.2 description "a legal Document", §8 "an uploaded document", §8 "Non-legal documents get Basic Mode only", §9.2 "scanned corpus files" (use "scanned Shared Corpus Documents"). Fix: capitalise to "Document" / "Legal Document" at each place. "Document number" and "document number" stay as an attribute name.

**40. [M]** §3 "Shared Corpus — ... 47 verified ... Documents" then "Six scanned files ... are not indexed". It is unclear whether the 47 includes the six (the memlog says 47 docs, 6 not indexed, so 41 are indexed). Fix: "the read-only set of 47 verified Vietnamese legal Documents (41 indexed, 6 scanned and not yet indexed, FR-1)". Also add to glossary: **Known-exceptions list** (FR-1), **Degraded** flag (FR-23, FR-24), **Document detail page**. "Provision" in FR-17 should read "Article or Clause".

**41. [M]** §3 "Document — one corpus or uploaded file." circular. Fix: "**Document** — one Shared Corpus file or one uploaded file. It belongs either to the Shared Corpus or to exactly one Notebook."

**42. [M]** NFR-4 sentence is ambiguous ("roughly 1/3 of the size at 1536 full precision, which would be ~200-350 MB"). Fix: "The baseline locked in the forge is `halfvec` at 1024 dimensions (~2 KB per vector), about one third of the ~200-350 MB (with HNSW) that 1536-dimension full-precision vectors would need."

**43. [M]** FR-10 bullet 3 "Every Question Part receives either Grounded Claims ... or a Gap Statement" conflicts with FR-16's unavailable-checker case. Fix: add "except when the Grounding Check is unavailable (FR-16)".

**44. [M]** §9.2 lists contextual retrieval as an optional thesis item; addendum §C says it is used only if error analysis after V3 (Project 3) shows missing context. Fix §9.2: "Optional: contextual retrieval for Cross-referencing Chunks, only if error analysis after V3 shows missing context (addendum §C)".

**45. [J]** NFR-3 "free tiers for hosting and database" versus the memlog intent to deploy for real users later; the Vercel Hobby non-commercial caveat is only in the addendum. Add to NFR-3: "Free tiers fit the academic phase; a broad public launch needs a paid review of hosting terms (addendum §A)."

**46. [M]** Addendum §A "Python: evaluation only, in `eval/`. Under review (see §D)." is stale; the memlog decided "Polyglot ... acceptable" and §E is the contract. Fix: "Python: evaluation only, in `eval/`, under the contract in §E. A Python parse worker is a gated thesis option (§D)."

**47. [M]** Addendum §E record fields omit "Question Parts" and the degraded flag that FR-24 requires. Fix: add both to the field list. (Per-step timings and token counts are already there; see finding 29.)

**48. [M]** Addendum §G: the list of research files at the end has no lead-in heading and sits after blank lines. Fix: insert "**Source reports:**" before the first `research/...` line.

**49. [J]** Memlog: "Question-part splitting is an LLM step"; PRD has no fallback if the splitter returns invalid JSON (addendum §B only says retry once). Add to FR-11: "If the split fails after one retry, the Question is answered as a single Question Part and the failure is logged."

**50. [M]** Memlog: "runs only on frozen shared corpus". FR-24 says "any Question". Fix FR-24: "...through the production pipeline against the frozen Shared Corpus at a chosen Rung config."

**51. [M, after fixes]** Add to §12 the assumptions introduced above: FR-6 upload quota and mixed-PDF threshold; FR-10 length limit and part limit; FR-2/FR-8 legal-detection rule; FR-9 history keeps answer text; FR-18 same-law matching by document number.

**52. [J, verify]** Addendum §B model names look inconsistent: generator "`deepseek-flash`" but runner-up "`deepseek-v4-pro`". Verify the exact IDs against the provider and use one naming scheme.

**53. [M]** SM-C2 (share of ⚠️ answers) and SM-C3 (answer length, Claim count) are not in FR-27's computed-by-script list. Fix: add "Share of Partially grounded answers, answer length and Claim count."

**54. [J]** Title "Vietnamese Legal RAG with Trust Labels" uses "label", which §3 replaces with Trust Summary / Answer Status; the title is flagged "confirm", so decide when confirming.

---

## Checked and OK (no action)

- All FR-n, SM-n, UJ-n, NFR-n and §n references not listed above resolve correctly, including FR-4 -> FR-18, FR-1 -> §9.2, FR-6 -> §9.3, §9.1 FR ranges (FR-1 to FR-29 all covered), SM validates-links, OQ -> addendum §A/§D, R1-R5.
- No "Open Question n" references appear in the PRD or addendum; the memlog's OQ1, OQ6 and OQ8 map to the right items.
- Slip table, never-cut list and checkpoints match memlog (order 2 to 7, wk4 V0, wk6 hybrid).
- SM-2 percentages (16/18 = 88.9%, 30/35 = 85.7%) match the memlog.
- Memlog items reflected: tiered grading, Eval Mode, 50 MB limit, streaming and NFR-2, degraded mode, grounding-checker fallback, explicit-signal-only versioning, cross-references within the same Document, Operator OCR deferral, novelty claim kept out of the Vision, addendum notes.
