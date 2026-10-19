# R1 review summary (partial.json 30 + unanswerable.json 40)

Date basis 2026-10-17. Details per item: `R1-review.json`. Method: script check of every evidence quote (NFC + whitespace-normalised) against `fulltext_cache` and article_index spans; clause numbers checked against the article text; every claimed gap re-searched accent-insensitively with synonyms over all 47 fulltexts (including the OCR text of ND 131/2022); false-premise article counts read from article_index; ALQAC question overlap scanned (max token Jaccard 0.38, no copy/paraphrase).

## Counts
- pass 43, fix 27, drop 0.
- partial: pass 3 (par-001, 003, 025), fix 27.
- unanswerable: pass 40 (all). No answerable content was found for any of the 40 claimed-absent items.

## Main failure patterns
1. Page convention (24 of 27 fixes): every evidence row stores the page where the quote sits, not the article_index span (e.g. BLLĐ Đ25 11-12 vs stored 12-12). All quotes themselves are verbatim; clauses are correct. Mechanical fix: set start/end_page from article_index (patch lists exact rows). Top-level `evidence` duplicates the parts' evidence, so both must be changed.
2. Currency (not yet decided by policy): replaced-law gold in par-008, 009 (ANM 2018 -> 116/2025), par-010 (PCMT 73/2021 -> 120/2025), par-018, 019 (Luật VC 2010 -> 129/2025). Proposed question_date 2026-03-01 for all. par-010 is a hard content error today (successor Đ32: register with Công an cấp xã, no fixed 06-12 month text). par-009: successor Đ16.2 partly answers the "age to open account" gap, so the gap is clean only under the old law. Watch-list (law amended, not replaced): BLHS VBHN-2017 items par-011, 022, 023, 024 (propose 2025-03-01), Luật Cư trú par-005/006/007, Luật GD par-014/015 (123/2025, Luật Nhà giáo), ND 168/2017 Đ14 amended by 94/2021 (par-017, possible stale 100 triệu).
3. Answer asserts content with no evidence row (par-013 Đ41, 016 Đ58, 020 Đ34, 021 Đ20.1.c/2, 022 Đ12.2 list, 026 Đ116, 029 Đ119.2, 030 Đ468 "20%/năm").
4. Gold incomplete: par-028 ("viết tay" -> Đ633 missing). Question quality: par-022 (15-year-old thief is not criminally liable under Đ173.1 yet answer implies it; change to 17).
5. Key_facts are paraphrases, not substrings of the quotes (29 cases, e.g. par-007, 023, 029, 030). Fine for an LLM judge, would fail a string-match scorer.
6. Gap wording is correct everywhere ("không tìm thấy trong các văn bản đã tra cứu"); no "luật không quy định" in any answer field (only in notes).

## Least sure about
- un-021 (waiting period after divorce): Luật HNGĐ Đ8 lists the marriage conditions exhaustively, so "no waiting period" is inferable; kept as pass, confidence low.
- Six PDFs are image-only with no text and no article_index (ND 53/2022, ND 105/2021, TT 75/2022, NQ 326/2016, dist_28, dist_74). Absence claims touching ANM/PCMT guidance (un-005, 006, 007, par-008/009/010) cannot be proven inside them; I judged them unlikely to hold the missing figures (confidence medium).
- un-003 notes are inaccurate (BLLĐ Đ167 "nhận công việc về làm tại nhà" exists) but the label is right.
- par-017 / par-014 / par-015 currency_watch rests on manifest notes about amendments (94/2021, 123/2025) that are not in the corpus and were not verified.
- par-019 quote shows as "not found" in a naive string match only because the PDF text layer stores decomposed Unicode ("đến"); semantically verbatim (normalise to NFC in the checker).
- par-021: the gap is correct but slightly less clean, since Luật TTTM defines "phán quyết của trọng tài nước ngoài" (Đ3.12).
