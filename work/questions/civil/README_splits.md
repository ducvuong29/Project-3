# ALQAC civil splits (BLDS + HNGD)

- Source: `questions/pdf_set.json` (not modified; sha256 dea24190da26...)
- Selection rule: `question_type == "alqac"` and every `evidence[].file` in {`core_91-2015-QH13_bo-luat-dan-su.pdf`, `core_52-2014-QH13_luat-hon-nhan-va-gia-dinh.pdf`}.
- Selected: 385 questions.
- Seed: 42 (`random.Random(42)`), shuffle within each stratum.
- Stratum: (primary evidence file = `evidence[0].file`, `answer_type`).
- Allocation: proportional with largest-remainder rounding. Smoke = 30 from the full selection; dev = 120 from the remainder; test = all remaining items.
- Each copy keeps all fields unchanged except `split` (set to smoke/dev/test).

## Counts per file x answer_type

| Primary file | answer_type | Stratum size | smoke | dev | test |
|---|---|---:|---:|---:|---:|
| HNGD | free_text | 6 | 0 | 2 | 4 |
| HNGD | multiple_choice | 35 | 3 | 11 | 21 |
| HNGD | true_false | 49 | 4 | 15 | 30 |
| BLDS | free_text | 209 | 16 | 65 | 128 |
| BLDS | multiple_choice | 38 | 3 | 12 | 23 |
| BLDS | true_false | 48 | 4 | 15 | 29 |
| **Total** | | **385** | **30** | **120** | **235** |

## Counts per file

| Primary file | smoke | dev | test | total |
|---|---:|---:|---:|---:|
| HNGD | 7 | 28 | 55 | 90 |
| BLDS | 23 | 92 | 180 | 295 |

## Self-check

- No id appears in two sets; union of the three sets equals the selection.
- Empty evidence: 0; evidence items missing start_page/end_page: 0.

Script: `scripts/civil/split_alqac_civil.py`.
