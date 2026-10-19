# B3 digest r1-1: Vietnamese non-legal QA / retrieval / RAG datasets
Accessed 2026-10-15. Budget used: 22 tool calls, one round (no second round). Class: F=fact from a retrieved source, S=search-engine summary (secondary), U=unverified.

## (a) Claims
| # | Claim | Source URL | Publisher | pub_date | accessed | Confidence | Class |
|---|---|---|---|---|---|---|---|
| 1 | ViMedAQA HF card: 44.3k samples (88,626 rows shown), train 39.9k / val 2.22k / test 2.22k; subsets Body-part 4.97k, Disease 15.7k, Drug 9.78k, Medicine 13.9k; fields question, answer, context, title, article_url, author; 144 authors (mostly pharmacists). No unanswerable mention. License not stated on card. | https://huggingface.co/datasets/tmnam20/ViMedAQA | HF (tmnam20) | card; repo modified 2024-05-28 | 2026-10-15 | med-high | F |
| 2 | ViMedAQA paper: ACL 2024 SRW (Tran, Nguyen, Nguyen, Dinh); 4 topics; abstract mentions testing "awareness of essential information". Anthology page is CC BY 4.0 for the paper only. Construction method not visible on the abstract page. | https://aclanthology.org/2024.acl-srw.31/ | ACL Anthology | 2024-08 | 2026-10-15 | med | F |
| 3 | ViMedAQA license: the original repo shows none. Only the fork TrungDuc-Luong/ViMedAQA is tagged Apache-2.0 (fork tag is not authoritative). A tmnam20/ViMedAQA-database repo exists (modified 2025-06-10), possibly the corpus. | https://huggingface.co/api/datasets?search=vimedaqa | HF API | 2026-10 | 2026-10-15 | med | F |
| 4 | UIT-ViQuAD 2.0: 5,173 paragraphs from 176 Wikipedia articles, 24,489 answerable + 11,501 unanswerable (human-annotated); train 28,457 QA; public test 3,821; private test 3,712. Source: search summary of VLSP 2021 ViMRC / JCSCE. HF copies (taidng/UIT-ViQuAD2.0) have no license tag. | https://arxiv.org/abs/2203.11400 ; https://huggingface.co/api/datasets?search=uit-viquad | arXiv; HF API | 2022 | 2026-10-15 | med | S+F |
| 5 | ViMMRC 2.0 (uitnlp): gated, CC-BY-SA-4.0 tag, "research purposes only", sign a data agreement, <1K entries, Vietnamese literature multiple-choice reading comprehension. ura-hcmut/ViMMRC is CC-BY-NC-ND-4.0. | https://huggingface.co/datasets/uitnlp/vimmrc2.0 | HF (NLP@UIT) | modified 2026-01-29 | 2026-10-15 | med-high | F |
| 6 | ViHealthQA: multiple HF copies. Licenses are inconsistent (none/MIT/unknown). The card carries a disclaimer that personal information was crawled with the content and needs filtering. Original is tarudesu/ViHealthQA (2023-11-28). | https://huggingface.co/api/datasets?search=ViHealthQA | HF API | 2023-2026 | 2026-10-15 | med | F |
| 7 | UIT-ViCoV19QA: 4,500 QA pairs from trusted medical sources, 1-4 paraphrased answers per question, PACLIC 2022. No evidence passages (community QA, BLEU/ROUGE evaluation). The license of the data was not verified. | https://aclanthology.org/2022.paclic-1.88 (via search summary) | ACL Anthology | 2022-10 | 2026-10-15 | med | S |
| 8 | ViRE (EACL 2026 Findings, Nguyen and Quan): first multi-domain Vietnamese IR benchmark. 10 datasets, 6 domains (education, legal, healthcare, customer support, lifestyle reviews, open-domain). New QA sets EduCoQA (counseling interactions) and CSConDa (customer-service conversations). Datasets and scripts public at https://github.com/longstnguyen/ViRE. License and sizes not retrieved. | https://aclanthology.org/2026.findings-eacl.110/ | ACL Anthology | 2026-03 | 2026-10-15 | high (existence), low (details) | F |
| 9 | NanoVNMTEB: 26 retrieval tasks, 4,768 queries, 247,475 docs, 24,671 positive qrels. Includes translated FiQA (finance), NQ, MSMARCO, BioASQ-like and SciFact-like tasks. These are translated from English (machine translation likely, so quality is unverified). | https://hakari-bench-leaderboard.hf.space/docs/benchmark-tasks/NanoVNMTEB | HAKARI leaderboard | 2026 | 2026-10-15 | med | F |
| 10 | AITeamVN/EvalRAGData: 120 manually created samples (the search snippet said 300, which conflicts; the card says 120). Tests noise tolerance, negative handling (refuse when context lacks knowledge) and information integration. Fields prompt/answer/system/checked. Apache-2.0. The context is embedded in the prompt. Domain not stated (general). | https://huggingface.co/datasets/AITeamVN/EvalRAGData | HF (AITeamVN) | n/a | 2026-10-15 | med-high | F |
| 11 | ViNumQA (VLSP 2025 NumQA): over 4,000 manually validated question-program-answer triples. Built from a human-verified FinQA translation plus new QA from domestic corporate financial reports (2020-2025), with a gold reasoning program. Size, license and evidence format were not verified; the page fetch failed. | https://aclanthology.org/2025.vlsp-1.26 (search summary) | ACL Anthology | 2025 | 2026-10-15 | med | S |
| 12 | VNHSGE: over 19,000 multiple-choice questions plus 300 literature essays, 9 subjects, built from national exam papers. For evaluating LLMs. | https://arxiv.org/abs/2305.12199 (search summary) | arXiv | 2023-05 | 2026-10-15 | med | S |
| 13 | Other HF items found by search (cards not opened, so unverified): ura-hcmut/Vietnamese-Customer-Support-QA (Apache-2.0, 2025-02-26); hungnm/vietnamese-medical-qa (Apache-2.0, 2024-02-16); HoangVuSnape/Vietnamese_Banking_QA (no license, 2024-08-29); quockhangdev/vietnamese-cultural-qa-benchmark (2026-08-03, no license tag); Dqdung205/medical-vietnamese-qa (CC-BY-SA-4.0). | https://huggingface.co/api/datasets?search=vietnamese+qa&limit=40 | HF API | 2024-2026 | 2026-10-15 | low-med | F (metadata only) |
| 14 | Quality note: a large share of HF "vietnamese-medical-qa" sets are community-made, license-less or synthetic ("synthetic-vietnamese-medical-qa" exists). They are not suitable as gold evaluation sets without audit. | same HF API | HF API | 2025 | 2026-10-15 | med | F/inference |

## (b) Per-domain dataset table
| Domain | Dataset | Size/splits | Gold answer | Gold evidence | Unanswerable | Corpus included | License | Last update | Quality |
|---|---|---|---|---|---|---|---|---|---|
| Medical (drug) | ViMedAQA | 44.3k; 39.9k/2.22k/2.22k | free-text abstractive | context passage plus article_url | none noted | context per row; a separate -database repo exists | not stated on the original (check the paper/GitHub) | HF 2024-05; DB 2025-06 | pharmacist-authored articles; build method unverified; abstractive answers make scoring harder |
| Medical | ViHealthQA | not verified | answer text | none (QA pairs) | none | no | mixed on copies | 2023-2024 | crawled; PII disclaimer |
| COVID | UIT-ViCoV19QA | 4,500 | 1-4 paraphrased answers | none | none | no | not verified | 2022 | community QA; evaluated by BLEU |
| Education | EduCoQA (ViRE) | not retrieved | counselling answers | retrieval qrels | not stated | in ViRE | not retrieved | 2026-03 | real interactions |
| Education | VNHSGE / VMLU | VNHSGE >19k MCQ | option letter | none | no | no | not verified | 2023 | exam MCQ, not RAG |
| Reading comp. | ViMMRC 2.0 | <1K | MCQ | passage | no | passages | CC-BY-SA-4.0, gated | 2026-01 | literature texts |
| Wikipedia | UIT-ViQuAD 2.0 | ~36k questions (24.5k answerable / 11.5k unanswerable) | span | paragraph plus span | yes, human-written (~32%) | yes (paragraphs) | not shown on HF copies | HF 2024-04 | Wikipedia only; not a domain corpus |
| Finance | ViNumQA | >4k | number plus program | tables/text from reports | no | in the dataset | unverified | 2025 | half translated FinQA |
| Finance (retrieval) | NanoVNMTEB FiQA-vn | part of 4,768 queries | n/a | qrels | no | yes | unverified | 2026 | translated English |
| General RAG | EvalRAGData | 120 | answer | context inside prompt | yes (negative handling) | inline | Apache-2.0 | n/a | small, manual |
| Banking | Vietnamese_Banking_QA | not verified | not verified | not verified | not verified | not verified | none | 2024-08 | unaudited |
| Customer support | Vietnamese-Customer-Support-QA (ura-hcmut) | not verified | not verified | not verified | not verified | not verified | Apache-2.0 | 2025-02 | not verified |
| Culture | vietnamese-cultural-qa-benchmark | not verified | not verified | not verified | not verified | not verified | none tagged | 2026-08 | unaudited |

## (c) Verdicts
- Medical: eval-ready partial. ViMedAQA is the only candidate with gold answer, context passage and source URL. Weak points are the license, abstractive answers, and having no unanswerable items. Buildable from official sources: yes. Unanswerable items can be made by pairing a question with a context from a different drug, or by holding out the context article from the index (inference). The drug scope is narrow.
- Education: partial. EduCoQA (ViRE) is promising but unverified. VNHSGE and VMLU are MCQ exam sets without evidence, so they are not RAG-ready. A university-regulation QA set was not found. Buildable from official sources (e.g. Ministry or university regulations): likely yes, but with no existing gold set.
- Finance/banking: partial to no. ViNumQA is numerical reasoning over reports rather than RAG. The banking QA sets are unaudited. Buildable from official sources (SBV circulars, bank FAQs): yes, but you would label it yourself.
- COVID/public health: partial. ViCoV19QA has answers but no evidence, and is outdated.
- Wikipedia/general: yes for the unanswerable mechanism. ViQuAD 2.0 gives a proven human-made unanswerable design, but it is not a domain corpus.
- Agriculture, history/tourism: no. Nothing found.
- Multi-domain: ViRE and NanoVNMTEB provide retrieval qrels (translated, so noisy). EvalRAGData is a small refusal test.

## (d) Leads
1. ViRE GitHub (https://github.com/longstnguyen/ViRE): get sizes, licenses and the EduCoQA structure.
2. ViMedAQA GitHub / paper PDF: license, construction method, and the -database corpus.
3. UIT-ViQuAD 2.0 official license (NLP@UIT page).
4. VMLU, ViExam and ViRAG-Bench: not searched.
5. VLSP 2025 NumQA paper (2025.vlsp-1.26): fetch the PDF.
6. arXiv 2503.07470 (Vietnamese IR learning objective and benchmark, 2025-03): the PDF came back unreadable; saved at C:\Users\PC\.claude\projects\F--RAG\f2c8fd22-0897-40da-b7a1-440928775ee1\tool-results\webfetch-1792001668831-kz8i3p.pdf.
7. Open HF cards for the banking QA, cultural QA and customer-support sets.

## (e) Not found or not verified
- No Vietnamese agriculture QA found.
- No history/tourism QA found beyond one unaudited HF cultural benchmark.
- ViHERMES, VietMed, ViMQ, Vietnamese PubMedQA, ViMedNLI, ViFinQA, Zalo AI QA 2019, MLQA-vi, XQuAD-vi, ViNewsQA, VMLU, ViExam and ViRAG-Bench were not searched or verified (budget).
- Licenses were not verified for ViMedAQA, ViQuAD 2.0, ViCoV19QA, ViRE or ViNumQA.
- ViRE sizes and details were not retrieved.
- No university-regulation QA dataset found.
- The EvalRAGData size is inconsistent between sources (120 on the card vs 300 in a snippet).
