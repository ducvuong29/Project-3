# 07 - Corpus currency audit (as of 2026-10-16)

Scope: 47 manifest rows. Method: (1) the effective/expiry clauses of the laws themselves were read in `data/fulltext_cache` (official Công báo copies; marked 'in corpus' - highest reliability); (2) Công báo / chinhphu pages fetched today for 116, 120, 129/2025 and 142/2025; (3) web search for the rest, where only unofficial sites answered it is marked [unofficial]. vbpl.vn, quochoi.vn, moj.gov.vn were not reachable via search for the items below, so nothing here rests on them. Confidence: H = official text read, M = official metadata or consistent secondary, L = manifest only / unverified.

`expiry_date` convention proposed: last calendar day the document was in force (inclusive); empty if still in force. `effective_status` enum proposed: `in_force`, `in_force_amended`, `in_force_unverified`, `in_force_amended_unverified`, `expired`, `superseded_text`, `not_yet_in_force` (none today). Status is a function of the question date, so the system must compute it from `effective_date`/`expiry_date`, not store a frozen label.

## 1. Headline findings

1. **Three of the 12 "core" laws are no longer the current law for a question dated 2026-10-16**, and all three are replaced by files labelled `distractor`:
   - `core_24` Luật An ninh mạng 24/2018 -> replaced by `dist_116` (116/2025/QH15) from 2026-07-01 (Điều 44.2 of 116/2025).
   - `core_73` Luật Phòng, chống ma túy 73/2021 -> replaced by `dist_120` (120/2025/QH15) from 2026-07-01 (Điều 55.2 of 120/2025). The Công báo date conflict is resolved: the text says 01/07/2026.
   - `core_58` Luật Viên chức 58/2010 -> replaced by `dist_129` (129/2025/QH15) from 2026-07-01 (Điều 43.2 of 129/2025).
   - (`core_01` is not replaced but is a 2017 snapshot; BLHS was amended again by 59/2024 and 86/2025 [unofficial], so "hiện nay" answers from it are unsafe.)
2. **Guidance files with the same problem:** `guid_57` NĐ 57/2022 -> `dist_28` NĐ 28/2026 (from 2026-01-19); `guid_12` NĐ 12/2022 -> NĐ 283/2026 from 2026-09-10 (successor NOT in corpus); `guid_115` NĐ 115/2020 -> NĐ 259/2026 from 2026-07-01 (successor NOT in corpus; sources unofficial). `guid_53` and `guid_105` guide laws that have expired; their own status is unverified.
3. **Correct pairs (distractor really is the outdated one):** BLLĐ 2012, Cư trú 2006 VBHN, Giáo dục 2005 VBHN, Điện ảnh 2006 VBHN, HNGĐ 2000, BLDS 2005, NĐ 74/2024, NĐ 62/2021, NĐ 81/2021. BLHS 2015 gốc: wording superseded from 2018-01-01 (it never applied in its original form; effective date was moved from 2016-07-01 to 2018-01-01).
4. **BLDS 142/2025/QH15 note is wrong:** Công báo lists 142/2025/QH15 as the Luật Phục hồi, phá sản (issued 2025-12-11, effective 2026-03-01), not a BLDS amendment. No law amending BLDS 2015 was found. BLDS stays "in force", confidence M (a bankruptcy law could still carry minor consequential amendments, not checked).
5. **Three distractors are not older versions** (`dist_60` Hộ tịch, `dist_52` Nuôi con nuôi, `dist_02` Khiếu nại): in force, topical distractors only. Treating them as "outdated" would be wrong.
6. Files without a text layer (no quote-based evidence possible): `guid_75`, `dist_74`, `dist_28`, `guid_53`, `guid_105`, `guid_326`.

## 2. Consequences for evaluation

- `role` in the manifest encodes the corpus-building intent (core = topic, distractor = other version), not currency on 2026-10-16. For every question dated today, **the gold answer must come from the in-force text**: for ANM/ma túy/viên chức that is the `dist_*` file; the `core_*` file becomes the version trap. Any existing "hiện nay" question whose evidence is `core_24`, `core_73`, `core_58`, `guid_57`, `guid_12` or `guid_115` should be re-checked; either re-date it (e.g. `question_date` before the replacement) or re-point the gold.
- SM-6 (never cite a non-current document as current) must be scored by effective status relative to the question date, not by `role`. A system that correctly cites 116/2025 for "hiện nay" is right even though the manifest calls it a distractor; a system that cites `core_24` for "hiện nay" violates SM-6.
- Retrieval metrics: give `core_*`/`dist_*` recall credit by the question's gold file, never by role.
- Questions with an explicit past date (e.g. "năm 2016", "tháng 3/2025") flip the roles again: BLDS 2005, BLLĐ 2012, Luật PCMT 2021 are gold, and the newer law is the trap (not yet in force on that date). The 20 drafts in `questions/v2_drafts/version_trap.json` cover each case.
- Questions that need the replacement decrees (283/2026, 259/2026, 28/2026 content) cannot be answered from the current corpus; do not write "hiện nay" gold from `guid_12`/`guid_115`/`guid_57` content.
- `manifest.csv` columns `effective_status` and `expiry_date` do not exist yet; proposed values are in the table. Not applied (manifest is read-only for this task).

## 3. Per-file table

| # | file | law_id | role (manifest) | verified effective date | verified status 2026-10-16 | replaced_by | source / basis | conf | proposed effective_status | proposed expiry_date |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | core_91-2015-QH13_bo-luat-dan-su.pdf | 91/2015/QH13 | core | 2017-01-01 | IN FORCE (no amending law confirmed) | - | Đ689 text in corpus (Công báo copy); 142/2025/QH15 = Luật Phục hồi, phá sản per congbao.chinhphu.vn/van-ban/luat-so-142-2025-qh15-468702.htm, NOT a BLDS amendment | M | in_force | - |
| 2 | core_01-VBHN-VPQH-2017_bo-luat-hinh-su-hop-nhat.pdf | 01/VBHN-VPQH | core | 2018-01-01 (BLHS; VBHN snapshot dated 2017-07-10) | IN FORCE but PARTLY AMENDED; this VBHN is a 2017 snapshot | -  (amended by 59/2024/QH15, 86/2025/QH15 [unofficial]; newer VBHN 135/VBHN-VPQH 2025-09-05) | Đ426 + footnotes 408/409 in corpus text (Luật 12/2017/QH14); amendments: hoatieu.vn [unofficial] | M | in_force_amended | - |
| 3 | core_45-2019-QH14_bo-luat-lao-dong.pdf | 45/2019/QH14 | core | 2021-01-01 | IN FORCE, PARTLY AMENDED | - (71/2025/QH15, 113/2025/QH15, 124/2025/QH15 amend parts [unofficial]; VBHN 18/VBHN-VPQH 2026-02-12) | Đ220 in corpus; amendments from manifest [unofficial, not re-verified] | M | in_force_amended | - |
| 4 | core_24-2018-QH14_luat-an-ninh-mang.pdf | 24/2018/QH14 | core | 2019-01-01 | REPLACED / EXPIRED | Luật An ninh mạng 116/2025/QH15 (also repeals Luật ATTTM 86/2015) from 2026-07-01 | Đ44.2 of 116/2025 (Công báo 35/2026 copy in corpus) + congbao.chinhphu.vn/van-ban/luat-so-116-2025-qh15-468678.htm (eff. 2026-07-01) | H | expired | 2026-06-30 |
| 5 | core_54-2010-QH12_luat-trong-tai-thuong-mai.pdf | 54/2010/QH12 | core | 2011-01-01 | IN FORCE (a consolidated text 60/VBHN-VPQH 2025 implies amendments; amending law not identified) | - | manifest; searches today found no official source naming the amending law | L | in_force_amended_unverified | - |
| 6 | core_68-2020-QH14_luat-cu-tru.pdf | 68/2020/QH14 | core | 2021-07-01 | IN FORCE, PARTLY AMENDED | - (59/2024/QH15 from 2026-01-01; 118/2025/QH15 from 2026-07-01 [unofficial]) | Đ38 in corpus; amendments from manifest [unofficial] | M | in_force_amended | - |
| 7 | core_52-2014-QH13_luat-hon-nhan-va-gia-dinh.pdf | 52/2014/QH13 | core | 2015-01-01 | IN FORCE (minor amendment 81/2025/QH15) | - | Đ132 in corpus; 121/VBHN-VPQH per manifest [unofficial] | M | in_force | - |
| 8 | core_73-2021-QH14_luat-phong-chong-ma-tuy.pdf | 73/2021/QH14 | core | 2022-01-01 | REPLACED / EXPIRED | Luật Phòng, chống ma túy 120/2025/QH15 from 2026-07-01 (earlier amended by 81/2025/QH15) | Đ54 of 73/2021 and Đ55 of 120/2025 in corpus (official Công báo 36/2026 text says 01/07/2026) | H | expired | 2026-06-30 |
| 9 | core_05-2022-QH15_luat-dien-anh.pdf | 05/2022/QH15 | core | 2023-01-01 | IN FORCE (no amendment found) | - | Đ49 in corpus | M | in_force | - |
| 10 | core_43-2019-QH14_luat-giao-duc.pdf | 43/2019/QH14 | core | 2020-07-01 | IN FORCE, PARTLY AMENDED | - (123/2025/QH15 from 2026-01-01 per VBHN 72/VBHN-VPQH on datafiles.chinhphu.vn) | Đ114 in corpus; manifest note (read official VBHN) | M | in_force_amended | - |
| 11 | core_09-2017-QH14_luat-du-lich.pdf | 09/2017/QH14 | core | 2018-01-01 | IN FORCE (amendment bill at NA committee review 2026-10-03, not enacted) | - | Đ in corpus; press (daibieunhandan.vn) on bill review [unofficial] | M | in_force | - |
| 12 | core_58-2010-QH12_luat-vien-chuc.pdf | 58/2010/QH12 | core | 2012-01-01 | REPLACED / EXPIRED | Luật Viên chức 129/2025/QH15 from 2026-07-01 (earlier amended by 52/2019/QH14) | Đ43.2 of 129/2025 in corpus + congbao.chinhphu.vn/van-ban/luat-so-129-2025-qh15-468689/61766.htm (eff. 2026-07-01) | H | expired | 2026-06-30 |
| 13 | guid_145-2020-ND-CP_dieu-kien-lao-dong-quan-he-lao-dong.pdf | 145/2020/NĐ-CP | guidance | 2021-02-01 | IN FORCE (replacement decree only in draft) | - | manifest (duthaovbpl draft); not re-verified | M | in_force | - |
| 14 | guid_135-2020-ND-CP_tuoi-nghi-huu.pdf | 135/2020/NĐ-CP | guidance | 2021-01-01 | IN FORCE (no replacement found) | - | manifest; not re-verified | L | in_force | - |
| 15 | guid_293-2025-ND-CP_muc-luong-toi-thieu.pdf | 293/2025/NĐ-CP | guidance | 2026-01-01 | IN FORCE | - | Đ5 in corpus (Công báo 1591+1592/2025) | H | in_force | - |
| 16 | guid_11-2020-TT-BLDTBXH_danh-muc-nghe-nang-nhoc-doc-hai.pdf | 11/2020/TT-BLĐTBXH | guidance | 2021-03-01 | IN FORCE, PARTLY AMENDED | - (19/2023/TT-BLĐTBXH adds list, eff. 2024-02-15) | manifest | M | in_force_amended | - |
| 17 | guid_09-2020-TT-BLDTBXH_lao-dong-chua-thanh-nien.pdf | 09/2020/TT-BLĐTBXH | guidance | 2021-03-15 | IN FORCE (no replacement found) | - | manifest | L | in_force | - |
| 18 | guid_12-2022-ND-CP_xu-phat-vphc-lao-dong-bhxh.pdf | 12/2022/NĐ-CP | guidance | 2022-01-17 | REPLACED / EXPIRED | Nghị định 283/2026/NĐ-CP (issued 2026-07-15) from 2026-09-10; NOT in corpus | Đ62 in corpus; replacement: thuvienphapluat.vn / luatvietnam.vn [unofficial] + manifest cites xaydungchinhsach.chinhphu.vn | M | expired | 2026-09-09 |
| 19 | guid_154-2024-ND-CP_quy-dinh-chi-tiet-luat-cu-tru.pdf | 154/2024/NĐ-CP | guidance | 2025-01-10 | IN FORCE (check: Luật Cư trú amended 2026-07-01; follow-up decree/TT 116/2026/TT-BCA not verified) | - | Đ15 in corpus | M | in_force | - |
| 20 | guid_75-2022-TT-BTC_le-phi-dang-ky-cu-tru.pdf | 75/2022/TT-BTC | guidance | 2023-02-05 | UNVERIFIED (TT 117/2026/TT-BTC on exemption/reduction may amend; not checked); no text layer | - | manifest | L | in_force_unverified | - |
| 21 | guid_53-2022-ND-CP_quy-dinh-chi-tiet-luat-an-ninh-mang.pdf | 53/2022/NĐ-CP | guidance | 2022-10-01 | UNVERIFIED: guides Luật ANM 2018, which expired 2026-07-01; 116/2025 gives no explicit rule for old decrees; new decree reported in draft | - (successor decree not issued as far as found) | manifest; Đ44-45 of 116/2025 read (silent on decrees) | L | in_force_unverified | - |
| 22 | guid_105-2021-ND-CP_quy-dinh-chi-tiet-luat-phong-chong-ma-tuy.pdf | 105/2021/NĐ-CP | guidance | 2022-01-01 | UNVERIFIED: guides Luật PCMT 2021, which expired 2026-07-01; Đ56 of 120/2025 is silent on old decrees | - (successor not found) | manifest; Đ55-56 of 120/2025 read | L | in_force_unverified | - |
| 23 | guid_57-2022-ND-CP_danh-muc-chat-ma-tuy-tien-chat.pdf | 57/2022/NĐ-CP | guidance | 2022-08-25 | REPLACED / EXPIRED | Nghị định 28/2026/NĐ-CP from 2026-01-19 (also repeals 90/2024/NĐ-CP) | thuvienphapluat.vn, thoibaotaichinhvietnam.vn [unofficial]; official PDF datafiles.chinhphu.vn/cpp/files/vbpq/2026/01/28-cp.signed.pdf is in corpus but has no text layer (not machine-read) | M | expired | 2026-01-18 |
| 24 | guid_168-2017-ND-CP_quy-dinh-chi-tiet-luat-du-lich.pdf | 168/2017/NĐ-CP | guidance | 2018-01-01 | IN FORCE, PARTLY AMENDED | - (94/2021/NĐ-CP amends Đ14) | manifest | M | in_force_amended | - |
| 25 | guid_131-2022-ND-CP_quy-dinh-chi-tiet-luat-dien-anh.pdf | 131/2022/NĐ-CP | guidance | 2023-01-01 | IN FORCE | - | manifest | M | in_force | - |
| 26 | guid_238-2025-ND-CP_hoc-phi.pdf | 238/2025/NĐ-CP | guidance | 2025-09-03 (date of signing) | IN FORCE | - | Đ29 in corpus (replaces 81/2021 and 97/2023) | H | in_force | - |
| 27 | guid_115-2020-ND-CP_tuyen-dung-su-dung-quan-ly-vien-chuc.pdf | 115/2020/NĐ-CP | guidance | 2020-09-29 | REPLACED / EXPIRED (secondary sources only) | Nghị định 259/2026/NĐ-CP (issued 2026-06-30) from 2026-07-01; NOT in corpus (also replaces 85/2023, 101/2017) | search results hcc.nghean.gov.vn, tcnnld.vn, hoatieu.vn [unofficial]; manifest "not verified" | M | expired | 2026-06-30 |
| 28 | guid_63-2011-ND-CP_huong-dan-luat-trong-tai-thuong-mai.pdf | 63/2011/NĐ-CP | guidance | 2011-09-20 | IN FORCE, PARTLY AMENDED (amending decree not identified) | - | manifest (VBHN 1073/VBHN-BTP) | L | in_force_amended_unverified | - |
| 29 | guid_126-2014-ND-CP_huong-dan-luat-hon-nhan-gia-dinh.pdf | 126/2014/NĐ-CP | guidance | 2015-02-15 | IN FORCE (unverified) | - | manifest | L | in_force | - |
| 30 | guid_326-2016-UBTVQH14_an-phi-le-phi-toa-an.pdf | 326/2016/UBTVQH14 | guidance | 2017-01-01 | IN FORCE (no amendment found); no text layer | - | manifest | L | in_force | - |
| 31 | dist_10-2012-QH13_bo-luat-lao-dong-2012.pdf | 10/2012/QH13 | distractor | 2013-05-01 | REPLACED / EXPIRED | BLLĐ 45/2019/QH14 from 2021-01-01 | Đ220.1 of 45/2019 in corpus | H | expired | 2020-12-31 |
| 32 | dist_03-VBHN-VPQH-2013_luat-cu-tru-2006-hop-nhat.pdf | 03/VBHN-VPQH | distractor | 2007-07-01 (Luật 81/2006 per Đ40; VBHN dated 2013-07-11, incl. 36/2013 eff. 2014-01-01) | REPLACED / EXPIRED | Luật Cư trú 68/2020/QH14 from 2021-07-01 | Đ40 of VBHN and Đ38.2 of 68/2020 in corpus | H | expired | 2021-06-30 |
| 33 | dist_07-VBHN-VPQH-2015_luat-giao-duc-2005-hop-nhat.pdf | 07/VBHN-VPQH | distractor | 2006-01-01 (Luật GD 38/2005, per manifest/usual; amended 44/2009, 74/2014, 97/2015) | REPLACED / EXPIRED | Luật Giáo dục 43/2019/QH14 from 2020-07-01 (transition Đ115) | Đ114.2 of 43/2019 in corpus | H | expired | 2020-06-30 |
| 34 | dist_100-2015-QH13_bo-luat-hinh-su-2015-goc.pdf | 100/2015/QH13 | distractor | 2016-07-01 as originally enacted; actual entry into force 2018-01-01 | ORIGINAL WORDING SUPERSEDED (code itself in force as amended) | Luật 12/2017/QH14 (eff. 2018-01-01), then 59/2024, 86/2025 | Đ426 original vs VBHN Đ426 + footnote 409 in corpus | H | superseded_text | 2017-12-31 (as standalone text) |
| 35 | dist_116-2025-QH15_luat-an-ninh-mang-2025.pdf | 116/2025/QH15 | distractor | 2026-07-01 | IN FORCE (successor of core_24) | - | Đ44.1 in corpus; congbao.chinhphu.vn/van-ban/luat-so-116-2025-qh15-468678.htm | H | in_force | - |
| 36 | dist_120-2025-QH15_luat-phong-chong-ma-tuy-2025.pdf | 120/2025/QH15 | distractor | 2026-07-01 | IN FORCE (successor of core_73) | - | Đ55.1 in corpus (Công báo page shows 07/01/2026 = same date in mm/dd order) | H | in_force | - |
| 37 | dist_129-2025-QH15_luat-vien-chuc-2025.pdf | 129/2025/QH15 | distractor | 2026-07-01 | IN FORCE (successor of core_58) | - | Đ43.1 in corpus; congbao page (01/07/2026) | H | in_force | - |
| 38 | dist_26-VBHN-VPQH-2013_luat-dien-anh-2006-hop-nhat.pdf | 26/VBHN-VPQH | distractor | 2007-01-01 (Luật 62/2006, Đ54; VBHN dated 2013-12-18) | REPLACED / EXPIRED | Luật Điện ảnh 05/2022/QH15 from 2023-01-01 | Đ54 of VBHN and Đ49.2 of 05/2022 in corpus | H | expired | 2022-12-31 |
| 39 | dist_60-2014-QH13_luat-ho-tich.pdf | 60/2014/QH13 | distractor | 2016-01-01 | IN FORCE (not a predecessor; plain topical distractor) | - | manifest; amendments not checked | L | in_force | - |
| 40 | dist_52-2010-QH12_luat-nuoi-con-nuoi.pdf | 52/2010/QH12 | distractor | 2011-01-01 | IN FORCE (topical distractor) | - | manifest | M | in_force | - |
| 41 | dist_02-2011-QH13_luat-khieu-nai.pdf | 02/2011/QH13 | distractor | 2012-07-01 | IN FORCE, PARTLY AMENDED (topical distractor) | - (42/2013, 81/2025, 84/2025, 136/2025) | manifest (VBHN 28/VBHN-VPQH 2026) | M | in_force_amended | - |
| 42 | dist_74-2024-ND-CP_muc-luong-toi-thieu-2024.pdf | 74/2024/NĐ-CP | distractor | 2024-07-01 | REPLACED / EXPIRED | NĐ 293/2025/NĐ-CP from 2026-01-01 | Đ5.2 of 293/2025 in corpus | H | expired | 2025-12-31 |
| 43 | dist_28-2026-ND-CP_danh-muc-chat-ma-tuy-2026.pdf | 28/2026/NĐ-CP | distractor | 2026-01-19 | IN FORCE (successor of guid_57) | - | thuvienphapluat.vn [unofficial] + manifest; no text layer | M | in_force | - |
| 44 | dist_62-2021-ND-CP_quy-dinh-chi-tiet-luat-cu-tru-2021.pdf | 62/2021/NĐ-CP | distractor | 2021-07-01 | REPLACED / EXPIRED | NĐ 154/2024/NĐ-CP from 2025-01-10 | Đ15.2 of 154/2024 in corpus | H | expired | 2025-01-09 |
| 45 | dist_81-2021-ND-CP_hoc-phi-2021.pdf | 81/2021/NĐ-CP | distractor | 2021-10-15 | REPLACED / EXPIRED | NĐ 238/2025/NĐ-CP from 2025-09-03 (with 97/2023) | Đ29.1 of 238/2025 in corpus | H | expired | 2025-09-02 |
| 46 | dist_22-2000-QH10_luat-hon-nhan-gia-dinh-2000.pdf | 22/2000/QH10 | distractor | 2001-01-01 | REPLACED / EXPIRED | Luật HNGĐ 52/2014/QH13 from 2015-01-01 | Đ109 of 22/2000 and Đ132 of 52/2014 in corpus | H | expired | 2014-12-31 |
| 47 | dist_33-2005-QH11_bo-luat-dan-su-2005.pdf | 33/2005/QH11 | distractor | 2006-01-01 | REPLACED / EXPIRED | BLDS 91/2015/QH13 from 2017-01-01 | Đ689 of 91/2015 in corpus | H | expired | 2016-12-31 |

## 4. Role flags (manifest role wrong for a question dated 2026-10-16)

| file | manifest role | true role today | action |
|---|---|---|---|
| core_24 | core | outdated (expired 2026-06-30) | use as version trap; gold -> dist_116 |
| core_73 | core | outdated (expired 2026-06-30) | gold -> dist_120 |
| core_58 | core | outdated (expired 2026-06-30) | gold -> dist_129 |
| core_01 | core | in force but 2017 snapshot, later amended | no "hiện nay" gold; use past-dated questions |
| dist_116 | distractor | current law | gold for "hiện nay" |
| dist_120 | distractor | current law | gold for "hiện nay" |
| dist_129 | distractor | current law | gold for "hiện nay" |
| dist_28 | distractor | current decree (from 2026-01-19) | gold for drug-list questions; needs OCR/text |
| guid_57 | guidance | outdated (expired 2026-01-18) | use only with dates before 2026-01-19 |
| guid_12 | guidance | outdated (expired 2026-09-09) | use only with dates before 2026-09-10; successor missing |
| guid_115 | guidance | outdated (expired 2026-06-30, unofficial) | same; successor missing |
| guid_53, guid_105 | guidance | status unverified (guide expired laws) | avoid "hiện nay" gold until checked |
| dist_60, dist_52, dist_02 | distractor | in force | topical distractors only, not version traps |

## 5. Do we need more PDFs? (not downloaded, listed only)

The version-trap questions in the draft file can all be answered from the current 47 PDFs. More PDFs are needed only to make "hiện nay" answers correct for items whose successor is missing. Priority is by impact on correctness of current answers.

| prio | document | why | official page |
|---|---|---|---|
| P1 | Nghị định 283/2026/NĐ-CP (xử phạt vi phạm hành chính lao động, BHXH, NLĐ đi làm việc ở nước ngoài; eff. 2026-09-10) | replaces `guid_12` (12/2022); every "mức phạt hiện nay" question needs it | search Công báo: https://congbao.chinhphu.vn (số 283/2026/NĐ-CP); vanban.chinhphu.vn |
| P1 | Nghị định 259/2026/NĐ-CP (tuyển dụng, sử dụng, quản lý viên chức; eff. 2026-07-01) | replaces `guid_115`; required with Luật Viên chức 129/2025 for current answers | https://congbao.chinhphu.vn (số 259/2026/NĐ-CP) |
| P1 | Nghị định 28/2026/NĐ-CP as a text-layer copy (OCR or a Công báo text copy) | `dist_28` has no text layer; it is the current drug-list decree | https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/01/28-cp.signed.pdf (already in corpus, needs OCR); Công báo page if published |
| P2 | Luật 118/2025/QH15 (amends 10 security laws incl. Luật Cư trú, eff. 2026-07-01) and the current consolidated Luật Cư trú | `core_68` is "partly amended" from 2026-07-01; amendments touch cư trú questions | https://congbao.chinhphu.vn ; vanban.chinhphu.vn |
| P2 | Luật 71/2025/QH15, 113/2025/QH15, 124/2025/QH15 or VBHN 18/VBHN-VPQH (2026-02-12) for Bộ luật Lao động 2019 | `core_45` amended; consolidated text would remove doubt on articles used in labour questions | https://vanban.chinhphu.vn (VBHN 18/VBHN-VPQH) |
| P2 | Luật 59/2024/QH15 and 86/2025/QH15 or VBHN 135/VBHN-VPQH (2025-09-05) for BLHS | `core_01` is a 2017 snapshot; criminal "hiện nay" questions need the current text | https://congbao.chinhphu.vn |
| P3 | Luật 123/2025/QH15 / VBHN 72/VBHN-VPQH (Luật Giáo dục) | `core_43` amended from 2026-01-01 | datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/72-vbhn-vpqh.pdf |
| P3 | Decree replacing/updating NĐ 53/2022 (ANM) and NĐ 105/2021 (ma túy), if issued | their base laws expired 2026-07-01 | https://congbao.chinhphu.vn |
| P3 | VBHN 60/VBHN-VPQH (2025-08-15) Luật Trọng tài thương mại; amending law not identified | `core_54` status unclear | https://vanban.chinhphu.vn |

Not needed: a BLDS amendment (none found; 142/2025 is the bankruptcy law); Luật 81/2025/QH15 (only needed if questions ask about the Luật PCMT 2021 text after 2025-07-01); older originals (Luật Cư trú 2006, GD 2005, Điện ảnh 2006 are present as VBHN).

If the evaluation team does not want to add PDFs, the minimum safe action is to mark questions touching `guid_12`, `guid_115`, `guid_57`, `guid_53`, `guid_105` as dated (question_date before the replacement) or drop "hiện nay" phrasing for them.

## 6. Version-trap draft set

`questions/v2_drafts/version_trap.json`: 20 questions, ids `v2-ver-001..020` (6 current, 5 past_date, 5 not_yet_in_force, 4 replaced). All gold answers are derived from the statuses above; each notes where the manifest role is inverted. Every quote is checked verbatim against the cached full text and pages checked against `article_index`.

## 7. Limits of this audit

- WebSearch is US-only and returned mostly commercial legal sites; official-site verification was done by reading the laws' own effective/expiry clauses (Công báo copies in the corpus) plus Công báo pages for four laws. Statuses marked M/L for amendments (BLLĐ, BLHS, Cư trú, Giáo dục, Trọng tài) are not confirmed on vbpl.vn.
- Dates for NĐ 283/2026, NĐ 259/2026 and NĐ 28/2026 come from secondary sites; confirm on Công báo before using them in a gold answer.
- A 'last day in force' of a document replaced on date D is D-1 by convention; for NĐ 238/2025 the effective date is the signing date 2025-09-03 per manifest.
