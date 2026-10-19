# D4 Existing Vietnamese QA / retrieval datasets - round 1 digest
Accessed 2026-10-15. Note: WebFetch answers come from a small summariser model; figures are "as reported by fetch", not verified against raw pages. Two PDF fetches (arXiv 2409.13699, 2609.27376) returned binary and were unread.

## (a) Claims
| # | claim | source | publisher | pub_date | conf | class |
|---|---|---|---|---|---|---|
| 1 | ALQAC 2025 has 2 tasks: legal doc retrieval (articles; P/R/F2) and legal QA with True/False, multiple-choice (A-D) and free-text (expert-evaluated). JSON fields: question id, type, text, relevant article citations (law ID + article no.), answer. Built on statute law. Closed models banned; external legal QA datasets disallowed. | https://sites.google.com/view/ALQAC-2025 | ALQAC organisers (KSE 2025) | 2025 | med (organiser page; no sizes/licence/test-label release stated) | primary |
| 2 | Zalo AI 2021 Legal: 2,556 queries, 61,425 passages, 2,556 positive pairs (as used in BKAI paper). | https://arxiv.org/html/2412.00657v1 | BKAI (HUST) arXiv | 2024-12 | med | secondary (paper using it) |
| 3 | Same paper introduces TVPL benchmark (thuvienphapluat): 165,334 train queries, 10,000 test queries, 224,006 passages, 189,641 positive pairs; 507,152 LLM-synthetic queries from 140,292 passages. | https://arxiv.org/html/2412.00657v1 | BKAI | 2024-12 | med | primary |
| 4 | VLegal-Bench (CMC): 10,450 expert-verified samples, 22 tasks, 5 Bloom levels, built from ~55,000 legal docs; license CC BY-NC-ND 4.0; formats MLC, binary, extraction, generation (ROUGE-L); landing page vilegalbench.cmcai.vn. Civil-law focus. Not a plain QA-with-citations set; corpus release depends on source licensing. | https://arxiv.org/abs/2512.14554v4 ; https://arxiv.org/html/2512.14554v3 | arXiv (CMC) | 2025-12 (v4 later) | med | primary |
| 5 | ViHERMES: multihop QA over Vietnamese healthcare regulations; test split 1,560 (312 x 5 hop levels) + train split; CC BY 4.0; evidence spans per instance; LLM-generated then annotator-verified; corpus crawled from Ministry of Health portals; no unanswerable items discussed; ACIIDS 2026; GitHub ura-hcmut/ViHERMES. | https://arxiv.org/html/2602.07361 | HCMUT URA | 2026-02 | med | primary |
| 6 | UIT-ViQuAD2.0 on HF (taidng): 39,569 rows; train 28,500 / val 3,810 / test 7,300; is_impossible flag, plausible_answers; 174 Wikipedia articles; >12K unanswerable; card gives no explicit SPDX licence ("freely available", cite COLING 2020 / VLSP 2021). Domain is Wikipedia, not law. | https://huggingface.co/datasets/taidng/UIT-ViQuAD2.0 | HF / UIT | updated 2024-04-13 | med | primary |
| 7 | ViMedAQA (tmnam20): 44,300 rows (card also shows 88,626 across splits - inconsistent); train 39,900 / val 2,220 / test 2,220; 4 topics (body-part, disease, drug, medicine); fields question, answer, context, article URL; context up to 5.71K chars. Licence not stated in fetched card. Updated 2024-05-28. | https://huggingface.co/datasets/tmnam20/ViMedAQA | HF | 2024-05-28 | med | primary |
| 8 | HF NamSyntax/Vietnamese-Legal-QA-RAG: 420 rows, single train split; fields question, ground_truth_context, ground_truth_answer, question_type (factoid / multi-hop / unanswerable); environmental regs; Apache-2.0; updated 2026-03-26. Likely LLM-generated (unverified). | https://huggingface.co/datasets/NamSyntax/Vietnamese-Legal-QA-RAG | HF | 2026-03-26 | med-low (no paper) | primary |
| 9 | HF search "vietnamese legal" lists many corpora (518,255-doc vbpl/thuvienphapluat clones, CC-BY-4.0, e.g. vohuutridung/vietnamese-legal-documents), thanhdath/vietnamese_legal_closed_qa_validation (2023), CATI-AI/vietnamese_legal_closed_qa_cot (2025), thangvip/vietnamese-legal-qa (2025), duyet/vietnamese-legal-instruct (467,732 pairs, instruction tuning), luanngo/Vietnamese-Legal-Chat-Dataset (VLSP 2025 chat format), headintheclouds6453/vlsp2025-... (revision). | https://huggingface.co/api/datasets?search=vietnamese%20legal | HF API | 2026-10-15 | med | primary |
| 10 | HVU_QA (Hung Vuong Univ): 30,000 question-context-answer triples, SQuAD-style, auto-crawled from govt/service portals (social services, labour law, administrative), CC BY 4.0, HF DANGDOCAO/GeneratingQuestions. Auto pipeline so quality uncertain; extractive span answers, no legal-basis citation. | https://huggingface.co/datasets/DANGDOCAO/GeneratingQuestions/blob/main/HVU_QA/README.md (via search snippet) | HVU | n/d | low-med | secondary |
| 11 | ICTU paper: QA dataset for Vietnamese public administrative documents; PhoBERT extractive EM/F1 40.72/57.33. Size/licence/availability not retrieved. | https://repository.ictu.edu.vn/bai-bao/building-a-question-answer-dataset-for-vietnamese-public-administrative-documents/ | ICTU | n/d | low | secondary |
| 12 | A paper (arXiv 2609.27376) screened 520 ALQAC records and found 80 labour-law eligible (ALQAC 2021) for a cross-lingual labour-law QA study. Snippet only. | https://arxiv.org/pdf/2609.27376 | arXiv | 2026 | low | secondary |
| 13 | No ML QA dataset found for traffic law, BHXH or tax from web search; only legal-portal Q banks (lawnet.vn) and the 600-question driving theory bank (unverified). | WebSearch results | - | - | low (absence of evidence) | - |

## (b) Per-domain dataset table
| Domain | Dataset | Size / split | Gold answer | Gold citation | Q type | Corpus included | Licence | Last update | Notes |
|---|---|---|---|---|---|---|---|---|---|
| Legal | ALQAC 2025 | n/d (not found) | yes | yes (law ID + article) | T/F, MCQ, free text | statute corpus provided to participants (unverified) | not stated | 2025 | Registration-gated; check test-label release |
| Legal | ALQAC 2021-24 | n/d | yes | yes (article) | retrieval + QA | yes | not stated | 2021-24 | Not verified this round |
| Legal | Zalo AI 2021 Legal Retrieval | 2,556 queries / 61,425 passages | no free answer (retrieval only) | yes (article IDs) | free-text query | yes | not verified | 2021 | Retrieval-only; no refusal items |
| Legal | BKAI TVPL | 165k train / 10k test / 224k passages | no | yes (passage) | partly synthetic queries | yes | not verified | 2024 | Large; query origin partly synthetic |
| Legal | VLegal-Bench | 10,450 / 22 tasks | yes | yes (article refs) | MLC, binary, extraction, generation | partial | CC BY-NC-ND 4.0 | 2025-12+ | Task-style, not open QA; ethics tasks only loosely related to refusal |
| Legal | NamSyntax Legal-QA-RAG | 420, train only | yes | context text, no ID | factoid / multihop / unanswerable | contexts only | Apache-2.0 | 2026-03 | Env regs; provenance unclear |
| Legal | VLSP 2025 DRILL / HF derivatives | n/d | chat format | unverified | free text | unverified | n/d | 2025 | Not checked |
| Medical | ViMedAQA | 44.3k; 39.9k/2.2k/2.2k | yes | context + article URL (no legal) | free text | context per row | n/s | 2024-05 | No unanswerable |
| Medical regs | ViHERMES | test 1,560 + train | yes | evidence spans | multihop free text | crawled from MoH; repo | CC BY 4.0 | 2026-02 | LLM-generated + verified; no unanswerable |
| Admin / public service | HVU_QA | 30k | span | no | extractive | in rows | CC BY 4.0 | n/d | Auto-generated |
| Admin | ICTU admin-docs QA | n/d | span | n/d | extractive | n/d | n/d | n/d | |
| General (unanswerable) | UIT-ViQuAD2.0 | 39.6k; 28.5k/3.8k/7.3k | span | passage | extractive | passages | n/s | 2024 | Only established unanswerable set; Wikipedia, not official |
| BHXH / tax / labour / traffic / education / court | none found | - | - | - | - | - | - | - | see (e) |

## (c) Verdicts
- Legal: PARTIAL. ALQAC/Zalo give gold article citations but are gated/dated and offer no refusal items; unanswerable must be self-built. Official Q&A portals could give official question + answer + cited basis: plausible, not verified here.
- Admin procedures: NO eval-ready set; buildable from procedure portals (e.g. dichvucong.gov.vn) with procedure code as citation (unverified).
- BHXH / tax / labour: NO (only ALQAC labour subset); buildable from agency FAQ portals citing legal basis (unverified).
- Medical: PARTIAL (ViMedAQA large but no legal citations; ViHERMES closest to regulation-with-evidence).
- Education/admissions, traffic, court judgments: NO found.
- Unanswerable: only UIT-ViQuAD2.0 (Wikipedia) and the small NamSyntax set; must be built for any chosen domain.

## (d) Leads
ALQAC 2021-2024 sites/papers for sizes and data licence; VLSP 2025 DRILL task page; vilegalbench.cmcai.vn; github.com/ura-hcmut/ViHERMES; HF cards for thangvip/vietnamese-legal-qa, CATI-AI closed_qa_cot, thanhdath closed_qa_validation; BKAI bkai-foundation-models legal datasets; ViHealthQA / VietMed; ViLQA and court-judgment corpora; NamSyntax provenance; official Q&A portals (BHXH, Tong cuc Thue, Bo Y te, Bo GD&DT, Cuc CSGT) as source for question + answer + legal basis.

## (e) Not found
ALQAC sizes/licences for any year; ViLQA, ViHealthQA, ViNewsQA, VietMed; BKAI HF dataset cards; Zalo 2021 licence; any traffic/tax/BHXH/education/court-judgment QA set; licences for UIT-ViQuAD2.0 and ViMedAQA; PDFs 2409.13699 and 2609.27376 unread; V-LegalBench vs VLegal-Bench treated as the same (unverified).
