# 01 — Source acquisition & profiling: ALQAC and Zalo Legal (via ViRE)

Date: 2026-10-09. Workspace: `/home/claude/legal-rag-dataset`.
Legend: **[V]** verified by running scripts on downloaded files; **[W]** read through WebFetch/WebSearch, so it has been summarized and not byte-checked; **[I]** inferred.

## 1. Summary

- **The official ALQAC JSON release exists, but it is gated and was NOT downloaded.** It is the Hugging Face dataset `nguyenlab/ALQAC` (NguyenLab is the organizer), with `gated: "auto"`: you must log in and agree to share contact info, and approval is automatic. The shell proxy refuses `huggingface.co` (HTTP 403 on CONNECT), so the files could not be fetched. Its file list and sizes were read via the HF API [W] (§2.1).
- **No GitHub copy of the official ALQAC 2022–2025 JSON files was found.** GitHub code/repo search is blocked in this session. Repos were found through WebSearch and probed by name only, without checkout (§2.4).
- **Downloaded:**
  - (a) ViRE repo [V]
  - (b) ViLQA's `ALQAC.csv`, which is byte-identical to ViRE's `data/ALQAC.csv` [V]
  - (c) the **ALQAC 2026** public test + law corpus from participant repo ViZeroLJP [V]. That year is a different task (legal judgment prediction); its law corpus has 18 laws keyed by `law_id`.
- **The ALQAC QA-style law_id inventory was reconstructed from a public derivative**, `another-symato/VMTEB-ALQAC-retrieval` (not gated, no license stated). All 620 qrels rows were read through the HF datasets-server [W], giving 12 distinct law_ids.
- **ZaloLegalQA in ViRE is NOT a 1,000-sample subset.** It contains all 3,196 Zalo-2021 training questions (3,298 query–article pairs). It has no answers, only gold passages. Passage IDs are `law_id+article_id` [V].

## 2. Sources found

### 2.1 ALQAC — official / organizer

| Source | What | Access / license | Status |
|---|---|---|---|
| https://huggingface.co/datasets/nguyenlab/ALQAC (sha `699e0d08…`, created 2026-04-21) | Official yearly releases. Files: `ALQAC_2023/{law,train,public_test,public_test_GOLD,private_test,private_test_GOLD}.json`; `ALQAC_2024/` (same files plus `unverified_train.json`); `ALQAC_2025/{law,train,private_test,private_test_GOLD}.json`; `additional_data/ALQAC_2022_training_data/{law,question}.json`; `additional_data/zalo/{zalo_corpus,zalo_question}.json`. Sizes [W]: law.json is 2,729,779 B for 2023 and 2024 (same size, so probably the same corpus [I]) and 5,210,314 B for 2025; train.json is 65,296 B (2023), 65,596 B (2024) and 475,687 B (2025); zalo_corpus.json is 110 MB. | **Gated** (auto-approve, requires an HF login and agreeing to share contact info). **No license field.** The card has empty YAML metadata. | Not downloaded: shell blocks huggingface.co. **Action: log in to HF, accept, download manually.** |
| https://sites.google.com/view/ALQAC-2025, …/ALQAC-2024, …/ALQAC2023, https://alqac.github.io/alqac-2022/, https://www.jaist.ac.jp/is/labs/nguyen-lab/home/alqac-2021/ | Task descriptions and JSON format examples | Data was released to registered teams by email (2021, 2022). **No dataset license is stated on any site**; only "Copyright © 20xx NguyenLab". Rules found: 2025 and 2026 prohibit proprietary LLMs and allow only open-weight models under 10B; 2023 prohibits the OpenAI API; 2024 allows any LLM but requires source code. | Read [W] |
| https://alqac.github.io (GitHub repo `alqac/alqac.github.io`, commit `816ef549`) | Index page only (`README.md`, `index.html`). No data. | — | Probed [V] |
| https://sites.google.com/view/alqac2026 | 2026 = legal case-outcome prediction (A_WIN / PARTIAL_A_WIN / PARTIAL_B_WIN / B_WIN) with retrieval API; law corpus `corpus_law_pub.json` "provided to all participating teams" | No license stated | Read [W] |

### 2.2 ALQAC — public derivatives / participant copies

| Source | What | License | Status |
|---|---|---|---|
| GitHub `ThanhHungCS/ViZeroLJP` @ `3dd9f0b4112356fdb1d3cd8010eb1b221c8ccd3d` | `ALQAC2026_public_test.json` (50 cases), `corpus_law_pub.json` (18 laws, 3,352 articles) | Repo license not checked. Organizer data, redistributed by a participant. | **Downloaded** → `raw/vizeroljp/` [V] |
| GitHub `ntphuc149/ViLQA` @ `0f60ed17…` `data/dataset/ALQAC.csv` | 530 extractive QA rows (context, question, answer). **No law_id.** | Repo MIT (README); the data's own license is not stated | **Downloaded** → `raw/vilqa/ALQAC.csv`; sha256 `2921ec33…` matches ViRE's `data/ALQAC.csv` [V] |
| HF `another-symato/VMTEB-ALQAC-retrieval` (sha `c45afe55…`, 2025-06-07) | Retrieval format. `corpus` 62,643 rows (`id` = `law_id#article`, title, text); `queries` 620; `data_ir` qrels 620 (score 1) | Not gated; **no license** | Read via datasets-server [W]; not downloaded (shell blocked) |
| HF `VietTung04/alqac_2025` (sha `c5142874…`) | 729 QA rows: 387 Đúng/Sai, 286 Trắc nghiệm, 56 Tự luận; fields `question_id, context, question_type, question_content, answer_options, answer_content`. No relevant_articles field. | Not gated; no license | Metadata only [W] |
| HF `ViLegal/ALQAC-EQA`, `ntphuc149/ExtractiveQA_ALQAC` | Extractive QA versions (probably the same lineage as ALQAC.csv [I]) | — | Seen in search only; not inspected |

### 2.3 Zalo AI 2021 Legal Text Retrieval

| Source | What | License | Status |
|---|---|---|---|
| ViRE `data/ZaloLegalQA/` (GitHub `longstnguyen/ViRE` @ `3b2b81b9ebf70556d432c4e48a92c49f0afaace8`, 2026-10-06) | `dataset.csv` + `all.jsonl` qrels | ViRE README: "Third-party datasets: original licenses apply". The repo code is MIT. | **Downloaded** → `raw/vire/` [V] |
| HF `nguyenlab/ALQAC` `additional_data/zalo/` | Zalo corpus + questions, as the organizers redistribute them | gated | not downloaded |
| HF `GreenNode/zalo-ai-legal-text-retrieval-vn` | corpus 61,425; qrels train 2,505 + test 793 = 3,298 (matches ViRE's 3,298 pairs [I]); queries config 818 rows | not gated; **MIT** in card (a third-party relabel) | metadata [W] |
| HF `minhnguyent546/zalo-ai-legal-text-retrieval-2021` | corpus 61,425; queries 3,196; qrels train 2,556 / test 640 | no license | metadata [W] |
| HF `NghiemAbe/Legal-Corpus-Zalo` | corpus 61,425 with `law_id, article_id, title, text` | no license | metadata [W] |
| GitHub `hieudx149/ZaloAI2021_LTR` @ `093251d6…` | `data/{train,test}_data_model.json` are **Git-LFS pointers** (164.5 MB / 23.2 MB), not raw data | — | Pointer only [V] |
| https://challenge.zalo.ai/portal/legal-text-retrieval | Official page (JS app; nothing readable) | Terms not readable | [W] |

**Original Zalo format** [V, from participant code `CuongNN218/zalo_ltr_2021/bm25_train.py`, read with `git show` and not executed]:
- `legal_corpus.json` = `[{law_id, articles:[{article_id, title, text}]}]`
- `train_question_answer.json` = `{items:[{question_id, question, relevant_articles:[{law_id, article_id}]}]}`

This matches ALQAC's `relevant_articles` schema. Figures from the task brief and the HF mirrors (61,425 articles, 3,196 questions) agree [W].

### 2.4 Repos probed with no ALQAC/Zalo raw data [V, name listing only]
`Soraishiro/Vietnamese-Legal-Information-Retrieval`, `DucLong06/Legal-Prompts` (prompts only), `nlmhoagn/LawRetrieval` (submission zips), `duyhungdao17/VIETNAMESE-AI-LEGAL-ASSISTANT`, `sinhtruc24/Vietnamese-Legal-RAG` (results only), `CuongNN218/zalo_ltr_2021` (code only), `doremonn2847/Legal-RAG-VN-Chatbot`, `nguyenvanhoangphuc/CondenserRoberta`, `HienNguyen186/DSC2026`. `tuikhongtenbo/KLTN` could not be cloned: the clone asked for credentials, so it is private or removed.

## 3. Downloaded files

| Path | Origin |
|---|---|
| `raw/vire/` | `git clone --depth 1` of ViRE (commit above). `data/ViNewsQA.csv` is listed in .gitattributes as LFS but arrived as a real file (git warned about it). |
| `raw/vilqa/ALQAC.csv` | raw.githubusercontent, ViLQA @ `0f60ed17` |
| `raw/vizeroljp/{ALQAC2026_public_test.json, corpus_law_pub.json, README.md}` | raw.githubusercontent, ViZeroLJP @ `3dd9f0b4` |
| `raw/zalo_hieudx149/*.head` | first bytes of LFS pointer files (no data) |

Scripts are in `scripts/profile/` (`profile_vire.py`, `profile_alqac2026.py`, `unmatched.py`, `build_alqac_laws.py`). Machine outputs are `reports/vire_profile.json`, `reports/alqac2026_profile.json` and `reports/alqac_laws.json`.

## 4. Profiling

### 4.1 ALQAC (official 2022–2025) — NOT profiled
The official files were not obtained, so per-year question counts, answer-type distributions and corpus sizes **are not available here**. The only numbers below come from derivatives.

### 4.2 ALQAC-derived: VMTEB-ALQAC-retrieval [W]
- 620 queries and 620 qrels rows (1 gold article per row); corpus of 62,643 rows.
- The corpus contains the ALQAC laws plus a Zalo-like corpus. The last rows are e.g. `99/2020/nđ-cp#51`, so the corpus is roughly 61,425 Zalo articles plus about 1.2k ALQAC articles [I].
- The source year(s) are not stated. 12 law_ids appear in the qrels.
- Per-law counts come from hand-tallying the WebFetch output. Each 100-row page was checked to sum correctly, and the total is 620.

| law_id | name_vi | qrels rows |
|---|---|---|
| 91/2015/QH13 | Bộ luật Dân sự 2015 | 202 |
| 01/VBHN-VPQH | Bộ luật Hình sự (văn bản hợp nhất 2017) | 159 |
| 45/2019/QH14 | Bộ luật Lao động 2019 | 80 |
| 24/2018/QH14 | Luật An ninh mạng 2018 | 79 |
| 54/2010/QH12 | Luật Trọng tài thương mại 2010 | 19 |
| 68/2020/QH14 | Luật Cư trú 2020 | 17 |
| 52/2014/QH13 | Luật Hôn nhân và gia đình 2014 | 16 |
| 73/2021/QH14 | Luật Phòng, chống ma túy 2021 | 13 |
| 05/2022/QH15 | Luật Điện ảnh 2022 | 12 |
| 43/2019/QH14 | Luật Giáo dục 2019 | 12 |
| 09/2017/QH14 | Luật Du lịch 2017 | 7 |
| 58/2010/QH12 | Luật Viên chức 2010 | 4 |

None of these are decrees (NĐ-CP) or circulars (TT). `01/VBHN-VPQH` is a consolidated text (văn bản hợp nhất), not a law number.

### 4.3 ViRE `data/ALQAC.csv` (= ViLQA copy) [V]
- 530 rows, columns `context, question, answer`.
- 530 distinct questions; 304 distinct contexts. All 530 answers are non-empty and all are **short extractive spans**, e.g. "03 năm" ×12 and "không" ×10. There is **no question_type, no law_id and no article_id.**
- **Law attribution by exact text match** against the 2026 corpus [V]:
  - 200 of 304 contexts match: 91/2015/QH13 (125 contexts, 187 questions), 100/2015/QH13 (74 contexts, 153 questions), 52/2014/QH13 (1, 1).
  - The 102 unmatched contexts have titles about labour contracts, cybersecurity, arbitration, tourism and cinema. That fits Bộ luật Lao động, Luật An ninh mạng, Trọng tài TM, Du lịch and Điện ảnh [I].
- Samples (truncated):
  - `{"context":"Tội chiếm đoạt hoặc hủy hoại di vật của tử sỹ\n\n1. Người nào chiếm đoạt…","question":"Chiếm đoạt di vật của tử sĩ có thể bị phạt tù lên đến bao nhiêu năm?","answer":"07 năm"}`
  - `{"context":"Tù chung thân\n\nTù chung thân là hình phạt tù không thời hạn…","question":"Theo Bộ luật Hình sự năm 2017, không áp dụng hình phạt tù chung thân đối với người dưới bao nhiêu tuổi phạm tội?","answer":"18 tuổi"}`

### 4.4 ALQAC 2026 (ViZeroLJP copy) [V]
- **`corpus_law_pub.json`**:
  - A list of 18 law entries `{id, law_id, content:[{aid, content_Article}]}`, 3,352 articles in total.
  - `aid` is a **globally unique integer, not the article number within the law**: for example, 91/2015/QH13 has aids 52771–53459. Article titles are stripped.
  - Types: 14 QH laws/codes, 3 NĐ-CP, and 1 UBTVQH resolution.

  | law_id | name_vi (from first article) | articles |
  |---|---|---|
  | 91/2015/QH13 | Bộ luật Dân sự 2015 | 689 |
  | 92/2015/QH13 | Bộ luật Tố tụng dân sự 2015 | 517 |
  | 100/2015/QH13 | Bộ luật Hình sự 2015 | 426 |
  | 93/2015/QH13 | Luật Tố tụng hành chính 2015 | 372 |
  | 45/2013/QH13 | Luật Đất đai 2013 | 212 |
  | 26/2008/QH12 | Luật Thi hành án dân sự 2008 | 183 |
  | 50/2014/QH13 | Luật Xây dựng 2014 | 168 |
  | 47/2010/QH12 | Luật Các tổ chức tín dụng 2010 | 163 |
  | 52/2014/QH13 | Luật Hôn nhân và gia đình 2014 | 133 |
  | 66/2014/QH13 | Luật Kinh doanh bất động sản 2014 | 82 |
  | 60/2014/QH13 | Luật Hộ tịch 2014 | 77 |
  | 02/2011/QH13 | Luật Khiếu nại 2011 | 70 |
  | 37/2015/NĐ-CP | NĐ quy định chi tiết về hợp đồng xây dựng | 54 |
  | 19/2011/NĐ-CP | NĐ hướng dẫn Luật Nuôi con nuôi [I] | 52 |
  | 52/2010/QH12 | Luật Nuôi con nuôi 2010 | 52 |
  | 326/2016/UBTVQH14 | NQ về án phí, lệ phí Tòa án | 48 |
  | 39/2009/QH12 | Luật Người cao tuổi 2009 | 31 |
  | 24/2012/NĐ-CP | NĐ về quản lý kinh doanh vàng | 23 |

- **`ALQAC2026_public_test.json`**:
  - 50 civil cases. Labels: PARTIAL_A_WIN 19, A_WIN 16, B_WIN 10, PARTIAL_B_WIN 5.
  - `related_law_provisions` is **free text** such as "Bộ luật Dân sự năm 2015 | Điều 584", not law_id/article pairs.
  - This is not QA data. It is useful only as a law corpus or for case-to-law citations.

### 4.5 ViRE ZaloLegalQA [V]
- **`dataset.csv`** has columns `qid, doc_id, question, title, context`:
  - 3,298 rows; 3,196 distinct qid; 2,232 distinct doc_id.
  - **No answer column.** Each row pairs a question with one gold passage.
  - `title` always starts with "Điều N. …"; context length ranges 72 / 1,440 / 252,881 chars (min / median / max).
- **`all.jsonl`** has `{query-id, corpus-id, score}`:
  - 3,298 rows, all score 1. Gold articles per query: 1 for 3,103 queries, 2 for 84, 3 for 9.
  - The qids and doc_ids are consistent with `dataset.csv` (0 mismatches).
- **The corpus is only the gold passages** (2,232 articles), not the full 61,425-article Zalo corpus.
- **IDs**: `doc_id` = `<law_id lowercase>+<article number>`, e.g. `159/2020/nđ-cp+13`. All 2,232 IDs parse.
- **724 distinct law_ids**: 394 thông tư, 245 nghị định, 52 QH laws, 33 quyết định (QĐ-TTg/QĐ-NHNN/…).
- Top laws by queries: 100/2019/NĐ-CP 412, 91/2015/QH13 62, 41/2019/QH14 50, 155/2020/NĐ-CP 46, 15/2020/NĐ-CP 45, 35/2019/NĐ-CP 45 (full list in `vire_profile.json`).
- **Overlap with the ALQAC laws in §4.2**: 6 of 12 law_ids also appear in Zalo: 91/2015/QH13 (62 queries), 43/2019/QH14 (30), 58/2010/QH12 (13), 52/2014/QH13 (7), 68/2020/QH14 (3), 54/2010/QH12 (2).
- Overlap with the 2026 corpus: 02/2011, 39/2009, 52/2014, 91/2015 and 93/2015 (QH12/13).
- Samples:
  - `{"qid":"0637bf82…","doc_id":"47/2011/tt-bca+7","question":"Công an xã xử phạt lỗi không mang bằng lái xe có đúng không?","title":"Điều 7. Nhiệm vụ của lực lượng Cảnh sát khác và Công an xã","context":"1. Bố trí lực lượng tham gia tuần tra, kiểm soát trật tự…"}`
  - `{"qid":"ade2b2ee…","doc_id":"41/2020/tt-bca+11","question":"Phải thực hiện thao tác nạp mẫu vào bình chứa và xử lý mẫu sơ bộ bằng hóa chất như thế nào?","title":"Điều 11. Tiến hành lấy, bảo quản mẫu","context":"1. Chuẩn bị cho việc lấy mẫu…"}`

### 4.6 Other ViRE `data/` files [V]

| File | Rows | Columns |
|---|---|---|
| ALQAC.csv | 530 | context, question, answer |
| CSConDa.csv | 8,349 | qid, question, answer, context |
| EduCoQA.csv | 511 (500 with answers) | qid, question, answer, context |
| UIT-ViQuAD2.csv | 29,080 | id, title, question, context, answer |
| ViMedAQA_v2.csv | 1,000 | idx, question, answer, context |
| ViNewsQA.csv | 22,046 | id, title, question, context, answer |
| ViRHE4QA_v2.csv | 1,000 | split, index, context, question, extractive answer, abstractive answer, label |
| ViRe4MRC_v2.csv | 1,000 | qid, context, question, answer, tag |
| VlogQA_2.csv | 1,230 | qid, context, question, answer |
| ViHERMES/qa.csv / contexts.csv | 1,561 / 998 | multi-hop QA with gold_context_ids |
| VixSTORY/qa.csv / contexts.csv | 4,624 / 6,796 | multi-hop QA |
| ZaloLegalQA/dataset.csv / all.jsonl | 3,298 / 3,298 | see §4.5 |

The README says "1,000-sample standardized subsets are in data/", but most files are larger. The tool samples 1,000 rows at run time (`-s1000`, seed 42) [I from README]. Licenses (README): ViRE code is MIT; **EduCoQA and CSConDa are CC BY-NC 4.0**; "Third-party datasets: original licenses apply".

## 5. Gaps and uncertainties
1. **The official ALQAC 2022–2025 files are not downloaded** (HF gated; shell blocks huggingface.co). Per-year question counts, answer types (Đúng/Sai, Trắc nghiệm, Tự luận), law.json article counts and per-law question counts **remain unverified**. Next step: download `nguyenlab/ALQAC` manually with an HF account and rerun profiling. Several brief claims are also unverified here: 2023 = 100 train questions / 2,131 articles / 17 laws; Zalo = 3,196 / 61,425. NeCo@ALQAC2023 does state 100 train and 100 public-test questions [W].
2. **The 12-law ALQAC list comes from a third-party derivative** (VMTEB), read through a summarizing fetch tool. The year(s) are unknown, and it may not cover every year's law.json. ALQAC 2025's law.json is about 2× the 2023/24 size, so it likely has more laws [I]. `alqac_laws.json` therefore has `n_articles_in_corpus = null` for laws absent from the 2026 corpus.
3. Law names for 45/2019, 24/2018, 54/2010, 43/2019 and 58/2010 come from prior knowledge and were not checked against the corpus text (flagged in `name_source`).
4. **No license for ALQAC data is stated anywhere** (sites, HF card). Assume research use only and contact NguyenLab before redistributing. Zalo license terms could not be read; one HF mirror claims MIT, which is not authoritative.
5. ViRE ZaloLegalQA has no answers, so it is usable for retrieval eval only. ViRE ALQAC.csv has answers but no article IDs; IDs were recovered for 200/304 contexts by text match.
6. 2026 `aid` values are global indices, not article numbers, so mapping them to "Điều N" needs the order within each law [I: aid_min corresponds to Điều 1].
