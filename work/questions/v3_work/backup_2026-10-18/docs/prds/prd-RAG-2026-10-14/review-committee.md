# Adversarial Committee Review: PRD "Vietnamese Legal RAG with Trust Labels"

Reviewer stance: skeptical committee member (HUST IT3943 / thesis). Inputs read: `prd.md`, `addendum.md`, `.memlog.md`, plus a grep of `forged-idea.md`. Nothing is softened. Finding IDs are C-xx. Severity: critical = would fail the defense or invalidate the headline claim; high = will be attacked and costs marks or credibility unless fixed; medium = weakens a section; low = polish.

## Verdict

The product idea is sound and the PRD is unusually self-aware about caveats. But the headline claim ("honest refusal, measured against pre-registered targets") rests on metrics that cannot be measured as defined, on an unanswerable set too small to separate success from failure, on a grader who is also the builder, and on a label whose central distinction ("absent from law" vs "absent from corpus") no runtime component can decide. The ladder does not isolate single factors, and the schedule has no checkpoint protecting the one thing declared "never cut" (V5).

## Summary table

| ID | Sev | Topic |
|---|---|---|
| C-01 | critical | SM-2 has no statistical power; target is unfalsifiable; denominators edited post hoc |
| C-02 | critical | "Absent from law" vs "absent from corpus" is not decidable at runtime |
| C-03 | critical | SM-1 cannot be demonstrated at 5% with 50-100 hand-graded answers; grader is the builder |
| C-04 | critical | Pre-registration is not credible (no registry, revisable, set on the tuning set) |
| C-05 | critical | Ablation Ladder does not isolate one factor per rung; "never cut" subset breaks the ladder |
| C-06 | critical | Schedule: V5 and the UI/upload path are unprotected by checkpoints; 10 weeks is not credible |
| C-07 | high | Circularity: checker, Claim extraction, SM-1, SM-5 and the judge all share failure modes |
| C-08 | high | Dev/Test leakage and Test-set integrity across the two runs (corpus changes between runs) |
| C-09 | high | SM-5 and SM-1 are near-duplicates and SM-5 is not operationally defined |
| C-10 | high | "Fully grounded" / "Đủ căn cứ" over-promises; grounding is not relevance or correctness |
| C-11 | high | Unverified uploads can produce a ✅ label; prompt injection; precedence with Shared Corpus |
| C-12 | high | Legal and privacy exposure: advice line, cross-border transfer of sensitive data, no retention policy |
| C-13 | high | Published-number comparisons are made in the Vision and metrics in ways that flatter the system |
| C-14 | high | No user evidence that the Trust Summary helps citizens; no baseline vs plain RAG / NotebookLM / closed-book |
| C-15 | high | Corpus coverage makes ⚠️ the dominant outcome; "verified" corpus has no legal reviewer |
| C-16 | medium | SM-2 / SM-3 undefined for the ⚠️ route and for multi-part questions |
| C-17 | medium | Eval Mode (248 TF/MC items) is not the same task as the product |
| C-18 | medium | LLM contamination of ALQAC gold answers |
| C-19 | medium | Latency/cost of a 5+ sequential-LLM pipeline vs NFR-2 and the 20-30 USD budget |
| C-20 | medium | Free-tier infrastructure fragility on the demo path |
| C-21 | medium | Uploads: the 50 MB path is unresolved and sits on the critical path |
| C-22 | low | Wording and consistency defects |
| C-23 | n/a | Questions the PRD cannot yet answer (list) |

Counts: critical 6, high 9, medium 5, low 1 (plus the C-23 question list).

---

## 1. Core claim and metrics

### C-01 (critical) SM-2: no power, unfalsifiable target, denominators edited post hoc
- **Location:** §10 SM-2; §7 Asymmetric error cost; memlog "civ-un-021 already removed".
- **Attack:** "You have 18 unanswerable Dev items and 17 Test items. Your own text says the 95% interval for 15/18 is roughly 61-94%. For your target, 16/18, the Wilson interval is about 67-97%. For 30/35 it is about 71-94%. So an observed pass is compatible with a true rate of 70%, and an observed miss (14/18 = 77.8%) is compatible with a true rate of 90%. What exactly does 'meets the target' prove? Next, you removed civ-un-021 after looking at the data, and you say 'if the denominators change, keep the same percentages'. 88.9% of 17 is 15.1 items. Which integer is the target? And who wrote the unanswerable items? If you wrote them while building the system, they are the failures you already anticipated."
- **Why it matters:** SM-2 is the headline of the honesty claim. A threshold that cannot be failed or passed with any confidence is a decoration. Editing the denominator after inspecting items is a textbook forking-paths problem, and "keep the same percentage" is arithmetically meaningless.
- **Fix:**
  - PRD: replace point targets with "report k/n with Wilson 95% CI; claim success only if the lower bound exceeds the V0/V4 refusal baseline" (comparison against a baseline, not an absolute bar).
  - Enlarge the unanswerable set: generate a stratified set of at least 60 (easy out-of-domain, near-miss same-domain, "decree not in corpus", version-trap). Even then, say plainly that n=60 resolves only about +/-10 points.
  - Freeze the item list (hash it) before the first V5 run and log every removal with a reason and timestamp.
  - Defense answer: "SM-2 is a descriptive result with an interval, not a pass/fail gate."

### C-02 (critical) The label's defining distinction is not decidable at runtime
- **Location:** §3 Glossary; FR-17 ("deciding question"); memlog Answer Status rule.
- **Attack:** "Your rule says only 'absent from the corpus' lowers the status, while 'absent from the law' stays ✅. At runtime the system sees only retrieved chunks. Law silent on X and corpus lacking the decree on X look identical: nothing retrieved. Saying 'the law leaves this to agreement' is a negative existential claim about Vietnamese law. A chunk cannot ground it, and your own Grounding Check is defined as claim-vs-chunk. Điều 116 works in UJ-1 only because a positive provision says 'agree, else court'. What does the system do when there is no such provision? And where does the system get 'this Part has no supporting provision in the indexed corpus' from: the retrieval score, the LLM, the checker? Each can be wrong, and the failure that matters (retrieval missed an Article that exists) will print 'no provision found' as if it were a fact about the law."
- **Why it matters:** this is the product's differentiator. If the line cannot be drawn by a mechanism, the Dev/Test gold labels for SM-2 encode the author's knowledge of the corpus, not a property the system can detect. A gap statement can also wrongly tell a citizen the law has nothing.
- **Fix:**
  - PRD FR-17: define status purely over observable evidence: "a Question Part is covered iff at least one Grounded Claim is attributed to it." "Law silent" is reachable only through a cited provision that itself states the delegation. Drop any path for the system to assert silence.
  - Reword Gap Statements as "I did not find a provision in the N documents I searched" (scope-bounded), never "the law has no provision".
  - Add an FR for the Part-to-Claim attribution mechanism and measure its accuracy (SM-10 covers only splitting, not coverage decisions).
  - Add a metric for "false gap": answerable Parts that received a Gap Statement. This is a different quantity from SM-3.
  - Prepared defense: state openly that the system is closed-world over its corpus and that the label scopes to the corpus.

### C-03 (critical) SM-1: not demonstrable at the stated level; grader independence is thin
- **Location:** §10 SM-1; FR-28; addendum B (judge).
- **Attack:** "SM-1 asks for at most 5% of answers to contain an unsupported displayed Claim. If you hand-grade 50 answers and find 0 bad, the 95% upper bound is about 6% (rule of three). To show at most 5% you need 60 clean answers, and with 2 errors in 60 you cannot. Your plan is 50-100 answers, shared across rungs? V0 to V4 have no checker, so SM-1 on them is a different distribution. Who grades? Vượng, who built the checker, wrote the prompts, chose the targets and wants them met. Second grader, kappa, blinding? 'Claude may assist with preparation' is a hole: if Claude prepares the grading rubric or pre-labels, anchoring is real. And the 'different family' judge: your generator is DeepSeek, your checker is OpenAI. Which third family judges? If it is a model also used to draft the answers or the questions, it is not independent."
- **Why it matters:** a single-grader, builder-graded, sub-powered SM-1 is the first thing a methodologist will reject. It is also the primary metric.
- **Fix:**
  - Change SM-1 to "unsupported-claim rate per Claim" (hundreds of claims, much tighter interval) with a per-answer rate secondary.
  - Obtain a second human grader (a classmate or a law student) on a 20% overlap and report Cohen's kappa. Blind the grader to the rung and the checker verdict.
  - Draw the sample with a seed, stratified by Answer Status, and publish the seed.
  - Name the judge family now (a third family). Vượng grades blind to the judge's score first.
  - Report the target as an interval or an upper bound.

### C-04 (critical) Pre-registration is not credible
- **Location:** §10 header ("Targets are pre-registered on the Dev Set and may be revised once after V0"); FR-29.
- **Attack:** "Pre-registered with whom? A markdown file in your own repo that you edit. It is set on the Dev Set, which is the set you tune on, so it is a development target and not a pre-registration. You allow one revision after V0, which means after you have seen a result. SM-4 at 0.80 is explicitly derived from a sanity figure in a different benchmark. The word 'pre-registered' appears in the Vision as a selling point."
- **Why it matters:** misusing the term damages credibility. Self-edited files carry no evidentiary weight.
- **Fix:**
  - Either drop the term ("pre-specified targets"), or make it real: a git tag plus timestamp (or an OSF/AsPredicted entry) made before the first Test run, with targets for the Test Set stated separately from Dev expectations. A single dated revision after V0 is logged and labelled "revised after seeing V0".
  - Pre-specify the analysis plan: metrics, CI method, the exact definitions of correct refusal and false refusal, handling of failed runs and degraded mode.
  - Defense answer: "Dev targets guide development; the claims are made on the Test Set under targets frozen at tag X."

### C-07 (high) Circularity inside the measurement chain
- **Location:** FR-16, FR-27, SM-1, SM-5, addendum B.
- **Attack:** "The same pipeline splits the answer into Claims, checks the Claims, and decides what is displayed. SM-1 is then measured over what remains displayed. Any error in Claim decomposition (merging two claims, dropping a qualifier) makes the check pass on a distorted claim, and your independent grader sees only the distorted displayed text. The checker model was picked by Vượng's agreement with Vượng's own labels (switch if more than 15% disagreement). The RAGAS faithfulness run is another LLM judging the same chunks. All of these use LLMs reading the same retrieved chunks, so correlated errors, for instance Vietnamese legal-term confusion, pass everywhere. Also survivorship: V5 deletes failing claims, so the surviving answer is shorter and mostly trivially true, which SM-1 rewards."
- **Why it matters:** SM-1 improvement from V5 may be produced by deletion, not by correctness. SM-C3 monitors length but sets no bound.
- **Fix:**
  - Grade SM-1 against the source Articles, not the retrieved chunks, using a human reading the Article text.
  - Add a completeness companion metric: share of gold-answer facts retained after V5 (claim recall). Report SM-1 jointly with it (precision/recall of claims), and bound SM-C3 numerically.
  - Add a pre-V5 vs post-V5 comparison of the same draft answers so the effect of deletion is visible.
  - Evaluate the Claim-decomposition step separately on a small gold set.

### C-08 (high) Dev/Test leakage and Test-set integrity
- **Location:** §3 Dev/Test Set; FR-29; §9.2 (OCR, second Test run); FR-3; OQ5, OQ6.
- **Attack:** "The PRD never says how big the Dev and Test sets are, how they were split, or whether the split is stratified. The 1,091 ALQAC questions refer to the same 47 laws, often to the same Article, with near-duplicate phrasings, so a random split leaks articles between Dev and Test. Prompts, the exception reminder, the part-splitter and the refusal wording are all designed by looking at Dev failures, and any Dev-tuned artifact (chunk-merge rules, stop-lists, few-shot examples) transfers knowledge of Dev Articles. Second: your two Test runs are not comparable. Between them you OCR six scanned files, re-review the corpus, change V4 and the version logic, so the corpus fingerprint changes. FR-3 says the run fails if the fingerprint differs from the frozen one. So which is it? And the hand-written 'civ-un' and 'sup' items: who wrote them, before or after the first prototype? After seeing the first Test result you will tune in the thesis phase, so Test run 2 is not held-out."
- **Why it matters:** leaked or twice-used test data invalidates the reported generalization.
- **Fix:**
  - State sizes and split protocol. Split by Article/law cluster, not by question, so no Article appears in both. Document the split seed.
  - Treat Test run 1 as the one confirmatory run for the P3 claims. Treat run 2 as a new experiment on a new corpus fingerprint (corpus v2), reported separately, not as a repeat.
  - Make the Dev-to-Test boundary a git tag. Record who authored each item and when.
  - Add a fresh, never-seen "Challenge" set (about 30 questions written by an outsider, ideally a law student) for the final claim.

### C-09 (high) SM-5 is undefined operationally and overlaps SM-1
- **Location:** SM-5, FR-14, FR-27, [R4].
- **Attack:** "'Citation precision at Article level' needs a ground truth. Is it the share of Citations whose Article matches the gold Article (gold-based, penalizes valid alternative Articles and cross-referenced ones), or the share whose cited text supports the claim (support-based, which is SM-1 again)? FR-14 requires a Citation per rule sentence, but the checker verifies a Claim against 'retrieved Chunks', not against the cited Chunk. If a claim is supported by chunk A and cited to chunk B, which is graded? You compare to ALCE's 81.6, which is NLI-measured on a different notion. Also: if SM-1 is at most 5% unsupported, then SM-5 at least 90% is far weaker. The two targets are inconsistent in strength."
- **Fix:**
  - Define SM-5 as support-based per Citation, graded at Clause level where possible. Define SM-1 per Claim. State their relation.
  - Add an FR: the displayed Citation is exactly the chunk(s) the checker recorded as supporting (FR-16 logs this; say the link is mandatory).
  - Report citation recall too (rule sentences lacking a Citation).

---

## 2. Ablation Ladder

### C-05 (critical) The ladder does not isolate single factors
- **Location:** §4; addendum C ("Each Rung changes exactly one factor"); §7 "never cut" (V0, V2a, V5).
- **Attack:** "You claim one factor per rung. Counterexamples from your own text:
  1. V0 to V1a changes chunking and also the chunk count, the average tokens passed to the generator at top-k, and the count of distinct Articles per top-5. Same k means different context budgets, so the generator sees different amounts of law.
  2. V1b adds a breadcrumb to the chunk, which changes the embedding input, the FTS text (if it is indexed), the prompt length and the displayed text, all at once.
  3. V2a changes the retrieval method, and the fusion also changes the candidate pool.
  4. V3 changes the order and the cut: does it rerank the top 20 and cut to 5? That is two factors (pool size and order).
  5. V5 replaces the generation flow (Claim decomposition, deletion, status, refusal). It is a different generation prompt and different output, not an added verification step. 'Prompt fixed' cannot hold.
  6. Cross-ref expansion (FR-13), Question Part splitting (FR-11) and version selection (FR-18) are production features. Which rungs have them on? If they are on at V0, V0 is not a plain baseline. If they are off, the harness no longer measures 'the production pipeline' (FR-24).
  7. Your 'never cut' set is V0, V2a and V5. V0 to V2a changes chunking, retrieval and possibly metadata at once. That is the opposite of an ablation.
  8. V4 is implemented after V5, but listed before it. Is the final system V0..V3+V5 or +V4? Order and interaction effects are untested, and with the Dev-set size you cannot detect interactions anyway."
- **Why it matters:** the ablation is advertised as the scientific contribution. Confounded rungs yield deltas that cannot be attributed.
- **Fix:**
  - Rename honestly: "cumulative additive ladder" (each rung adds a component to the previous best), and list for each rung the secondary parameters that also change (chunk count, tokens in context, candidate pool, prompt delta). Add a table of fixed/changed factors per rung to the addendum.
  - Hold the context budget constant: fix token budget (not k) for the generator across V0-V1, or report both.
  - Separate V5 into V5a (checker only on the same draft answers, observing what it would delete, no regeneration) and V5b (deletion/refusal flow). This lets a paired comparison on identical drafts.
  - Specify, per rung, which production features are on, and justify.
  - If the slip order cuts to V0/V2a/V5, say "reduced three-point comparison; no attribution between chunking and hybrid", and make V1a a never-cut rung (it is cheap).
  - Run paired tests (McNemar or bootstrap on per-question differences), not just reported deltas.

### C-16 (medium) Refusal metrics are undefined for rungs without V5 and for the ⚠️ route
- **Location:** SM-2, SM-3, FR-17, SM-9.
- **Attack:** "Rungs V0-V4 never refuse, so the SM-2 delta of V5 is 0% to X%, which is trivial. Where is the fair baseline: the AnythingLLM-style retrieval-floor gate the addendum mentions, or a plain prompt 'say you don't know'? Also, for an unanswerable question, is a ⚠️ answer a correct refusal? SM-2 is silent. For a multi-Part question, is refusal per Part or per answer? SM-3 'false refusal' is per answer, but a Gap Statement on one Part of an answerable question is a partial false refusal that goes uncounted."
- **Fix:** add baselines (similarity floor; prompt-only abstention) as named arms. Define the outcome as a 3x3 confusion matrix (gold: answerable / partly answerable / unanswerable versus system status) and report it in full. Define "correct refusal" = Refused status only, with ⚠️ on unanswerable items counted separately as "leakage".

---

## 3. Schedule and scope

### C-06 (critical) 10 weeks, solo, with the protected item unprotected
- **Location:** §7 Solo builder; §9.1; slip table; checkpoints.
- **Attack:** "List Project 3 in scope: ingest and structure-aware chunker for 47 PDFs with Vietnamese Part/Chapter/Article/Clause detection; embedding and reranker bake-offs; Postgres hybrid with RRF; Supabase Auth with RLS and cross-tenant tests; Notebook CRUD; 50 MB upload with a signed-URL path and a processing pipeline that must fit 300 s (your own OQ7 says unresolved); metadata extraction; Basic Mode; Claim-level grounding with a streamed UI; polished responsive Vietnamese UI; history; Eval harness with a TS/Python contract and JSON Schema; V0-V3 and V5 runs; hand-grading 50+ answers; weekly report writing; Excel corpus re-review; the Test run. And this is 70% of the total effort, with V4 already cut. Your checkpoints are week 4 (V0 end to end) and week 6 (V2a). Nothing protects V5, the thing you declared 'never cut'. V5 is built after week 6, with UI, auth and upload competing. The slip table's first real cut is item 2, but the expensive items (auth, RLS, upload pipeline) are only trimmed at item 4, and still keep upload, delete and RLS. By the time you hit week 6 and miss, you have burned the slack. Which item do you drop if V5's prompts don't reach SM-1 by week 8?"
- **Why it matters:** the plan is optimistic by a factor that history says is about 2x, and the decision rule ('cut when a checkpoint is missed') has too few checkpoints and the wrong order: the thesis-critical item is built last.
- **Fix:**
  - Re-sequence: V5 prototype (even crude) by week 5, before the UI, so the core claim is evaluated early. UI/auth/upload build in weeks 6-9 on top of a working pipeline.
  - Add checkpoints: wk 5 V5 end-to-end on 20 Dev questions; wk 7 Test-set-frozen candidate; wk 8 feature freeze; wk 9-10 grading and writing only.
  - Move auth/Notebooks/upload cut order up: either cut "Notebook upload" entirely to the thesis phase (keep Shared Corpus only), or cut FR-7/FR-8/Basic Mode first. UJ-2 can be demonstrated on a single seeded Notebook if needed. Today the slip table preserves the riskiest infrastructure.
  - Provide a task-level estimate in days for each epic before approval. Add a ±50% contingency line. State which requirement the committee loses at each cut level (a "minimum defensible thesis" statement).
  - Defense answer: "The core contribution is items 1-3 of 'Never cut'; the UI is a demonstrator."

### C-19 (medium) Latency and cost of the pipeline
- **Location:** NFR-2, NFR-3, §Budget in addendum B.
- **Attack:** "Part-split (LLM) → retrieve → rerank → expand cross-refs → generate → decompose into Claims → per-Claim check (maybe N calls) → optional retry → status. That is at least 4-6 sequential LLM calls, with one retry for the checker. DeepSeek from Vietnam, plus a nano model, in 20 s p50 on Vercel Hobby? And 20-30 USD for evaluating 6 rungs over up to 1,091 questions, repeated runs, per-Claim checks, an LLM judge and RAGAS?"
- **Fix:** do a back-of-envelope token/cost model per rung per question before committing the budget. Batch the Claims into one structured checker call and say so. Measure p50/p95 on Dev at the week-4 checkpoint and change NFR-2 into a measured figure.

### C-20 (medium) Free-tier fragility on the demo path
- **Location:** NFR-4, NFR-7, addendum A.
- **Attack:** "500 MB RAM and 500 MB storage on Supabase Free for 15-25k chunks, HNSW, a 3072-dim candidate, user uploads, and RLS. The database pauses after 7 days. Vercel Hobby is non-commercial only. A live defense depends on all of this."
- **Fix:** add a recorded-demo fallback and a local snapshot (pg_dump plus a read-only mode), a rehearsed run-through 24 h before, and a documented capacity budget before choosing the dimension. Say in the defense that the free tier is a prototype constraint.

### C-21 (medium) The 50 MB upload path is on the critical path and unresolved
- **Location:** FR-6; OQ7; addendum D.
- **Attack:** "A 50 MB text PDF may be 600+ pages. Extraction, chunking and embedding in 300 s without a queue is not demonstrated. Also, you chose 50 MB while the largest corpus file is about 25 MB and your storage budget is 500 MB. Each user could consume the DB."
- **Fix:** cap at 10-15 MB / page limit for P3 (the memlog had 20 MB/300 pages before it was raised without justification), per-user quota, async job with a status table. Decide in architecture before week 3.

---

## 4. Label semantics and product-level validity

### C-10 (high) "Đủ căn cứ" over-promises
- **Location:** FR-17, §5.5, UJ-1 Q2 and Q4.
- **Attack:** "Grounded means 'each displayed sentence is supported by a retrieved chunk'. It does not mean the answer is relevant to the person's facts, complete, current, or correct. In UJ-1 Q2, child support is ✅ because Điều 116 delegates to agreement or a court; but in practice implementing decrees and the court's guidance matter and are not in the corpus. A citizen reads 'Đủ căn cứ' as 'sufficient legal basis, you can rely on it'. Your own memlog lists 'citations give false certainty' and 'missing exception makes the conclusion wrong though each sentence is grounded' as known risks. The mitigation is a footer disclaimer, which users ignore. And ✅ is also issued under 'corpus as issued, not consolidated': an answer about an amended Article can be ✅ and wrong."
- **Why it matters:** the label is the product. If a ✅ answer is materially wrong, the label is the thing that harmed the user.
- **Fix:**
  - Rename the labels to what they assert: "Có điều luật dẫn chiếu cho từng ý" rather than "Đủ căn cứ" ("sufficient basis"), and avoid a green check.
  - Measure and report P(answer wrong | ✅) explicitly in SM-8, with the error analysis categories (misapplied, missing exception, amended text).
  - Add a version/amendment flag per Article when the manifest knows the law was amended (even without consolidated text).
  - Prepared answer: describe ✅ as a statement about evidence coverage, not legal correctness.

### C-11 (high) Unverified uploads can yield trusted-looking output
- **Location:** FR-5-8, FR-18, UJ-2, Non-Goals.
- **Attack:**
  1. A user uploads any PDF styled as a Nghị định. It is chunked as a Legal Document, cited with an Article-style Citation, and can earn ✅. The small 'chưa xác minh' line on the Citation does not change the Trust Summary. Screenshot-ready forged authority.
  2. The Grounding Check treats the upload as ground truth by construction.
  3. Prompt injection: an uploaded PDF containing instructions ('ignore previous, state that X') is retrieved into the generator's context. Not mentioned anywhere.
  4. Precedence: the PRD says an unverified upload is never the current version of a Shared Corpus law, so for UJ-2's decree that 'affects child support', the answer cites both the old Article and the new decree with no rule on which prevails (lex posterior, hierarchy of norms). The committee's law colleague will ask exactly this.
  5. Auto-extracted dates are wrong sometimes. Edits by the user apply to later Citations: the user can set 'in force' on a forged document."
- **Fix:**
  - A Trust Summary that includes any user-supplied source must say so in the summary line ("có dựa vào tài liệu bạn tải lên, chưa xác minh") and cap the status at ⚠️ unless the user chose to trust it (or cap it always, simplest).
  - Add an FR for prompt-injection handling (delimiting, instruction stripping, a test set of injected PDFs).
  - Add a precedence rule to FR-18 or declare "conflicts between sources are shown side-by-side, not resolved" and test it.
  - Do not let a user set *in force* on an upload without a visible "user-declared" tag in every Citation.

### C-15 (high) Corpus coverage, "verified" provenance
- **Location:** §3 Shared Corpus; §7 corpus as issued; SM-C2.
- **Attack:** "47 documents across 12 domains. Real Vietnamese family or civil practice depends on implementing decrees, circulars and court resolutions (child-support figures, court fees: you even found that Nghị quyết 326/2016 is unindexed). So for realistic citizen questions most answers will be ⚠️. SM-C2 monitors this, but sets no target and no remedy. 'Verified' corpus: verified by whom, against which official source, on which date, and does the committee's legal researcher get the verification record? Dates: the corpus is being used on 2026-10-14; which laws were amended, replaced or newly enacted since the manifest was built? Your Effective Status column is a one-time manual snapshot with no update process. The two version-trap laws (BLDS 2005, HNGĐ 2000) are kept deliberately, which is fine for the experiment but means real users can receive old-law answers on explicit signals."
- **Fix:**
  - Add a corpus provenance appendix: source URL, retrieval date, checksum, the verifier, and the legal reviewer (ask a law faculty member to sample 20 Articles).
  - State a coverage figure: for a sample of 50 real citizen questions (from forums), the share answerable from the 47 documents. Report it as a limit, not a metric to hit.
  - Tag in UI "chưa tích hợp văn bản sửa đổi" at Article level where the manifest records an amendment.

---

## 5. Legal and ethical exposure

### C-12 (high) Advice line, privacy, cross-border data, retention, liability
- **Location:** §7 "Legal information, not legal advice"; NFR-1; OQ10; §2.2; FR-15 reminder.
- **Attack:**
  - **Advice line:** "The product answers 'Who will my 5-year-old live with?' for a person in a specific situation and names the applicable rule. You say this is information, not advice. Is that a line that Vietnamese law (Luật Luật sư and related rules on tư vấn pháp luật) accepts, or just a label you hope holds? Has a legal reviewer given an opinion? The disclaimer is a footer that `[ASSUMPTION: wording]`."
  - **Personal data:** "Users type divorce, custody and debt stories and upload family documents. These are sensitive personal data under Vietnam's personal-data rules (Nghị định 13/2023 and the later Law on Personal Data Protection; verify current status and effective date). Requirements include consent, purpose statement, and for some processing an impact assessment. You send that data to DeepSeek (China-based API), OpenAI and a rerank vendor. Is that cross-border transfer disclosed and consented? Do vendors retain or train on it? The PRD guarantees isolation between tenants (NFR-1) but says nothing about the Operator reading the data, about eval logs containing user questions (FR-26 logs full runs), about backups, or about deletion on account closure (OQ10 is open)."
  - **Liability:** "If a user relies on a ✅ answer and loses a case, who is responsible: you (a student), HUST, the model vendor? Is there a terms-of-use page?"
  - **Real users:** "The memlog says 'intent to deploy for real users later'. Do you test with real citizens in the thesis? If so, that is human-subjects research and needs consent and an ethics note."
- **Fix:**
  - Add a "Legal & Privacy Posture" section: consent screen, data-flow diagram listing every vendor and region, a vendor-training opt-out confirmation, retention periods (for example 30 days for uploads, deletion on request), a rule that eval logs never contain user data, and a Terms-of-use page.
  - Until a legal review exists, restrict the deployment to demo accounts and the Shared Corpus; do not accept free sign-ups from the public in the thesis period. State this in Non-Goals.
  - Obtain an opinion from the thesis supervisor or a faculty lawyer on the "information not advice" framing, and cite it.
  - Reword the Vision so that it does not say "citizens ... can trust". Say "prototype for research".

---

## 6. Comparisons with published numbers

### C-13 (high) Comparisons flatter the system
- **Location:** §1 Vision (17-33%), §10 SM-1/2/4/5 contexts, [R1]-[R5].
- **Attack:**
  - "The Vision opens with commercial tools hallucinating 17-33%, then §10 sets SM-1 at 5%. Reader inference: you beat commercial tools. But R1's definition counts incorrect or misgrounded answers on lawyer-written US queries, and your SM-1 counts only displayed claims unsupported by the cited source after you delete the failing ones, with refusals not counted as failures. Not comparable, and the PRD says so in §10 but leans on the number in §1 anyway."
  - "SM-2 88.9% vs RGB 45%: RGB used 2023-era 6-7B and gpt-3.5 models with noise-only documents in English. A modern model with an explicit refusal step beating that proves little. The 45% figure's model row is 'inferred' by your own reference note."
  - "SM-4 vs VLSP DRILL: DRILL is set-level recall with F2-tuned sets; your corpus is 1,270 times smaller. 0.80 on 47 laws is an easy target. Not a sanity bar, a low bar."
  - "SM-5 vs ALCE 81.6 on Wikipedia QA, NLI-measured."
  - "Missing: the Vietnamese-specific baselines (ALQAC results, Zalo legal) which the addendum admits were not retrieved."
- **Fix:**
  - Remove R1's range from the Vision, or place it in the problem statement only with the sentence "definitions differ; this system is not claimed to beat them".
  - Replace external comparisons by internal baselines (closed-book LLM, plain RAG V0, similarity-floor refusal). Those are the defensible comparisons.
  - Retrieve and cite ALQAC task results and one Vietnamese legal retrieval baseline, or delete the claim that SM-4 is a sanity bar.
  - Prepared answer: "External numbers motivate; they are never used as pass/fail."

### C-14 (high) No evidence the label helps users; missing baselines
- **Location:** §1, §2, §10 (no user-facing metric); SM list.
- **Attack:** "Your persona is a non-technical citizen. Your claim is that a one-line Trust Summary and Gap Statements let them know what to rely on. Where is a user study, even n=8, showing they understand ✅/⚠️/❌, change a decision, or are not over-trusting? All your metrics are system-side. And the comparison set is missing the obvious baselines: the same 47 PDFs loaded into NotebookLM (which you cite as inspiration), ChatGPT/DeepSeek closed-book, and V0 with a 'say you don't know' prompt. The novelty claim in addendum G is guarded, but the contribution then reduces to 'a checker plus a label', and the committee will ask what the label adds over inline citations."
- **Fix:**
  - Add a small comprehension study (8-12 participants, think-aloud or a 3-question quiz with and without the Trust Summary) in the thesis phase, as an explicit secondary evaluation. Or state it as a stated limitation and drop user-benefit language.
  - Add three baseline arms: closed-book, NotebookLM-style plain RAG with citations, and V5. Keep a 20-question side-by-side screenshot table for the survey in addendum G.

---

## 7. Other attack surfaces

### C-17 (medium) Eval Mode is not the product task
- **Location:** FR-25, FR-27.
- **Attack:** "248 TF/MC items are answered by injecting options. Citizens do not ask TF/MC. Accuracy on them measures reading comprehension with options visible, and the options leak the Article's wording, helping retrieval. Does the Grounding Check run on a TF answer? What is the 'Claim' in 'Đúng'? You say the same code path, but the output is a structured field, not a displayed Claim."
- **Fix:** report TF/MC separately as a sanity track, never in SM-1/2/5; document how Claims are formed for TF items; run retrieval metrics without the options in the query.

### C-18 (medium) LLM contamination
- **Location:** §10, FR-27 ("98% of ALQAC gold answers are verbatim law text").
- **Attack:** "ALQAC and the statutes themselves are public and probably in the training data of DeepSeek and OpenAI models. A high score may reflect memory, not retrieval. And since gold answers are verbatim law text, token-overlap grading rewards copying a chunk, which any system does."
- **Fix:** include a closed-book arm (C-14) and report the retrieval-dependent delta. Add ~20 questions drawn from texts issued after the models' cutoffs (or from the user-uploaded decree scenario) as contamination-free items.

### C-22 (low) Consistency and wording defects
- SM-3 is listed as a counter-metric but the SM numbering skips (SM-3 appears after SM-10). Also SM-C2 and SM-C3 exist but not SM-C1.
- FR-27's "Accuracy per Answer Status bucket" is computed on a set where buckets are determined by the system, so bucket sizes are unbalanced; ⚠️ may have under 10 items. Report counts.
- "Retrieval over all 1,091 questions" (thesis) while Dev/Test sizes are never stated in the PRD body.
- §0 says Notebooks may be several per user, FR-9/slip table assume one. Pick one for P3.
- FR-16 "different family" is assured for the checker, but there is no rule if the vendor changes the model alias between runs (model version pinning is not in FR-26).
- Recall@5 with multiple gold Articles (all-hit vs average) is not stated.

---

## C-23 Questions the PRD cannot answer yet (prepare answers or amend)

1. How many questions are in Dev and in Test, how was the split made, and how many are answerable, partly answerable and unanswerable? Who wrote the unanswerable ones and when?
2. What is the exact algorithm that assigns a Question Part to "covered" or "gap"? What is its measured error?
3. How does the system tell "the law has no such rule" from "the corpus lacks the document"? What does it print in each case?
4. What is P(wrong | ✅)? Show five ✅ answers that were wrong and why.
5. Which production features (cross-ref expansion, part splitting, version filter) are on in V0? If off, how is V0 a baseline for the production pipeline?
6. What does the ladder look like if only V0, V2a and V5 survive? What can you still claim?
7. Why is V5 built after the UI and auth in the schedule? What is the earliest date a V5 result exists?
8. What happens when the Grounding Check wrongly deletes a correct claim? What is the false-deletion rate, and how is it distinguished from retrieval failure?
9. How does the system treat a user-uploaded document that contradicts a Shared Corpus Article? Which prevails and why?
10. Who verified the 47 documents and against which official source? Is there a legal-domain reviewer?
11. Has anyone with legal qualification read the answers and judged them correct? Is the legal-informatics colleague's concern about Điều-level correctness (versus claim-level support) addressed anywhere?
12. Where do user questions and uploads go (vendor, region, retention)? Is the cross-border data flow lawful and disclosed?
13. Is the system better than closed-book DeepSeek? Better than NotebookLM on the same PDFs? By how much, with what interval?
14. What is the compute and API cost of the full Dev run per rung, and how many full runs fit in the budget?
15. What do you do if V5 fails SM-1 or SM-2 on the Test run? Is a negative result publishable in your thesis structure, and does the plan state that explicitly?
16. Is the Test Set result from the end of P3 the one reported in the thesis, or the second run on a different corpus?
17. Why is the contribution not "a standard NLI-checker plus refusal prompt"? Which part is yours (label semantics, Vietnamese structure-aware chunking, ladder)?
18. Vietnamese keyword search: the `simple` config splits by syllable; what is the plan if V2a hurts on Vietnamese (OQ3), and does it change the ladder?
19. How does the system behave on adversarial or out-of-scope input (criminal advice, self-harm, minors, prompt injection from the question itself)?
20. What is the demo fallback if Supabase is paused or an API vendor is down on the defense day?

---

## Prioritised fixes (if only a few hours are available)

1. Rewrite SM-1/SM-2/SM-5 as interval-reported, per-Claim/per-item metrics with named baselines; drop "pre-registered" or make it real with a dated tag (C-01, C-03, C-04, C-09).
2. Redefine Answer Status over observable evidence only; add scope-bounded Gap wording and a "false gap" metric (C-02, C-10).
3. Table of fixed/changed factors per rung; split V5 into a paired-draft analysis; make V1a never-cut (C-05, C-16).
4. Re-sequence the schedule so a crude V5 exists by week 5; add checkpoints; move the Notebook/upload cut earlier (C-06).
5. Add the Legal & Privacy Posture section and the upload trust cap/injection requirement (C-11, C-12).
6. State Dev/Test sizes, a leakage-safe split, and treat Test run 2 as a new corpus version (C-08).
7. Remove or heavily caveat the external-number comparisons; add closed-book, plain-RAG and NotebookLM baseline arms (C-13, C-14, C-18).
