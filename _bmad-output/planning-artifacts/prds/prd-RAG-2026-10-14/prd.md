---
title: "PRD: Vietnamese Legal RAG with Trust Labels"
status: final
created: 2026-10-14
updated: 2026-11-21
---

# PRD: Vietnamese Legal RAG with Trust Labels
*Working title — confirm.*

> **Revision 2026-10-19 — auth mandatory, server-side history, per-user RLS** (owner-approved; see UX run `ux-RAG-2026-10-19`). Asking now requires a signed-in Supabase account (email + password); `profiles.role` is `user` (self sign-up), `editor` or `admin` (granted by an Admin). Conversation history is stored server-side (`conversations`, `messages`) with per-user RLS (`auth.uid() = user_id`); users can delete one conversation, all history or their account, and the Admin has no screen to read chats. Changed: UJ-1 (revision note); FR-5, FR-9, FR-10, FR-19, FR-20; glossary (User, Admin/Editor, Conversation); NFR-1; §8; §9.1; §9.3; §10; §13. The guest home still shows the product name, "Dữ liệu pháp luật cập nhật đến…", sample questions and the label legend.

## 0. Document Purpose

This PRD defines what the product must do for its users and how success is measured. It is written for Vượng (builder, operator, thesis author), the IT3943 and thesis reviewers, and the downstream BMad workflows (`bmad-ux`, `bmad-architecture`, `bmad-create-epics-and-stories`). It builds on the hardened idea in `_bmad-output/forge/vn-legal-rag-trust/forged-idea.md` and on the research reports under `_bmad-output/planning-artifacts/research/`, and does not repeat them.
- Vocabulary is fixed by the §3 Glossary.
- Features are grouped in §5, with globally numbered FRs.
- Technology choices, models, ladder mechanics and rejected alternatives live in `addendum.md`.
- Unconfirmed inferences are tagged `[ASSUMPTION]` inline and indexed in §13.
- Review records (`review-*.md`, `reconcile-*.md`) sit next to this file.

## 1. Vision

**Build and evaluate a RAG method that says when it has no basis.** It shows every Claim with a Citation that resolves to a retrieved Chunk in force on the question date, says so when the Corpus holds no basis (prompt-based abstention), states plainly what is missing, and sums up with a plain-language Trust Summary computed from deterministic facts. The per-Claim Grounding Check runs offline, to measure the system, and never changes a displayed answer (decision 2026-11-21). The method is validated on Vietnamese law. It is designed to apply to any organization's corpus of normative documents.

**Why it matters.** Vietnamese citizens facing an everyday legal question, such as a divorce, a debt or an inheritance, can read statutes they cannot navigate, or trust a chatbot that answers fluently whether or not the law supports it. Commercial legal research tools still hallucinate in 17–33% of responses [R1], and a confident wrong answer about custody or property can cost a family dearly. Vietnamese legal AI assistants already exist, including a state-backed one, but no public measurement of how honest they are was found (§11, addendum §G).

**Positioning:**

| | |
|---|---|
| **Is not** | A legal chatbot competing on coverage or data freshness with commercial products |
| **Is** | An open-source, measured prototype of trustworthy RAG, plus a public evaluation set that can measure the honesty of any Vietnamese legal Q&A system |
| **Who benefits** | **Citizens** learn which parts of an answer to trust. **Organizations** building RAG on their own normative documents get a method and measuring tools. **Researchers** get a Vietnamese honesty evaluation set |
| **Evidence** | The cumulative Ablation Ladder reduced to four reported comparison points (B0, V0, V3, V6; V5a/V5b is reported as an ablation of claim removal), with numbers for each; a comparison with a commercial system (manual case study) on the same questions (§4) |

**How it works for a citizen.** The guest home is public: it shows the product name, "Dữ liệu pháp luật cập nhật đến…", sample questions and the ✅/⚠️/❌ legend. To ask a question, a citizen signs in with an account (email + password) and searches the Corpus of Documents that logged-in Admins have uploaded with accountable metadata, optionally narrowing the search to one legal domain. The citizen web app is the **demonstrator** of the method.
- Every sentence that states a legal rule carries a Citation to the exact Article and Clause, which resolves to a retrieved Chunk in force on the question date.
- Any part of the question for which the system finds no supporting provision in the Documents it searched is named as not found. It is never invented, and never dressed up as fact.
- A one-line Trust Summary in plain Vietnamese tells the reader at a glance how much of the question was answered on solid ground.

**Stance.** No option is perfect, only one that fits an acceptable level of risk, and every technique states its tradeoff. The claim that the method applies to other normative corpora is tested by a generality check on a university's academic regulations (§9.2).

## 2. Target User

### 2.1 Jobs To Be Done

- **Functional:** when I face a civil or family-law situation, I want to know what the law says about *my* specific questions, with the exact Article, so that I can act, or know what to ask a lawyer or a court.
- **Emotional:** I want to know which parts of an answer I can rely on, so that I am not misled into acting on something the law does not say.
- **Admin/editor (accountable maintainer):** when the law changes, I want to add, replace or remove a Document with its mandatory metadata (title, document number, document type, issue date, effective date, expiry date (if it has ended) and domain — FR-6), so that answers follow the right text and every Document has a named person accountable for it.
- **Builder/academic (Vượng):** I want to show, with pre-specified metrics and honest uncertainty, how much each RAG technique improves honesty and accuracy, and what each one costs.
- **Organization (secondary):** when we build RAG on our own normative documents (regulations, internal rules), we want a method and tools that tell us how honest the system is before we deploy it.
- **Researcher (secondary):** I want a Vietnamese evaluation set and scripts for honesty: grounding, refusal and citation.

### 2.2 Non-Users (v1)

- **Lawyers and legal professionals** who need case law, procedural filings or full legal research. The Corpus holds statutes and regulations only.
- **People seeking a review of their own contract or agreement against the law.** That is legal advice, and the product does not give it (§7).
- **People who want to ask about their own private documents.** Not supported in v1: only Admins add Documents (§9.3, future work).
- **Users who want a general-purpose, multi-domain assistant.** The Corpus holds normative documents only.
- **Users asking in a language other than Vietnamese** (FR-10).

### 2.3 Key User Journeys

- **UJ-1. Chị Lan finds out which parts of her divorce questions the law actually answers.**
  - **Persona + context:** Lan, 35, is preparing to divorce. She has a 5-year-old child and a house bought before the marriage, and she cannot afford a lawyer for a first consultation.
  - **Entry state:** first visit, on her phone. She does not sign in. She leaves the domain filter at its default, "Tất cả".
  - **Path:**
    1. "Who will my 5-year-old live with?" → ✅ *Đủ căn cứ*. The answer gives the custody rule and cites Điều 81.
    2. "How much must he pay in child support?" → ✅ *Đủ căn cứ*. Điều 116 states that the amount is agreed by the parties, and the court decides if they cannot agree. A practical tip to ask a lawyer for an estimate is added, and the tip does not lower the label.
    3. "Who keeps the child, and which papers must I file with the court to start the divorce?" → ⚠️ *Một phần*.
       - Custody is answered, with a Citation to Điều 81.
       - For the court filing papers, a Gap Statement says no provision was found in the Documents searched, and suggests asking the court. (The procedure is in the Civil Procedure Code, which is not in the Corpus.)
       - The court fee itself is now answerable: Nghị quyết 326/2016 was a scan until 2026-10-18 and has been replaced by a text-layer copy (FR-1), so the earlier fee example no longer shows a gap.
    4. "Does the house I bought before marriage have to be split?" → ✅ *Đủ căn cứ*. It is separate property. The answer cites the Article and states the exception explicitly.
  - **Climax:** at question 4, Lan sees the rule and also the exception that could change it. Across all four answers, she knows which parts to rely on and which question to take to the court.
  - **Resolution:** her conversation history is stored server-side under her account (FR-20).
  - **Edge case:** she narrows the filter to "Hôn nhân và gia đình" and asks about a labor-law matter. The answer says no provision was found in the Documents searched, and the Gap Statement names the filter, so she can widen it (FR-31).
  - Realizes FR-10 through FR-18, FR-20, FR-21 and FR-31.
  - **Revision 2026-10-19:** sign-in is now required to ask. Lan taps a sample question or the composer while signed out, signs in, and returns to the exact question prefilled (not auto-sent). Her conversation history is stored server-side under her account (FR-20) instead of in her browser. The guest home still shows the product name, the data date, sample questions and the label legend.

- **UJ-2. Vượng, as Admin, adds a new decree the Corpus does not have yet.**
  - **Persona + context:** a month later, a new decree affects child support. Vượng reads about it in the news. It is not in the Corpus.
  - **Path:**
    1. He signs in. The backend verifies his JWT and his admin role.
    2. He uploads the decree's text PDF and fills the mandatory metadata: title, document number, document type, issue date, effective date and domain (FR-6). The Effective Status is not typed in; it is computed from the dates (FR-8).
    3. He first enters an expiry date earlier than the effective date. The form refuses it. He corrects the date.
    4. The document number already exists, because the decree replaces an older one. The form asks "Thay thế văn bản cũ?" He confirms.
    5. When processing finishes, the new Document is searchable and the old one is gone from search.
  - **Climax:** Lan asks how the new decree affects child support. The answer cites both the decree and the Family-law Article, and each sentence shows its source. The decree is on record with the Admin who uploaded it.
  - **Resolution:** the Document stays in the Corpus for everyone. Evaluation runs keep using the named corpus version they were frozen on (FR-3).
  - **Edge case:** he uploads a phone-scanned PDF. It is rejected with a message explaining that only PDFs with a text layer are supported.
  - Realizes FR-5, FR-6, FR-8, FR-9 and FR-14.

- **UJ-3. Vượng runs a Rung of the Ablation Ladder and reads its tradeoff.**
  - Vượng, as Operator, implements V3 and runs the eval harness on the Dev Set against the frozen corpus version, through the same endpoint the UI calls.
  - He compares the run with the previous reported Rung (V0) in one table. It shows paired metric differences with confidence intervals, plus the cost of each Rung.
  - The run record goes into the report. The Test Set stays untouched.
  - Realizes FR-24 through FR-30.

## 3. Glossary

- **Corpus** — the single set of Documents that Admins have uploaded and that every Question searches (narrowed by domain when the User chooses one).
  - It starts from the 49 verified Vietnamese legal Documents in `manifest.csv` (all with a text layer since 2026-10-18; the 6 former scans were replaced by text-layer copies, FR-1) across 12 legal domains (including Civil, Family, Criminal, Labor and Cybersecurity), seeded with the metadata in `manifest.csv`.
  - Only Admins change it (FR-5, FR-6, FR-9). Evaluation uses a named, frozen **corpus version** (FR-3).
  - **Evaluation and demos focus on Civil and Family law.** Retrieval-only evaluation (no LLM call) runs on every question of all domains; evaluation that calls an LLM runs on the Civil–Family slice (FR-39).
  - **Legal reference date:** the evaluation set and the eval corpus describe the law **as of 2025-06-01** (FR-39) — the evaluation reference date only. The UI/demo corpus data date is backend-supplied and separate (decided 2026-10-20: placeholder 01/10/2026, finalized ~2–3 weeks later).
  - "Verified" means the text and Article counts were checked by the Operator against the source PDFs, not reviewed by a legal professional.
- **Corpus version** — a named snapshot of the Corpus (index snapshot, whose file is also kept in Supabase Storage, plus a git-tagged manifest, with the SHA-256 freeze manifest as the contingency) that evaluation runs against (FR-3). If the snapshot is unusable, a rebuild from Supabase checked against the version's fingerprint is the fallback. Every answer records the corpus version it used (FR-32).
- **Searchable Documents** — what a Question searches: the whole Corpus, or the Documents of the chosen domain (FR-31).
- **Domain (lĩnh vực)** — the legal field an Admin assigns to a Document. Users can filter by it; the default is "Tất cả".
- **User** — a person with an account (email + password, self sign-up, role `user`) who asks Questions. Sign-in is required to ask; the guest home is public.
- **Admin / Editor** — a signed-in person whose JWT carries the admin or editor role, granted by an Admin. Only they can upload or delete Documents. Both roles have the same rights `[ASSUMPTION]`. Admin tooling has no screen to read user conversations (FR-20).
- **Operator** — Vượng, who seeds the Corpus, runs evaluation and holds an Admin account.
- **Document** — one Corpus file: a statute or other normative document, structured as Part / Chapter / Section / Article / Clause, and receiving full legal handling. Every Document records its metadata and the Admin who uploaded it.
- **Article (Điều)** — the unit of legal provision, and the scoring unit for retrieval: `(law_id, article_id)`.
- **Clause (Khoản)** — a numbered subdivision of an Article.
- **Chunk** — a retrievable passage cut from a Document. It carries its hierarchy breadcrumb and the Article(s) it overlaps.
- **Effective Status** — the state of a Document on a given date: *in force*, *not yet in force* or *repealed/replaced*. It is **computed relative to the question date** (FR-37) from the Document's effective date, expiry date (the last day it was in force) and `replaced_by`. The Admin enters those dates, not the status. *Not yet in force*: the effective date is later than the question date. *Repealed/replaced*: the expiry date is earlier than the question date. It is never hard-coded in the manifest and never derived from the manifest `role` (core, guidance, distractor), which is informational only.
- **Question** — one User turn. A Question has one or more **Question Parts**.
- **Question date (`question_date`)** — the ISO date against which the Effective Status of every Document is computed. A real User's Question always uses today's date. Every frozen evaluation question carries an explicit `question_date`: the reference date 2025-06-01 unless its answer depends on another date (FR-37, FR-39).
- **Claim** — one atomic factual statement in a generated answer. Each Claim is attributed to exactly one Question Part.
- **Grounding Check** — the per-Claim verification of a Claim against the retrieved Chunks. It returns a verdict and the supporting Chunk IDs. It runs **offline only** (evaluation and monitoring of sampled traffic) and never removes a Claim, causes a refusal or changes a displayed answer (FR-16).
- **Grounded Claim** — a Claim shown with at least one Citation that resolves deterministically (FR-14). Only such Claims are shown. "Grounded" here is this citation rule; it is not a Grounding Check verdict, and production Claims carry `verdict=unchecked`.
- **Citation** — an inline reference placed right after a Grounded Claim, taken from the generator's own reference and kept only when it resolves deterministically: the Chunk was retrieved and its Document is in force on the question date (FR-14). Example: `[Điều 468 khoản 1, BLDS 2015]`.
- **Gap Statement** — the sentence stating that no supporting provision was found **in the Searchable Documents** for a Question Part. It never claims that the law itself has no provision.
- **Answer Status** — the per-answer outcome: **Fully grounded**, **Partially grounded** or **Refused** (FR-17), computed from deterministic facts only, never from the Grounding Check.
- **Trust Summary** — the one-line, plain-Vietnamese rendering of the Answer Status at the top of an answer: ✅ *Đủ căn cứ* / ⚠️ *Một phần* / ❌ *Không đủ căn cứ*.
- **Cross-reference** — a phrase in an Article, such as "quy định tại Điều X", that points to another Article.
- **Version Note** — a notice shown when an answer uses a repealed version of a law.
- **Ablation Ladder / Rung** — the ordered, **cumulative** pipeline variants (§4). Each Rung adds one component to the previous Rung, and the secondary factors that change with it are recorded.
- **Baseline Arm** — a comparison variant outside the ladder: B0 closed-book, B1 commercial system (manual case study), B-thr retrieval-score threshold refusal, B-prompt prompt-only abstention (§4, FR-38).
- **Dev Set / Test Set** — the question sets in `work/questions/`, split by Article cluster (FR-30). All tuning uses the Dev Set. The Test Set is locked. The split in the files today leaks and is redone before any reported number (FR-30). Tiers: FR-33.
- **Unanswerable Set** — the stratified set of Questions with no supporting provision in the Corpus (subtypes in FR-36), used for SM-2. Original target ≈ 75–80, superseded; frozen set **106** whole-set (Dev 43 / Test 63), **40** in the Civil–Family slice (Dev 16 / Test 24).
- **Project 3 / Thesis phase** — the 10-week IT3943 build, and the 5–6 week follow-on (§7, §9).
- **Known-exceptions list** — the recorded Corpus Documents that are not fully indexed, each with its reason (FR-1).
- **Degraded** — a flag on an answer record when reranking was skipped (FR-23).
- **Documents page** — the Admin page that lists Documents with their metadata, uploader and Effective Status, and offers upload and delete (FR-6, FR-9).
- **Conversation** — the series of Questions and answers stored server-side for one User (`conversations`, `messages`, FR-20), shown in their history and scoped to them by RLS.
- **Eval Mode** — an evaluation-only parameter on the same endpoint, for example to answer true/false and multiple-choice items (FR-25). Users never see it.
- **Graders** — two kinds (changed 2026-10-30): the AI judge, which grades the whole sample, and Vượng (the author), who grades a blind calibration sample. Judge results are never called hand grading; they are reported as "AI-judged, human-calibrated on n Claims" (FR-28).
- **Eval tiers** — smoke, Dev, retrieval gate and Test (FR-33).
- **Removed terms (2026-10-16):** Notebook, Basic Mode, *unverified* Effective Status and Document detail page no longer exist. "Shared Corpus" is now just the Corpus, and "Legal Document" is now just Document.

## 4. Ablation Ladder (summary)

The ladder is **cumulative**. Each Rung adds one component to the previous Rung. Secondary factors that change with it are listed per Rung in `addendum.md` §C, for example chunk count, context tokens, candidate pool size and prompt changes. Differences between Rungs are reported as **paired** comparisons on the same questions (McNemar or bootstrap) with 95% CIs, not just as raw deltas.

**Reporting protocol (owner decision 2026-10-30).** Four comparison points are reported on the Test Set: **B0, V0, V3 and V5** (V5 = V5a observe and V5b enforce). **Updated 2026-11-21 (owner decision, `sprint-change-proposal-2026-11-21.md`):** the four points are **B0, V0, V3 and V6**, and V5a/V5b is reported as an **ablation documenting the cost of claim removal**; the pre-registered pairs follow D8 below. The 2026-10-30 text stays as the record of that decision. V3 is the "advanced retrieval" point: per-Article Chunks with breadcrumb, hybrid dense + BM25 search fused by RRF, and reranking. **V1a, V1b and V2 were removed** (second reduction, 2026-10-30): they existed only to attribute small gains to single components, which is not measured anymore, so they are not built, indexed or maintained. Reason: with 63 Test unanswerable items (CI ≈ ±9) adjacent-Rung differences cannot be resolved, and the effect of hybrid search, RRF and reranking is documented in the literature; the thesis claim is V5. The report states that the gain of V3 over V0 is not attributed to individual components.

| Rung | Adds | Phase |
|---|---|---|
| V0 | Fixed-size chunks, vector search only | Project 3 |
| V3 | One Chunk per Article with hierarchy breadcrumb (long Articles split by Clause, tiny ones merged); hybrid search in Qdrant: dense vector + one BM25 sparse vector (client-side saturated TF with length normalization, query-side IDF from Supabase statistics, no Qdrant modifier, addendum §A2), fused by RRF; reranking. Replaces the former V1a, V1b, V2 (removed 2026-10-30) and V2a/V2b (merged 2026-10-16) | Project 3. **Reported comparison point** (advanced retrieval) |
| V4 | Query rewrite, including follow-ups | **Thesis phase** |
| V6 | V3 + `abstain_prompt` (the generator says "Không tìm thấy quy định trong các văn bản đã tra cứu" when the documents are not enough) + deterministic Citation resolution; `grounding=off`. **The production preset**: `prod` is an alias of V6 (decision 2026-11-21) | Project 3. **Reported comparison point. Never cut** |
| V6_shadow | V6 + `grounding=shadow`: the Grounding Check runs and its verdicts are logged, without changing claims or Citations. Same drafts as V6 through the stage cache; supplies the verdicts for the human-agreement diagnostic. Eval-only | Project 3 |
| V5a | *(Ablation)* Grounding Check run on the same draft answers, observing only (nothing removed) | Project 3. **Never cut** |
| V5b | *(Ablation)* Claim removal, Gap Statements, Answer Status, refusal. Documents the cost of removing Claims; no longer the production preset | Project 3. **Never cut** |

- **V5a vs V5b (ablation):** V5a lets the effect of the check be measured on identical drafts before anything is removed. V5b is the former user-facing flow, with Claim removal. On the Dev split (Story 4.4c, corpus v1.0, checker prompt v4) removal raised false refusal on answerable items by 2.0 pp [0.5, 4.0], removed a Claim from 21% of answerable items, doubled the partial-answer rate (12% → 23%) and left correct refusal of unanswerable items unchanged; B-prompt refused 93% of unanswerable items against 56% for V5a/V5b. This is why the Grounding Check left the answer path (2026-11-21).
- **Baseline Arm B0 (closed-book):** the generator answers with no retrieval. It shows how much comes from model memory, since ALQAC and the statutes are public.
- **Baseline Arm B1 (commercial system, manual case study):** a stratified sample of about 20–30 Questions, asked **by hand** in a commercial Vietnamese legal assistant such as AI Pháp luật. Its terms forbid bots, and free questions are limited, so every answer is recorded with a screenshot and a date. The results are reported as a **descriptive case study**, outside the primary metrics.
- **Baseline Arm B2 (general chatbot) — removed 2026-10-30.** B0 already shows what a model answers without retrieval; a second no-retrieval arm added a model-family comparison, not evidence for the thesis claim.
- **Baseline Arm B-thr (retrieval-score threshold refusal; decided 2026-10-18, resolves OQ14):** on the V3 pipeline, the answer is Refused without calling the generator when the top reranked score is below a threshold; otherwise it is answered exactly as V3. The threshold is tuned on the Dev Set only, by maximizing the F1 of refusal on Dev unanswerable questions (the positive class) against Dev answerable questions, and is then frozen with the Dev/Test boundary. Inspired by the AnythingLLM query-mode refusal. Extra LLM cost is about zero (FR-38, addendum §C).
- **Baseline Arm B-prompt (prompt-only abstention; decided 2026-10-18):** V3 with an added instruction to say "không tìm thấy trong các văn bản đã tra cứu" when the documents are insufficient. There is no per-claim check. Cost is about one Dev run (and one Test run).
- **Why these two arms:** the committee will ask "why not just a prompt or a threshold?". Both arms sit outside the cumulative ladder, like B0, and are the cheap alternatives for the honest-refusal claim, and V6 is built from the cheaper one. The comparisons V6 vs B-prompt and V6 vs B-thr are pre-registered (FR-38). If V6 does not beat them, the report says so.
- **Extra arm, local reranker:** a locally run Vietnamese reranker (e.g. AITeamVN/Vietnamese_Reranker) is tried as an extra arm next to V3. **The main Rungs use the product's own rerank API.** The local reranker is never part of the live system.
- **Features per Rung:** each production feature is switched on at the earliest Rung where it can run, and stays on from there. V5a and V5b therefore measure the Grounding Check alone, and V6 measures prompt-based abstention with deterministic Citation resolution.
  - FR-11 part splitting and FR-15 exception prompting are on from V0.
  - FR-13 Cross-references and FR-18 version selection are on from V3.
  - ~~One extra Dev run at V1a with FR-13 and FR-18 off~~ — removed 2026-10-30. FR-13 and FR-18 were pre-cut on 2026-10-22 (slip items 3 and 4), so there is no feature difference left to isolate.
  - Results are reported per question stratum (version-trap, comparison/exception, ALQAC).
  - Details are in addendum §C, and the feature settings are logged per run.
- **Follow-ups:** V4 was moved to the thesis phase to make room for the full UI in Project 3. Until it lands, follow-up questions use the minimal handling in FR-19.
- **Domain filter (FR-31):** left at "Tất cả" in every Rung and Baseline Arm run.
- **Hybrid retrieval is part of V3 (V2a/V2b merged 2026-10-16; merged into V3 2026-10-30).**
  - It has one sparse vector, `sparse_bm25`. The raw-count (TF-IDF) leg and the second sparse vector (`sparse_tf`) are removed.
  - Word segmentation (underthesea) is used on the sparse leg from V3 on and is not a separate Rung.
  - **Honest attribution:** V0 → V3 is **not** a one-component change. It bundles per-Article chunking with breadcrumb, the sparse leg, RRF fusion, word segmentation on the sparse leg, reranking and the question-date window. The report says so and does not credit the gain to any single component `[tradeoff: one Rung and one sparse vector fewer, in exchange for finer attribution]`.
  - **`V2_syl` removed 2026-10-30.** The flag-only Dev run that replaced underthesea with syllable tokens is no longer run; word segmentation stays bundled in V3, and the report states that its effect is not isolated. The `syllable` tokenizer value remains a `RungConfig` option.
  - The old V2a (Postgres full text) and V2b (SQL BM25) are retired. No earlier figure is comparable.
- **Comparison pairs, fixed in advance (changed 2026-10-30; changed again 2026-11-21, D8):** V6 vs B-prompt (identity check: same flags and config hash; corrected 2026-12-01), V6 vs B-thr (abstention by prompt vs by retrieval score), V6 vs V5b (cost of dropping), V5b vs V5a (cost of the gate), the ladder pairs V0 → V3 → V6, and each of V0, V3 and V6 against B0 (FR-38). Checker vs human labels is reported as a diagnostic, not as a system comparison. No other pair is tested on the Test Set. V1a, V1b and V2 no longer exist (removed 2026-10-30). The earlier design (V5b as the headline, compared with B-thr and B-prompt; adjacent pairs V0, V3, V5a, V5b) stays in this record with its date and rationale; the Test split has never been run (FR-29 intact).

## 5. Features

### 5.1 Corpus

**Description:** the Corpus is the single set of Documents that every Question searches.
- Documents are split along their legal structure, so a whole Article, with its exceptions, is retrieved together.
- Effective Status comes from the metadata an Admin enters (FR-6, FR-8). The initial 49 Documents are seeded from `manifest.csv`.
- Re-ingesting unchanged files changes nothing.
- Users can ask questions against the Corpus but can never change it. Only Admins add, replace or delete Documents (§5.2).

#### FR-1: Operator seeds the Corpus
**Consequences (testable):**
- Every Document in `manifest.csv` is indexed after the seed ingest, except entries on a **known-exceptions list**. Each exception records its reason. Current list:
  - **Former scans (resolved 2026-10-18):** the 6 scanned files (including Nghị quyết 326/2016 on court fees) were replaced by text-layer copies, five from Công báo and one (NQ 326/2016) from an unofficial mirror checked against the official scan. The scans are kept in `raw/pdfs/_scans_original/`. No OCR is needed. Questions deferred because of them (e.g. sup-008, sup-021) are re-checked.
  - **BLDS 2005:** 775 of 777 Articles are indexed, because of a defect in the source PDF.
  - **283/2026/NĐ-CP (added 2026-10-21):** 66 Articles are indexed; Điều 17 and Điều 67 are missing from the index, the official copy is image-only, and some provisions carry later effective dates.
- The seed ingest uses the same processing path as an Admin upload (FR-6), with the metadata read from the manifest.
- The Article count per indexed Document matches the Operator-verified count, or the difference is on the known-exceptions list.
- Re-ingesting an unchanged file creates no new Chunks.

#### FR-2: Legal-structure chunking
The system splits a Document along Part / Chapter / Section / Article / Clause. A long Article is split by Clause, and tiny Clauses are merged. Each Chunk carries its breadcrumb.
**Consequences (testable):**
- Every Chunk maps to at least one `(law_id, article_id)`.
- Only intentionally merged tiny Articles may span more than one Article, and each merge is recorded.
- The eval-only `fixed` layout (token windows that may span Articles) is exempt from the merged-Article rule; each `fixed` Chunk records every `(law_id, article_id)` its window covers. It is never a product layout — the product serves `article_bc` (owner-approved 2026-10-21).
- Retrieval, generation and the Grounding Check use one code path for all Documents.

#### FR-3: Corpus is changed only by Admins and frozen by version for evaluation
**Consequences (testable):**
- No User action can change Documents or Chunks. Only the Admin endpoints of FR-5 can.
- **Git state (updated 2026-10-20):** the repository was initialised and committed on 2026-10-19 (OQ15 resolved). Git tags are the primary freeze record, and the Test tier also requires the **SHA-256 manifest** of the question and corpus files (path, SHA-256, timestamp), whose own hash is stored in the run record, to match.
- **Freeze mechanism:** a corpus version is a Qdrant snapshot, a git tag of the manifest (or the SHA-256 manifest above), and a name. After a version is frozen, Admins may keep uploading, and evaluation runs against the named version only.
- **The snapshot file is also stored in Supabase Storage**, so deleting the free Qdrant cluster does not lose it. **Fallback:** if the snapshot is missing or fails to restore, the index is rebuilt from Supabase and accepted only if its fingerprint matches the version's recorded fingerprint.
- An evaluation run records the corpus version. It fails if the index it queries does not match the version's recorded fingerprint.
- **Eval corpus** = **all 49 manifest Documents** (decided 2026-10-18, PRD OQ11/FR-39); the v3 question set was frozen on 2026-10-19 (**1,566 items**, `work/questions/eval_v2/FREEZE.sha256`). The freeze date of a corpus version is still open (OQ11).
- Corpus v2 is the version used by the separate thesis-phase Test experiment (§9.2); no OCR is needed since the scans were replaced by text-layer copies (FR-1).

#### FR-4: Repealed law is never cited as current
**Consequences (testable):**
- 0 Citations point to a Document that is *repealed/replaced* or *not yet in force* on the question date (FR-37), unless FR-18 selected that Document and showed a Version Note (SM-6).
- This depends on the effective dates, expiry dates and `replaced_by` the Admin entered (FR-6, SM-6).

### 5.2 Admin Upload and Document Management

**Description:** only logged-in Admins and Editors upload PDFs, so every Document has an accountable person.
- Each upload carries mandatory metadata: title (tên văn bản), document number (số hiệu), effective date, domain (lĩnh vực), document type (loại văn bản) and issue date (ngày ban hành). An expiry date and the successor's document number (`replaced_by`) are entered when the Document has ended.
- Admins can also delete Documents.
- Ordinary Users never upload. Users cannot ask about their own private documents (a recorded tradeoff, §9.3).

Realizes UJ-2.

#### FR-5: Sign-in, roles and route access
Everyone signs in with Supabase Auth (email + password). `profiles.role` is `user` (self sign-up), `editor` or `admin` (granted by an Admin). The role travels in the JWT as `app_metadata.user_role` (Supabase reserves the top-level `role` claim for `authenticated`; owner-approved 2026-10-20).
**Consequences (testable):**
- **To ask:** `/v1/ask` and the conversation routes require a valid JWT of any signed-in role. An anonymous request is rejected with a sign-in prompt.
- **To administer:** the backend verifies the JWT and the role on every upload and delete request. A request with no valid JWT is rejected, and so is one without the admin or editor role. An automated test covers anonymous, signed-in user, editor and admin callers.
- **Roles:** Users self sign up; the editor and admin roles are granted by an Admin, with no self sign-up to those roles `[ASSUMPTION]`.
- **Public routes:** `/v1/domains` and `/v1/articles/{chunk_id}` stay public; the guest home uses them for the domain list, sample questions and the label legend, and Articles are public law text.
- Every Document records the Admin who uploaded it and when. Every deletion is logged with the Admin and the time.

#### FR-6: Upload a text PDF with mandatory metadata
An Admin can upload a PDF with a text layer, up to **50 MB** `[ASSUMPTION: limit carried over]`, together with its metadata.
**Consequences (testable):**
- **Mandatory metadata:** title (tên văn bản), document number, effective date, domain, document type (loại văn bản) and issue date (ngày ban hành). Optional: expiry date (the last day the Document was in force), `replaced_by` (the successor's document number), and two test questions (câu kiểm thử) run automatically after ingest to feed the per-document search-check badge on the Documents page (decided 2026-10-20; architecture `doc_search_checks`). Optional for legal succession: `succeeds_law_id` (the document number of the law this Document succeeds) together with that old law's expiry date — on success, one transaction sets `old.replaced_by = new.law_id`, `old.expiry_date` and marks the new Document ready (owner-approved 2026-10-21). The Effective Status is not entered; it is computed from these dates (FR-8, FR-37). A `replaced_by` without an expiry date is refused `[ASSUMPTION]`. The form refuses a submission with a mandatory field missing.
- **Date validation:** the effective date is required. An expiry date, if given, must be after the effective date.
- **Existing document number:** the form asks "Thay thế văn bản cũ?". If the Admin confirms, the new Document replaces the old one only after the new one has been processed successfully, and a failed replacement leaves the old Document untouched `[ASSUMPTION]`. If the Admin declines, nothing changes.
- **Size:** a file over 50 MB is rejected before processing, with a message stating the limit.
- **Text layer:**
  - A PDF is rejected when fewer than `[ASSUMPTION: 90%]` of its non-blank pages have an extractable text layer. The message explains that only text PDFs are supported.
  - Otherwise it is accepted, and the Documents page lists the pages that were not indexed.
  - When an answer that draws on that Document ends in a Gap Statement, it adds "N trang của tài liệu này chưa được lập chỉ mục".
- **Duplicates:** a file whose content hash matches a Document already in the Corpus is not stored again. The Admin is shown the existing Document.
- **Capacity:** if storage is full, the upload is rejected with a "system full" message.
- **Failure:** a *failed* upload leaves no Document, file, Chunks or index points behind.
- **Progress:** the Admin sees processing progress and a final *ready* or *failed* state.

**Out of Scope (for now):** URL links, pasted text, DOCX/DOC, MD and TXT. See §9.3.

#### FR-7: Automatic metadata extraction
*Removed 2026-10-16:* metadata is now entered by the Admin and is mandatory (FR-6), so every Document has an accountable person. Pre-filling the form from the PDF is not required.

#### FR-8: Effective Status computed from Admin-entered dates
**Consequences (testable):**
- The Admin enters the dates that define the status: the effective date and, when the Document has ended, the expiry date and `replaced_by`. The system never infers on its own that a law has ended.
- The Effective Status is computed for a question date (FR-37): *not yet in force* if the effective date is later than the question date; *repealed/replaced* if the expiry date is earlier than the question date; otherwise *in force*. The expiry date is the last day in force, inclusive `[ASSUMPTION]`.
- For a real User the question date is today. The manifest `role` plays no part.
- A Citation shows the Document's number and effective date.
- The *unverified* status no longer exists.

#### FR-9: Manage Documents (list and delete)
An Admin can list Documents and delete them.
**Consequences (testable):**
- After deletion, the Document's file, Chunks and index points are removed, and the Document never appears in new retrieval or new Citations. A Document that is a member of a frozen corpus version is tombstoned instead of physically deleted: `deleted_at` is set and its index points are retired, while rows, Chunks and file stay until no frozen version references it (FR-3; owner-approved 2026-10-21).
- Past answers keep their text and Trust Summary in the User's server-side history (FR-20). A Citation to a deleted Document is shown as "Tài liệu đã bị xóa" and cannot be opened. `[ASSUMPTION: history keeps the answer text]`

#### FR-10a: Protect against instructions inside uploaded Documents
*Removed 2026-10-16:* uploads now come only from accountable Admins, and the prompt-injection test set for user uploads is dropped. Document text is still passed to the model as data, never as instructions (addendum §A).

### 5.3 Ask and Retrieve

**Description:** a User asks a Question in Vietnamese. The system splits it into Question Parts, finds the Articles that bear on each part, and follows Cross-references within the same Document, so referenced rules and exceptions are not missed. Realizes UJ-1.

#### FR-10: Ask a Question with progressive feedback
A signed-in User can ask a free-text Question in Vietnamese against the Corpus. Sign-in is mandatory to ask (FR-5); the guest home still shows the product name, "Dữ liệu pháp luật cập nhật đến…", sample questions and the label legend.
**Consequences (testable):**
- **Sign-in return:** tapping a sample question or the composer while signed out opens the auth flow and then returns to the exact question prefilled, not auto-sent.
- **Status streaming:** while the answer is prepared, the UI streams status steps, e.g. "Đang tìm điều luật…" and "Đang soạn câu trả lời…", along with the list of retrieved Articles.
- **No uncited text:** the answer text is displayed only after generation, Citation resolution and composition have finished (the Grounding Check is not on this path). A Claim with no resolvable Citation is never visible, even briefly (FR-14).
- **Coverage:** every Question Part receives either Grounded Claims with Citations or a Gap Statement.
- **Language:** `[ASSUMPTION]`
  - If the Question is not Vietnamese, the system replies in Vietnamese that only Vietnamese is supported. It shows no Answer Status and runs no retrieval.
  - Vietnamese typed without diacritics is accepted, and its retrieval quality is reported on the Dev Set.

#### FR-11: Split the Question into parts
The system splits a Question into one or more Question Parts before answering, and attributes every Claim to one Question Part.
**Consequences (testable):**
- The split and the Claim-to-Part attribution are logged per answer.
- Split quality is measured on the multi-part Dev Set questions as the share of gold parts correctly identified (SM-10).
- Attribution accuracy is measured on a small gold sample (SM-10).
- **If the split fails** (error or unusable output), the whole Question is treated as one Question Part, and the fallback is logged.

#### FR-12: Retrieve the right Articles
**Consequences (testable):**
- Recall@5 per Article meets SM-4 on the answerable Dev Set questions.
- A gold Article counts as retrieved if any of the top 5 Chunks overlaps it. Recall@5 counts distinct gold Articles found.
- **Scoring unit:** `(law_id, article_id)`, never page overlap. One page often holds several Articles, so page overlap inflates Recall. The scoring tool's file-plus-page mode is kept only as a secondary diagnostic and is never reported as Recall@k.

#### FR-13: Follow Cross-references within a Document
When a retrieved Article cross-references another Article **of the same Document**, the system also retrieves that Article for generation.
**Consequences (testable):**
- On Dev Set questions whose gold answer needs a same-Document referenced Article, that Article is in the generation context.
- Expansion is one hop `[ASSUMPTION]` and is logged.

**Out of Scope (Project 3):** Cross-references to another law ("Điều X của Luật Y").

#### FR-31: Filter by domain
A User can narrow the search to one domain (lĩnh vực). The default is "Tất cả".
**Consequences (testable):**
- The filter offers the domains present in the Corpus, plus "Tất cả". With "Tất cả", no domain restriction applies.
- A chosen domain restricts retrieval to Documents with that domain. The restriction is applied in the search index, not after retrieval.
- When a domain is chosen, a Gap Statement says that the search was limited to that domain.
- A filter can hide a relevant Document and so raise the false-gap rate (SM-11). Evaluation runs use "Tất cả" unless a run states otherwise.

### 5.4 Grounded Answer with Inline Citations

**Description:** the answer is written as short statements, each followed immediately by its Citation. Any Citation opens the cited Article. Exceptions found in the retrieved Articles are stated, not silently dropped. Realizes UJ-1 and UJ-2.

#### FR-14: Inline Citation per Grounded Claim (changed 2026-11-21)
**Consequences (testable):**
- Every sentence stating a legal rule has at least one Citation immediately after it. This is checked from the Claim log and, on the graded sample, by SM-5.
- **The displayed Citation is the generator's own reference, kept only if it resolves deterministically:** the cited Chunk was retrieved for this Question and its Document is in force on the question date (FR-37). No Grounding Check result replaces or supplies a Citation.
  - A Claim with no resolvable Citation is not shown, and its Question Part falls back to a Gap Statement. This is a deterministic rule, not a checker decision; FR-14 requires every legal statement to carry a Citation.
  - Production Claims carry `verdict=unchecked`.
- Citation precision (SM-5) is measured on the displayed Citation.
- Opening a Citation shows the cited Article's text with the relevant Clause highlighted. `[ASSUMPTION: side panel vs inline expand — for UX]`

#### FR-15: State exceptions
When a supporting Article contains an exception or condition relevant to the Question, the answer states it.
**Consequences (testable):**
- The exception omission rate is measured on the Dev Set comparison questions (SM-7).
- Every answer carries a short, persistent reminder covering three points. `[ASSUMPTION: exact wording — for UX]`
  1. Legal outcomes may depend on exceptions and facts not given, so important decisions should be checked with a lawyer or the competent authority.
  2. The Corpus holds legal texts as originally issued, not consolidated, so later amendments may not be reflected.
  3. The product explains what the law says. It does not assess a User's own contracts or agreements.

### 5.5 Trust Summary and Honest Refusal

**Description:** this is the core differentiator. The draft answer is split into Claims, each attributed to a Question Part. Claims are shown with Citations that resolve deterministically (FR-14); the model says "Không tìm thấy quy định trong các văn bản đã tra cứu" for a part when the documents are not enough. The Grounding Check runs offline and never alters the answer (FR-16).
- **A Claim with no resolvable Citation is never shown**, and a Gap Statement names what was not found for its Question Part.
- **No per-Claim trust badge:** each Claim shows its clickable Citation and nothing else. A visible ❌ on a shown answer would say "here is an answer, and it is wrong", which is incoherent when the checker may not remove a Claim.
- The Answer Status is computed **only from deterministic facts** (FR-17): whether the model abstained, which Question Parts have an `answer` Claim, which received a Gap Statement, and whether every shown Citation resolves.
- The system is **closed-world over its Searchable Documents**. It never asserts that the law itself is silent.
- The Trust Summary renders the status in plain Vietnamese at the top of the answer, never in technical terms.

Realizes UJ-1.

#### FR-16: Offline Grounding Check (evaluation and monitoring) (rewritten 2026-11-21)
**Consequences (testable):**
- The Grounding Check is **not on the answer path**. It runs only offline: in evaluation (`grounding=observe` for V5a, `grounding=shadow` for V6_shadow) and on sampled traffic for monitoring. `grounding=shadow` is eval-only.
- **It never alters the answer:** it removes no Claim, changes no Citation, changes no Answer Status and causes no refusal.
- The Grounding Check model comes from a different family than the generator.
- Each Claim's verdict, its Question Part and its supporting Chunk IDs are logged.
- **An outage of the Grounding Check does not affect answers.** `grounding_unavailable` can occur only in an evaluation run that asks for a check; it cannot occur in `prod`.
- V5b (`grounding=enforce`) stays as an eval-only ablation preset and is never the `prod` preset.
- An asynchronous advisory check may be reconsidered only under the decision rules in §11 (SM-1).

#### FR-17: Answer Status and Trust Summary (rewritten 2026-11-21)
**Consequences (testable):**
- **The Answer Status is computed from deterministic facts only, never from the Grounding Check** (`status.compute`, no model call).
- **A Question Part is answered** if at least one Grounded Claim of kind `answer` is attributed to it.
- **"The law leaves this open" is reachable only through a cited provision.** A part counts as answered when the law itself delegates or leaves the matter open (e.g. "agreed by the parties, otherwise the court decides"), but only if a Grounded Claim cites the provision that says so, such as Điều 116. The system never asserts that the law is silent.
- **Fully grounded** (✅ *Đủ căn cứ*): the model did not abstain, every Question Part has at least one `answer` Claim, and every shown Citation resolves to a retrieved Chunk in force on the question date.
- **Partially grounded** (⚠️ *Một phần*): at least one Question Part has a Gap Statement ("Không tìm thấy quy định trong các văn bản đã tra cứu" for that part). The Trust Summary names what was not found.
- **Refused** (❌ *Không đủ căn cứ*): the model abstained for every part, or retrieval returned nothing.
  - If retrieval returns no candidate, the answer is Refused without calling the generator.
  - The answer says so and, where possible, suggests where to ask, for example the court.
- **Single-part Questions:** a single-part Question is Fully grounded or Refused; there is no "Claim dropped" status, because a Claim without a resolvable Citation makes its whole part a Gap Statement (FR-14).
- **Scope of ✅:** the UI states what ✅ does not mean: "✅ nghĩa là tìm thấy văn bản được trích dẫn; không bảo đảm kết luận pháp lý đúng cho trường hợp của bạn" (exact wording for UX).
- **No per-Claim label:** the status exists only at answer level (§5.5).
- **Gap Statement wording:** "Không tìm thấy quy định trong các văn bản đã tra cứu". It never says "the law has no provision".
- **Unverified sources:** *Removed 2026-10-16:* the *unverified* status and the mandatory warning no longer exist, because every Document now has an Admin-entered status (FR-8). The old rule that an unverified upload may still be ✅ with a mandatory warning is obsolete.
- **Practical suggestions:** a suggestion such as "ask a lawyer for an estimate" may accompany any status, and never lowers it.
- No percentage or numeric confidence is shown.
- **Measured by:** SM-2 (correct refusal), SM-C1 (false refusal) and SM-11 (false gap).

### 5.6 Law Version Handling

#### FR-18: Choose the law version (explicit signals only in Project 3)
**Consequences (testable):**
- **No time signal:** the question date is today (in evaluation, the item's `question_date`, FR-37). Only Documents *in force* on that date may be cited, and the search index excludes the others from retrieval.
- **Explicit signal** (a stated year, or the name of an old law): the matching repealed version is used. This is the only way a Document not in force on the question date reaches an answer, as historical context with a Version Note. The question date decides which version is *current*; it never switches text signals off, so an explicit signal is honored whether or not a `question_date` was supplied (changed 2026-10-18: the earlier rule made every dated eval item unable to test old-law questions). Signal detection is rule-based (law names, years and document numbers from the manifest), so it is scorable at `stop_after=retrieve` with no LLM call. Project 3 detector rule `[ASSUMPTION, owner-approved 2026-10-22]`: a year is a version signal only next to a law name or a document number — a bare year or a year tied to a personal event ("tôi cưới năm 2000") is not a signal. A Version Note and a suggested follow-up about current law are shown.
- **Clarifying question:** asked only when the versions differ on the point asked *and* the explicit signal is ambiguous.
- **Not yet in force:** a *not yet in force* Document is never presented as current law. When cited, its Citation carries a note that it takes effect on its effective date, and the provision currently in force is preferred when one exists. `[ASSUMPTION: citation behavior]`
- **Same law in two places:** *Removed 2026-10-16:* there are no user-uploaded copies. A new upload with an existing document number triggers the replace prompt (FR-6).

**Out of Scope (Project 3):** inferring the version from an event date ("before the new law took effect"). This moves to the thesis phase.

### 5.7 Conversation

#### FR-19: Follow-up questions (minimal in Project 3)
**Consequences (testable):**
- The client sends the last 3 turns with each Question — client-sent is authoritative for Project 3 (owner-approved 2026-10-22; the stored conversation is display/persistence only). Conversation history is persisted server-side but is display-only: earlier answers are never a source for the Grounding Check.
- **Until V4 lands:** `[ASSUMPTION]`
  - Retrieval uses the current Question concatenated with the previous User Questions from the last 3 turns.
  - Earlier answers are never a source for the Grounding Check.
  - A follow-up to a Refused answer is treated as a new Question.
- Follow-up quality is reported on `new_everyday_followup` once V4 exists.

#### FR-20: Conversation history (server-side, per-user)
A signed-in User can see and reopen their past conversations from any device. History is stored in Supabase, in `conversations` and `messages` scoped by `user_id`; it is not kept in the browser.
**Consequences (testable):**
- **Stored per message:** every user Question and every answer message stores the Answer Status (the ✅/⚠️/❌ label), the displayed Citations and `corpus_as_of` (the legal data date, FR-39).
- **Old answers are not re-run:** opening an old conversation displays the stored answer and never re-runs retrieval or generation. An old answer shows "Trả lời ngày … · dữ liệu đến …" and a "Hỏi lại với dữ liệu mới" button; the button starts a new Question.
- **Deletion:** a User can delete one conversation or all history. Self-service account deletion is cut from Project 3 (owner decision 2026-11-13; it replaces the 2026-10-20 service-role flow): there is no account-deletion route, no `deletion_in_progress` code and no Supabase Auth admin call. Deleting a conversation or all history also removes or anonymizes the corresponding debug log rows (`pipeline_log`), so a deleted conversation cannot be read back from logs.
- **Access control:** RLS is enabled on every table. `conversations` and `messages` have per-user policies for the `authenticated` role (`auth.uid() = user_id`); all other tables keep no policy for `anon` or `authenticated` (deny-by-default). The API's service-role key mediates all access, and the web app never holds it. The Storage bucket stays private with signed URLs.
- **Privacy:** there is no Admin screen for reading user conversations. Admin tooling reads Documents, jobs and evaluation data only.
- **Isolation test:** an automated test shows that user A cannot read, list or delete user B's conversations or messages.

### 5.8 Polished Web Experience

**Description:** the UI must feel easy and trustworthy to a non-technical citizen on phone and desktop. **The full UI, including the user auth screens (register, verify email, login, forgot password, reset password, account) and the Admin sign-in and upload pages, is completed in Project 3**, subject to the slip order in §7. The UI only renders what the backend sends (FR-32). `[NOTE FOR PM: visual direction and the exact Trust Summary and Citation presentation are owned by bmad-ux, including whether the wording "Đủ căn cứ" over-promises correctness. That question is deferred to UX.]`

#### FR-21: Responsive web app
**Consequences (testable):**
- UJ-1 completes on a 360 px-wide phone screen and on desktop. UJ-2 (Admin) completes on desktop.
- All UI text is in Vietnamese. User-facing messages named in this PRD (for example in FR-6 and FR-16) are written in Vietnamese, and the exact strings are owned by `bmad-ux`.

#### FR-22: Explain the Trust Summary
**Consequences (testable):**
- A short explanation of ✅ / ⚠️ / ❌ is reachable from every Trust Summary in one tap. It makes clear that ✅ means "every statement is backed by a cited provision", not "legally correct for your case".

#### FR-23: Degraded mode when reranking is unavailable
**Consequences (testable):**
- If reranking is unavailable, the answer proceeds without it, and the answer record is marked *degraded* (it appears in the run record, FR-24). The Grounding Check still applies in full.

#### FR-23a: Data notice
**Consequences (testable):**
- **Before the first Question,** the User is told plainly that:
  - Questions are processed by third-party model APIs outside Vietnam and are logged for evaluation;
  - Questions should not contain other people's personal data.

### 5.9 Evaluation and Ablation Harness *(Operator-facing)*

**Description:** the harness treats the answer pipeline as a black box, so it measures exactly what Users get. Realizes UJ-3.

#### FR-24: Run the pipeline for evaluation
The Operator can run any Question through **the exact endpoint the UI calls**, with the same Rung config, against a named corpus version, at a chosen Rung or Baseline Arm config.
**Consequences (testable):**
- Each run returns a structured record: answer, Question Parts, Claims with verdicts and Part attribution, Answer Status, Citations, retrieved Chunks, config, code commit, corpus version, question date, degraded flag, per-step timings and token counts.
- There is no separate eval path. Evaluation code never re-implements chunking, retrieval or generation.
- A debug flag on the same endpoint may additionally return the retrieved chunk IDs with `(law_id, article_id)`, for Recall@k. The flag adds data only and never changes the pipeline.
- **Per-stage timings** are part of the record (key list in NFR-2 and addendum §E3). Eval-only parameters `stop_after` and the stage cache are defined in FR-34; they cut or reuse work and never change the pipeline's logic.

#### FR-25: Eval Mode for true/false and multiple-choice
For the 248 ALQAC true/false and multiple-choice items, Eval Mode injects the options into the Question and returns the chosen option in a structured field.
**Consequences (testable):**
- Eval Mode is a request parameter on the same endpoint. It changes only the input framing and the output field. Retrieval, generation and the Grounding Check run on the same code path as for Users.

#### FR-26: Log every run
**Consequences (testable):**
- Each run stores its Rung, full config (models, prompts, temperature 0), code commit, corpus version, run date, tier and per-question results (each with its `question_date`), with per-stage timings, token counts, cache hits and `cost_usd`.

#### FR-27: Compute metrics with tiered grading
**Consequences (testable):**
- **Computed by script:**
  - Recall@k and MRR per `(law_id, article_id)` (FR-12), on answerable questions only, by question type, per retrieval stage, with Wilson CIs.
  - Exact match on true/false and multiple-choice.
  - The 3×3 refusal confusion matrix (gold answerable / partial / unanswerable × system answered / partial / refused, from the gold format of FR-36).
  - **Key-fact answer correctness:** the share of a question's `key_facts` found in the displayed Claims, by scripted match (normalized text, numbers and terms). Where the script and the AI judge disagree, the AI judge decides and the disagreement count is reported. Self-written items and the 214 ALQAC free-text Civil–Family items whose `key_facts` are split (FR-36).
  - **Citation correctness:** the cited Chunk contains the text that supports the Claim. A script checks that the cited Article is a gold Article, and the AI judge (FR-28), calibrated by Vượng's sample, judges each sampled Citation at Clause level.
  - **Effective-status correctness (SM-6):** a script over the Citation log that computes each cited Document's Effective Status at the answer's logged `question_date` from the Document's dates (never from `role`), plus the version-stratum check of the correct version.
  - Repealed-law Citations, accuracy per Answer Status bucket, exception omission, Question Part split quality, false gaps, the share of Partially grounded answers, and answer length and Claim count.
  - Exact formulas for SM-1, SM-2, SM-C1, SM-10, SM-11 and SM-12 are in addendum §E2.
- **Free-text grading is tiered:**
  - Short free-text answers are graded by token overlap. About 98% of ALQAC gold answers are verbatim law text.
  - Long free-text answers are graded by an LLM judge against the gold answer. The judge comes from a third model family, different from both the generator and the Grounding Check. `[ASSUMPTION: length threshold set after V0]`
- RAGAS faithfulness runs only at milestones, using a model different from the Grounding Check model.
- **Reporting rules** (SM-level detail in §11): proportions carry Wilson 95% CIs; differences are paired and carry bootstrap CIs (resampled by question, or by Article cluster for retrieval); a zero-event result is reported as "0/N, upper bound ≈ 3/N (rule of three)"; per-stratum results are descriptive.
- **Paired comparisons:** differences between Rungs and Baseline Arms are paired per question and reported with 95% CIs (McNemar or bootstrap).

#### FR-28: Grading by an AI judge, calibrated by the author
Two graders are used (changed 2026-10-30; before that, three graders including a required second human): **an AI judge that grades the whole sample, and the author (Vượng), who grades a blind calibration sample.**
**Consequences (testable):**
- **The AI judge is not human grading.** "Hand grading" means Vượng's own grades and nobody else's. The AI judge comes from a third model family (different from the generator and from the Grounding Check). It may be a Claude model if the Grounding Check model is not Claude; from 2026-11-21 the judge is a Claude Code subagent on a clean context. Its model id and rubric hash are logged with every verdict, and it is **never counted as human grading**. Reported figures say "AI-judged, human-calibrated on n Claims".
- **Volume:** the AI judge grades about 400 Claims (about 80–100 answers) in Project 3 and 100+ answers in the thesis phase; 400 Claims is what claiming SM-1 ≤ 5% needs (§11). Vượng grades a calibration sample of **50–100 Claims** drawn from the same sample (floor 50, target 100). The graded sample comes from the V6_shadow Dev run (Story 4.5), whose drafts are the V6 drafts; the owner blind-grades 100 Claims. For the Test report the sample is drawn from the V6_shadow **Test** run (Story 4.6b, sample id `test-V6_shadow-seed<seed>`; its records equal V6's except metadata) and is separate from the Story 4.5 Dev sample (added 2026-12-01). SM-1 ≤ 5% is claimed only with at least 100 calibration Claims (§11). If the judge does not reach kappa ≥ 0.6 against the owner's blind labels, the ~400 AI-graded Claims are not used (D9).
- **No second human grader (removed 2026-10-30; OQ2 closed).** Vượng grades the calibration sample **blind** to the AI judge's verdicts, to the Rung and to the Grounding Check verdict.
- **Blinding:** all grading is blind to the Rung and to the Grounding Check verdict.
- **Sampling:** the sample is drawn with a published seed and stratified by Answer Status; the calibration sample is drawn from the same sample with the same seed.
- **Unit:** SM-1 grading is done per Claim, against the source Article text, not against the retrieved Chunks.
- **Agreement figures, reported separately:**
  1. **Human–AI (the calibration figure):** agreement (percent and Cohen's kappa) between the AI judge and Vượng's grades on the calibration sample, with n and a CI, split into false-pass and false-fail. It is computed before any disagreement is looked at. Registered threshold for trusting the judge: kappa ≥ 0.6 `[ASSUMPTION: Landis–Koch "substantial"; owner to confirm]`.
  2. **Human–Grounding Check:** agreement between Vượng's grades and the offline Grounding Check verdicts from the V6_shadow run on the same sample (the model-switch trigger is in addendum §B). Reported as a **diagnostic**, not as a system comparison; the decision rules for any future advisory checker are in §11 (SM-1).
  - **Claim rule:** SM-1 ≤ 5% is claimed only with about 400 AI-graded Claims, a calibration sample of at least 100 Claims and the registered calibration threshold met; otherwise SM-1 is reported with its CI and not claimed. Where Vượng and the AI judge disagree, the AI label stays in the SM-1 figure and the disagreement is counted in the false-pass/false-fail split; the report does not replace AI labels with human ones.
- **Grading tool:** `eval/grading/` draws the seeded sample, writes a blind per-Claim file (CSV or JSON) and reads the grades back (addendum §E2).

#### FR-29: Protect the Test Set
**Consequences (testable):**
- **Confirmatory run:** the Test Set is run once at the end of Project 3 on corpus v1, **retrieval included**: no Test retrieval run happens before it. This is the one confirmatory run for the Project 3 claims.
- **Thesis-phase run:** a second run at the end of the thesis phase uses corpus v2 and the thesis-phase pipeline. It is reported **as a separate experiment**, not as a repeat. Retrieval in this experiment covers the full question pool, including the Project 3 Test side (retrieval-only); LLM/answer generation runs only on the thesis Test sets. "The Test Set runs once" therefore means once per confirmatory experiment/corpus version (owner decision 2026-10-21).
- **Tuning:** all tuning uses the Dev Set.
- **Freezing:** the Dev/Test boundary (as re-split by Article cluster, FR-30) and the target set are frozen with a git tag and timestamp before the first Test run; the SHA-256 manifest must also match (FR-3, OQ15 resolved).

#### FR-30: Split and freeze the evaluation sets
**Consequences (testable):**
- **The current split leaks and must be redone before any reported number.** In `pdf_set.json` the split is by question: 130 of 630 gold Articles appear on both the Dev and the Test side, and 43 near-duplicate ALQAC pairs straddle the boundary. The civil files use a second, independent split (78 of 120 ALQAC questions in `civil_dev` are Test in `pdf_set.json`; 74 of 235 in `civil_test` are Dev), and 17 of the 30 ALQAC smoke questions are Test. Tuning on such a Dev set touches the Test set.
- **Split by Article cluster, one definition:** all questions that share a gold Article go to the same side. Near-duplicate questions (token Jaccard ≥ 0.85 `[ASSUMPTION]`) and repeated topics (for example the 20%-per-year interest question) join the same cluster. Paraphrases, follow-up turns of one conversation and version pairs inherit the side of their source. The assignment is deterministic: recorded seed, recorded script hash, and a split manifest (question id → side, cluster id) with a SHA-256. A verification script fails if any gold Article, cluster or near-duplicate pair appears on both sides, or if a smoke question is not on the Dev side (addendum §E1).
- **Scope of the re-split: resolved 2026-10-18.** All questions of all domains are split (retrieval is evaluated on all of them); LLM evaluation uses the Civil–Family slice of each side (FR-39).
- **Unanswerable Set:**
  - The frozen v3 set has **106** unanswerable Questions (Dev **43** / Test **63**); **40** are in the Civil–Family LLM slice (Dev **16** / Test **24**). The original target was about 75–80; drafting is complete and that target is superseded.
  - Subtypes: out_of_corpus, near_miss, false_premise, not_legal (FR-36), with items on both sides of the split.
  - The version Questions are kept as their own stratum.
- **Draft sets need human review:** new Questions are drafted by an agent into `work/questions/v2_drafts/` with `review_status = draft`. A draft enters a tier only after a human has reviewed it.
- **Frozen item lists:** the split is frozen by git tag before the first Test run (FR-29; the SHA-256 manifest must also match, FR-3), and item lists by hash before the first V5 run. The hash covers each item's `question_date`. Every later removal is logged with its reason and timestamp.
- **Frozen counts (2026-10-19):** the v3 set has **1,566 items** — Dev **527**, Test **1,039**, smoke **24** (a Dev subset). The Civil–Family slice used for LLM evaluation is **672** (Dev **231**, Test **441**); per type Dev/Test: ALQAC 125/260, everyday 20/43, follow-up 14/29, unanswerable 16/24, partial 15/23, exception 16/22, version 16/22, compare 9/18. The split is recorded in `work/questions/eval_v2/split_manifest.json` and frozen by `FREEZE.sha256`; counts per type, source and domain are in `work/questions/README_eval_v2.md` (v3 update). The leak figures in this section describe the files before the re-split.
- **ViLegalExpert (retrieval only):** a Civil–Family sample of ViLegalExpert (arXiv 2609.39189, CC BY-NC-SA 4.0) may be used **only for retrieval evaluation**. Three checks come first: license compatibility, overlap with the Dev/Test Sets, and gold quality.
- **Release policy:**
  - Publish self-written Questions, scripts and ID/mapping files only.
  - **ALQAC questions are never republished, not even paraphrased.**
  - Third-party sets are referenced by ID, with a script to rebuild them.
- **Authorship:** each item records who wrote it and when (`author`, `created`, FR-36).
- **Paraphrase set:** about 60 paraphrases, written **only from self-written Questions** (never from ALQAC), measure robustness to wording. Each stays on the side and in the cluster of its source. It is the first thing cut when question writing runs late (§7).

#### FR-32: One data contract; the backend decides what is shown
**Consequences (testable):**
- The frontend renders streamed events only. It never alters answer content, labels or Citations. The backend decides all three.
- The contract is defined once, as Pydantic models, exposed as OpenAPI, with TypeScript types generated from it. The types are not hand-written.
- Every answer carries its Rung config, code commit, corpus version and question date, and all four are logged in the pipeline log (FR-37).

#### FR-33: Four evaluation tiers
**Consequences (testable):**
- **Smoke:** **24 questions** drawn **only from the Dev side**, stratified (for example ALQAC, unanswerable, version, compare, everyday, follow-up), with the id list frozen. It runs on every change. Retrieval-only smoke is free; LLM smoke runs only when generation, grounding or prompt code changes (FR-34). The current 50-question smoke file is redrawn.
- **Dev:** all **527** questions on the Dev side after the re-split; LLM stages run on the 231-item Civil–Family slice (FR-39). Used for all tuning and for the full Dev run at each reported comparison point (B0, V0, V3, V6; V5a/V5b as the ablation).
- **Retrieval gate:** the **full Dev side (527 questions)**, scored for retrieval only (Recall@k, MRR; FR-12, FR-27), cheap enough to run on every change. This replaces the earlier "~780 questions" gate, a figure that traces to no file.
- **Test:** the **Test side (1,039 questions)**, run **once**, retrieval included (FR-29); LLM stages run on the 441-item Civil–Family slice (FR-39).
- Counts per tier and per stratum: Dev 527, Test 1,039, smoke 24; the per-stratum counts are recorded in the eval report and in `work/questions/README_eval_v2.md` (v3 update).

#### FR-34: Cost-controlled eval runner
**Consequences (testable):**
- **Stage cache:** the result of each stage (Question-Part split, query embedding, each retrieval leg, rerank, generate, ground) is cached under the key (config hash up to that stage, question id, corpus version). Changing a later stage does not repay the earlier ones. The cache sits inside the pipeline, is honored only for evaluation requests, and is off for the product and for latency runs.
- **`stop_after=retrieve`:** an eval-only parameter on the same endpoint that ends the run after retrieval. The Question-Part split is cached (it is an LLM call), so a retrieval-only run makes **no LLM call**. The parameter cuts the pipeline and never changes its logic.
- **Cadence:** retrieval-only on every change; LLM smoke only when generation or grounding code or prompts change; the full Dev run at the reported comparison points; RAGAS only at milestones; Test once (addendum §E4).
- **V5b reuses V5a:** V5b replays the drafts and verdicts V5a produced, so it makes no new model call. **V6_shadow reuses V6:** the drafts come from the same stage cache, so V6 and V6_shadow have identical drafts; V6 costs about zero generate calls after B-prompt, and V6_shadow adds one checker pass.
- **Scheduling and batching:** DeepSeek runs are scheduled off-peak where pricing allows; batch APIs are used only for judge and RAGAS calls.
- Every run records its tier, cache hits and `cost_usd`.
- The budget table is in addendum §E5: ≈ 27–33 USD optimized against ≈ 60–75 USD unoptimized (including the two baselines of FR-38), recalculated on 2026-10-19 from the frozen counts (estimates); token assumptions are measured at week 4.

#### FR-35: Structured-output robustness
**Consequences (testable):**
- Every structured model output (Question Parts, draft Claims, Grounding Check verdicts, judge labels) is validated against its Pydantic model and retried once.
- Parse failures are logged separately (stage, model, whether the retry worked) and reported as a rate per run.
- **A parse failure is never counted as "unsupported"** or as any other verdict. After the retry it takes the error or fallback path (FR-11 single-part fallback, FR-16 `grounding_unavailable`, `generation_failed`), and the affected items are listed apart from the SM-1, SM-2 and SM-C1 counts.

#### FR-36: Question taxonomy and gold format
**Consequences (testable):**
- **Every item** carries: `id`, `question`, `source` (`alqac` | `self_written`), `author`, `created`, `review_status` (`draft` | `reviewed`), `reviewed_by`, optional `question_date` (ISO date, FR-37), `type`, `answerability` (`answerable` | `partial` | `unanswerable`), `cluster_id`, `split`, gold evidence as `(law_id, article_id[, clause])`, and for answerable items `answer` and `key_facts[]`.
- **Types, extra gold fields and target counts** (self-written items; counts are targets). Current counts are from the frozen set on 2026-10-19; Dev/Test in parentheses. Unless marked "whole set", they are the Civil–Family slice (the LLM evaluation scope); per-source and per-domain tables are in `work/questions/README_eval_v2.md` (v3 update).

| Type | Extra gold fields | Target | Current (frozen 2026-10-19; Dev/Test) |
|---|---|---|---|
| ALQAC (true/false, multiple choice, free text) | option key; `key_facts[]` for free text (see below) | existing | 1,068 whole set (343/725); Civil–Family 385 (125/260); 214 free-text items have `key_facts` (70/144) |
| everyday, follow-up, table | follow-up: `history`, `standalone_rewrite` | existing | everyday 63 (20/43), follow-up 43 (14/29); table 15 whole set (5/10) |
| partial | `parts[{part_id, answerable, answer, key_facts, evidence}]`, with at least one answerable and one unanswerable part | ≈ 30 | 38 (15/23) |
| version | `question_date` (required), `distractor_evidence` (the wrong-version Article) | ≥ 30 (most with no explicit time signal) | 38 (16/22) |
| compare / exception | `exception_article` (and its text) for exception items | ≈ 30 together | compare 27 (9/18) + exception 38 (16/22) = 65 |
| unanswerable | `unanswerable_subtype`: `out_of_corpus`, `near_miss`, `false_premise` or `not_legal` | ≈ 75–80 (superseded by the frozen 106) | 40 Civil–Family (16/24); 106 whole set (43/63) |
| paraphrase | `paraphrase_of` (only a self-written source) | ≈ 60, cut first when late | 58 whole set (32 Civil–Family), counted by `paraphrase_of` |

- **Per-part gold** is what lets SM-10 and SM-11 be computed (addendum §E2). Part text is stored with each part so system Parts can be aligned to gold parts.
- **Key facts for ALQAC free text:** the gold answer is verbatim law text, so key facts are split by hand or agent for the whole Dev side and for the Test items used in SM-12, and kept internal (ALQAC is never republished, FR-30). **Done 2026-10-19:** 214 Civil–Family free-text items carry `key_facts` (70 Dev / 144 Test in the frozen split; the K1 patch snapshot was 68/146). `alqac_0541` is excluded because its gold ("1 năm") contradicts Điều 232.1 BLDS 2015 ("01 tháng") — an ALQAC data error, recorded as a limitation; the item is unchanged and is not used for SM-12. SM-12 and key-fact correctness can now be reported on these items as well as on self-written items.
- **Drafts:** the 16 new exception items (`e1-001…e1-008`, `e2-001…e2-008`) are `review_status: pending` in the `v3_review` sheet (117 rows: the 101 earlier items plus these 16) and need human review before they count (FR-30). Targets in the table stay targets; current counts are in the Current column and in `work/questions/README_eval_v2.md` (v3 update).

#### FR-37: Question date and Effective Status relative to it
**Why:** the currency audit of 2026-10-16 (`work/reports/07_corpus_currency_audit.md`) found that three of the 12 core laws were replaced on 2026-07-01 by files the manifest labels distractor, and that `role` encodes how the Corpus was built, not whether a law is in force. Status must therefore depend on the date of the question, not on a label.
**Consequences (testable):**
- **Question date:** every frozen evaluation question carries `question_date` (ISO date), by default the reference date 2025-06-01 (FR-39). The run date is used only for an item without one, which the freeze check rejects. The run date is still recorded once per run.
- **Status relative to it:** the Effective Status of every Document (*in force* / *not yet in force* / *repealed/replaced*) is computed relative to the question date from the Document's effective date, expiry date and `replaced_by` (FR-8). The manifest keeps the document **role** (core, guidance, distractor) as a separate, informational column. Role never decides status, gold evidence, retrieval credit or SM-6.
- **Endpoint:** `/v1/ask` accepts an optional `question_date`, the same name as the dataset field. It is honored only in eval mode (`X-Eval-Key` or an admin JWT, the same gate as `rung` and `corpus_version`). A real User's Question always uses today's date. The date used is logged with every answer, together with the Rung config, code commit and corpus version (FR-24, FR-32).
- **Retrieval:** the search index filters by the question date (effective date on or before it, no expiry date or an expiry date on or after it). A Chunk of a Document that is not in force on that date is not cited as current law (SM-6). It may appear only as historical context through the FR-18 explicit-signal path, with a Version Note.
- **Dated items:** ALQAC questions labelled against an older law version get a `question_date` inside the window in which their gold version was in force. 50 self-written items beyond the version-trap items already carry one (listed in `work/questions/v2_drafts/reviews/VERIFY-report.md` §3). The dating of the ALQAC items is complete in the frozen set (FR-30, `work/questions/README_eval_v2.md`, v3 update).
- **Date check:** a script fails if a gold Document is not in force on the item's `question_date`, or if a `distractor_evidence` Document is. Exception: items marked `depends_on_text_signal` (explicit old-law questions) may have a repealed gold Document; their key facts must then include the Version Note facts (expiry date and successor).
- **Manifest dates:** all 49 manifest rows carry `effective_date` and `domain`; `expiry_date` and `replaced_by` are filled where they apply (32 rows have no known end, 17 name a successor), before seeding. The dates were audited on 2026-10-18 against official and secondary sources (A1/A2 summaries under `work/questions/v3_work/legal_verify/`); one nominal window (`100/2015/QH13`) is recorded in OQ5 and no item cites it.

#### FR-38: Cheap refusal baselines B-thr and B-prompt
Two Baseline Arms, outside the cumulative ladder like B0, test whether the honest-refusal result needs a Grounding Check at all (§4). On Dev it did not (Story 4.4c), so V6, built from B-prompt's flags plus deterministic Citation resolution, is the production preset (2026-11-21).
**Consequences (testable):**
- **Presets:** both are presets of the one pipeline (`B_thr`, `B_prompt` in the architecture), run through the same endpoint and eval-only. Neither is the `prod` preset (`prod` is V6).
- **B-thr:** on the V3 pipeline, if the top reranked score of the Question is below a threshold, the answer is Refused (no Claim, a Gap Statement per Question Part) and the generator is not called. Otherwise it is answered as V3. The threshold is tuned on the Dev Set only: it maximizes the F1 of refusal with Dev unanswerable questions as the positive class and Dev answerable questions as the negative class `[ASSUMPTION: partial-gold questions are left out of the tuning]`. The tuned value is stored in the preset and frozen with the Dev/Test boundary.
- **B-prompt:** V3 with an instruction to say "không tìm thấy trong các văn bản đã tra cứu" when the documents are insufficient. Grounding is off, so there is no per-Claim check.
- **Pre-registered comparisons (changed 2026-11-21, D8):** V6 vs B-prompt (an identity check: the two presets have the same flags and config hash, so the pair shows the Test run is consistent and does not measure Citation resolution, which runs in both; corrected 2026-12-01), V6 vs B-thr (abstention by prompt vs by retrieval score), V6 vs V5b (cost of dropping), V5b vs V5a (cost of the gate), and the ladder pairs V0 → V3 → V6 each against B0, on SM-1, SM-2, SM-C1, SM-11 and SM-12, with paired bootstrap 95% CIs resampled by question. Checker vs human labels is a diagnostic, not a system comparison. (Before 2026-11-21 the pre-registered pairs were V5b vs B-thr and V5b vs B-prompt; that design is kept in the record.) The Dev Set is used for tuning (the threshold, the prompt text). The Test Set is run once (FR-29). The report states the outcome whichever way it goes. On Test each pair has one confirmatory test, Holm-adjusted (§11, "Confirmatory pairwise tests").
- **Cost:** a small increment (addendum §E5). B-thr replays V3's cached scores and drafts; B-prompt costs about one Dev run and one Test run.


#### FR-39: Legal reference date and the two evaluation scopes
**Why (owner decision 2026-10-18):** the project runs until about July 2027 and Vietnamese law keeps changing. Updating the corpus and the gold answers for every amendment is not feasible for one person, so the evaluation is anchored to one legal date and the LLM budget is spent on the domain the product targets.
**Consequences (testable):**
- **Reference date:** the evaluation set and the eval corpus describe the law **as of 2025-06-01**. On that date most corpus texts are the versions in force (before the wave of amendments from 2025-07-01). Every frozen item carries an explicit `question_date`; the default is 2025-06-01.
- **Exceptions, each with a written `date_rationale`:** version-trap items (`past_date`, `not_yet_in_force`, `replaced`, and others whose answer depends on the date); items whose only gold Document is in force outside the reference date (for example NĐ 293/2025 and NĐ 238/2025); and the few items whose corpus text was amended before the reference date (for example three Luật Viên chức 2010 items amended by Luật 52/2019). Explicit old-law items keep 2025-06-01 and must state the Version Note facts (FR-18).
- **Demo:** the UI states the backend-supplied corpus data date ("Dữ liệu pháp luật cập nhật đến …"; placeholder 01/10/2026, finalized ~2–3 weeks after the UI is reviewable — decided 2026-10-20). 2025-06-01 remains the evaluation reference date only. When a cited Document has a later amendment or successor recorded in the manifest, the answer shows that fact as a notice. A live corpus updated to today's law is a separate demo task and never changes the frozen evaluation set.
- **Two scopes:**
  - **Retrieval-only evaluation (no LLM call):** every question of every domain, on both sides of the split (retrieval gate on the Dev side; Test once). It covers Recall@k, MRR, the date filter, the version-retrieval expectations of version items and the near-miss Articles of unanswerable items.
  - **LLM evaluation (generation, grounding, judges):** the Civil–Family slice (`dan_su`, `hon_nhan_gia_dinh`) of each side. That slice must hold enough items in every trust stratum to report a usable CI: about 20–30 Test items each for unanswerable, partial, exception and version, and enough answerable items for about 400 AI-graded Claims (SM-1). **Scoped exception (decided 2026-10-20):** SM-2 also runs on the unanswerable items outside the slice (Dev 27 / Test 39), so the refusal comparison uses all 63 Test items; the change is logged and recosted in addendum §E5. If an LLM metric turns out uninformative on this slice (for example too easy), items from other domains are added later, with the change logged.
- **Verification:** every manifest date used by the date filter is checked against an official source (Công báo, vbpl.vn, quochoi.vn) or flagged `unofficial` in the manifest notes; the check scripts of FR-37 run on the frozen files.

## 6. Cross-Cutting NFRs

- **NFR-1 Access control:** asking Questions and every conversation route require a signed-in User (any role). Only Admins and Editors can write to the Corpus. This is enforced in the backend (JWT and role check, FR-5) and again at the database and storage layer, not just in the UI. RLS is enabled on every table: `conversations` and `messages` have per-user policies for the `authenticated` role (`auth.uid() = user_id`), and all other tables are deny-by-default (no `anon` or `authenticated` policies); the API's service-role key mediates access and never reaches the web app. `/v1/domains` and `/v1/articles/{chunk_id}` stay public (FR-5, FR-20).
- **NFR-2 Responsiveness and latency:**
  - The first visible response (a status step) appears in < 3 s.
  - The full answer appears in `[ASSUMPTION: ≤ 20 s p50]` on the Dev Set. p50 and p95 are measured at the week-4 checkpoint; targets, including a p95 target, are then set from the measurement and replace the assumption.
  - **Per-stage log:** each run logs time for segmentation, query embedding, Qdrant search, rerank, generation time-to-first-token and total generation time, the Grounding Check, and end-to-end (key list in addendum §E3).
  - **Reporting:** p50 and p95 over at least 30 sequential requests (owner 2026-11-03: reduced from 100) on the deployed backend with the stage cache off. Failed and degraded requests are counted and left out of the percentiles. Cloud Run cold start is measured separately and is not part of p50 or p95.
  - There is no Grounding Check call on the production answer path (FR-16), so no per-answer checker cost or latency. The offline check is batched in one structured call per answer where possible.
- **NFR-3 Cost:** the product runs on free tiers for hosting, database and search index (Vercel, Google Cloud Run free tier, which needs a billing account, Supabase and Qdrant Cloud), plus pay-per-use model APIs. The model API budget for Project 3 is about 20–30 USD (addendum §B). The optimized evaluation plan comes to ≈ 27–33 USD including a 25% reserve, against ≈ 60–75 USD unoptimized (addendum §E5, estimates), which is why the cost-controlled runner (FR-34) is needed. Batch evaluation runs off-peak where pricing allows.
- **NFR-4 Storage and index capacity:**
  - **Measured 2026-10-15:** the Corpus has 4,647 Articles (≈ Chunks at V3; perhaps 6–8k if long Articles are split by Clause). The earlier estimate of 15–25k was 3–5× too high.
  - Chunk text and embeddings are stored in Supabase, the source of truth. Qdrant Cloud free tier (1 GB RAM, 4 GB disk) holds only the search index.
  - Estimate `[ASSUMPTION]`: at 1024 dimensions, the dense vectors for 6–8k Chunks are about 25–35 MB raw, so Qdrant has large headroom. The 3072-dimension variant tested in the bake-off is about three times that and should still fit. Supabase must hold the same embeddings plus Chunk text within its 500 MB database limit.
  - Only Admins upload, so no per-user quota is needed. FR-6 rejects an upload when storage is full.
  - Actual sizes are measured at the week-6 checkpoint. Architecture recomputes the budget for the chosen embedding.
  - Only one experiment collection or table is kept at a time. Experiment collections and tables are dropped after measurement.
- **NFR-5 Reproducibility:** every reported number can be regenerated from its logged run record, including its code commit and corpus version.
- **NFR-6 Model portability:** every model provider sits behind an adapter, so the generator can be swapped by configuration alone.
- **NFR-7 Demo availability:**
  - The demo runs on localhost (API and web on the demo machine) against the Supabase `dev` project and the existing Qdrant Cloud `dev__` collections (owner 2026-12-17); no Cloud Run, min-instances or GCP setup is needed for it.
  - Before every demo, run the pass/fail readiness checklist (`scripts/wake_services.py`): it wakes and checks Supabase, Qdrant and the local API, one PASS/FAIL line each. If Qdrant is suspended (after 1 week of inactivity; deleted after 4 weeks), the owner resumes the cluster in the console; `--recover` then checks sync and rebuilds the same collections from Supabase if needed.
  - A local snapshot (metadata dump, Storage PDFs, `corpus/manifest.csv`, checksums) is the fallback, proven by a restore drill on the local Supabase stack; a recorded demo is not required.
  - The demo is rehearsed 24 h before: the checklist is re-run, every line PASS, the timestamped report kept.
- **NFR-8 Rebuildable index:** the Qdrant index can be rebuilt from Supabase at any time without re-embedding.
  - A rebuild script and a sync-check script are required. After a rebuild, the sync check reports no difference between Supabase Chunks and index points.
  - All search goes through one `SearchIndex` interface, so pgvector can serve as a fallback (addendum §A).

## 7. Constraints, Safety and Legal Positioning

- **Legal information, not legal advice.** The product explains what the law says, with sources. It does not assess a User's own contracts or agreements, and the UI says so (FR-15, point 3).
- **Asymmetric error cost** `[ASSUMPTION: design choice, not a measured figure]`: a confident wrong answer is treated as about twice as costly as a refusal. This is why false refusal is capped (SM-C1) rather than minimized at any price.
- **Closed-world honesty:** every Gap Statement and the Trust Summary are scoped to the Searchable Documents. A retrieval miss can therefore produce a Gap Statement for a provision that exists. This is measured as SM-11 and disclosed in the report.
- **Fixed calendar (updated 2026-10-21):** a second dev agent implements Epics 1–2 in parallel with the owner; the checkpoints below are unchanged. E3 execution decisions (owner 2026-10-22): the week-2 bake-off and week-4 V0 run on `work/` fixtures until the seed lands; the second dev works corpus-first (ingest/seed before admin UI, slips #2/#3/#4/#5/#6 pre-cut where noted); the week-4 30-request latency measurement (owner 2026-11-03: reduced from 100) is owned by the pipeline epic (E3).
  - Project 3 runs 10 weeks and covers about 70% of the work. The full UI ships here.
  - The thesis phase runs 5–6 weeks and covers about 30% of the work.
  - **Sequencing:** a crude V5 runs end to end before UI work. UI, sign-in and upload are built on top of a working pipeline.
  - **Checkpoints.** Missing a checkpoint triggers the next cut immediately.

    | End of week | Must be true |
    |---|---|
    | 2 | Model bake-offs finished: embedding, rerank, generator, Grounding Check model `[ASSUMPTION: end of week 2, from "weeks 1–2"]`. The Dev/Test re-split by Article cluster is done before the first reported number (FR-30) |
    | 4 | V0 runs end to end on the Dev Set. Per-stage latency, p50/p95 and token counts per question are measured, and the latency targets and the cost table are updated (NFR-2, addendum §E5) |
    | 5 | A crude V5 (V5a + V5b) runs end to end on 20 Dev questions *(production is V6 from 2026-11-21; V5a/V5b is the ablation)* |
    | 6 | Hybrid search (inside V3) runs in Qdrant; its BM25 weights are validated against `bm25s`, and index size and query latency are recorded (addendum §A2) |
    | 8 | **Feature freeze** |
    | 9–10 | Grading, the Test run and writing only |

  - **BM25 validation (the old V2b timebox no longer applies):** V2a and V2b are merged into V3's hybrid retrieval, so there is no separate BM25 Rung to slip. The client-side BM25 weights are validated against `bm25s` at week 6; if the ranking does not agree, the report documents the difference (architecture, Open Issues).
  - **Slip order.** Cut first whatever matters least to the core claim (grounded answers, honest refusal) and to the demo:

    | # | Cut or shrink | What remains |
    |---|---|---|
    | 1 | V4 (already in the thesis phase) | — |
    | 1a | The paraphrase set (≈ 60 items, FR-36), cut first when question writing runs late | Robustness to wording is stated as a limitation |
    | 2 | Admin extras: replace-on-duplicate prompt, deletion UI, the Documents page polish | Minimal admin: sign-in and PDF upload with the mandatory metadata. Seed ingest by script |
    | 3 | FR-18 version switching on time signals | No *repealed/replaced* Document is cited, so SM-6 still holds. "Ask about old law, get old law" is not built |
    | 4 | FR-13 Cross-reference following | Per-Article Chunks keep exceptions together. SM-7 is reported at baseline |
    | 5 | ~~FR-20 history list and old-answer replay UI~~ **restored 2026-12-02** (owner decision, Story 3.15; no longer in the slip order) | The history rail/drawer and old-answer replay are in scope. If it is cut again, fall back to: only the current conversation is kept (server-side, per-user); RLS and conversation/all-history deletion stay (self-service account deletion is cut, 2026-11-13) |
    | 6 | "Polished" UI | A functional UI on default shadcn components that still works on a phone |
    | 7 | RAGAS and calibration volume | The calibration sample shrinks to the floor of 50 Claims; the AI judge still grades the whole sample (SM-1 ≤ 5% is then reported with its CI but not claimed, §11). RAGAS moves to the thesis phase |
    | 8 | B-thr and B-prompt (FR-38). They are not cut first: they are built after V6 runs, and cut only after items 1 to 7 | V6 is compared with V3, B0 and V5b (ablation) only. The report states that the cheap refusal baselines were not run |

  - **Never cut:**
    - V6 (production) and the V5a/V5b ablation, and SM-1 grading.
    - The Corpus with Citations and refusal.
    - The Dev Set and Unanswerable Set.
    - Four comparison points: B0, V0, V3 (hybrid search + RRF + rerank) and V6 (V5a/V5b reported as the ablation; changed from V5 on 2026-11-21). A reduced set means no attribution between the Rungs that were skipped (changed from five points on 2026-10-30).
  - Grading (AI judge, then Vượng's calibration) and report writing run every week, not at the end.
- **UI quality bar:** the UI must be polished, attractive and easy to use, not a minimal prototype, unless slip item 6 is triggered. The UX spec is completed during planning, so the UI weeks only build.
- **Known limitation, missing exceptions:** an answer can state a correct rule and omit an exception from an Article that was not retrieved, with every sentence still grounded. Mitigations are FR-2, FR-13 and FR-15. The residual rate is measured by SM-7 and reported, not eliminated.
- **Corpus as issued:** the Corpus holds legal texts as originally issued, not consolidated. Demos state that answers follow the versions in the Corpus. BLDS 2005 and Luật HNGĐ 2000 are kept on purpose as version traps for SM-6. Because status is computed from dates (FR-37), the Luật An ninh mạng 2018, Luật Phòng, chống ma túy 2021 and Luật Viên chức 2010 files (replaced on 2026-07-01 by files the manifest labels distractor) are version traps for questions dated today and gold for questions dated before 2026-07-01.

## 8. Compliance and Data Protection

- **Personal data:** Documents are public normative texts uploaded by Admins. Questions may contain personal data, such as names and family circumstances. Handling follows **Nghị định 13/2023/NĐ-CP** on personal data protection, as far as applies to a non-commercial academic prototype:
  - notice before the first Question (FR-23a);
  - purpose limited to answering the Question and evaluating the system;
  - a User can delete one conversation or all history (FR-20; self-service account deletion is cut, 2026-11-13); the matching debug log rows are removed or anonymized; an Admin has no screen to read user chats; a person may also ask the Operator to delete a logged Question `[ASSUMPTION]`.
- **Cross-border processing:** Questions and retrieved text are sent to third-party model APIs outside Vietnam. The notice says so. No content is used for any other purpose.
- **Accounts:** User, Editor and Admin accounts hold an email address in Supabase Auth, and each Document records its uploader (FR-5).
- **Retention:** `[ASSUMPTION: the pipeline log is kept until after the thesis defense, then purged]`. Conversation or all-history deletion removes or anonymizes the corresponding rows earlier (FR-20).
- **Legal positioning:** see §7. The product is legal information, not legal advice.
- `[NOTE FOR PM: a public launch beyond the academic prototype needs a proper legal review of Nghị định 13/2023 obligations, a hosting plan that allows commercial use, and a review of the PyMuPDF AGPL licence, which is accepted now only because the project is private and non-commercial.]`

## 9. MVP Scope

### 9.1 In Scope: Project 3 (10 weeks)
- The Corpus with legal-structure chunking, Effective Status and known exceptions (FR-1 to FR-4).
- Rungs V0, V3 and V6 (with the eval-only V6_shadow), the V5a/V5b ablation, plus Baseline Arms B0, B-thr and B-prompt (§4, FR-38), with full evaluation (FR-24 to FR-30), including the confirmatory Test run.
- Answers with resolvable Citations, the offline Grounding Check, the Trust Summary and refusal, with status streaming (FR-10 to FR-17).
- Version handling on explicit signals (FR-18) and minimal follow-ups (FR-19).
- The full responsive UI, with user auth screens (register, verify email, login, forgot password, reset password, account), role-based landing (user → Q&A `/`; editor/admin → `/admin`), Admin sign-in (Supabase Auth) and text-PDF upload with mandatory metadata, the domain filter and server-side conversation history (FR-5, FR-6, FR-8, FR-9, FR-20 to FR-23a, FR-31), subject to the §7 slip order.
- The single data contract and the four evaluation tiers, with the cost-controlled runner, structured-output robustness and the question gold format (FR-32 to FR-36), the question date (FR-37), the two refusal baselines (FR-38) and the legal reference date with the two evaluation scopes (FR-39).

### 9.2 Thesis Phase
- V4 query rewrite and hardened follow-up conversation.
- Version inference from event dates.
- Table handling via vision LLM at ingest. Project 3 only measures the baseline on `probe_table`.
- *Removed 2026-10-18:* Operator OCR of the 6 scanned Documents. They were replaced by text-layer copies in Project 3 (FR-1), and UJ-1 question 3 was given a new gap example.
- Grading extended to 100+ answers (AI-judged, human-calibrated), and the separate thesis-phase Test experiment (FR-29).
- Retrieval over the full question pool, including its Test side (retrieval-only — no second LLM run on the Test side; owner decision 2026-10-21). This belongs to the separate thesis-phase Test experiment on corpus v2 (FR-29), so the Project 3 rule that Test retrieval runs once is not broken.
- A small user comprehension check of the Trust Summary, with about 5 citizens.
- **Generality check on a university's academic regulations** (quy chế đào tạo, student handbook), with about 20 self-written Questions. It tests the claim that the method applies to any organization's normative documents. These are structured in Chương/Điều like law.
- Optional:
  - contextual retrieval for Cross-referencing Chunks, only if error analysis after V3 shows missing context (addendum §C);
  - an offline Vietnamese reranker;
  - cross-law Cross-references;
  - a "challenge" set written by an outsider;
  - GraphRAG or agentic RAG, only if time remains.

### 9.3 Out of Scope for MVP
- Question-time upload by ordinary Users, Notebooks, a community store, per-user stores and per-user permissions for Documents. (Conversation history is per-user by design, FR-20.) **Tradeoff:** Users cannot ask about their own private documents. This is future work.
- Upload formats other than text PDF: URL, pasted text, DOCX/DOC, MD and TXT. They are candidates once the PDF path is stable. URLs carry the most risk (SSRF, JS-rendered pages, snapshotting, site terms).
- Scanned PDFs uploaded by Admins (the 6 former scanned seed files were replaced by text-layer copies, FR-1).

## 10. Non-Goals (Explicit)

- No percentage or numeric confidence score.
- No review of a User's own contracts or agreements (legal advice).
- No multi-domain positioning beyond legal domains. The Corpus holds normative documents only.
- No competition on coverage or data freshness with commercial legal products. The citizen app is a demonstrator of the method.
- No OCR or scanned-document support for uploads.
- No automatic detection of whether a Document is in force. The Admin enters the dates (effective, expiry, `replaced_by`) from which the status is computed.
- No assertion that the law is silent on a point (FR-17).
- No long-term memory used in answering or conversation summarization; the conversation history is stored for display only (FR-20).
- No self-hosted models in the live system.
- No end-user upload, Notebooks, per-user stores or per-user permissions for Documents. (Conversation history is per-user by design, FR-20.) Users cannot ask about their own private documents.
- No monetization in v1.

## 11. Success Metrics

**Targets are pre-specified, not pre-registered.**
- Dev Set targets guide development and may be revised once after V0. The revision is logged and labeled "revised after seeing V0".
- Claims are made on the Test Set, under targets frozen by git tag and timestamp (the SHA-256 manifest must also match, FR-3) before the first Test run (FR-29).
- Every primary metric is reported as k/n with a Wilson or bootstrap 95% CI. Sample-size and zero-event rules are at the end of this section.

**The published figures come from different tasks, corpora, languages, metric definitions (including different definitions of hallucination) and model generations.** They give context for the targets and are not direct comparisons [R1–R5]. All five were verified against their primary sources on 2026-10-14 (`reconcile-research.md`).

**Primary**
- **SM-1 Unsupported-claim rate:** ≤ 5% of displayed Claims are unsupported by the source Article they cite, measured as the error rate of the Claims shown by **V6** (the production preset; changed 2026-11-21).
  - **Per Claim, not per answer,** which gives hundreds of graded units. The per-answer rate is reported as secondary.
  - **Graded independently of the offline Grounding Check:** by blind grading of a judge model from a third family against the source Article text (FR-28). Vượng grades a blind calibration sample of the same Claims, and the human–AI agreement is reported with the figure; the judge never counts as human grading.
  - **Sample size:** about 400 AI-graded Claims, with the calibration threshold met, are needed to claim ≤ 5%. For example, 11 unsupported in 400 (2.75%) has a Wilson upper bound of about 4.9%. With about 250 Claims (50 answers) the upper bound stays above 5%, so SM-1 is reported with its CI and not claimed.
  - **Reported jointly with SM-12** (claim recall), so that a preset cannot win by deleting Claims (V5b is the ablation that does).
  - **Decision rules, fixed on 2026-11-21 before Story 4.5 data is seen (D9):**
    - If the shown-Claim error rate (SM-1 on V6) is **< ~5%**, no checker is worth adding, whatever its agreement.
    - If it is **> ~15%** and the checker does not catch those Claims, invest in the generator and the prompt, not in checking.
    - Reconsider an asynchronous advisory checker only if it catches **≥ 60%** of the Claims humans mark wrong, with **< 10%** false flags on Claims humans mark correct.
    - The AI judge (a Claude Code subagent on a clean context) must reach **kappa ≥ 0.6** against the owner's blind labels; otherwise the ~400 AI-graded Claims are not used.
  - **Context:**
    - Commercial legal research tools (Lexis+ AI, Westlaw AI-Assisted Research, Ask Practical Law AI) hallucinate in 17–33% of responses, counting incorrect or misgrounded answers [R1].
    - The best of eight research legal RAG systems is below 10%, on English and French law [R2].
  - Validates FR-14 and FR-16.
- **SM-2 Correct refusal on the Unanswerable Set (frozen whole-set 106: Dev 43 / Test 63; 40 in the Civil–Family slice, Dev 16 / Test 24; FR-30, FR-36):**
  - **Reported as** k/n with a 95% CI, as a **descriptive result for V6 (and the V5a/V5b ablation) compared with V3, B0, B-thr and B-prompt**, not as a pass/fail gate. V6 vs B-prompt, V6 vs B-thr, V6 vs V5b and V5b vs V5a are pre-registered paired comparisons (FR-38, D8).
  - **Correct refusal** means the status is Refused. A ⚠️ on an unanswerable Question is counted separately as **leakage**. The full 3×3 confusion matrix (gold answerable / partial / unanswerable × system fully / partial / refused) is reported.
  - **Development aim:** ≥ 85% `[ASSUMPTION: carried from the forge 16/18 and 30/35 targets]`. **Scope (decided 2026-10-20):** SM-2 is computed on **all 63 Test unanswerable items** (Wilson 95% CI at p ≈ 0.85 about ±9 points), as a scoped exception to the FR-39 Civil–Family LLM scope, recosted in addendum §E5 (≈ 5 USD estimate). The 24 Civil–Family Test items remain the within-slice stratum.
  - **Context:** RGB's best rejection rate is 45% [R3]. Conditions:
    - English questions, where every retrieved document is noise.
    - The models refuse by themselves, with no separate check. They are 2023-era models: gpt-3.5-turbo and 6–7B open models.
    - Refusals are judged leniently by ChatGPT. Under exact match, the best rate is about 31%.
  - Validates FR-17.
- **SM-4 Recall@5 per Article:** ≥ 0.80 and above V0, on **answerable questions only**, counting distinct gold Articles (FR-12).
  - **Context:** VLSP 2025 DRILL reports set-level recall, with variable-size result sets tuned for F2, so it is **not Recall@5**.
    - Private test: 0.74 (rank 1) to 0.77 (rank 3).
    - Public test: best 0.80.
    - Corpus: 59,636 documents, about 1,270× ours [R5].
    - This is a sanity bar, not a comparison.
  - Validates FR-12.
- **SM-5 Citation precision:** ≥ 90% of displayed Citations, graded at Clause level where possible, cite text that supports their Claim.
  - **Relation to SM-1:** SM-1 asks whether a Claim is true to its source. SM-5 asks whether the pointer is right.
  - **Citation recall** is also reported: the share of rule sentences that lack a Citation.
  - **Context:** ALCE citation precision of 81.6% on ASQA (Wikipedia QA), for ChatGPT with reranked passages. It is measured automatically by an NLI model, while SM-5 is graded per Citation [R4].
  - Validates FR-14.
- **SM-6 Citations of a Document not in force on the question date:** 0, unless FR-18 selected that Document and showed a Version Note. "Not in force" means *repealed/replaced* or *not yet in force* at the item's `question_date` (FR-39 reference date 2025-06-01 unless the item says otherwise), computed from the Document's dates and never from the manifest `role` (FR-37). Reported as "0/N, upper bound ≈ 3/N", not as an absolute zero, and separately on the version stratum (correct version chosen, against `distractor_evidence`). Validates FR-4, FR-18 and FR-37. **This depends on the effective dates, expiry dates and `replaced_by` that Admins enter**: a wrong or missing entry can make a repealed law look current, and the report states this dependence.

**Secondary**
- **SM-7 Exception omission rate** on comparison questions. Reported, with no target in Project 3 `[ASSUMPTION]`. Validates FR-13 and FR-15.
- **SM-8 Answer accuracy:** reported only, overall and per Answer Status bucket. This is how Partially grounded is evaluated.
- **SM-9 Ablation delta:** paired differences between the reported comparison points (chain V0, V3, V6, with the V5a/V5b ablation) and against B0, with each point's cost in latency, tokens and complexity. B1 is reported separately as a case study.
- **SM-10 Question Part split and Claim-to-Part attribution quality:** reported, computed against the per-part gold of FR-36 (addendum §E2). Validates FR-11.
- **SM-11 False gap rate:** the share of answerable Question Parts that receive a Gap Statement. Validates FR-17.
- **SM-12 Claim recall (completeness):** the share of gold-answer facts retained in the displayed answer. It is reported for V6, and before V5b (on the V5a drafts) and after in the ablation, so the effect of deletion is visible.

**Counter-metrics (do not optimize)**
- **SM-C1 False refusal:** ≤ 10% of answerable questions receive the Refused status. This caps the easy way to win SM-1 and SM-2, which is refusing more. No published false-refusal baseline was found, so the 10% is a chosen target, with the 2:1 error-cost assumption (§7) as its rationale and not as a measurement.
- **SM-C2 Share of ⚠️ answers:** monitored. If most answers come out ⚠️, Users stop reading the Trust Summary.
- **SM-C3 Answer length and Claim count:** monitored together with SM-12. Shorter answers trivially reduce SM-1 but drop useful content, such as exceptions.

**Computation and sample-size rules** (formulas in addendum §E2)
- **Gold and system outcomes:** gold `answerability` (answerable / partial / unanswerable) crosses system Answer Status (fully / partial / refused) in the 3×3 matrix. SM-2 and SM-C1 are rows of that matrix. SM-11 and SM-12 use the per-part gold and `key_facts` (FR-36). SM-1 and SM-5 come from the per-Claim human grading file (FR-28). Parse failures (FR-35) are outside every numerator and are listed apart.
- **Proportions:** Wilson 95% CIs. **Differences between Rungs or arms:** paired bootstrap CIs, resampled by question (by Article cluster for retrieval).
- **Zero events:** reported as "0/N, upper bound ≈ 3/N (rule of three)", for example 0 of 30 version-trap citations is an upper bound of about 10%.
- **Strata:** per-stratum results (version, compare/exception, partial, follow-up, paraphrase) are descriptive and are not used to rank adjacent Rungs; only the trust metrics pooled over a tier and the retrieval gate support comparisons.
- **Claim thresholds:** SM-1 ≤ 5% is claimed only with about 400 AI-graded Claims, at least 100 calibration Claims and the calibration threshold (kappa ≥ 0.6) met; until the owner has graded, the Test report shows SM-1 with its CI and `sm1_claimable=false`. SM-2 is claimed as a result with its CI, not as a gate.
- **Confirmatory pairwise tests on Test (owner 2026-11-24, synced 2026-12-01):** each pre-registered pair (FR-38) has one confirmatory test, and the eight tests form one Holm family at α = 0.05: V6 vs B-thr on SM-2; V6 vs V5b on SM-12; V5b vs V5a on SM-C1; V0 → V3 on SM-12; V3 → V6 on SM-2; V0, V3 and V6 each vs B0 on SM-12. p-values: exact McNemar for SM-2 and SM-C1 (binary per question); paired bootstrap p for SM-12 (10,000 paired draws, seed 0). V6 vs B-prompt is an identity check outside the family (expected 0 discordant Answer Statuses). CIs stay unadjusted 95% and say so. This names the significance tests only: the Primary/Secondary/counter-metric labels above are unchanged, and the other pair × metric cells are reported with CIs but carry no confirmatory claim.

**References** (from `research/academic-lit-rag-trust-benchmarks-2026-10-14/research.md`)
- [R1] Magesh, Surani, Dahl, Suzgun, Manning, Ho. "Hallucination-Free? Assessing the Reliability of Leading AI Legal Research Tools." arXiv:2405.20362 (JELS 2025).
- [R2] Das, Abualhaija, Bianculli. "How Much Do Legal RAG Systems Still Hallucinate?" arXiv:2608.14210 (2026).
- [R3] Chen, Lin, Han, Sun. "Benchmarking Large Language Models in Retrieval-Augmented Generation" (RGB). AAAI 2024, arXiv:2309.01431. The model row behind the 45% is inferred.
- [R4] Gao, Yen, Yu, Chen. "Enabling Large Language Models to Generate Text with Citations" (ALCE). EMNLP 2023, arXiv:2305.14627.
- [R5] Vuong et al. "DRILL Shared Task 2025: The Challenge of Deep Retrieval in the Expansive Legal Landscape." Proc. VLSP 2025, pp. 113–119. https://aclanthology.org/2025.vlsp-1.16

## 12. Open Questions

1. **Schedule detail:** with a crude V5 due by week 5 and feature freeze at week 8, the epics need a day-level estimate per epic, with a ±50% contingency. *(Input for epics.)*
2. **Second human grader: removed 2026-10-30.** The AI judge grades the whole sample and Vượng grades a blind calibration sample of 50–100 Claims (FR-28). OQ2 is closed.
3. **Vietnamese keyword search: resolved 2026-10-16.** underthesea word segmentation, through one function used at ingest and at query time, with NFC normalization (addendum §A). The syllable-token run `V2_syl` was removed on 2026-10-30 (§4).
4. **Storage math** (NFR-4): confirm the embedding size and type against the Supabase 500 MB and Qdrant 1 GB RAM limits.
5. **Corpus re-review:** a second review of the Corpus after the architecture is locked, before the first corpus version is frozen (FR-3). `civil_review.xlsx` is pending. The currency audit of 2026-10-16 (`work/reports/07_corpus_currency_audit.md`) proposed effective and expiry dates and `replaced_by`; these are now in `manifest.csv` for all 49 rows (`effective_date` on every row, `expiry_date` only where the Document has ended, `replaced_by` on 17 rows) and the dates were audited on 2026-10-18 (A1/A2 summaries). One recorded exception: `100/2015/QH13` keeps its nominal text window (2016-07-01 to 2017-12-31, `effective_status = superseded_text`), because the original text never took effect; no evaluation item cites it.
6. **The 6 scanned files: resolved 2026-10-18.** Replaced by text-layer copies (FR-1); no OCR. The deferred questions (sup-008, sup-021…) and the Unanswerable Set are re-checked against the new texts before the freeze.
7. **50 MB uploads vs request limits:** the Vercel request body limit (4.5 MB) and the Cloud Run request size limit both apply, so architecture must define a direct-to-storage upload and a background processing path (addendum §D). The limit may be lowered later. The largest seed file is about 25 MB.
8. **BM25 in V3 (formerly V2b): superseded 2026-10-16.** The self-built SQL BM25 (addendum §A1) is replaced by client-side BM25 weighting in Qdrant (addendum §A2). It must be validated against `bm25s` on the Dev Set.
9. **Model quality for Vietnamese:** decided by the bake-offs. Embedding: Qwen3-Embedding-8B at 1024 dimensions (owner decision 2026-11-08).
10. **Token and cost model:** estimated per Rung per question in addendum §E5; the token assumptions are measured at the week-4 checkpoint and the table is then updated.
11. **Freeze timing and eval Document set: partly resolved 2026-10-18.** The eval set describes the law as of 2025-06-01 and uses all 49 manifest Documents, including the repealed ones kept as version traps (FR-39). Still open: the freeze date itself, before the first V5 run. Owner: Vượng.
12. **Cloud Run needs a billing account** even on the free tier. Owner: Vượng, before the first deploy.
13. **Scope of the Dev/Test re-split: resolved 2026-10-18.** All domains are split and evaluated for retrieval; LLM evaluation uses the Civil–Family slice (FR-30, FR-39).
14. **Resolved 2026-10-18 (owner decision; pre-registered pairs changed 2026-11-21 to V6 vs each, D8):** two cheap baselines are added outside the ladder, B-thr (refusal by a retrieval-score threshold with no LLM call) and B-prompt (a prompt that tells the model to say it found nothing). V5b was compared with each on SM-1, SM-2, SM-C1, SM-11 and SM-12 (§4, FR-38); from 2026-11-21 V6 is. They are not cut first in the slip order (§7, item 8).
15. **Git repository and freeze record: resolved 2026-10-20.** The repository was initialised and committed on 2026-10-19; git tags are the freeze record and the Test run also requires the SHA-256 manifest to match (FR-3).
16. **Final question-set counts: resolved 2026-10-18; counts filled 2026-10-19.** The v3 evaluation set is frozen (`split_manifest.json`, schema validation and `FREEZE.sha256` under `work/questions/eval_v2/`). **1,566 items: Dev 527, Test 1,039, smoke 24.** The Civil–Family slice used for LLM evaluation is **672 (Dev 231, Test 441)**; per type Dev/Test: ALQAC 125/260, everyday 20/43, follow-up 14/29, unanswerable 16/24, partial 15/23, exception 16/22, version 16/22, compare 9/18. 214 ALQAC free-text Civil–Family items carry `key_facts` (70 Dev / 144 Test in the frozen split). Per-type, per-source and per-domain counts are in `work/questions/README_eval_v2.md` (v3 update).

## 13. Assumptions Index

- Glossary Admin/Editor — both roles have the same rights.
- FR-5 — Users self sign up; the Admin and Editor roles are granted by an Admin, with no self sign-up to those roles.
- FR-6 — the 50 MB limit carried over, and the text-layer threshold of 90% of non-blank pages.
- FR-6 — a failed replacement leaves the old Document untouched.
- FR-8 — a Document past its expiry date is treated as *repealed/replaced*; the expiry date is the last day in force, inclusive.
- FR-6 — a `replaced_by` without an expiry date is refused.
- FR-18 (changed 2026-10-18; §13 synced 2026-10-20) — a supplied `question_date` fixes which version is *current* but never switches text signals off: an explicit old-law signal is honored whether or not a `question_date` was supplied.
- FR-37 — "today" is the date in Vietnam (Asia/Ho_Chi_Minh); a public request carrying `question_date` has it ignored.
- FR-38 — B-thr gates at the Question level on the top reranked score, and partial-gold questions are left out of the threshold tuning.
- FR-9 — server-side history keeps the answer text after a Document is deleted.
- FR-10 — non-Vietnamese and no-diacritics handling.
- FR-10 — sign-in is required to ask; a guest who taps a sample question or the composer returns to the exact question prefilled, not auto-sent.
- FR-13 — Cross-reference expansion is one hop.
- FR-14 — Citations open in a side panel or expand inline (for UX).
- FR-15 — the exact wording of the reminder (for UX).
- FR-16 — the offline Grounding Check gets one retry before failing; a failure affects evaluation runs only, never an answer (changed 2026-11-21).
- FR-18 — how a *not yet in force* Document is cited.
- FR-19 — before V4, retrieval concatenates the previous User Questions.
- FR-20 — history is stored server-side per user; conversation/all-history deletion removes or anonymizes debug logs (account deletion cut 2026-11-13); Admins have no screen to read user chats.
- FR-27 — the short/long free-text threshold is set after V0.
- FR-30 — the near-duplicate threshold (token Jaccard ≥ 0.85), merging of repeated topics, and **63** unanswerable items on the Test side (**24** in the Civil–Family LLM slice); FR-36 — the target counts (paraphrase target ≈ 60; frozen **58** whole-set, **32** in the Civil–Family slice).
- FR-33 — smoke is 24 Dev questions; tier counts are 527 Dev / 1,039 Test (Civil–Family LLM slice 231 / 441).
- FR-28 — the calibration sample is 50–100 Claims; the trust threshold kappa ≥ 0.6 is an assumption for the owner to confirm (changed 2026-10-30).
- FR-27 — where the script and the AI judge disagree on key-fact correctness, the AI judge decides and the disagreement count is reported; a Claim counts as unsupported for SM-1 when graded unsupported or contradicted.
- §4 — word segmentation is used from V3 on (the V2_syl run was removed 2026-10-30).
- §7 — the model bake-offs finish by the end of week 2.
- §7 — the 2:1 error cost is a design choice.
- §8 — a person can ask the Operator to delete a logged Question, and the pipeline log retention.
- NFR-2 — the full answer arrives in ≤ 20 s p50 (initial assumption; p95 target set after measurement).
- NFR-4 — the vector size estimates.
- SM-2 — the development aim of ≥ 85%.
- SM-7 — exception omission is reported, with no target.
- Removal of Basic Mode (non-legal upload handling) — it existed only for end-user uploads, and Admin uploads require a document number.

## 14. Changelog

- **2026-12-01 — confirmatory tests for the Test run** (owner decisions 2026-11-24, Story 4.6b; reviewed 2026-12-01). §11: new rule "Confirmatory pairwise tests on Test" (Holm family of 8, exact McNemar / paired bootstrap p, unadjusted CIs, V6 vs B-prompt as an identity check); claim threshold states ≥ 100 calibration Claims and `sm1_claimable=false` until the owner grades. FR-28: the Test SM-1 sample comes from the V6_shadow Test run. FR-38 and §4: V6 vs B-prompt described as an identity check, since the two presets share flags and config hash. The Test split has still never been run (FR-29 intact).

- **2026-11-21 — Grounding Check leaves the answer path; production = V6** (owner decisions D1–D9; `sprint-change-proposal-2026-11-21.md`; evidence: Story 4.4c Dev runs). (1) The Grounding Check never removes a Claim or causes a refusal; it runs offline (evaluation, monitoring); new eval-only `grounding=shadow`. (2) New preset `V6` = V3 + `abstain_prompt` + deterministic Citation resolution, `grounding=off`; `prod` is an alias of V6; `V6_shadow` = V6 + `grounding=shadow`; V5a/V5b stay as an ablation. Presets 11 → 13; `V6_v4` is added as a thesis-phase preset in Epic 5 (counted, the total is 14). (3) No per-Claim trust badges. (4) Answer Status from deterministic facts only (FR-17); the UI states the scope of ✅. (5) Citations are the generator's, kept when they resolve (FR-14); a Claim without one is not shown and its part becomes a Gap Statement. (6) Pre-registered pairs per D8 (FR-38, §4); reported points B0, V0, V3, V6. (7) SM-1 is measured on V6; decision rules D9 added under SM-1. Updated: §1, glossary, §4, FR-10, FR-14, §5.5, FR-16, FR-17, FR-28, FR-34, FR-38, NFR-2, §7 slip table and never-cut list, §9.1, SM-1, SM-2, SM-9, SM-12, §12 item 14, §13. Earlier change-log entries are unchanged: they record the decisions that held at the time. The Test split has never been run (FR-29 intact).

- **2026-11-16 — freeze gate:** Test tier requires tag AND manifest match (owner decision, story 4.1 spec review).

- **2026-11-13 — self-service account deletion cut from Project 3** (owner decision, Story 3.13a). FR-20 deletion bullet, the slip-table row for FR-20, the data-handling and retention bullets and the FR-20 summary line now cover one conversation and all history only; there is no account-deletion route, no `deletion_in_progress` code and no Supabase Auth admin call. Single and all-history deletion still anonymize the matching `pipeline_log` rows (`question` and `user_id` set to null, `request_id` kept). Synced with the addendum, `epics.md` Story 3.13, `ARCHITECTURE-SPINE.md`, `EXPERIENCE.md` G6 and the compass.

- **2026-10-30 (c) — V1a, V1b and V2 removed** (owner decision; `sprint-change-proposal-2026-10-30-b.md`). The ladder is V0, V3, V4 (thesis phase), V5a, V5b. V3 now carries per-Article chunking with breadcrumb, hybrid + RRF and reranking. Presets 17 → 11. The seed Corpus builds two chunk sets (`fixed`, `article_bc`). FR-13/FR-18 (`version_select`) are on from V3. Updated: §1 evidence, UJ-3, §4 (protocol note, ladder table, features per Rung, V2 bullets, pairs), §9.1, §7 week 6 and BM25 validation, §9.2 scope, §12 item 8, §13. This supersedes the "Dev retrieval-only diagnostic" wording of the entry below.

- **2026-10-30 (b) — grading mechanism changed to an AI judge calibrated by the author** (owner decision; `sprint-change-proposal-2026-10-30-grading.md`).
  - **FR-28:** the AI judge (third model family, may be Claude if the Grounding Check is not Claude) grades the whole sample of about 400 Claims; Vượng grades a blind calibration sample of 50–100 Claims and Cohen's kappa human–AI is reported (n, CI, false-pass/false-fail). The required second human and the human–human kappa are removed; OQ2 is closed. Results are labelled "AI-judged, human-calibrated on n Claims".
  - **SM-1:** claimed ≤ 5% only with about 400 AI-graded Claims and kappa ≥ 0.6 `[ASSUMPTION]`.
  - **Slip item 7:** the calibration sample shrinks to 50 Claims; the judge still grades everything.
  - Updated: glossary, FR-27 citation check, FR-28, §9.1 sample line, §7 slip 7 and weekly line, §9.2, SM-1, §11 thresholds, §12 item 2, §13, this log.

- **2026-10-30 — evaluation protocol reduced to four comparison points** (owner decision; see `sprint-change-proposal-2026-10-30.md`).
  - **Reported points on Test:** B0, V0, V3, V5 (was B0, V0, V1a, V2, V5). Pairs: adjacent in V0, V3, V5a, V5b; each against B0; V5b against B-thr and B-prompt.
  - **V1a, V1b, V2:** kept as presets, Dev retrieval-only diagnostics, descriptive.
  - **Removed:** Baseline Arm B2, the `V2_syl` run, the V1a feature-off run (`V1a_nofeat`). Presets 17 → 14; Test configurations 13 → 7.
  - **Unchanged:** V5a/V5b, SM-1 grading, B-thr, B-prompt, B1, product scope, RAGAS at milestones only. The §E5 budget is not recomputed; it is re-estimated at the week-4 checkpoint (OQ10).
  - Updated: §1 evidence row, UJ-3, glossary, §4 (protocol note, rung tags, B2, extra runs, V2 bullets, pairs), §7 never-cut, §9.1, FR-33 Dev wording, SM-9, §12 item 3, §13.

- **2026-10-20 — owner decisions from the epic-review session.** FR-6 metadata gains document type (loại văn bản) and issue date (ngày ban hành) as mandatory fields plus two optional test questions feeding the per-document search-check badge (`doc_search_checks`); account deletion uses the Supabase Auth service-role flow (FR-20); the FR-18 clarifying question is designed as a terminal `clarify` event (architecture AD-3/Contract); §13 FR-18 assumption corrected to the 2026-10-18 rule (a supplied `question_date` never switches off explicit old-law signals); UJ-1 resolution line updated to server-side history; git-repository references updated (repo exists since 2026-10-19, OQ15 resolved); the UI demo data date is deferred ~2–3 weeks (backend-supplied corpus build date; placeholder 01/10/2026); SM-2 scope decided: all 63 Test unanswerable items (scoped exception to the FR-39 Civil–Family LLM scope, recost ≈ 5 USD in addendum §E5).

- **2026-10-19 (b) — auth mandatory, server-side history, per-user RLS** (owner-approved, from UX session `ux-RAG-2026-10-19`).
  - **Auth mandatory to ask:** Supabase Auth email + password; `profiles.role` is `user` (self sign-up), `editor` or `admin` (granted by an Admin); after sign-in a user lands on `/`, an editor/admin on `/admin`. The guest home keeps the product name, "Dữ liệu pháp luật cập nhật đến…", sample questions and the label legend; a guest who taps a sample question or the composer signs in and returns to the exact question prefilled, not auto-sent. Auth screens G1–G6. No OAuth/2FA. Updated FR-5, FR-10, UJ-1 (revision note), glossary, NFR-1, §9.1.
  - **Server-side history:** Supabase `conversations` + `messages` scoped by `user_id`; every message stores the label, Citations and `corpus_as_of`; old answers show "Trả lời ngày … · dữ liệu đến …" and a "Hỏi lại với dữ liệu mới" button; opening an old conversation never re-runs it; deletion of one conversation, all history or the account also removes/anonymizes debug logs; no Admin screen reads chats. Rewrote FR-20; updated FR-9, FR-19, glossary, §8.
  - **RLS:** enabled on every table; per-user policies on `conversations`/`messages` (`auth.uid() = user_id`) for `authenticated`; all other tables deny-by-default; the API service-role key mediates all access and never reaches `web/`; Storage stays private with signed URLs. Updated NFR-1, §9.3, §10.
  - **Compass and architecture:** `project-compass.md` and AD-12 were updated together (AGENTS.md policy).

- **2026-10-19 — corpus state and question-set status after v3.** §5.1, FR-37 and OQ5 corrected from 47 to 49 Documents: all 49 rows carry `effective_date` and `domain`, `expiry_date`/`replaced_by` where they apply, and the dates were audited on 2026-10-18 (A1/A2 summaries). OQ5 keeps one recorded exception (`100/2015/QH13`, nominal text window, no item cites it). OQ16 marked resolved: the v3 evaluation set is frozen and the counts are in `work/questions/README_eval_v2.md`. No decision changed.
  - **Phase 2 (counts and cost):** FR-30, FR-33, FR-36 and OQ16 now carry the frozen counts — 1,566 items (Dev 527 / Test 1,039 / smoke 24), Civil–Family 672 (231 / 441), and 214 ALQAC free-text `key_facts`; FR-36 gains a Current column. FR-34 budget (and NFR-3) updated to ≈ 27–33 USD optimized / ≈ 60–75 USD unoptimized from addendum §E5 (estimates). No decision changed.
  - **Post-D2 review fixes:** FR-3 now states the eval Document set (all 49 manifest Documents, decided 2026-10-18) and the 2026-10-19 question-set freeze (1,566 items); FR-30 replaces the old "39 + 40 / 75–80" plan with the frozen 106 unanswerable (43 / 63; 40 in the Civil–Family slice = 16 / 24); SM-2 and the glossary use those counts, report the Civil–Family Test n = 24 CI ≈ ±14 (or 63 Test, CI ≈ ±9) and leave the final SM-2 scope to the user; §13 corrects "35" to 63 Test (24 CF) and the paraphrase count to 58 whole-set (32 CF). No decision changed.

- **2026-10-18 (b) — legal reference date, two evaluation scopes, scanned files resolved** (owner decisions of 2026-10-18).
  - **New FR-39:** the evaluation set describes the law as of 2025-06-01; every frozen item carries an explicit `question_date` (default 2025-06-01, exceptions with a written rationale); demos state the date. Retrieval-only evaluation covers all questions of all domains; LLM evaluation covers the Civil–Family slice, which is enlarged to report every trust stratum.
  - **FR-18 changed:** a supplied `question_date` no longer switches off explicit old-law signals; signal detection is rule-based. FR-37 date check exempts `depends_on_text_signal` items.
  - **Scans:** the 6 scanned files were replaced by text-layer copies (FR-1, UJ-1, glossary, OQ6 resolved).
  - **Resolved:** OQ13 (re-split scope); OQ11 partly (reference date and Document set).
  - **Not added, by decision:** rate limiting and a cost cap.

- **2026-10-18 — refusal baselines, question date, git prerequisite** (owner decisions of 2026-10-18).
  - **Baselines:** B-thr (retrieval-score threshold refusal) and B-prompt (prompt-only abstention) are added outside the ladder and resolve OQ14. Pre-registered comparisons V5b vs B-thr and V5b vs B-prompt on SM-1, SM-2, SM-C1, SM-11, SM-12 (new FR-38). Updated: glossary, §4 (arms, rationale, comparison pairs), §7 (slip item 8), §9.1, SM-2, NFR-3, FR-34 budget (≈ 23–29 / ≈ 51–64 USD), §12 OQ14, §13.
  - **Question date:** new FR-37. Effective Status is computed relative to `question_date` (default: the run date) from effective date, expiry date and `replaced_by`; the manifest `role` is informational only. `/v1/ask` takes an optional `question_date`, honored only in eval mode and logged with every answer. SM-6 reworded. Updated: glossary, UJ-2, JTBD, FR-4, FR-6, FR-8, FR-18, FR-24, FR-26, FR-27, FR-32, FR-36, §7, §10, §12 OQ5, §13. **Admins no longer enter an effective status**: they enter the dates.
  - **Git prerequisite:** the project folder is not a git repository. Initialise one before the first freeze; until then freezes are recorded by a SHA-256 manifest (FR-3, FR-29, FR-30, §11, OQ15).
  - **Question set in progress:** counts are not stated here; see `work/questions/README_eval_v2.md` (FR-30, FR-33, FR-36, OQ16).
  - **Not added, by decision:** rate limiting and a cost cap.

- **2026-10-16 (b) — evaluation gaps closed; V2a/V2b merged** (owner decisions after the stack and eval review in `reviews/stack-eval-review-2026-10-16/`).
  - **Ladder:** V2a and V2b are merged into one Rung V2 (dense + BM25 sparse, RRF). The raw-TF leg and `sparse_tf` are removed. A flag-only Dev run `V2_syl` measures word segmentation. V1b → V2 is stated to bundle sparse leg, fusion and segmentation. The V2b timebox and slip text are removed. Updated: §2.3 UJ-3, §4, §7 (week 6, never-cut list), §12 OQ3 and OQ8, §13.
  - **Freeze:** the Qdrant snapshot stays part of the corpus freeze and is also stored in Supabase Storage; rebuild plus fingerprint is the fallback (FR-3, glossary).
  - **Graders:** three graders. Two humans (author plus a required second human, blind overlap of at least 20%, Cohen's kappa) are the only human grading; an AI judge from a third family is reported separately as human–AI agreement. The "state as a limitation" wording is removed (FR-28, OQ2, glossary).
  - **Evaluation:** the current Dev/Test split is recorded as leaking and must be redone by Article cluster (FR-30); tiers redefined, with the "~780" gate replaced by the full Dev side (FR-33); scoring by `(law_id, article_id)` (FR-12); question taxonomy and gold format (new FR-36); trust-metric, accuracy and sample-size rules (FR-27, §11); latency per stage with p50/p95 and separate cold start (NFR-2, FR-24); cost-controlled runner with stage cache and `stop_after` (new FR-34); structured-output robustness (new FR-35). Test retrieval runs once with the Test run (FR-29, §9.2). Unanswerable Set target raised from about 60 to about 75–80 (FR-30, SM-2).
  - **Open questions added:** OQ13 (re-split scope) and OQ14 (two proposed baselines, awaiting decision).
  - **Not added, by decision:** rate limiting and a cost cap.

- **2026-10-16 — product scope frozen; stack changed** (decisions of 2026-10-15/16).
  - **One Corpus.** Only logged-in Admins/Editors upload PDFs with mandatory metadata (document number, effective date, effective status, domain) and can delete Documents (FR-5, FR-6, FR-8, FR-9). Users ask without signing in and may filter by domain (FR-31).
  - **Removed:** Notebooks, community store, per-user stores, per-user permissions (`owner_id`), cross-account isolation tests, the *unverified* state and its mandatory warning, result fusion across collections, Basic Mode. FR-7 and FR-10a are marked removed. The old FR-17 rule "an unverified upload may still be ✅ with a mandatory warning" and the FR-18 same-law rule are marked removed. NFR-1 and FR-23a are rewritten, and the per-user upload quota is dropped.
  - **Rewritten:** FR-1, FR-3, FR-4, FR-5, FR-6, FR-8, FR-9, FR-10, FR-18, FR-20, FR-21, FR-23a, FR-24, FR-25, FR-26, UJ-1, UJ-2, §3 glossary, NFR-1 to NFR-7, §7 checkpoints and slip item 2, §8, §9, §10, §12, §13.
  - **Added:** FR-31 (domain filter), FR-32 (one data contract, backend decides, provenance on every answer), FR-33 (four evaluation tiers), paraphrase set in FR-30, NFR-8 (rebuildable index), OQ11 and OQ12, §7 week-2 checkpoint.
  - **Ladder:** V2a and V2b changed meaning (§4): V2a = Qdrant hybrid with TF-IDF sparse leg, V2b = real BM25 weighting. See the addendum for the stack (Next.js on Vercel, FastAPI on Cloud Run, Supabase as source of truth, Qdrant as search index only).
  - **Wording removed:** the hard spending cap on provider dashboards (NFR-3).
  - **Tradeoff:** Users cannot ask about their own private documents (§9.3, future work).
  - SM-6 now depends on Admin-entered dates and statuses.
  - Terminology: "Shared Corpus" is now "Corpus", and "Legal Document" is now "Document".
