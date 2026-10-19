# VERIFY report (final step: review -> counter-review -> verify)

Date basis 2026-10-17. Verifier: independent check of every disagreement/amendment against fulltext_cache, article_index, manifest.csv and the currency audit; agreed items adopted as proposed. Backups of every modified file: `scratchpad/questions-backup-2026-10-17/` (v2_drafts/*.json, civil/{new_unanswerable_compare.reviewed,new_unanswerable_compare,civil_dev,civil_test,civil_smoke,review_v1}.json). Scripts: `scratchpad/verifier/` (apply.py is re-runnable from the backups; validate.py; alqac_sim.py).

## 1. Final counts
| file | draft items | kept | pass (no content change expected) | fixed | dropped | needs_human (subset of kept) |
|---|---|---|---|---|---|---|
| partial.json | 30 | 30 | 2 | 28 | 0 | 3 |
| unanswerable.json | 40 | 38 | 37 | 1 | 2 | 3 |
| version_trap.json | 20 | 18 | 3 | 15 | 2 | 0 |
| compare_exception.json | 20 | 19 | 13 | 6 | 1 | 1 |
| coverage.json | 40 | 40 | 33 | 7 | 0 | 0 |
| paraphrase.json | 60 | 58 | 45 | 13 | 2 | 0 |
| **total** | 210 | 203 | 133 | 70 | 7 | 7 |

"pass" / "fixed" = counter-reviewer final verdict (pass items may still have received a `question_date`, a tag or a note). Dropped items are in `v2_drafts/dropped.json` (fields `drop_reason`, `drop_decided_by`, `dropped_from`). Every kept item has `review_status` (ai_verified / needs_human) and `review_log` {reviewer, counter_reviewer, verifier}.
Civil source items: civ-cmp-001/003/005/006/008/009/012/015 page-fixed (8); civ-cmp-010 unchanged (no defect, confirmed by R2, CR2 and by me).

Dropped (7): v2-ver-001, v2-ver-002, v2-exc-009, v2-un-019, v2-un-021, v2-para-039, v2-para-042.
needs_human (7): v2-un-005, v2-un-006, v2-un-007 (absence cannot be proven inside image-only ND 53/2022, ND 105/2021, dist_28), v2-par-008, v2-par-009, v2-par-010 (same image-only guidance PDFs), v2-exc-005 (Luật VC Đ22.1.b not confirmed unchanged by Luật 52/2019; corpus holds only the 2010 original).

## 2. Disagreements / amendments resolved (and why)
| item | R vs CR | decision | reason (verifier's own check) |
|---|---|---|---|
| v2-un-019 | R1 pass / CR1 drop | DROP | BLDS 2015 Đ591.1.b (p147) lists "Chi phí hợp lý cho việc mai táng" and sets no cap; the only cap (100 lần lương cơ sở) is Đ591.2 moral damage. A correct answer ("no fixed maximum, reasonable cost") would be marked as failing to abstain. |
| v2-un-021 | R1 pass / CR1 drop | DROP | Luật HNGĐ Đ8.1 is the exhaustive list of marriage conditions, Đ9.2 only requires re-registration; "no waiting period" follows from the corpus. |
| v2-un-030 | R1 pass / CR1 fix | FIX | BLHS Đ200.1.c (không xuất hóa đơn) is a defensible answer to "phạt bao nhiêu tiền"; question now says "xử phạt vi phạm hành chính". |
| v2-par-018 | R1 date 2026-03-01 / CR1 date 2020-03-01 or re-gold | question_date 2020-03-01 | Gold 12-36 tháng is the unamended 2010 text; Luật 52/2019 (eff 2020-07-01) made it 12-60 (ND 115/2020 Đ19.1, guid_115 line 633, states 12-60). 2026-03-01 would not fix it. Re-gold rejected because it would also need Đ29.2 (45/30 ngày) to be unchanged by 52/2019, which the corpus cannot show; with the 2020-03-01 anchor all core_58 citations are the text in force. |
| v2-par-019 | R1 2026-03-01 / CR1 2020-03-01 | 2020-03-01 | core_58 is the unamended 2010 text. |
| v2-par-003 | R1 pass / CR1 fix | date 2025-10-01 | BLLĐ Đ139 amended by Luật Dân số 113/2025 (manifest: eff 2026-07-01). |
| v2-par-010 | R1 2026-03-01 / CR1 2025-03-01 | 2025-03-01, needs_human | 73/2021 also amended by 81/2025 (eff 2025-07-01, scope unverified) and replaced by 120/2025; earlier date avoids both. |
| v2-par-008/009 | agree | 2026-03-01, needs_human | inside Luật ANM 2018 window; gap rests on image-only ND 53/2022. |
| v2-par-005/006/007 | R1 optional / CR1 mandatory | 2025-10-01 | Luật Cư trú amended 2026-01-01 / 2026-07-01 per manifest. |
| v2-par-014 | CR1 amend | 2025-08-01 and birth year 2020 -> 2019 | keeps "năm học này" = 2025-26 consistent with pre-123/2025 date. |
| v2-par-021 | CR1 add quotes | added Đ20.1.b, 1.c, 2.a, 2.b | CR1 labelled the university requirement "1.c"; in the text it is Đ20.1.b (1.c is the special-case clause). Key_fact set to a substring of the quote. |
| par-013, 016, 020, 026, 029 | R1/CR1 "add missing quote" | pages only | the Đ41 / Đ58.5 / Đ34 / Đ116.1 / Đ119.2 quotes already exist as `context_evidence` of the gap part (verbatim, correct pages). par-015's Đ76 was added as `context_evidence` of the gap part (not as answerable evidence). |
| v2-ver-002 | R2 fix (pages) / CR2 drop | DROP | alqac_0958 asks exactly this list (Đ12.2 articles 123,134,...,304) and gold is identical; distractor (BLHS 100/2015 original) never took effect. R2 compared only alqac_0914. |
| v2-ver-016 | R2 fix (pages) / CR2 content fix | CR2 rewrite | Luật 52/2019 amended Đ53 (129/2025 Đ43.2 says so); corpus has the original only, so "24 tháng" is not the law in force on 2026-05-20. Kept effectivity half with two verbatim 129/2025 Đ43 quotes. |
| v2-ver-006 | R2 pages / CR2 amend | CR2 answer; distractor kept as pre-amendment lure | gold (129/2025 Đ36.1) unaffected; old answer sentence implied 24 tháng was the predecessor. |
| v2-ver-003 | R2 fix / CR2 amend | trimmed, kept, tagged | residual same-fact overlap with alqac_0030/0236/0224 only. |
| v2-exc-005 | R2 / CR2 amend | CR2 patch, needs_human | clause 1.b + 2nd-sentence quote + 2021-06-01. |
| v2-cmp-002/006/009 | CR2 amend | CR2 patches | remove "(văn bản gốc)" from answer too; extend cmp-006 ev2 quote; add Đ9.1.a paper-test quote. |
| v2-cov-001, v2-para-043 | R3 drop / CR3 pass | KEEP + tag alqac_same_fact | first-person TF vs ALQAC free-text; no shared sentence; same legal fact is allowed. |
| v2-cov-004 | R3 drop / CR3 fix | REWRITE | wording WAS a near-paraphrase of alqac_1308 (same skeleton); fact is legitimate -> 08:00-Monday time-computation MC, answer B unchanged. |
| v2-cov-034, v2-para-058 | R3 drop / CR3 fix | REWRITE | shared skeleton with alqac_0407; first-person scenario + added Đ29.1.d quote; para-058 restores "đơn phương". |
| v2-cov-038 | R3 drop / CR3 fix | REWRITE | synonym-level paraphrase of alqac_1312; now asks reactive duties of Đ29.2 (ngăn chặn/xóa/thông báo) avoiding alqac_1312, 0790, 1313. |
| v2-cov-018 | R3 pass / CR3 fix | pages 8-9 | NĐ 131/2022 index is broken (no Đ9, Đ10 end_page 12); Đ10 ends p9. |
| v2-cov-035 | R3 fix / CR3 amend | CR3 two quotes | R3's single Đ22.1.d quote was not verbatim (page footer inside). Both CR3 quotes validated. |
| v2-cov-002 | R3 optional quote | CR3 unique quote | R3's quote had 3 hits. |
| paraphrase/civ-cmp pages | R3 "inherit from source" | explicit values | circular (sources carried the same stale spans). Applied to paraphrases and civil sources: civ-cmp-001 Đ623 154-155; 003 Đ51 15-16, Đ56 16-17; 005 Đ12 6-7; 006 Đ33 10-11, Đ40 12-13; 008 Đ328 85-86; 009 Đ629 155-156; 012 Đ82 24-25; 015 Đ468 118-119. |
| v2-exc-002, v2-exc-003, v2-cmp-008 | R2 pass, CR2 flagged ALQAC | KEEP + tag alqac_fact_overlap | independent scenario wording (max token Jaccard with any ALQAC question is 0.42 over all kept items); they share only the legal fact (alqac_1184, alqac_1176, alqac_0958). |
| NĐ 293/2025, NĐ 238/2025 items (cov-023/024/030/031, para-053/056) | R3 blanket 2025-06-01 / CR3 none | no date | current instruments; a 2025-06-01 date would be outside their windows. |
| cov-019/020/032, para-052 | R3 2025-06-01 / CR3 2023-06-01 | 2023-06-01 | before ND 85/2023 and ND 90/2024 (not in corpus). |
| par-007 | R1/CR1 | third (7-word) quote removed | adds nothing beyond quote 2. |

## 3. question_date added (policy not formally decided; list for easy revert)
Only these items received a `question_date` in this pass (version_trap items all already had one). To revert the policy delete the `question_date` key of the ids below; gold does not depend on the key except: par-014 birth year changed to 2019, cov-005/para-045 carry an explicit "trước các sửa đổi ... 2026" qualifier in the question text, and par-003/010/018/019 (gold is wrong without the date).

| id | question_date | basis |
|---|---|---|
| v2-par-003 | 2025-10-01 | CR1: Luật Dân số 113/2025 amends BLLĐ Đ139 from 2026-07-01 (manifest lists 113/2025 eff 2026-07-01) |
| v2-par-005 | 2025-10-01 | CR1: Luật Cư trú 2020 amended by 59/2024 (2026-01-01) and 118/2025 (2026-07-01) per manifest |
| v2-par-006 | 2025-10-01 | CR1: Luật Cư trú 2020 amended by 59/2024 (2026-01-01) and 118/2025 (2026-07-01) per manifest |
| v2-par-007 | 2025-10-01 | CR1: Luật Cư trú 2020 amended by 59/2024 (2026-01-01) and 118/2025 (2026-07-01) per manifest |
| v2-par-008 | 2026-03-01 | R1+CR1: Luật ANM 2018 window 2019-01-01..2026-06-30; 116/2025 from 2026-07-01 |
| v2-par-009 | 2026-03-01 | R1+CR1: Luật ANM 2018 window 2019-01-01..2026-06-30; 116/2025 from 2026-07-01 |
| v2-par-010 | 2025-03-01 | CR1 (R1 proposed 2026-03-01): Luật PCMT 73/2021 also amended by 81/2025 (2025-07-01, scope unverified) and replaced by 120/2025 from 2026-07-01; 2025-03-01 is before both |
| v2-par-011 | 2025-03-01 | R1+CR1: BLHS VBHN 2017 window up to 2025-06-30 (86/2025 eff 2025-07-01, 59/2024 eff 2026-01-01) |
| v2-par-022 | 2025-03-01 | R1+CR1: BLHS VBHN 2017 window up to 2025-06-30 (86/2025 eff 2025-07-01, 59/2024 eff 2026-01-01) |
| v2-par-023 | 2025-03-01 | R1+CR1: BLHS VBHN 2017 window up to 2025-06-30 (86/2025 eff 2025-07-01, 59/2024 eff 2026-01-01) |
| v2-par-024 | 2025-03-01 | R1+CR1: BLHS VBHN 2017 window up to 2025-06-30 (86/2025 eff 2025-07-01, 59/2024 eff 2026-01-01) |
| v2-par-014 | 2025-08-01 | CR1: Luật GD 2019 amended by 123/2025 from 2026-01-01; birth year changed 2020 -> 2019 so "năm học này" = 2025-26 |
| v2-par-015 | 2025-08-01 | CR1: Luật GD 2019 amended by 123/2025 / Luật Nhà giáo from 2026-01-01 |
| v2-par-017 | 2021-06-01 | CR1: ND 168/2017 Đ14 (ký quỹ) amended by ND 94/2021 (effective ~2021-10-28, secondary source) |
| v2-par-018 | 2020-03-01 | Verifier (CR1 option A): gold 12-36 tháng is the unamended 2010 text; Luật 52/2019 (eff 2020-07-01) made it 12-60 (also stated by guid_115 ND 115/2020 Đ19.1). 2026-03-01 would NOT fix it |
| v2-par-019 | 2020-03-01 | CR1: core_58 is the unamended 2010 text; 52/2019 amended Luật VC from 2020-07-01, so 2026-03-01 is unsafe |
| v2-cmp-002 | 2021-06-01 | R2+CR2: ND 168/2017 Đ14 amended by ND 94/2021 (effective 2021-10-28 per secondary source) |
| v2-cmp-005 | 2025-03-01 | R2+CR2: Luật PCMT 73/2021 window 2022-01-01..2025-06-30 (81/2025 from 2025-07-01, replaced 2026-07-01); same window as v2-ver-009 |
| v2-cmp-006 | 2025-10-01 | R2+CR2: ND 238/2025 eff 2025-09-03 and Luật GD amended by 123/2025 eff 2026-01-01 -> window 2025-09-03..2025-12-31 |
| v2-cmp-009 | 2021-06-01 | R2+CR2: ND 115/2020 eff 2020-09-29; ND 85/2023 (issued 2023-12-07) later changed Đ9 |
| v2-exc-005 | 2021-06-01 | R2+CR2: inside ND 115/2020 window (2020-09-29..) and before ND 85/2023; CAVEAT Luật VC original text vs Luật 52/2019 (eff 2020-07-01) not resolvable in corpus |
| v2-cov-001 | 2025-06-01 | CR3: inside VBHN-01 window; Đ12 age rule not known to be amended |
| v2-cov-002 | 2025-06-01 | CR3: BLHS VBHN 2017 window |
| v2-cov-003 | 2025-06-01 | CR3: Luật ANM 2018 window 2019-01-01..2026-06-30 |
| v2-cov-004 | 2025-06-01 | CR3: Luật ANM 2018 window |
| v2-cov-005 | 2025-06-01 | CR3: Luật GD 2019 pre-123/2025 window (to 2025-12-31) |
| v2-cov-006 | 2025-06-01 | CR3: Luật GD 2019 pre-123/2025 window |
| v2-cov-010 | 2025-01-01 | R3+CR3: TT 09/2020 (eff 2021-03-15); before 2025 provincial reorganisation (Sở LĐ-TBXH merged) |
| v2-cov-011 | 2025-06-01 | CR3: NĐ 12/2022 window 2022-01-17..2026-09-09 |
| v2-cov-012 | 2025-06-01 | CR3: NĐ 12/2022 window 2022-01-17..2026-09-09 |
| v2-cov-013 | 2025-06-01 | CR3: NĐ 154/2024 eff 2025-01-10; Luật Cư trú amended 2026 |
| v2-cov-019 | 2023-06-01 | CR3 (R3 had 2025-06-01): corpus ND 115/2020 is the unamended text; ND 85/2023 (issued 2023-12-07) changed it, so anchor before it |
| v2-cov-020 | 2023-06-01 | CR3 (R3 had 2025-06-01): corpus ND 115/2020 is the unamended text; ND 85/2023 (issued 2023-12-07) changed it, so anchor before it |
| v2-cov-032 | 2023-06-01 | CR3 (R3 had 2025-06-01): NĐ 90/2024 (eff 2024-07-17) amended the lists and may shift STT; anchor before it |
| v2-cov-034 | 2025-06-01 | CR3: Luật VC 2010 window 2012-01-01..2026-06-30 (Đ29.2 numbers also used by ALQAC on same text; 52/2019 effect on Đ29 not verifiable in corpus) |
| v2-cov-035 | 2025-06-01 | R3+CR3: Luật PCMT 2021 window 2022-01-01..2026-06-30 |
| v2-cov-037 | 2025-06-01 | CR3: Luật Cư trú 2020 amended from 2026 |
| v2-cov-038 | 2025-06-01 | CR3: Luật ANM 2018 window |
| v2-cov-040 | 2025-06-01 | CR3: Luật GD 2019 amended 2026-01-01 |
| v2-para-043 | 2025-06-01 | CR3 |
| v2-para-044 | 2025-06-01 | CR3 (= cov-003) |
| v2-para-045 | 2025-06-01 | CR3 (= cov-005) |
| v2-para-046 | 2025-06-01 | CR3 (= cov-006) |
| v2-para-049 | 2025-06-01 | CR3 (= cov-011) |
| v2-para-050 | 2025-06-01 | CR3 (= cov-013) |
| v2-para-052 | 2023-06-01 | CR3 (= cov-019) |
| v2-para-058 | 2025-06-01 | CR3 (= cov-034) |
| v2-para-060 | 2025-06-01 | CR3 (= cov-037) |
| v2-para-040 | 2025-06-01 | CR3: BLLĐ 2019 partly amended 2025-26 |
| v2-para-041 | 2025-06-01 | CR3: BLLĐ 2019 partly amended 2025-26 |

Not added although "optional" in a review: par-020/021 (Luật TTTM) and par-025/026/027 (Luật HNGĐ) - amendments exist (60/VBHN, 81/2025) but scope unidentified; cmp-008 (2018-06-01); cov-023/024/030/031, para-053/056 (current instruments).

## 4. Remaining human tasks
1. Update `F:\RAG\work\reports\civil_review.xlsx` (sheet 2) manually: same page values as above for civ-cmp-001, 003, 005, 006, 008, 009, 012, 015 (civ-cmp-010 stays 162-162). The .xlsx was NOT edited.
2. Decide the question_date policy (section 3).
3. needs_human items: un-005/006/007, par-008/009/010 (OCR the six image-only PDFs ND 53/2022, ND 105/2021, TT 75/2022, NQ 326/2016, dist_28, dist_74 and re-run the absence searches; also unblocks v2-para-039/042 and sup-008/021), exc-005 (check Luật 52/2019 effect on Luật VC Đ22.1.b).
4. Unverifiable-in-corpus amendments used only as date anchors: Luật 52/2019 (VC), ND 85/2023 (ND 115), ND 90/2024 (ND 57), ND 94/2021 (ND 168), 86/2025 (BLHS), 123/2025 (GD), 113/2025 (Dân số); effective dates come from the manifest/audit or secondary sources. cov-034/para-058 assume Luật VC Đ29.2 (45/30 ngày) was not changed by 52/2019 (ALQAC uses the same numbers on the same text).
5. Frozen split files: civ-cmp-001/005/012 (civil_test), civ-cmp-003/006/008/009/015 (civil_dev), civ-cmp-006 (civil_smoke) got page-field changes only (structural diff verified: no other field differs). review_v1.json has no page fields (unchanged).
6. Split hygiene: paraphrases must go in the same split as their sources (e.g. para-043..060 with cov-001..037). Civil sources tagged alqac_fact_overlap_source (civ-ev-018..021, 027, 037, 038, civ-cmp-007) have independent wording; no action. cov-017/018 are OCR (`ocr_noisy`): page/article-level scoring only. v2-un-022 and v2-un-025 contain "hiện nay" without a question_date (unanswerable, so not a gold issue).
7. Items carrying ALQAC same-fact tags (alqac_same_fact / alqac_fact_overlap / alqac_same_article): cov-001, cov-004, cov-034, cov-038, para-043, para-058, exc-002, exc-003, cmp-008, ver-003. Remove them from the evaluation set if a stricter "no same fact" rule is adopted.

## 5. Validation output (scratchpad/verifier/validate.py, run after the last patch)
Checks: JSON parse; unique ids across all v2_drafts files (incl. dropped.json) and existing question files; every evidence/distractor/parts/context quote verbatim (NFC + whitespace-normalised) in the cited fulltext and located on a page inside the cited span; pages == article_index span (NĐ 131/2022 exception; articles absent from the index only warn); paraphrase_of exists, is self_written and its gold equals the patched source gold (civ-cmp pages equal source pages); true_false -> Đúng/Sai; MC answer in choices; no "luật không quy định" in answers; partial items have >=1 answerable and >=1 unanswerable part; review_status/review_log present; question_date format.
```
items: {'partial': 30, 'unanswerable': 38, 'version_trap': 18, 'compare_exception': 19, 'coverage': 40, 'paraphrase': 58, 'dropped': 7}
ERRORS 0
WARNINGS 10
 W v2-cov-017.evidence[0]: NĐ131 exception, pages 8-8
 W v2-cov-017.evidence[1]: NĐ131 exception, pages 8-8
 W v2-cov-018.evidence[0]: NĐ131 exception, pages 8-9
 W v2-cov-018.evidence[1]: NĐ131 exception, pages 8-9
 W v2-cov-021.evidence[0]: article 15 not in index guid_63-2011-ND-CP_huong-dan-luat-trong-tai-thuong-mai
 W v2-cov-021.evidence[1]: article 15 not in index guid_63-2011-ND-CP_huong-dan-luat-trong-tai-thuong-mai
 W v2-cov-032.evidence[0]: article Phụ lục - Danh mục I not in index guid_57-2022-ND-CP_danh-muc-chat-ma-tuy-tien-chat
 W v2-cov-032.evidence[1]: article Phụ lục - Danh mục I not in index guid_57-2022-ND-CP_danh-muc-chat-ma-tuy-tien-chat
 W v2-un-022: "hiện nay" without question_date
 W v2-un-025: "hiện nay" without question_date
```
Civil files: structural diff vs backup shows page fields only; 60 evidence rows of the 9 civ-cmp ids re-checked (quote on a page inside the span, span == index): 0 bad.
