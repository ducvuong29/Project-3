# Reconcile: research reports vs PRD (2026-10-14)

Scope: `research/technical-model-selection-vietnamese-legal-rag-2026-10-13/research.md` (T) and `research/academic-lit-rag-trust-benchmarks-2026-10-14/research.md` (A) against `prd.md` and `addendum.md`. Intentional changes in `.memlog.md` are not flagged. Primary sources were fetched on 2026-10-14 (arXiv abstract pages for R1-R3; full-text PDFs for R3, R4, R5 extracted with pdftotext).

## 1. Verified references (PRD §10 [R1]-[R5])

| Ref | PRD claim | Full citation (fill into PRD) | Verdict | Exact conditions in the primary source |
|---|---|---|---|---|
| R1 | Commercial legal research tools hallucinate 17-33% | Magesh, V., Surani, F., Dahl, M., Suzgun, M., Manning, C. D., Ho, D. E. "Hallucination-Free? Assessing the Reliability of Leading AI Legal Research Tools." arXiv:2405.20362 (May 2024); *Journal of Empirical Legal Studies* 22 (2025). https://arxiv.org/abs/2405.20362 | OK | Abstract: Lexis+ AI, Westlaw AI-Assisted Research and Ask Practical Law AI "each hallucinate between 17% and 33% of the time". US law, English, 2024 tools. GPT-4 was the baseline. "Hallucination" there means incorrect or misgrounded answers. |
| R2 | Best research legal RAG below 10% | Das, S., Abualhaija, S., Bianculli, D. "How Much Do Legal RAG Systems Still Hallucinate?" arXiv:2608.14210 (submitted 14 Aug 2026). https://arxiv.org/abs/2608.14210 | OK | Abstract: hallucinations "ranging from less than 10% of responses for the best-performing systems to nearly half in the worst case". Eight legal RAG systems, per response, on GDPR (English) and a French civil code, plus 142 expert-written questions. False-premise questions were worst. Preprint; not Vietnamese. |
| R3 | RGB best negative rejection 45%, model alone, 2023-era models | Chen, J., Lin, H., Han, X., Sun, L. "Benchmarking Large Language Models in Retrieval-Augmented Generation." AAAI 2024; arXiv:2309.01431. https://arxiv.org/abs/2309.01431 | OK, with caveats | Full text, Negative Rejection section: "The highest rejection rates for LLMs in English and Chinese were only 45% and 43.33%". Table 3 (the row holding 45.00 / 43.33; the extracted layout hides the row label, most likely gpt-3.5-turbo/ChatGPT). Test: only noise documents supplied. 45% is the ChatGPT-judged rejection rate; the exact-match rate is lower (best about 31%, English). Other models are 6-7B open models. |
| R4 | ALCE best citation precision about 82% on ASQA, 2023-era models | Gao, T., Yen, H., Yu, J., Chen, D. "Enabling Large Language Models to Generate Text with Citations." EMNLP 2023; arXiv:2305.14627. https://arxiv.org/abs/2305.14627 | OK | Table 4/19, ASQA: ChatGPT (gpt-3.5-turbo), VANILLA 5 passages + RERANK: citation recall 84.8, precision 81.6 (so "about 85/82"). Without rerank 73.6/72.5. GPT-4 best precision 76.5. Wikipedia corpus, NLI-based automatic citation metrics (not human, not legal). Abstract also says that on ELI5 the best models lack complete citation support 50% of the time. |
| R5 | VLSP 2025 DRILL best about 0.74-0.77, corpus about 1,000x larger | Vuong, T.-H.-Y., Nguyen, T.-M., Nguyen, H.-T., Dao, T.-K., Nguyen, H.-T., Le, H.-Q. "DRILL Shared Task 2025: The Challenge of Deep Retrieval in the Expansive Legal Landscape." Proc. VLSP 2025, pp. 113-119. https://aclanthology.org/2025.vlsp-1.16 | Numbers OK; comparison needs a caveat (see finding G1) | Private test (627 queries): top-3 recall 0.7394 (rank 1, F2 0.7261, precision 0.6773), 0.7181 (rank 2), 0.7653 (rank 3). Public test top recall is 0.7981 (rank 1). Report's 0.63 baseline = 2-stage baseline (BM25 + fine-tuned cross-encoder), private recall 0.6253, F2 0.5512. Corpus: "59,636 legal documents" (task text also calls it an article corpus). Recall is set-level (average share of gold articles in the returned set, no fixed k), not Recall@5. 1.34 gold articles per query. Teams could not use closed-source LLMs. |
| "about 1,000x larger" | | | OK as order of magnitude | 59,636 vs 47 documents = about 1,270x by document count. Units differ (documents vs articles/chunks), so keep it as "about 1,000x more documents". |

## 2. Findings

Severity: High = changes a claim or target a reviewer will check. Medium = real gap, easy fix. Low = polish.

### Reference verification and number handling

**G1 (High) SM-4 context compares Recall@5 with DRILL set-level recall.**
- DRILL recall has no k. Teams return variable-size sets tuned for F2 (precision 0.51-0.68), so their recall is not Recall@5.
- Report A and the PRD both say "not directly comparable", but neither names the metric difference.
- The public-leaderboard best is 0.7981, which is about equal to the SM-4 target of 0.80. "VLSP best 0.74-0.77" cites the private set only and hides this.
- Fix: in SM-4 write "DRILL 2025 private-test recall (set-level, not @5) of the top three teams 0.72-0.77; public-test top 0.80; 59,636-document corpus [R5]. A sanity bar, not a comparison." Replace "about 0.74-0.77" with "0.74-0.77 for ranks 1 and 3".

**G2 (Medium) SM-2 percentages contradict their own fractions.**
- "≥ 89%" and "≥ 86%" are rounded up from 16/18 = 88.9% and 30/35 = 85.7%. On the stated Dev sample, 16/18 would miss a ≥ 89% target.
- Report A states the targets as "16/18 (≈ 89%), 30/35 (≈ 86%)".
- Fix: write "≈ 89% (16/18)" and "≈ 86% (30/35)", or use ≥ 88% and ≥ 85%. Redo this after the denominators change (civ-un-021 is already removed, so the denominator is now 17 or 34).

**G3 (Medium) R3 context is incomplete.**
- The PRD says "RGB best 45%, with the model alone and 2023-era models".
- Add that the setting is noise-only retrieval, that 45% is the lenient ChatGPT-judged rate (exact match is lower), and that it is English; Chinese best is 43.33%.
- Add that the comparison models are gpt-3.5-turbo and 6-7B open models, not 2026 systems.

**G4 (Medium) Reference list is generic.**
- [R1] and [R2] are descriptions, and [R3]-[R5] have no titles.
- Fix: paste the citations from the table above. Remove the closing `[NOTE FOR PM: re-verify ...]` line, since this file records that the re-verification has been done (note R3's row label is inferred).

**G5 (Low-Medium) Hallucination definitions differ.**
- Report A caveat: each study defines hallucination differently (per response vs per summary; incorrect vs ungrounded).
- SM-1 is defined as "displayed Claim not supported by its cited source" (ungrounded, per response). R1 counts incorrect or misgrounded answers, and R2 uses its own per-response definition.
- The PRD says figures are from different tasks and models but does not name the definition mismatch. Fix: add "definitions of hallucination differ" to the §10 lead-in. Also note R2 covers English and French law, not Vietnamese.

**G6 (Low) R4 metric type.** ALCE citation precision is NLI-automatic (TRUE model) on Wikipedia QA. SM-5 will be graded on Article-level citation precision. Add "automatic NLI-based, Wikipedia" to the SM-5 context.

### Report content dropped or contradicted

**D1 (Medium) Open Question 6 ("BM25 on Supabase: is a real BM25 extension available?") is already answered.**
- Report A: `pg_search` BM25 is not an installable extension on Supabase. It also says the `simple` config is the fallback and `pg_trgm` is to be tested. The addendum also rejects PGroonga (TF only).
- Consequence: V2b "real BM25" has no obvious Supabase-native implementation.
- Fix: reword Open Q6 to "V2b needs an app-side or external BM25 path (extension not available on Supabase free tier; verify)", or mark V2b as depending on that.

**D2 (Medium) Vercel Hobby is non-commercial only (A, source [7]); the PRD does not carry this.**
- The `.memlog.md` states the intent "to deploy for real users later", and §8 only says "No monetization in v1".
- The addendum quotes only the 300 s and 4.5 MB limits.
- Fix: add to NFR-3 or §7 a line that Hobby tier terms limit use to non-commercial, so a real public launch needs a plan change. Add to addendum A.

**D3 (Medium) The report's `Do not use unaccent` and `test pg_trgm` guidance is missing.**
- Addendum §A/§C specify `simple` plus `ts_rank_cd`, and Open Q3 raises syllable splitting. Neither mentions that `unaccent` is unsafe for Vietnamese (merges distinct words; marked unverified in A) or that `pg_trgm` is a candidate.
- Fix: add one line to addendum §C V2a and Open Q3.

**D4 (Medium) DeepSeek JSON risk dropped.**
- Report T's "strongest argument against the pick": DeepSeek JSON mode is not schema-strict and may return empty content. This is the reason the checker is on OpenAI.
- The addendum §B records the model choices but not the risk. The generator's structured output (Claims, Question Parts, split step) therefore needs validation and retry handling.
- Fix: add a risk note under addendum §B ("generator JSON can be empty or off-schema; validate, retry once, log"). Runner-up models (`deepseek-v4-pro` for the generator, `gpt-5-mini` for the checker) and the switch trigger "nano disagrees with human labels on more than about 15% of claims" are also dropped; add them as a decision rule tied to FR-28 agreement reporting.

**D5 (Low) Storage guidance partly absorbed.**
- NFR-4 computes with 1536 dims at full precision, while Report A recommends 1024 dims plus `halfvec`, and the addendum already lists `halfvec`. The 1536 figure in NFR-4 is a worst-case illustration and is consistent with "architecture must recompute".
- Missing: pgvector must be ≥ 0.7 for HNSW on `halfvec`; `vector` HNSW is capped at 2,000 dims and `halfvec` at 4,000 (so OpenAI 3-large at 3072 needs `halfvec`); Supabase Free has only 500 MB RAM, which constrains HNSW index builds; "4 bytes/dim and 2 bytes/dim" is marked unverified in A.
- Fix: one sentence in addendum §A.

**D6 (Low) Staleness note dropped.** Report T: refresh before acting after 2027-04 (prices and model names). Add to addendum §B.

**D7 (Low) Eval judge wording.**
- Addendum §B says "Eval judge: Vượng + Claude". FR-28 says only Vượng's grades count as human grades and Claude never enters agreement figures. SM-1 needs a judge from a different family than the generator and the checker, which Claude satisfies.
- Fix: clarify in addendum §B that Claude is the LLM judge and Vượng is the human reference. Report T explicitly scoped the judge out.

**D8 (Low) Open items in A not carried.** CRAG, "Know Your Limits", RAGTruth per-model rates, ALQAC score tables and Zalo legal retrieval results were not retrieved, and no production RAGAS faithfulness numbers exist. FR-27 uses RAGAS faithfulness at milestones with no published baseline. Consider a line in addendum §G: "no external reference range for RAGAS faithfulness". AbstentionBench (A source 3b, scale does not fix abstention) is not cited; optional addition to SM-2 context.

**D9 (Low) Thin Vietnamese per-model evidence.** Report T: per-model Vietnamese scores were not retrievable (VN-MTEB, VLegal-Bench), and the MiniCheck result has no Vietnamese evidence. Covered by Open Q7; consider also saying so beside the Grounding Check model choice (FR-16 / addendum §B), since the runtime checker is unvalidated on Vietnamese.

## 3. Items that check out (no action)

- Targets in PRD §10 (SM-1 ≤ 5%, SM-3 ≤ 10%, SM-4 ≥ 0.80 and above V0, SM-5 ≥ 90%, SM-6 = 0) match Report A's table.
- Pre-registration with one revision after V0 matches Report A.
- 2:1 error cost is correctly tagged as a design assumption.
- Model picks (deepseek-flash, gpt-5.4-nano, embedding and rerank bake-offs, adapter hedge) match Report T.
- Supabase 7-day pause (NFR-7), Vercel 300 s and 4.5 MB limits, and RRF hybrid search match Report A.
