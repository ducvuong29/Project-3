# CR2 counter-review of R2 (49 ids)

Details and exact patches: `CR2-counter.json`. Date basis 2026-10-17.

## Counts
- cr_position: agree 41, amend 6, disagree 2.
- final_verdict: pass 17, fix 29, drop 3 (v2-ver-001, v2-ver-002, v2-exc-009).
- Changed vs R2: only v2-ver-002 (fix -> drop). v2-ver-016 stays "fix" but the fix is a content change, not a page change.

## Page convention
Confirmed: start/end_page = article_index span (ALQAC items, scripts/civil/lib.py E()). Re-ran all 40 draft items and the 9 civil items against fulltext_cache and article_index. Every R2 page patch matches the index values; no page defect missed. The only script flag beyond R2 (cmp-006 ev2) is a false positive from a repeated short quote.

## Disagreements
1. v2-ver-016 (R2 fix, pages): gold is wrong. Luat 52/2019/QH14 (eff 2020-07-01) amended Luat Vien chuc Dieu 53 (thoi hieu 02/05 nam per secondary sources); 129/2025 Dieu 43.2 itself says 58/2010 "da duoc sua doi theo Luat 52/2019". The corpus holds the 2010 original, so on 2026-05-20 "24 thang" is not the law in force. Fix: keep only the effectivity half, evidence 129/2025 Dieu 43.1 and 43.2 (quotes verified verbatim).
2. v2-ver-002 (R2 fix, pages): R2 compared only alqac_0914; alqac_0958 is Dieu 12 khoan 2 with the identical article list, so the item re-asks an ALQAC fact. The distractor (BLHS 2015 original) never took effect. Drop.
3. Same 52/2019 problem lowers v2-ver-006 (amend): the "24 thang" distractor/answer sentence is not the immediate predecessor; reword answer.

## Amendments to R2 patches
- ver-003: still medium leakage (Dieu 38.3 = alqac_0030/0236/0224) after R2's trim; keep as fix, flagged.
- cmp-002: also remove "(van ban goc)" from the answer; 2021-06-01 date correct (ND 94/2021 effective 2021-10-28).
- cmp-006: date 2025-10-01 correct (window 2025-09-03..2025-12-31); ev2 quote truncated before "trong co so giao duc cong lap", extend (verified).
- cmp-009: date 2021-06-01 correct (ND 85/2023 of 2023-12-07 changed Dieu 9); add the paper-test sentence as evidence, not only to the answer.
- exc-005: R2 wrote "quote 2nd sentence" but the patch omitted it; patch now includes exact quote (verified) plus clause 1.b and date 2021-06-01 (caveat: Dieu 22.1.b not confirmed unchanged by 52/2019).

## Re-verification of R2 "pass" items (16 of 16 re-read, 9+ deeply)
ver-010, 017, 018; cmp-001, 003, 004, 007, 008, 010; exc-001, 002, 003, 004, 007, 008, 010 all pass. Low/medium leakage notes R2 missed: exc-003 (exception = alqac_1176), exc-002 (= alqac_1184), cmp-008 (alqac_0958 is clause 2, not another clause), cmp-003 half (alqac_0171). exc-007 vs exc-009 distinction (cross-reference vs inline exception) confirmed consistent.

## civ-cmp-010
Claim "no defect" confirmed: all copies (reviewed, old json, civil_test, paraphrase) have 162-162 = index, identical text, quotes verbatim, no ALQAC overlap. Other civ patches (001, 003, 005, 006, 008, 009, 012, 015) verified exactly as R2 stated. Low observations: civ-cmp-003 ev0 quote cut at page break; civ-cmp-001 and civ-cmp-012 halves overlap ALQAC (001: alqac_1026; 012: alqac_0174/0437); civ-cmp-015 and v2-ver-007 share a core fact; ver-009 and cmp-005 share Dieu 30.2.

## Currency dates (correctness only)
Inside the gold version window: ver-002 2018-06-01, 008 2019-09-01, 009 2025-03-01, 010 2016-06-01, 011 2022-09-01, 012 2020-06-01, 013 2017-12-01, 014 2021-03-01, 015 2026-03-15, 016 2026-05-20 (date ok, gold wrong); R2 proposals cmp-005 2025-03-01, cmp-002/009/exc-005 2021-06-01, cmp-006 2025-10-01 are all valid. Note: no date makes the unamended Luat Vien chuc 2010 text and ND 115/2020 coexist (52/2019 took effect 2020-07-01, ND 115 on 2020-09-29), so exc-005 relies on Dieu 22.1.b being unchanged.

Web checks used (unofficial secondary sources): ND 94/2021 date, Luat 52/2019 Dieu 53, ND 85/2023 date, Luat Dien anh amendments.
