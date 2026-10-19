# CR3 counter-review of R3 (coverage.json 40, paraphrase.json 60)

Date 2026-10-17. Output: `CR3-counter.json` (100 R3 ids + NEW-001..004). Method: every evidence quote re-searched in `data/fulltext_cache` with page markers and spans compared to `article_index` plus a heading scan; every coverage pass and all paraphrase pass items re-read against the article text (33/33 coverage passes, 45/45 paraphrase passes read side by side with their sources); image-only PDFs (NĐ 74/2024, TT 75/2022, NĐ 131/2022 pp8-9) rendered and read by eye.

## Counts (100 R3 items)

| CR position | n | final verdict |
|---|---|---|
| agree | 77 | R3 passes, R3 fixes and the 2 drops (para-039, 042) confirmed |
| amend (same direction, patch changed) | 17 | |
| disagree | 6 | cov-001, cov-004, cov-034, cov-038, para-043, para-058 |

Final: pass 78, fix 20, drop 2. R3 had pass 78, fix 14, drop 8; net change: 6 drops reversed (2 to pass, 4 to fix), 2 passes upgraded to fix (cov-018 span error, para-024 scope narrowing).

## Key disagreements

1. ALQAC drops (rule: no copying/paraphrasing ALQAC questions; same legal fact is allowed).
   - cov-001 and para-043: independent first-person true/false wording versus alqac_0914/0958 free-text; keep as pass with tag `alqac_same_fact`.
   - cov-004: the wording IS a near-paraphrase of alqac_1308 (same skeleton "ngăn chặn chia sẻ, xóa ... bao lâu"), but the fact is legitimate: fix with a new 08:00-Monday time-computation scenario and new MC choices (answer B unchanged).
   - cov-038: synonym-level paraphrase of alqac_1312; fix by switching to a platform-incident scenario on the reactive duties of Đ29.2 (not "kiểm soát nội dung"), avoiding Đ29.1/29.4 which alqac_0790/1313 cover.
   - cov-034 and para-058: same fact as alqac_0407, different form (free text, specific ground, contract type); reword first-person, add the missing Đ29.1.d quote (verified p12). para-058 also restores the dropped "đơn phương" (meaning drift is fixable, not a drop).
2. para-039 / para-042: agree drop (hold). Both PDFs are image-only, no OCR tool; I read the page images (23.800 d/giờ vùng I is correct, p2) but there is no machine-checkable text-layer evidence.

## Errors in R3's patches / missed defects

- cov-035: R3's new Đ22.1.d quote is not verbatim (page-break footer sits inside it; 0 hits). Replaced by two quotes, 1 hit each (p10, p11).
- cov-002: R3's "unique" optional quote has 3 hits (pp92-94); a unique 38-word alternative is given.
- cov-018: evidence span 8-12 copied from a broken index; Đ10 really ends on p9 (NĐ 131/2022 index lacks Đ9, shows Đ10 end 12). Fix to 8-9. Same index defect noted as NEW-002.
- para-023/025/027/029/031/032: R3's "inherit corrected pages from source" is circular; the six civ-cmp sources carry the same stale spans (NEW-001, exact values given for sources and paraphrases).
- cov-005/para-045: R3's patch was two alternatives with a malformed question; exact wording given (article + "trước các sửa đổi có hiệu lực từ năm 2026" + date).
- cov-010: lighter fix than adding evidence: trim the DN branch from the answer.
- para-024: upgraded from optional to light fix ("đủ điều kiện kết hôn", "không bị mất năng lực hành vi").

## Question_date check (R3's blanket 2025-06-01 is wrong for some items)

| instrument | window | date to use |
|---|---|---|
| Luật ANM 2018 (cov-003/004/038, para-044) | 2019-01-01..2026-06-30 | 2025-06-01 ok |
| Luật Viên chức 2010 (cov-034, para-058) | 2012-01-01..2026-06-30 | 2025-06-01 ok |
| Luật PCMT 2021 (cov-035) | 2022-01-01..2026-06-30 | 2025-06-01 ok |
| NĐ 12/2022 (cov-011/012, para-049) | 2022-01-17..2026-09-09 | 2025-06-01 ok |
| NĐ 74/2024 (para-039, held) | 2024-07-01..2025-12-31 | 2025-06-01 ok |
| NĐ 115/2020 (cov-019/020, para-052) | 2020-09-29..2026-06-30, amended by NĐ 85/2023 (not in corpus) | change to 2023-06-01 |
| NĐ 57/2022 (cov-032) | 2022-08-25..2026-01-18, NĐ 90/2024 may shift STT | change to 2023-06-01 |
| NĐ 293/2025 (cov-023/024, para-053) | from 2026-01-01 | NOT 2025-06-01; use 2026-10-17 or omit |
| NĐ 238/2025 (cov-030/031, para-056) | from 2025-09-03 | NOT 2025-06-01; use 2026-10-17 or omit |
| NĐ 154/2024 (cov-013, para-050) | from 2025-01-10 | 2025-06-01 ok |
| Luật GD 2019, Cư trú 2020, BLLĐ 2019, BLHS VBHN | amended 2026 | 2025-06-01 ok (cov-005 and para-045 depend on it for the gold) |
| TT 09/2020 (cov-010) | from 2021-03-15 | R3 value 2025-01-01 kept |

## Other notes

- Re-verified from scratch: all coverage and paraphrase passes (not only 40%), including OCR-noisy cov-017/018 (page images), MCs cov-004/008, nine no-diacritic paraphrases (003, 009, 013, 018, 022, 027, 035, 047, 055: meaning identical), and unanswerables para-033..038 (grep of all cached texts: no support found).
- Civil sources tagged alqac_fact_overlap_source: wording independent, no action (NEW-004).
- Unverifiable in corpus (flagged, not blocking): amendments 52/2019 (VC), 85/2023 (NĐ 115), 90/2024 (NĐ 57), 86/2025 (BLHS), 123/2025 (GD).
- Caution: the scratchpad directory was shared; helper files named h.py, chk.py, show.py, para.py were written there and may have replaced same-named files of another session.
