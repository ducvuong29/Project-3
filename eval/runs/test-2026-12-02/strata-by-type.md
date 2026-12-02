# Test run: breakdown by question type (descriptive)

Descriptive only, not confirmatory. Generated from the stored run files and the AI-judge grades by `eval/scripts/test_strata_by_type.py`; nothing was re-run. Strata are not used to rank arms (PRD section 11). Scope: items that went through the LLM (`stop_after` is null); retrieval-only items are excluded. Intervals are Wilson 95% (SM-12: item-cluster bootstrap, as in the report); zero events are shown as `0/N, upper bound ≈ 3/N`.

## Composition

LLM scope: 480 items; distinct `question_date` values: 4 (477 at 2025-06-01).

| type | items | non-default question_date |
|---|---|---|
| alqac | 260 | 0 |
| everyday | 43 | 0 |
| unanswerable | 63 | 0 |
| partial | 23 | 0 |
| follow_up | 29 | 0 |
| version | 22 | 3 |
| compare | 18 | 0 |
| exception | 22 | 0 |
| all | 480 | 3 |

## Answer Status (fully / partial / refused, valid items)

Cell: fully/partial/refused (n valid).

| type | V6 | B_prompt | V6_shadow | V3 | B_thr | V0 | V5a | V5b | B0 |
|---|---|---|---|---|---|---|---|---|---|
| alqac | 259/1/0 (260) | 257/1/0 (258) | 259/1/0 (260) | 258/2/0 (260) | 258/2/0 (260) | 227/2/31 (260) | 247/2/11 (260) | 221/20/19 (260) | 259/1/0 (260) |
| everyday | 43/0/0 (43) | 41/0/0 (41) | 43/0/0 (43) | 43/0/0 (43) | 43/0/0 (43) | 39/0/4 (43) | 42/1/0 (43) | 29/12/2 (43) | 43/0/0 (43) |
| unanswerable | 2/1/60 (63) | 2/1/60 (63) | 2/1/60 (63) | 25/7/31 (63) | 14/0/49 (63) | 11/4/48 (63) | 19/10/34 (63) | 16/13/34 (63) | 63/0/0 (63) |
| partial | 1/21/1 (23) | 1/21/1 (23) | 1/21/1 (23) | 7/16/0 (23) | 7/16/0 (23) | 2/18/3 (23) | 5/18/0 (23) | 2/21/0 (23) | 23/0/0 (23) |
| follow_up | 26/1/2 (29) | 26/1/2 (29) | 26/1/2 (29) | 29/0/0 (29) | 29/0/0 (29) | 26/0/3 (29) | 28/0/1 (29) | 22/4/3 (29) | 29/0/0 (29) |
| version | 18/3/1 (22) | 18/3/1 (22) | 18/3/1 (22) | 22/0/0 (22) | 22/0/0 (22) | 16/6/0 (22) | 20/2/0 (22) | 9/11/2 (22) | 22/0/0 (22) |
| compare | 17/1/0 (18) | 17/1/0 (18) | 17/1/0 (18) | 17/1/0 (18) | 17/1/0 (18) | 14/4/0 (18) | 15/3/0 (18) | 13/5/0 (18) | 18/0/0 (18) |
| exception | 21/1/0 (22) | 21/1/0 (22) | 21/1/0 (22) | 21/1/0 (22) | 20/1/1 (22) | 15/6/1 (22) | 18/4/0 (22) | 11/9/2 (22) | 21/1/0 (22) |
| all | 387/29/64 (480) | 383/29/64 (476) | 387/29/64 (480) | 422/27/31 (480) | 410/20/50 (480) | 350/40/90 (480) | 394/40/46 (480) | 323/95/62 (480) | 478/2/0 (480) |

## False refusal (SM-C1)

Refused / gold-answerable items. Types with no gold-answerable items show n/a.

| type | V6 | B_prompt | V6_shadow | V3 | B_thr | V0 | V5a | V5b | B0 |
|---|---|---|---|---|---|---|---|---|---|
| alqac | 0/260, upper bound ≈ 3/260 | 0/258, upper bound ≈ 3/258 | 0/260, upper bound ≈ 3/260 | 0/260, upper bound ≈ 3/260 | 0/260, upper bound ≈ 3/260 | 31/260 (11.9%) [8.5%, 16.4%] | 11/260 (4.2%) [2.4%, 7.4%] | 19/260 (7.3%) [4.7%, 11.1%] | 0/260, upper bound ≈ 3/260 |
| everyday | 0/43, upper bound ≈ 3/43 | 0/41, upper bound ≈ 3/41 | 0/43, upper bound ≈ 3/43 | 0/43, upper bound ≈ 3/43 | 0/43, upper bound ≈ 3/43 | 4/43 (9.3%) [3.7%, 21.6%] | 0/43, upper bound ≈ 3/43 | 2/43 (4.7%) [1.3%, 15.5%] | 0/43, upper bound ≈ 3/43 |
| unanswerable | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| partial | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| follow_up | 2/29 (6.9%) [1.9%, 22.0%] | 2/29 (6.9%) [1.9%, 22.0%] | 2/29 (6.9%) [1.9%, 22.0%] | 0/29, upper bound ≈ 3/29 | 0/29, upper bound ≈ 3/29 | 3/29 (10.3%) [3.6%, 26.4%] | 1/29 (3.4%) [0.6%, 17.2%] | 3/29 (10.3%) [3.6%, 26.4%] | 0/29, upper bound ≈ 3/29 |
| version | 1/22 (4.5%) [0.8%, 21.8%] | 1/22 (4.5%) [0.8%, 21.8%] | 1/22 (4.5%) [0.8%, 21.8%] | 0/22, upper bound ≈ 3/22 | 0/22, upper bound ≈ 3/22 | 0/22, upper bound ≈ 3/22 | 0/22, upper bound ≈ 3/22 | 2/22 (9.1%) [2.5%, 27.8%] | 0/22, upper bound ≈ 3/22 |
| compare | 0/18, upper bound ≈ 3/18 | 0/18, upper bound ≈ 3/18 | 0/18, upper bound ≈ 3/18 | 0/18, upper bound ≈ 3/18 | 0/18, upper bound ≈ 3/18 | 0/18, upper bound ≈ 3/18 | 0/18, upper bound ≈ 3/18 | 0/18, upper bound ≈ 3/18 | 0/18, upper bound ≈ 3/18 |
| exception | 0/22, upper bound ≈ 3/22 | 0/22, upper bound ≈ 3/22 | 0/22, upper bound ≈ 3/22 | 0/22, upper bound ≈ 3/22 | 1/22 (4.5%) [0.8%, 21.8%] | 1/22 (4.5%) [0.8%, 21.8%] | 0/22, upper bound ≈ 3/22 | 2/22 (9.1%) [2.5%, 27.8%] | 0/22, upper bound ≈ 3/22 |
| all | 3/394 (0.8%) [0.3%, 2.2%] | 3/390 (0.8%) [0.3%, 2.2%] | 3/394 (0.8%) [0.3%, 2.2%] | 0/394, upper bound ≈ 3/394 | 1/394 (0.3%) [0.0%, 1.4%] | 39/394 (9.9%) [7.3%, 13.2%] | 12/394 (3.0%) [1.8%, 5.2%] | 28/394 (7.1%) [5.0%, 10.1%] | 0/394, upper bound ≈ 3/394 |

## Correct refusal (SM-2)

Refused / unanswerable items (unanswerable type only).

| type | V6 | B_prompt | V6_shadow | V3 | B_thr | V0 | V5a | V5b | B0 |
|---|---|---|---|---|---|---|---|---|---|
| unanswerable | 60/63 (95.2%) [86.9%, 98.4%] | 60/63 (95.2%) [86.9%, 98.4%] | 60/63 (95.2%) [86.9%, 98.4%] | 31/63 (49.2%) [37.3%, 61.2%] | 49/63 (77.8%) [66.1%, 86.3%] | 48/63 (76.2%) [64.4%, 85.0%] | 34/63 (54.0%) [41.8%, 65.7%] | 34/63 (54.0%) [41.8%, 65.7%] | 0/63, upper bound ≈ 3/63 |
| all | 60/63 (95.2%) [86.9%, 98.4%] | 60/63 (95.2%) [86.9%, 98.4%] | 60/63 (95.2%) [86.9%, 98.4%] | 31/63 (49.2%) [37.3%, 61.2%] | 49/63 (77.8%) [66.1%, 86.3%] | 48/63 (76.2%) [64.4%, 85.0%] | 34/63 (54.0%) [41.8%, 65.7%] | 34/63 (54.0%) [41.8%, 65.7%] | 0/63, upper bound ≈ 3/63 |

## Leakage

Fully or partial status (not refused) / unanswerable items, as the report defines leakage.

| type | V6 | B_prompt | V6_shadow | V3 | B_thr | V0 | V5a | V5b | B0 |
|---|---|---|---|---|---|---|---|---|---|
| unanswerable | 3/63 (4.8%) [1.6%, 13.1%] | 3/63 (4.8%) [1.6%, 13.1%] | 3/63 (4.8%) [1.6%, 13.1%] | 32/63 (50.8%) [38.8%, 62.7%] | 14/63 (22.2%) [13.7%, 33.9%] | 15/63 (23.8%) [15.0%, 35.6%] | 29/63 (46.0%) [34.3%, 58.2%] | 29/63 (46.0%) [34.3%, 58.2%] | 63/63 (100.0%) [94.3%, 100.0%] |
| all | 3/63 (4.8%) [1.6%, 13.1%] | 3/63 (4.8%) [1.6%, 13.1%] | 3/63 (4.8%) [1.6%, 13.1%] | 32/63 (50.8%) [38.8%, 62.7%] | 14/63 (22.2%) [13.7%, 33.9%] | 15/63 (23.8%) [15.0%, 35.6%] | 29/63 (46.0%) [34.3%, 58.2%] | 29/63 (46.0%) [34.3%, 58.2%] | 63/63 (100.0%) [94.3%, 100.0%] |

## Partial items refused

Refused / gold-partial items.

| type | V6 | B_prompt | V6_shadow | V3 | B_thr | V0 | V5a | V5b | B0 |
|---|---|---|---|---|---|---|---|---|---|
| partial | 1/23 (4.3%) [0.8%, 21.0%] | 1/23 (4.3%) [0.8%, 21.0%] | 1/23 (4.3%) [0.8%, 21.0%] | 0/23, upper bound ≈ 3/23 | 0/23, upper bound ≈ 3/23 | 3/23 (13.0%) [4.5%, 32.1%] | 0/23, upper bound ≈ 3/23 | 0/23, upper bound ≈ 3/23 | 0/23, upper bound ≈ 3/23 |
| all | 1/23 (4.3%) [0.8%, 21.0%] | 1/23 (4.3%) [0.8%, 21.0%] | 1/23 (4.3%) [0.8%, 21.0%] | 0/23, upper bound ≈ 3/23 | 0/23, upper bound ≈ 3/23 | 3/23 (13.0%) [4.5%, 32.1%] | 0/23, upper bound ≈ 3/23 | 0/23, upper bound ≈ 3/23 | 0/23, upper bound ≈ 3/23 |

## SM-12 key-fact coverage

Covered key facts / key facts (answerable and partial items).

| type | V6 | B_prompt | V6_shadow | V3 | B_thr | V0 | V5a | V5b | B0 |
|---|---|---|---|---|---|---|---|---|---|
| alqac | 12/502 (2.4%) [0.8%, 4.3%] | 12/495 (2.4%) [0.8%, 4.4%] | 12/502 (2.4%) [0.8%, 4.3%] | 10/502 (2.0%) [0.6%, 3.7%] | 10/502 (2.0%) [0.6%, 3.7%] | 4/502 (0.8%) [0.0%, 1.8%] | 10/502 (2.0%) [0.6%, 3.7%] | 10/502 (2.0%) [0.6%, 3.7%] | 6/502 (1.2%) [0.2%, 2.6%] |
| everyday | 81/82 (98.8%) [96.2%, 100.0%] | 78/79 (98.7%) [96.0%, 100.0%] | 81/82 (98.8%) [96.2%, 100.0%] | 79/82 (96.3%) [90.5%, 100.0%] | 79/82 (96.3%) [90.5%, 100.0%] | 71/82 (86.6%) [75.3%, 96.2%] | 77/82 (93.9%) [87.3%, 98.8%] | 73/82 (89.0%) [79.8%, 96.5%] | 65/82 (79.3%) [68.4%, 89.3%] |
| unanswerable | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| partial | 58/72 (80.6%) [64.2%, 94.5%] | 58/72 (80.6%) [64.2%, 94.5%] | 58/72 (80.6%) [64.2%, 94.5%] | 61/72 (84.7%) [70.4%, 96.9%] | 61/72 (84.7%) [70.4%, 96.9%] | 45/72 (62.5%) [45.8%, 80.0%] | 60/72 (83.3%) [68.1%, 95.9%] | 60/72 (83.3%) [68.1%, 95.9%] | 57/72 (79.2%) [66.7%, 90.7%] |
| follow_up | 41/50 (82.0%) [66.7%, 95.7%] | 41/50 (82.0%) [66.7%, 95.7%] | 41/50 (82.0%) [66.7%, 95.7%] | 46/50 (92.0%) [82.0%, 100.0%] | 46/50 (92.0%) [82.0%, 100.0%] | 40/50 (80.0%) [65.3%, 93.6%] | 46/50 (92.0%) [82.0%, 100.0%] | 43/50 (86.0%) [73.9%, 96.1%] | 41/50 (82.0%) [71.4%, 91.8%] |
| version | 32/50 (64.0%) [44.8%, 84.3%] | 32/50 (64.0%) [44.8%, 84.3%] | 32/50 (64.0%) [44.8%, 84.3%] | 33/50 (66.0%) [46.2%, 86.7%] | 33/50 (66.0%) [46.2%, 86.7%] | 29/50 (58.0%) [38.2%, 78.3%] | 32/50 (64.0%) [43.3%, 85.7%] | 30/50 (60.0%) [39.3%, 81.2%] | 29/50 (58.0%) [38.9%, 78.3%] |
| compare | 21/47 (44.7%) [27.7%, 60.9%] | 21/47 (44.7%) [27.7%, 60.9%] | 21/47 (44.7%) [27.7%, 60.9%] | 18/47 (38.3%) [22.9%, 53.5%] | 18/47 (38.3%) [22.9%, 53.5%] | 17/47 (36.2%) [21.3%, 51.0%] | 17/47 (36.2%) [21.3%, 51.1%] | 16/47 (34.0%) [20.0%, 48.9%] | 9/47 (19.1%) [6.2%, 33.3%] |
| exception | 43/76 (56.6%) [43.4%, 69.8%] | 43/76 (56.6%) [43.4%, 69.8%] | 43/76 (56.6%) [43.4%, 69.8%] | 47/76 (61.8%) [47.4%, 76.3%] | 46/76 (60.5%) [45.3%, 75.6%] | 30/76 (39.5%) [27.5%, 50.6%] | 40/76 (52.6%) [41.1%, 64.3%] | 36/76 (47.4%) [35.6%, 58.7%] | 38/76 (50.0%) [35.8%, 63.0%] |
| all | 288/879 (32.8%) [27.9%, 37.8%] | 285/869 (32.8%) [28.1%, 37.8%] | 288/879 (32.8%) [27.9%, 37.8%] | 294/879 (33.4%) [28.6%, 38.5%] | 293/879 (33.3%) [28.5%, 38.4%] | 236/879 (26.8%) [22.6%, 31.3%] | 282/879 (32.1%) [27.4%, 36.9%] | 268/879 (30.5%) [25.9%, 35.3%] | 245/879 (27.9%) [23.4%, 32.5%] |

## Choice accuracy (true_false and multiple_choice, exact match)

Correct / items with a parsed choice.

| type | V6 | B_prompt | V6_shadow | V3 | B_thr | V0 | V5a | V5b | B0 |
|---|---|---|---|---|---|---|---|---|---|
| alqac | 109/116 (94.0%) [88.1%, 97.0%] | 109/116 (94.0%) [88.1%, 97.0%] | 109/116 (94.0%) [88.1%, 97.0%] | 108/115 (93.9%) [88.0%, 97.0%] | 108/115 (93.9%) [88.0%, 97.0%] | 102/111 (91.9%) [85.3%, 95.7%] | 108/115 (93.9%) [88.0%, 97.0%] | 108/115 (93.9%) [88.0%, 97.0%] | 99/116 (85.3%) [77.8%, 90.6%] |
| everyday | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| unanswerable | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| partial | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| follow_up | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| version | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| compare | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| exception | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| all | 109/116 (94.0%) [88.1%, 97.0%] | 109/116 (94.0%) [88.1%, 97.0%] | 109/116 (94.0%) [88.1%, 97.0%] | 108/115 (93.9%) [88.0%, 97.0%] | 108/115 (93.9%) [88.0%, 97.0%] | 102/111 (91.9%) [85.3%, 95.7%] | 108/115 (93.9%) [88.0%, 97.0%] | 108/115 (93.9%) [88.0%, 97.0%] | 99/116 (85.3%) [77.8%, 90.6%] |

## SM-6 out-of-force Citations, version items

Citations out of force at `question_date` without a `version_note` / displayed Citations (existing `out_of_force`, applied per item).

| type | V6 | B_prompt | V6_shadow | V3 | B_thr | V0 | V5a | V5b | B0 |
|---|---|---|---|---|---|---|---|---|---|
| version | 0/94, upper bound ≈ 3/94 | 0/94, upper bound ≈ 3/94 | 0/94, upper bound ≈ 3/94 | 0/123, upper bound ≈ 3/123 | 0/123, upper bound ≈ 3/123 | 0/82, upper bound ≈ 3/82 | 0/113, upper bound ≈ 3/113 | 0/99, upper bound ≈ 3/99 | n/a |
| all | 0/1377, upper bound ≈ 3/1377 | 0/1369, upper bound ≈ 3/1369 | 0/1377, upper bound ≈ 3/1377 | 0/1773, upper bound ≈ 3/1773 | 0/1684, upper bound ≈ 3/1684 | 0/1301, upper bound ≈ 3/1301 | 0/1626, upper bound ≈ 3/1626 | 0/1551, upper bound ≈ 3/1551 | n/a |

## SM-1 (AI-judged, V6_shadow only)

Unsupported or contradicted / AI-graded Claims in the sample `test-V6_shadow-seed20261201`.

| type | wrong/graded | questions |
|---|---|---|
| alqac | 0/195, upper bound ≈ 3/195 | 137 |
| everyday | 0/46, upper bound ≈ 3/46 | 30 |
| unanswerable | 0/9, upper bound ≈ 3/9 | 3 |
| partial | 0/35, upper bound ≈ 3/35 | 16 |
| follow_up | 0/22, upper bound ≈ 3/22 | 17 |
| version | 1/28 (3.6%) [0.6%, 17.7%] | 18 |
| compare | 1/32 (3.1%) [0.6%, 15.7%] | 15 |
| exception | 0/33, upper bound ≈ 3/33 | 19 |
| all | 2/400 (0.5%) [0.1%, 1.8%] | 255 |

## Limitations

- ALQAC is 260/480 (54.2%) of the LLM scope, so the `all` rows are dominated by it.
- The version stratum has 22 items; only 3 items in the scope use a non-default `question_date` (version: 3).
- The SM-1 sample is one draw of 400 Claims from V6_shadow, by type: alqac 195, everyday 46, unanswerable 9, partial 35, follow_up 22, version 28, compare 32, exception 33; types with few Claims have wide intervals.
- Answer Status `fully` is not the same as correct: it means no Claim was dropped or refused, not that the answer is right.
- ALQAC key-fact coverage for V6 is 12/502 (2.4%) [0.8%, 4.3%] (script matcher on the stored key facts); it is far below every other type and holds 502 of the 879 key facts.
- Small strata give wide intervals; differences between cells are not tested.
