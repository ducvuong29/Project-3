# R3 review summary (coverage.json 40, paraphrase.json 60)

Review date 2026-10-17. Machine checks: every evidence quote searched in `data/fulltext_cache` (page markers) and every page span compared with `data/article_index`; items read one by one against the cited article text. Details per item in `R3-review.json`.

## Counts

| set | pass | fix | drop |
|---|---|---|---|
| coverage (40) | 33 | 3 (cov-005, 010, 035) | 4 (cov-001, 004, 034, 038) |
| paraphrase (60) | 45 | 11 | 4 (para-039, 042, 043, 058) |

## Top issues

1. ALQAC fact overlap in coverage (rule: never copy/paraphrase ALQAC). Dropped: cov-034 (= alqac_0407, Luật Viên chức Đ29.2 notice 45 days), cov-038 (= alqac_1312, ANM Đ29.2 children), cov-004 (= alqac_1308, ANM Đ26.2.b 24 giờ), cov-001 (alqac_0914/0958, BLHS Đ12; borderline 0.55). Paraphrases para-043 and para-058 inherit. Partial overlap kept with tags: cov-036/059 (alqac_0033/0203), cov-037/060 (alqac_0173). Several self-written civ-ev sources are near-identical to ALQAC facts (civ-ev-038 ~ alqac_0439, civ-ev-027 ~ alqac_0031, civ-cmp-007 ~ alqac_0319, civ-ev-019/020/021/018, civ-ev-037 ~ alqac_0401): tagged `alqac_fact_overlap_source` for the orchestrator.
2. Paraphrase evidence incomplete/unverifiable: para-039 and para-042 inherit on_hold sources sup-008 / sup-021 (file, pages, quote all null; NĐ 74/2024 and TT 75/2022 have no text layer) -> drop/hold. para-040 and para-041 have null file/pages/quote although pdf_set.json has pages; verified quotes supplied in patches.
3. Known wrong pages: para-023, 025, 027, 029, 031, 032 (end_page one short vs article_index); marked fix, "inherit corrected pages from source", exact values in patches.
4. Meaning drift in paraphrases: para-026 ('con đã lớn' for 'thành niên'), para-029 ('tiền ký cược' for 'tài sản ký cược'), para-054 ('cách nhau' for 'khác nhau'), para-058 (dropped 'đơn phương'); minor narrowing in para-024 (optional).
5. Currency (all use question_date 2025-06-01 in the proposal): Luật ANM 2018 (cov-003/004/038, para-044; replaced 2026-07-01), Luật Viên chức 2010 (cov-034, para-058), Luật PCMT 2021 (cov-035), NĐ 12/2022 (cov-011/012, para-049; replaced 2026-09-10), NĐ 115/2020 (cov-019/020, para-052; replaced 2026-07-01), NĐ 57/2022 (cov-032; replaced 2026-01-19), NĐ 74/2024 (para-039). Low-risk: Luật GD 2019 amended 2026-01-01 (cov-005/006/040, para-045/046), BLHS VBHN, Luật Cư trú, BLLĐ. No item uses "hiện nay"; all name the instrument, but present-tense phrasing needs a date field.
6. Other fixes: cov-005 ambiguity (phổ cập THCS vs bắt buộc); cov-010 answer includes the doanh nghiệp branch (Đ5.1) with no quote; cov-035 answer lists 4th group (Đ22.1.d) without a quote. NĐ 131/2022 items cov-017/018 pass but are `ocr_noisy` (usable for page/article-level scoring only).
7. Near-duplicates: cov-032 (Heroin) is the same template as sup-007 (Cần sa, NĐ 57/2022). Paraphrases and their sources co-exist in v2 (e.g. para-043..060 vs cov-001..037): they must be put in the same split to avoid leakage.
8. Quote hygiene: cov-002 second quote is boilerplate (33 occurrences in the file); located correctly in Đ173.1 but weak.
