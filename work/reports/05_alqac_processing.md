# 05 - ALQAC and Zalo processing

Scripts: `scripts/build/{profile_alqac,dupcheck,build_alqac,build_zalo,write_report}.py`. Raw stats: `reports/_alqac_stats.json`, `reports/_zalo_stats.json`. All numbers below were computed by these scripts.

## 1. File profile (official ALQAC)

All question files are JSON lists. Keys: `question_id`, `question_type` (`Đúng/Sai`, `Trắc nghiệm`, `Tự luận`), `text`, `choices` (dict A-D, only for Trắc nghiệm), and in labelled files `relevant_articles` (list of `{law_id, article_id}`, `article_id` always a string) and `answer` (`Đúng`/`Sai`, a choice key, or free text). Non-GOLD test files have no answers/articles. ALQAC_2025 test file has no `question_type`. ALQAC_2022 `question.json` has `id`, `text`, `answer` (free text), `relevant_articles` only. `zalo_question.json` has `id`, `text`, `relevant_articles` (no answers).

| file | n | answers+articles | Đúng/Sai | Trắc nghiệm | Tự luận | #articles per q | non-NFC texts |
|---|---|---|---|---|---|---|---|
| ALQAC_2023/private_test.json | 110 | no | 82 | 26 | 2 | - | 1 |
| ALQAC_2023/private_test_GOLD.json | 110 | yes | 82 | 26 | 2 | {1: 101, 2: 8, 3: 1} | 1 |
| ALQAC_2023/public_test.json | 100 | no | 50 | 50 | 0 | - | 0 |
| ALQAC_2023/public_test_GOLD.json | 100 | yes | 50 | 50 | 0 | {1: 100} | 0 |
| ALQAC_2023/train.json | 100 | yes | 50 | 40 | 10 | {1: 100} | 0 |
| ALQAC_2024/private_test.json | 100 | no | 48 | 43 | 9 | - | 0 |
| ALQAC_2024/private_test_GOLD.json | 100 | yes | 48 | 43 | 9 | {1: 94, 2: 4, 3: 2} | 0 |
| ALQAC_2024/public_test.json | 208 | no | 132 | 76 | 0 | - | 1 |
| ALQAC_2024/public_test_GOLD.json | 208 | yes | 132 | 76 | 0 | {1: 199, 2: 8, 3: 1} | 1 |
| ALQAC_2024/train.json | 100 | yes | 50 | 40 | 10 | {1: 100} | 0 |
| ALQAC_2024/unverified_train.json | 430 | yes | 208 | 173 | 49 | {1: 428, 2: 2} | 5 |
| ALQAC_2025/private_test.json | 82 | no | 0 | 0 | 0 | - | 0 |
| ALQAC_2025/private_test_GOLD.json | 82 | yes | 11 | 60 | 11 | {1: 81, 2: 1} | 0 |
| ALQAC_2025/train.json | 729 | yes | 387 | 286 | 56 | {1: 718, 2: 10, 3: 1} | 6 |
| additional_data/ALQAC_2022_training_data/question.json | 520 | yes | 0 | 0 | 0 | {1: 520} | 0 |

(ALQAC_2022: all 520 are free text with 1 article each; ALQAC_2025 private_test.json has no types; its GOLD has Đúng/Sai 11, Trắc nghiệm 60, Tự luận 11.)

### law.json contents

`ALQAC_2023/law.json` and `ALQAC_2024/law.json` are byte-identical (same md5). `ALQAC_2025/law.json` is a superset (17 laws of 2023/24 + 11 new = 28 laws, same article counts for the shared 17). Law ids in 2023-2025 are **Vietnamese law names, not numbers**; ALQAC_2022 law.json uses numbers. Laws (article counts):

| law_id string (law.json) | articles | in 2023/24 | core mapping |
|---|---|---|---|
| Luật Phòng, chống ma túy | 55 | yes | 73/2021/QH14 |
| Luật Bảo vệ môi trường | 171 | yes | Luật Bảo vệ môi trường |
| Luật Viên chức | 62 | yes | 58/2010/QH12 |
| Luật Cư trú | 38 | yes | 68/2020/QH14 |
| Luật Tiếp cận thông tin | 37 | yes | Luật Tiếp cận thông tin |
| Luật Trồng trọt | 83 | yes | Luật Trồng trọt |
| Luật An ninh mạng | 43 | yes | 24/2018/QH14 |
| Luật Chăn nuôi | 83 | yes | Luật Chăn nuôi |
| Hiến pháp | 118 | yes | Hiến pháp |
| Luật Du lịch | 78 | yes | 09/2017/QH14 |
| Luật Tố tụng hành chính | 372 | yes | Luật Tố tụng hành chính |
| Luật Hôn nhân và gia đình | 133 | yes | 52/2014/QH13 |
| Bộ luật dân sự | 689 | yes | 91/2015/QH13 |
| Luật Điện ảnh | 50 | yes | 05/2022/QH15 |
| Luật Trọng tài thương mại | 81 | yes | 54/2010/QH12 |
| Luật Thanh niên | 41 | yes | Luật Thanh niên |
| Luật Giáo dục | 115 | yes | 43/2019/QH14 |
| Luật Đường bộ | 86 | no (2025 only) | Luật Đường bộ |
| Luật Giá | 75 | no (2025 only) | Luật Giá |
| Luật Căn cước | 46 | no (2025 only) | Luật Căn cước |
| Luật Khám bệnh, chữa bệnh | 121 | no (2025 only) | (unused in pool) |
| Luật Phòng, chống tác hại của rượu, bia | 36 | no (2025 only) | Luật Phòng, chống tác hại của rượu, bia |
| Luật Bảo vệ quyền lợi người tiêu dùng | 80 | no (2025 only) | Luật Bảo vệ quyền lợi người tiêu dùng |
| Luật Giao dịch điện tử | 53 | no (2025 only) | Luật Giao dịch điện tử |
| Luật Viễn thông | 73 | no (2025 only) | Luật Viễn thông |
| Luật Tài nguyên nước | 86 | no (2025 only) | (unused in pool) |
| Luật Đất đai | 260 | no (2025 only) | Luật Đất đai |
| Luật Nhà ở | 198 | no (2025 only) | Luật Nhà ở |

| 2022 law_id | articles |
|---|---|
| 91/2015/QH13 | 689 |
| 24/2018/QH14 | 43 |
| 45/2019/QH14 | 220 |
| 01/VBHN-VPQH | 425 |

Law counts in labelled question files (article references):

| law_id | 2022/question | 2023/private_testG | 2023/public_testG | 2023/train | 2024/private_testG | 2024/public_testG | 2024/train | 2024/unverified_train | 2025/private_testG | 2025/train |
|---|---|---|---|---|---|---|---|---|---|---|
| 01/VBHN-VPQH | 159 |  |  |  |  |  |  |  |  |  |
| 24/2018/QH14 | 79 |  |  |  |  |  |  |  |  |  |
| 45/2019/QH14 | 80 |  |  |  |  |  |  |  |  |  |
| 91/2015/QH13 | 202 |  |  |  |  |  |  |  |  |  |
| Bộ luật dân sự |  | 18 |  |  | 18 | 16 |  | 64 | 2 | 78 |
| Hiến pháp |  | 12 |  |  | 1 | 12 |  | 29 |  | 41 |
| Luật An ninh mạng |  | 3 |  |  |  | 3 |  | 30 |  | 33 |
| Luật Bảo vệ môi trường |  | 1 |  |  | 4 | 1 |  | 39 |  | 40 |
| Luật Bảo vệ quyền lợi người tiêu dùng |  |  |  |  |  |  |  |  | 6 |  |
| Luật Chăn nuôi |  |  |  |  |  |  |  |  | 9 |  |
| Luật Căn cước |  |  |  |  |  |  |  |  | 10 |  |
| Luật Cư trú |  | 8 | 15 | 17 |  | 23 | 17 | 2 |  | 40 |
| Luật Du lịch |  | 5 | 13 | 7 | 13 | 18 | 7 |  |  | 24 |
| Luật Giao dịch điện tử |  |  |  |  |  |  |  |  | 8 |  |
| Luật Giá |  |  |  |  |  |  |  |  | 8 |  |
| Luật Giáo dục |  | 4 | 5 | 12 | 10 | 9 | 12 | 21 |  | 42 |
| Luật Hôn nhân và gia đình |  | 16 | 17 | 16 | 18 | 33 | 16 | 25 |  | 74 |
| Luật Nhà ở |  |  |  |  |  |  |  |  | 8 |  |
| Luật Phòng, chống ma túy |  | 9 | 9 | 13 | 9 | 18 | 13 | 6 |  | 37 |
| Luật Phòng, chống tác hại của rượu, bia |  |  |  |  |  |  |  |  | 9 |  |
| Luật Thanh niên |  | 2 |  |  | 7 | 2 |  | 13 |  | 15 |
| Luật Tiếp cận thông tin |  | 8 |  |  | 1 | 8 |  | 69 |  | 74 |
| Luật Trọng tài thương mại |  | 9 | 21 | 19 | 7 | 30 | 19 | 29 |  | 78 |
| Luật Trồng trọt |  | 2 |  |  |  | 2 |  | 25 |  | 27 |
| Luật Tố tụng hành chính |  | 11 |  |  |  | 11 |  | 67 | 8 | 78 |
| Luật Viên chức |  | 4 | 12 | 4 | 18 | 16 | 4 | 6 |  | 25 |
| Luật Viễn thông |  |  |  |  |  |  |  |  | 6 |  |
| Luật Điện ảnh |  | 8 | 8 | 12 | 2 | 16 | 12 | 7 |  | 35 |
| Luật Đường bộ |  |  |  |  |  |  |  |  | 6 |  |
| Luật Đất đai |  |  |  |  |  |  |  |  | 3 |  |

## 2. Dedupe and pool

Dedupe key = (NFC + lowercase + punctuation-stripped + whitespace-collapsed question text, answer_type, normalized choices). Same text with different type (e.g. Đúng/Sai vs Trắc nghiệm of the same sentence) is **not** merged (5 such text collisions between types were found when keying on text alone). Files used in order (first occurrence defines `source`): 2023 train, 2023 public_test_GOLD, 2023 private_test_GOLD, 2024 train, 2024 public_test_GOLD, 2024 private_test_GOLD, 2025 train, 2025 private_test_GOLD, then ALQAC_2022 question.json. Non-GOLD test files skipped (no answers). 2025 private_test (plain) skipped, GOLD used.

| file | records | new unique in pool | duplicates (dropped, kept in provenance) |
|---|---|---|---|
| ALQAC_2023/train | 100 | 100 | 0 |
| ALQAC_2023/public_test_GOLD | 100 | 100 | 0 |
| ALQAC_2023/private_test_GOLD | 110 | 106 | 4 |
| ALQAC_2024/train | 100 | 0 | 100 |
| ALQAC_2024/public_test_GOLD | 208 | 0 | 208 |
| ALQAC_2024/private_test_GOLD | 100 | 99 | 1 |
| ALQAC_2025/train | 729 | 426 | 303 |
| ALQAC_2025/private_test_GOLD | 82 | 80 | 2 |
| ALQAC_2022 question.json | 520 | 519 | 1 |

- 2023-2025 labelled records: 1529; unique: **911**. ALQAC_2022: 520 records, 519 unique (1 internal duplicate), no overlap with 2023-2025 pool (0 cross-dups).
- **Pool total: 1430** unique questions with answers (`questions/alqac_pool.json`): {'true_false': 446, 'multiple_choice': 389, 'free_text': 595}. Of these 519 come from ALQAC 2022 (all free_text, criminal/labour/civil/cybersecurity numeric-id laws) and 911 from 2023-2025.
- Questions with more than one evidence article: 18.
- `alqac_unverified.json` (2024 unverified_train, 430 records): 429 unique (1 internal duplicate), types {'true_false': 207, 'multiple_choice': 173, 'free_text': 49}; 426 of them also exist in the pool (flagged in `notes`), so only 3 are new. Not part of the pool.
- Provenance: every record has `notes` = `provenance: file#question_id; ...`; full lists in `questions/alqac_provenance.json`. (schema.py rejects extra fields, hence notes + sidecar.)
- ids: `alqac_NNNN` (pool), `alqacu_NNNN` (unverified); evidence `file/start_page/end_page` = null, `split` = null.

## 3. Core vs non-core

Core = every evidence article in the 12 core law_ids. **Core: 1066** {'true_false': 288, 'multiple_choice': 220, 'free_text': 558}; **non-core: 364** {'true_false': 158, 'multiple_choice': 169, 'free_text': 37}. No question mixes core and non-core laws (0).

| source | core | pool total |
|---|---|---|
| alqac_2023_train | 100 | 100 |
| alqac_2023_public_test | 100 | 100 |
| alqac_2023_private_test | 74 | 106 |
| alqac_2024_private_test | 86 | 99 |
| alqac_2025_train | 187 | 426 |
| alqac_2025_private_test | 0 | 80 |
| alqac_2022_training | 519 | 519 |

Core questions touching each core law_id (a multi-law question counts for each law):

| law_id | questions |
|---|---|
| 91/2015/QH13 | 295 |
| 01/VBHN-VPQH | 159 |
| 24/2018/QH14 | 111 |
| 52/2014/QH13 | 88 |
| 54/2010/QH12 | 85 |
| 45/2019/QH14 | 80 |
| 43/2019/QH14 | 52 |
| 73/2021/QH14 | 45 |
| 58/2010/QH12 | 41 |
| 68/2020/QH14 | 39 |
| 05/2022/QH15 | 37 |
| 09/2017/QH14 | 34 |

Core laws with no question in the pool: none.

Non-core questions per ALQAC law (extra laws needed to use them). "Likely official number" is from my own knowledge and was NOT verified against the data or an official source.

| ALQAC law_id (name) | questions | likely official number (unverified) |
|---|---|---|
| Luật Tố tụng hành chính | 86 | 93/2015/QH13 |
| Luật Tiếp cận thông tin | 75 | 104/2016/QH13 |
| Luật Bảo vệ môi trường | 44 | 72/2020/QH14 |
| Hiến pháp | 38 | Hiến pháp 2013 (no QH number) |
| Luật Trồng trọt | 27 | 31/2018/QH14 |
| Luật Thanh niên | 22 | 57/2020/QH14 |
| Luật Căn cước | 10 | 26/2023/QH15 |
| Luật Phòng, chống tác hại của rượu, bia | 9 | 44/2019/QH14 |
| Luật Giao dịch điện tử | 8 | 20/2023/QH15 |
| Luật Nhà ở | 8 | 27/2023/QH15 |
| Luật Chăn nuôi | 8 | 32/2018/QH14 |
| Luật Giá | 8 | 16/2023/QH15 |
| Luật Bảo vệ quyền lợi người tiêu dùng | 6 | 19/2023/QH15 |
| Luật Viễn thông | 6 | 24/2023/QH15 |
| Luật Đường bộ | 6 | 35/2024/QH15 |
| Luật Đất đai | 3 | 31/2024/QH15 |

Notes on versions: ALQAC 2022 questions refer to 2017 consolidated BLHS (01/VBHN-VPQH), 91/2015/QH13, 45/2019/QH14, 24/2018/QH14 by number. 2023-2025 law.json text of Cư trú (38 art.), Du lịch (78), Viên chức (62), Giáo dục (115), Điện ảnh (50), Trọng tài (81), HNGĐ (133), Phòng chống ma túy (55), BLDS (689), An ninh mạng (43) matches the article counts expected for the manifest law versions; article numbering should still be checked once PDFs are parsed. Verify against the PDF edition.

## 4. law_id mapping log

| raw label in ALQAC | mapped to | rule |
|---|---|---|
| Luật Phòng, chống ma túy | 73/2021/QH14 | ALQAC law name -> manifest law_id (article count of law.json matched) |
| Luật Hôn nhân và gia đình | 52/2014/QH13 | ALQAC law name -> manifest law_id (article count of law.json matched) |
| Luật Cư trú | 68/2020/QH14 | ALQAC law name -> manifest law_id (article count of law.json matched) |
| Luật Du lịch | 09/2017/QH14 | ALQAC law name -> manifest law_id (article count of law.json matched) |
| Luật Trọng tài thương mại | 54/2010/QH12 | ALQAC law name -> manifest law_id (article count of law.json matched) |
| Luật Viên chức | 58/2010/QH12 | ALQAC law name -> manifest law_id (article count of law.json matched) |
| Luật Giáo dục | 43/2019/QH14 | ALQAC law name -> manifest law_id (article count of law.json matched) |
| Luật Điện ảnh | 05/2022/QH15 | ALQAC law name -> manifest law_id (article count of law.json matched) |
| Luật Tiếp cận thông tin | Luật Tiếp cận thông tin | no core match: kept ALQAC law name; NOT in the 12 core laws |
| Luật Tố tụng hành chính | Luật Tố tụng hành chính | no core match: kept ALQAC law name; NOT in the 12 core laws |
| Luật Thanh niên | Luật Thanh niên | no core match: kept ALQAC law name; NOT in the 12 core laws |
| Bộ luật dân sự | 91/2015/QH13 | ALQAC law name -> manifest law_id (article count of law.json matched) |
| Hiến pháp | Hiến pháp | no core match: kept ALQAC law name; NOT in the 12 core laws |
| Luật Bảo vệ môi trường | Luật Bảo vệ môi trường | no core match: kept ALQAC law name; NOT in the 12 core laws |
| Luật Trồng trọt | Luật Trồng trọt | no core match: kept ALQAC law name; NOT in the 12 core laws |
| Luật An ninh mạng | 24/2018/QH14 | ALQAC law name -> manifest law_id (article count of law.json matched) |
| Luật Giao dịch điện tử | Luật Giao dịch điện tử | no core match: kept ALQAC law name; NOT in the 12 core laws |
| Luật Phòng, chống tác hại của rượu, bia | Luật Phòng, chống tác hại của rượu, bia | no core match: kept ALQAC law name; NOT in the 12 core laws |
| Luật Nhà ở | Luật Nhà ở | no core match: kept ALQAC law name; NOT in the 12 core laws |
| Luật Chăn nuôi | Luật Chăn nuôi | no core match: kept ALQAC law name; NOT in the 12 core laws |
| Luật Bảo vệ quyền lợi người tiêu dùng | Luật Bảo vệ quyền lợi người tiêu dùng | no core match: kept ALQAC law name; NOT in the 12 core laws |
| Luật Đất đai | Luật Đất đai | no core match: kept ALQAC law name; NOT in the 12 core laws |
| Luật Viễn thông | Luật Viễn thông | no core match: kept ALQAC law name; NOT in the 12 core laws |
| Luật Giá | Luật Giá | no core match: kept ALQAC law name; NOT in the 12 core laws |
| Luật Đường bộ | Luật Đường bộ | no core match: kept ALQAC law name; NOT in the 12 core laws |
| Luật Căn cước | Luật Căn cước | no core match: kept ALQAC law name; NOT in the 12 core laws |
| 01/VBHN-VPQH | 01/VBHN-VPQH | identity (numeric id, case/NFC/nđ-normalised) |
| 91/2015/QH13 | 91/2015/QH13 | identity (numeric id, case/NFC/nđ-normalised) |
| 45/2019/QH14 | 45/2019/QH14 | identity (numeric id, case/NFC/nđ-normalised) |
| 24/2018/QH14 | 24/2018/QH14 | identity (numeric id, case/NFC/nđ-normalised) |

Decisions: (a) `01/VBHN-VPQH` kept as the manifest string (the manifest warns that the number is reused by a 2025 Cư trú consolidation; the ALQAC 2022 label means the 2017 BLHS consolidation, 425 articles in 2022 law.json); no `01/2017/VBHN-VPQH` variant occurs in any file. (b) No NĐ/ND variants or non-NFC law ids occur in ALQAC files; matching still normalises case, NFC and `nđ`. (c) Names are matched case-insensitively (`Bộ luật dân sự` -> BLDS). (d) Non-core laws keep their ALQAC name as `law_id`. (e) Zalo corpus ids are lowercase (`91/2015/qh13`); 8 of the 12 core numbers exist there in lowercase (09/2017/qh14, 24/2018/qh14, 43/2019/qh14, 52/2014/qh13, 54/2010/qh12, 58/2010/qh12, 68/2020/qh14, 91/2015/qh13); they were left unchanged in `zalo_text`.

## 5. Supplementary questions

`questions/supplementary.json` is a byte-identical copy of `supplementary.draft.json` (30 questions: table 9, follow_up 6, compare 6, unanswerable 5, alqac 4). Evidence pages are null (31 evidence items), not invented. **schema.py rejects `split: null`** (type check `must be str, got NoneType`, even with `--no-split`; it only tolerates the key being absent), and also rejects null `file`/`start_page`/`end_page`. Result: schema.py reports errors for every record of supplementary, alqac_pool, core, noncore and unverified until splits/pages are filled. Checked: after removing `split` and substituting dummy file/page values, all 1430 pool, 429 unverified and 30 supplementary records pass with 0 errors.

## 6. Zalo text dev set (`data/zalo_text/`)

| item | value |
|---|---|
| laws in zalo_corpus.json | 3271 |
| articles (corpus.jsonl) | 61425 |
| duplicate doc_ids | 0 |
| articles with empty text | 357 (none of them gold) |
| questions raw / queries.jsonl | 3196 / 3196 |
| positives per query | {'1': 3103, '2': 84, '3': 9} |
| gold references missing from corpus | 0 |
| gold articles / laws | 2232 / 724 |
| duplicate question texts | 0 |
| non-gold articles | 59193 |
|   of which same law as a gold article | 19854 |
|   other laws | 39339 |
| distractors sampled (seed 42) | 25000 (same-law: 19854, all of them taken first; the rest random from other laws) |
| **corpus_hard.jsonl size** | 27232 = 2232 gold + 25000 distractors |

doc_id = `<law_id>|<article_id>` with the original lowercase law_id. `title` is filled for the 2232 gold articles from ViRE (`Điều N. ...`) and empty for the others because zalo_corpus.json has no titles.

### ViRE ZaloLegalQA comparison

| item | value |
|---|---|
| dataset.csv rows / unique qid / unique doc_id | 3298 / 3196 / 2232 |
| all.jsonl qrels / unique queries / unique docs | 3298 / 3196 / 2232 |
| qrel scores | {'1': 3298} |
| query ids shared with zalo_question.json | 3196 of 3196 |
| queries with identical positive set | 3196 of 3196 |
| ViRE docs present in zalo corpus | 2232 of 2232 |

ViRE is exactly the gold subset of the official Zalo data (same qids, same positives, corpus-id format `law+article` instead of `law|article`); ViRE has only the 2232 gold documents, not the 61,425-article corpus.

### ALQAC vs Zalo question overlap

| set | exact match (normalized) | near match (word-Jaccard >= 0.8) |
|---|---|---|
| alqac_pool (1430) | 1 | 2 |
| alqac_unverified (429) | 1 | 1 |

**The sets are not fully disjoint.** Overlapping: `alqac_0089` ("Nhiệm vụ của giáo dục thường xuyên là gì?", Luật Giáo dục art. 42; Zalo version has a "02 " prefix; near match) and `alqac_0480` (identical text, Luật Giáo dục art. 60, both in core). Zalo gold for both is `43/2019/qh14` with the same article. Not removed from the pool; decide whether to drop them from the PDF set or from the Zalo dev set. `alqacu_0075` matches the same Zalo question as `alqac_0480`.

## 7. Anomalies

- Records skipped for missing/invalid answer, unknown type or missing articles: 0 (checked in all labelled files). Malformed records: 0.
- Article ids not present in the law.json of the same dataset: 2 (Luật Trồng trọt art. 64, in ALQAC_2025 train `train_alqac25_520` and 2024 unverified `02-TN-169`; Trồng trọt has 83 articles listed as ...63, 65, ... i.e. no 64; non-core law). Duplicate articles inside a question: 0. Answer/evidence conflicts among duplicate questions: 0 (but see next point).
- The same sentence appears with different formats (Đúng/Sai vs Trắc nghiệm vs Tự luận) and different answer notation, e.g. "Hợp đồng là một trong những căn cứ làm phát sinh nghĩa vụ" (BLDS art. 275) and "Theo Luật Giá, hàng hóa là gì" (art. 4). They are kept as separate records; a leak risk if questions are split by id rather than by text.
- 3 of those 5 same-text/different-format cases involve 2024 unverified_train (Luật Tiếp cận thông tin: MC letter vs free-text answer).
- A few texts are not NFC in the raw files (2023 private_test 1, 2024 public_test 1, 2024 unverified 5, 2025 train 6); all texts were NFC-normalised in the outputs.
- Core free_text (558) is dominated by ALQAC 2022 (519, long free-text legal answers); core true_false / multiple_choice are 288 / 220.
- `ALQAC_2023/law.json` == `ALQAC_2024/law.json` (identical md5).