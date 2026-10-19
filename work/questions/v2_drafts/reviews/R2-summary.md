# R2 review summary (version_trap.json 20, compare_exception.json 20, + 7 known error items)

Date basis: 2026-10-17. Details per item: `R2-review.json`.

## Counts (40 draft items)
- pass 16, fix 22, drop 2.
- version_trap: pass 3 (ver-010, 017, 018), fix 16, drop 1 (ver-001).
- compare_exception: pass 13, fix 6 (cmp-002, 005, 006, 009, exc-005, exc-006), drop 1 (exc-009).
- 11 fixes are page-only (ver-002, 004, 005, 006, 008, 009, 012, 014, 016, 019, 020); 5 more combine pages with other changes (ver-003, 007, 011, 015, plus ver-013 which has no page issue).

## Findings
1. Pages (criterion 1). All version_trap items store the quote page in start/end_page; article_index gives the article span (compare_exception.json and civil lib.py use the index span). 16 of the 20 version items differ (only ver-010, 013, 017, 018 match), e.g. BLLD 2019 Dieu 25: 11-11 vs index 11-12. Quotes themselves are all verbatim in the cited fulltext (checked with a script, whitespace-normalised). compare_exception pages all equal the index.
2. Version logic is sound in all 20 version items: gold is drawn from the instrument in force on question_date, distractors are the wrong version, and the inverted manifest roles (core_24, core_73, core_58 vs dist_116/120/129) are handled correctly. No version item needs its gold re-pointed. Residual risks: ver-011 (VBHN 26/2013 predates Luat 35/2018 and 61/2020, Dieu 37 unverified), ver-016 (Luat VC 2010 Dieu 53.1 vs Luat 52/2019, unverified).
3. ALQAC leakage. ver-001 is a near-paraphrase of alqac_1178 (thu viec toi da 180 ngay, nguoi quan ly doanh nghiep): drop. exc-009 re-asks alqac_0153/0069 (Toa an tu choi thu ly khi co thoa thuan trong tai): drop. ver-003 partly restates alqac_0140 (khong cap moi So ho khau): trim. Lower risk: ver-014 (template of alqac_0246), ver-015, ver-016 (same 24-thang fact as alqac_0172).
4. Exception logic. exc-009: rule and exception are in the same sentence of Dieu 6, so it is not exception_other_article. exc-005: the clause label of Luat VC Dieu 22 should be 1.b.
5. Currency (criterion 4). Compare/exception items naming replaced or amended instruments without a question_date: cmp-002 (ND 168/2017 Dieu 14 amended by 94/2021), cmp-005 (Luat PCMT 2021 replaced), cmp-006 (Luat GD 2019 amended by 123/2025), cmp-009 and exc-005 (ND 115/2020 and Luat VC 2010 replaced from 2026-07-01). Minimal fix proposed for each = add `question_date` inside the validity window of the cited texts (no policy decision made). Low-risk currency tags (not fixed): cmp-001/003/007/008, exc-004/010 (BLLD 2019, Luat Cu tru 2020, BLHS VBHN 2017 are partly amended after the corpus text).
6. Other: ver-007 and ver-015 and ver-013 cite facts that are not in the quoted evidence (468.1 limit 20%, 44.2, Dieu 426 para 2): add quotes. exc-006 wording ambiguous.

## The 7 known error items (exact corrections)

Rule: set `start_page`/`end_page` to the article_index span (same convention as scripts/civil/lib.py and assemble_civil.py). Build source is `questions/civil/new_unanswerable_compare.reviewed.json` (assemble_civil.py reads it); then regenerate or patch the copies. civil_test.json is frozen: change page metadata only.

| id | evidence item | now | correct (article_index) |
|---|---|---|---|
| civ-cmp-001 | Dieu 623 | 154-154 | 154-155 |
| civ-cmp-003 | Dieu 51 | 15-15 | 15-16 |
| civ-cmp-003 | Dieu 56 | 16-16 | 16-17 |
| civ-cmp-005 | Dieu 12 | 6-6 | 6-7 (Dieu 11 stays 6-6) |
| civ-cmp-008 | Dieu 328 | 86-86 | 85-86 (Dieu 329 stays 86-86) |
| civ-cmp-010 | Dieu 651, 652 | 162-162 | already 162-162: NO defect found (quotes verbatim on p.162); report as not reproducible |
| civ-cmp-012 | Dieu 82 | 24-24 | 24-25 (Dieu 81 stays 24-24) |
| v2-cmp-005 | (not a page defect) | no `question_date`; names Luat PCMT 2021, replaced 2026-07-01 | add `question_date` = "2025-03-01" (same window as v2-ver-009). The text contains no "hien nay". |

Same page defect found in three more civil items not in the brief: civ-cmp-006 (Dieu 33 -> 10-11, Dieu 40 -> 12-13), civ-cmp-009 (Dieu 629 -> 155-156), civ-cmp-015 (Dieu 468 -> 118-119).

Files where each id appears (all under F:\RAG\work\questions\civil\ unless noted):
- civ-cmp-001: new_unanswerable_compare.reviewed.json, new_unanswerable_compare.json, civil_test.json, review_v1.json (no evidence), v2_drafts\paraphrase.json (v2-para-023), reports\civil_review.xlsx (sheet2).
- civ-cmp-003: reviewed.json, new_unanswerable_compare.json, civil_dev.json, review_v1.json, paraphrase.json (v2-para-025), civil_review.xlsx.
- civ-cmp-005: reviewed.json, new_unanswerable_compare.json, civil_test.json, review_v1.json, paraphrase.json (v2-para-027), civil_review.xlsx.
- civ-cmp-008: reviewed.json, new_unanswerable_compare.json (older question wording), civil_dev.json, review_v1.json, paraphrase.json (v2-para-029), civil_review.xlsx.
- civ-cmp-010: reviewed.json, new_unanswerable_compare.json, civil_test.json, review_v1.json, paraphrase.json (v2-para-030), civil_review.xlsx.
- civ-cmp-012: reviewed.json, new_unanswerable_compare.json, civil_test.json, review_v1.json, paraphrase.json (v2-para-031), civil_review.xlsx.
- (extra) civ-cmp-006: reviewed, old json, civil_dev, civil_smoke; civ-cmp-009: reviewed, old json, civil_dev; civ-cmp-015: reviewed, old json, civil_dev, paraphrase.json (v2-para-032).
- v2-cmp-005: only v2_drafts\compare_exception.json (no paraphrase of it exists).
- Generator scripts mentioning the ids (not data): scripts\civil\r_apply.py, scripts\civil\build_review_single.py.
