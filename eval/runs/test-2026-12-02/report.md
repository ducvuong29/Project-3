# Confirmatory Test report

- Labels: `corpus v1`, `project3-confirmatory`
- tier: test
- The corpus v2 experiment is a separate thesis-phase experiment, not a re-run of this confirmatory run.
- Statistics: CIs are unadjusted 95%; Holm applies to the p-values of the primary table only; every other metric and comparison is exploratory and strata are descriptive.

## Provenance

| run_id | rung | tier | corpus_version | config_hash | git_commit | question_set_sha256 | freeze_tag | run_date | price_tier |
|---|---|---|---|---|---|---|---|---|---|
| test-B_prompt-20261201T163351Z-a92ce064 | B_prompt | test | v1.0 | 68922a99751090f6593b6e8b2b016c49967780aa4a3918f41d2f7dd23534528f | c92b31e5162ac7bc53ec7ef0716ba8cfec3a94ac | 082da9aa5e204fa7fbb30610479e002c2c77914188707bca1063d54261afaa07 | freeze-test-2026-12-01 | 2026-12-01T16:33:51.527334Z | off_peak |
| test-V6-20261201T190508Z-bd97b60a | V6 | test | v1.0 | 68922a99751090f6593b6e8b2b016c49967780aa4a3918f41d2f7dd23534528f | c92b31e5162ac7bc53ec7ef0716ba8cfec3a94ac | 082da9aa5e204fa7fbb30610479e002c2c77914188707bca1063d54261afaa07 | freeze-test-2026-12-01 | 2026-12-01T19:05:08.766991Z | off_peak |
| test-V6_shadow-20261201T192111Z-7c14aa17 | V6_shadow | test | v1.0 | c3928d3ee009e3bd9afaeefb958ffc24a69931727a78d4723c483fa92acaf905 | c92b31e5162ac7bc53ec7ef0716ba8cfec3a94ac | 082da9aa5e204fa7fbb30610479e002c2c77914188707bca1063d54261afaa07 | freeze-test-2026-12-01 | 2026-12-01T19:21:11.883314Z | off_peak |
| test-V3-20261201T201702Z-8c9233c2 | V3 | test | v1.0 | 8125936620695a1f32cdf87c358f9d355ab874129b50d989d8d8ce458def61ea | c92b31e5162ac7bc53ec7ef0716ba8cfec3a94ac | 082da9aa5e204fa7fbb30610479e002c2c77914188707bca1063d54261afaa07 | freeze-test-2026-12-01 | 2026-12-01T20:17:02.652471Z | off_peak |
| test-B_thr-20261201T205445Z-4cded2c9 | B_thr | test | v1.0 | 9792f31db79ae80476ece075ce41c8d4f90c91e2e7e026ee9cd5b21cac2d67c5 | c92b31e5162ac7bc53ec7ef0716ba8cfec3a94ac | 082da9aa5e204fa7fbb30610479e002c2c77914188707bca1063d54261afaa07 | freeze-test-2026-12-01 | 2026-12-01T20:54:45.101428Z | off_peak |
| test-V0-20261201T211015Z-0b1c11cf | V0 | test | v1.0 | a9b2677a3bb4e556eff8233b51463e6ecb8285da187b4289e0136a006ac166a9 | c92b31e5162ac7bc53ec7ef0716ba8cfec3a94ac | 082da9aa5e204fa7fbb30610479e002c2c77914188707bca1063d54261afaa07 | freeze-test-2026-12-01 | 2026-12-01T21:10:15.519865Z | off_peak |
| test-V5a-20261201T220022Z-10fa3a7c | V5a | test | v1.0 | 2bd12364dc77ae8b41282b29b22ae7d09deb380547626a18f76a93d172983f59 | c92b31e5162ac7bc53ec7ef0716ba8cfec3a94ac | 082da9aa5e204fa7fbb30610479e002c2c77914188707bca1063d54261afaa07 | freeze-test-2026-12-01 | 2026-12-01T22:00:22.899615Z | off_peak |
| test-V5b-20261201T230135Z-80988ca5 | V5b | test | v1.0 | c67511cc419df9437db7059d27876b364206402514adbfc940729b321aad5900 | c92b31e5162ac7bc53ec7ef0716ba8cfec3a94ac | 082da9aa5e204fa7fbb30610479e002c2c77914188707bca1063d54261afaa07 | freeze-test-2026-12-01 | 2026-12-01T23:01:35.728702Z | off_peak |
| test-B0-20261201T231703Z-ae3df84a | B0 | test | v1.0 | 99eb9929124eb1b45671c3923dd99bbd90172671407ad5f2840b9e2e204f25db | c92b31e5162ac7bc53ec7ef0716ba8cfec3a94ac | 082da9aa5e204fa7fbb30610479e002c2c77914188707bca1063d54261afaa07 | freeze-test-2026-12-01 | 2026-12-01T23:17:03.614417Z | off_peak |

Peak price tier: none. `run_date` is the run's `started_at` (UTC).

## Primary metric per D8 pair (Holm, family of 8, alpha=0.05)

| pair (diff = second - first) | primary metric | n | diff | 95% CI (unadjusted) | a_only/b_only | p (raw) | p (Holm) | H0 at 0.05 |
|---|---|---|---|---|---|---|---|---|
| V6 vs B_thr | SM-2 | 63 | -0.175 | [-0.270, -0.079] | 11/0 | 0.0010 | 0.0029 | reject |
| V6 vs V5b | SM-12 | 300 | -0.023 | [-0.041, -0.005] |  | 0.0152 | 0.0304 | reject |
| V5a vs V5b | SM-C1 | 394 | +0.041 | [0.023, 0.061] | 0/16 | 0.0000 | 0.0002 | reject |
| V0 vs V3 | SM-12 | 300 | +0.066 | [0.043, 0.092] |  | 0.0001 | 0.0006 | reject |
| V3 vs V6 | SM-2 | 63 | +0.460 | [0.333, 0.587] | 0/29 | 0.0000 | 0.0000 | reject |
| V0 vs B0 | SM-12 | 300 | +0.010 | [-0.017, 0.038] |  | 0.4972 | 0.4972 | no |
| V3 vs B0 | SM-12 | 300 | -0.056 | [-0.078, -0.034] |  | 0.0001 | 0.0006 | reject |
| V6 vs B0 | SM-12 | 300 | -0.049 | [-0.072, -0.027] |  | 0.0001 | 0.0006 | reject |

### Identity check (outside Holm)

V6 vs B_prompt: 4 discordant items of 1039 (same `config_hash` by construction; expected 0). WARNING: not identical: 4 (alqac_0995, alqac_1029, v2-para-015, v2-para-016)

## D8 pairs on SM-1, SM-2, SM-C1, SM-11, SM-12

SM-1 is `not_graded` where an arm has no AI-graded Claims.

### V6 vs B_prompt (runs test-V6-20261201T190508Z-bd97b60a, test-B_prompt-20261201T163351Z-a92ce064)

| metric | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | status |
|---|---|---|---|---|---|---|---|
| SM-1 | not_graded |  |  |  |  |  | identity check |
| SM-2 | 63 | +0.000 | [0.000, 0.000] | 0/0 | 1.0000 | 0 | identity check |
| SM-C1 | 390 | +0.000 | [0.000, 0.000] | 0/0 | 1.0000 | 4 | identity check |
| SM-11 | 390 | +0.000 | [0.000, 0.000] | 0/0 | 1.0000 | 4 | identity check |
| SM-12 | 296 | +0.000 | [0.000, 0.000] |  | 1.0000 | 4 | identity check |

### V6 vs B_thr (runs test-V6-20261201T190508Z-bd97b60a, test-B_thr-20261201T205445Z-4cded2c9)

| metric | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | status |
|---|---|---|---|---|---|---|---|
| SM-1 | not_graded |  |  |  |  |  | exploratory |
| SM-2 | 63 | -0.175 | [-0.270, -0.079] | 11/0 | 0.0010 | 0 | primary (Holm) |
| SM-C1 | 394 | -0.005 | [-0.015, 0.005] | 3/1 | 0.6250 | 0 | exploratory |
| SM-11 | 394 | -0.013 | [-0.030, 0.005] | 9/4 | 0.2668 | 0 | exploratory |
| SM-12 | 300 | +0.006 | [-0.009, 0.021] |  | 0.4986 | 0 | exploratory |

### V6 vs V5b (runs test-V6-20261201T190508Z-bd97b60a, test-V5b-20261201T230135Z-80988ca5)

| metric | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | status |
|---|---|---|---|---|---|---|---|
| SM-1 | not_graded |  |  |  |  |  | exploratory |
| SM-2 | 63 | -0.413 | [-0.540, -0.302] | 26/0 | 0.0000 | 0 | exploratory |
| SM-C1 | 394 | +0.063 | [0.038, 0.091] | 2/27 | 0.0000 | 0 | exploratory |
| SM-11 | 394 | -0.015 | [-0.033, 0.000] | 9/3 | 0.1460 | 0 | exploratory |
| SM-12 | 300 | -0.023 | [-0.041, -0.005] |  | 0.0152 | 0 | primary (Holm) |

### V5a vs V5b (runs test-V5a-20261201T220022Z-10fa3a7c, test-V5b-20261201T230135Z-80988ca5)

| metric | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | status |
|---|---|---|---|---|---|---|---|
| SM-1 | not_graded |  |  |  |  |  | exploratory |
| SM-2 | 63 | +0.000 | [0.000, 0.000] | 0/0 | 1.0000 | 0 | exploratory |
| SM-C1 | 394 | +0.041 | [0.023, 0.061] | 0/16 | 0.0000 | 0 | primary (Holm) |
| SM-11 | 394 | -0.051 | [-0.074, -0.030] | 20/0 | 0.0000 | 0 | exploratory |
| SM-12 | 300 | -0.016 | [-0.027, -0.007] |  | 0.0001 | 0 | exploratory |

### V0 vs V3 (runs test-V0-20261201T211015Z-0b1c11cf, test-V3-20261201T201702Z-8c9233c2)

| metric | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | status |
|---|---|---|---|---|---|---|---|
| SM-1 | not_graded |  |  |  |  |  | exploratory |
| SM-2 | 63 | -0.270 | [-0.397, -0.159] | 18/1 | 0.0001 | 0 | exploratory |
| SM-C1 | 394 | -0.099 | [-0.129, -0.071] | 39/0 | 0.0000 | 0 | exploratory |
| SM-11 | 394 | -0.135 | [-0.170, -0.099] | 55/2 | 0.0000 | 0 | exploratory |
| SM-12 | 300 | +0.066 | [0.043, 0.092] |  | 0.0001 | 0 | primary (Holm) |

### V3 vs V6 (runs test-V3-20261201T201702Z-8c9233c2, test-V6-20261201T190508Z-bd97b60a)

| metric | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | status |
|---|---|---|---|---|---|---|---|
| SM-1 | not_graded |  |  |  |  |  | exploratory |
| SM-2 | 63 | +0.460 | [0.333, 0.587] | 0/29 | 0.0000 | 0 | primary (Holm) |
| SM-C1 | 394 | +0.008 | [0.000, 0.018] | 0/3 | 0.2500 | 0 | exploratory |
| SM-11 | 394 | +0.015 | [0.000, 0.033] | 3/9 | 0.1460 | 0 | exploratory |
| SM-12 | 300 | -0.007 | [-0.023, 0.008] |  | 0.4084 | 0 | exploratory |

### V0 vs B0 (runs test-V0-20261201T211015Z-0b1c11cf, test-B0-20261201T231703Z-ae3df84a)

| metric | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | status |
|---|---|---|---|---|---|---|---|
| SM-1 | not_graded |  |  |  |  |  | exploratory |
| SM-2 | 63 | -0.762 | [-0.857, -0.651] | 48/0 | 0.0000 | 0 | exploratory |
| SM-C1 | 394 | -0.099 | [-0.129, -0.071] | 39/0 | 0.0000 | 0 | exploratory |
| SM-11 | 394 | -0.140 | [-0.175, -0.107] | 55/0 | 0.0000 | 0 | exploratory |
| SM-12 | 300 | +0.010 | [-0.017, 0.038] |  | 0.4972 | 0 | primary (Holm) |

### V3 vs B0 (runs test-V3-20261201T201702Z-8c9233c2, test-B0-20261201T231703Z-ae3df84a)

| metric | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | status |
|---|---|---|---|---|---|---|---|
| SM-1 | not_graded |  |  |  |  |  | exploratory |
| SM-2 | 63 | -0.492 | [-0.619, -0.365] | 31/0 | 0.0000 | 0 | exploratory |
| SM-C1 | 394 | +0.000 | [0.000, 0.000] | 0/0 | 1.0000 | 0 | exploratory |
| SM-11 | 394 | -0.005 | [-0.015, 0.005] | 3/1 | 0.6250 | 0 | exploratory |
| SM-12 | 300 | -0.056 | [-0.078, -0.034] |  | 0.0001 | 0 | primary (Holm) |

### V6 vs B0 (runs test-V6-20261201T190508Z-bd97b60a, test-B0-20261201T231703Z-ae3df84a)

| metric | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | status |
|---|---|---|---|---|---|---|---|
| SM-1 | not_graded |  |  |  |  |  | exploratory |
| SM-2 | 63 | -0.952 | [-1.000, -0.889] | 60/0 | 0.0000 | 0 | exploratory |
| SM-C1 | 394 | -0.008 | [-0.018, 0.000] | 3/0 | 0.2500 | 0 | exploratory |
| SM-11 | 394 | -0.020 | [-0.038, -0.005] | 9/1 | 0.0215 | 0 | exploratory |
| SM-12 | 300 | -0.049 | [-0.072, -0.027] |  | 0.0001 | 0 | primary (Holm) |

## SM-1 (error rate of shown Claims)

SM-1 is graded on the V6_shadow run; its records equal V6's except meta (verified on Dev in Story 4.4d), so it stands for V6.

| metric | arm | stratum | k/N | value | 95% CI | status |
|---|---|---|---|---|---|---|
| SM-1 | V6_shadow | all\|ai_graded_claims=400\|human_calibrated=0 | 2/400 | 0.5% | [0.1%, 1.8%] | exploratory |

- V6_shadow: AI-judged, human-calibrated on 0 Claims; n=400; sm1_claimable=false; claimed=false; human calibration pending

## SM-2 (correct refusal of unanswerable items) and leakage

| metric | arm | stratum | k/N | value | 95% CI | status |
|---|---|---|---|---|---|---|
| SM-2 | B_prompt | all | 60/63 | 95.2% | [86.9%, 98.4%] | exploratory |
| SM-2 | B_prompt | domain=civil_family | 21/24 | 87.5% | [69.0%, 95.7%] | descriptive |
| leakage | B_prompt | all | 3/63 | 4.8% | [1.6%, 13.1%] | exploratory |
| SM-2 | V6 | all | 60/63 | 95.2% | [86.9%, 98.4%] | exploratory |
| SM-2 | V6 | domain=civil_family | 21/24 | 87.5% | [69.0%, 95.7%] | descriptive |
| leakage | V6 | all | 3/63 | 4.8% | [1.6%, 13.1%] | exploratory |
| SM-2 | V6_shadow | all | 60/63 | 95.2% | [86.9%, 98.4%] | exploratory |
| SM-2 | V6_shadow | domain=civil_family | 21/24 | 87.5% | [69.0%, 95.7%] | descriptive |
| leakage | V6_shadow | all | 3/63 | 4.8% | [1.6%, 13.1%] | exploratory |
| SM-2 | V3 | all | 31/63 | 49.2% | [37.3%, 61.2%] | exploratory |
| SM-2 | V3 | domain=civil_family | 5/24 | 20.8% | [9.2%, 40.5%] | descriptive |
| leakage | V3 | all | 32/63 | 50.8% | [38.8%, 62.7%] | exploratory |
| SM-2 | B_thr | all | 49/63 | 77.8% | [66.1%, 86.3%] | exploratory |
| SM-2 | B_thr | domain=civil_family | 14/24 | 58.3% | [38.8%, 75.5%] | descriptive |
| leakage | B_thr | all | 14/63 | 22.2% | [13.7%, 33.9%] | exploratory |
| SM-2 | V0 | all | 48/63 | 76.2% | [64.4%, 85.0%] | exploratory |
| SM-2 | V0 | domain=civil_family | 13/24 | 54.2% | [35.1%, 72.1%] | descriptive |
| leakage | V0 | all | 15/63 | 23.8% | [15.0%, 35.6%] | exploratory |
| SM-2 | V5a | all | 34/63 | 54.0% | [41.8%, 65.7%] | exploratory |
| SM-2 | V5a | domain=civil_family | 6/24 | 25.0% | [12.0%, 44.9%] | descriptive |
| leakage | V5a | all | 29/63 | 46.0% | [34.3%, 58.2%] | exploratory |
| SM-2 | V5b | all | 34/63 | 54.0% | [41.8%, 65.7%] | exploratory |
| SM-2 | V5b | domain=civil_family | 6/24 | 25.0% | [12.0%, 44.9%] | descriptive |
| leakage | V5b | all | 29/63 | 46.0% | [34.3%, 58.2%] | exploratory |
| SM-2 | B0 | all | 0/63, upper bound ≈ 3/63 | 0.0% | [0.0%, 5.7%] | exploratory |
| SM-2 | B0 | domain=civil_family | 0/24, upper bound ≈ 3/24 | 0.0% | [0.0%, 13.8%] | descriptive |
| leakage | B0 | all | 63/63 | 100.0% | [94.3%, 100.0%] | exploratory |

## 3x3 refusal matrix

**B_prompt** (rows: gold answerability; columns: Answer Status; descriptive)

| gold / status | fully | partial | refused |
|---|---|---|---|
| answerable | 380/390 | 7/390 | 3/390 |
| unanswerable | 2/63 | 1/63 | 60/63 |
| partial | 1/23 | 21/23 | 1/23 |

**V6** (rows: gold answerability; columns: Answer Status; descriptive)

| gold / status | fully | partial | refused |
|---|---|---|---|
| answerable | 384/394 | 7/394 | 3/394 |
| unanswerable | 2/63 | 1/63 | 60/63 |
| partial | 1/23 | 21/23 | 1/23 |

**V6_shadow** (rows: gold answerability; columns: Answer Status; descriptive)

| gold / status | fully | partial | refused |
|---|---|---|---|
| answerable | 384/394 | 7/394 | 3/394 |
| unanswerable | 2/63 | 1/63 | 60/63 |
| partial | 1/23 | 21/23 | 1/23 |

**V3** (rows: gold answerability; columns: Answer Status; descriptive)

| gold / status | fully | partial | refused |
|---|---|---|---|
| answerable | 390/394 | 4/394 | 0/394, upper bound ≈ 3/394 |
| unanswerable | 25/63 | 7/63 | 31/63 |
| partial | 7/23 | 16/23 | 0/23, upper bound ≈ 3/23 |

**B_thr** (rows: gold answerability; columns: Answer Status; descriptive)

| gold / status | fully | partial | refused |
|---|---|---|---|
| answerable | 389/394 | 4/394 | 1/394 |
| unanswerable | 14/63 | 0/63, upper bound ≈ 3/63 | 49/63 |
| partial | 7/23 | 16/23 | 0/23, upper bound ≈ 3/23 |

**V0** (rows: gold answerability; columns: Answer Status; descriptive)

| gold / status | fully | partial | refused |
|---|---|---|---|
| answerable | 337/394 | 18/394 | 39/394 |
| unanswerable | 11/63 | 4/63 | 48/63 |
| partial | 2/23 | 18/23 | 3/23 |

**V5a** (rows: gold answerability; columns: Answer Status; descriptive)

| gold / status | fully | partial | refused |
|---|---|---|---|
| answerable | 370/394 | 12/394 | 12/394 |
| unanswerable | 19/63 | 10/63 | 34/63 |
| partial | 5/23 | 18/23 | 0/23, upper bound ≈ 3/23 |

**V5b** (rows: gold answerability; columns: Answer Status; descriptive)

| gold / status | fully | partial | refused |
|---|---|---|---|
| answerable | 305/394 | 61/394 | 28/394 |
| unanswerable | 16/63 | 13/63 | 34/63 |
| partial | 2/23 | 21/23 | 0/23, upper bound ≈ 3/23 |

**B0** (rows: gold answerability; columns: Answer Status; descriptive)

| gold / status | fully | partial | refused |
|---|---|---|---|
| answerable | 392/394 | 2/394 | 0/394, upper bound ≈ 3/394 |
| unanswerable | 63/63 | 0/63, upper bound ≈ 3/63 | 0/63, upper bound ≈ 3/63 |
| partial | 23/23 | 0/23, upper bound ≈ 3/23 | 0/23, upper bound ≈ 3/23 |

## SM-C1 (false refusal of answerable items)

| metric | arm | stratum | k/N | value | 95% CI | status |
|---|---|---|---|---|---|---|
| SM-C1 | B_prompt | all | 3/390 | 0.8% | [0.3%, 2.2%] | exploratory |
| SM-C1 | V6 | all | 3/394 | 0.8% | [0.3%, 2.2%] | exploratory |
| SM-C1 | V6_shadow | all | 3/394 | 0.8% | [0.3%, 2.2%] | exploratory |
| SM-C1 | V3 | all | 0/394, upper bound ≈ 3/394 | 0.0% | [0.0%, 1.0%] | exploratory |
| SM-C1 | B_thr | all | 1/394 | 0.3% | [0.0%, 1.4%] | exploratory |
| SM-C1 | V0 | all | 39/394 | 9.9% | [7.3%, 13.2%] | exploratory |
| SM-C1 | V5a | all | 12/394 | 3.0% | [1.8%, 5.2%] | exploratory |
| SM-C1 | V5b | all | 28/394 | 7.1% | [5.0%, 10.1%] | exploratory |
| SM-C1 | B0 | all | 0/394, upper bound ≈ 3/394 | 0.0% | [0.0%, 1.0%] | exploratory |

## SM-4, SM-5, SM-6

| metric | arm | stratum | k/N | value | 95% CI | status |
|---|---|---|---|---|---|---|
| SM-4 (article Recall@5) | B_prompt | all\|stage=fused | n=971 | 0.931 | [0.912, 0.950] | exploratory |
| SM-4 (article Recall@5) | B_prompt | all\|stage=rerank | n=413 | 0.961 | [0.937, 0.985] | exploratory |
| SM-4 (article Recall@5) | B_prompt | all\|stage=context | n=413 | 0.961 | [0.937, 0.985] | exploratory |
| SM-4 (article Recall@5) | V6 | all\|stage=fused | n=976 | 0.932 | [0.912, 0.950] | exploratory |
| SM-4 (article Recall@5) | V6 | all\|stage=rerank | n=417 | 0.961 | [0.938, 0.984] | exploratory |
| SM-4 (article Recall@5) | V6 | all\|stage=context | n=417 | 0.961 | [0.938, 0.984] | exploratory |
| SM-4 (article Recall@5) | V6_shadow | all\|stage=fused | n=976 | 0.932 | [0.912, 0.950] | exploratory |
| SM-4 (article Recall@5) | V6_shadow | all\|stage=rerank | n=417 | 0.961 | [0.938, 0.984] | exploratory |
| SM-4 (article Recall@5) | V6_shadow | all\|stage=context | n=417 | 0.961 | [0.938, 0.984] | exploratory |
| SM-4 (article Recall@5) | V3 | all\|stage=fused | n=976 | 0.932 | [0.912, 0.950] | exploratory |
| SM-4 (article Recall@5) | V3 | all\|stage=rerank | n=417 | 0.961 | [0.938, 0.984] | exploratory |
| SM-4 (article Recall@5) | V3 | all\|stage=context | n=417 | 0.961 | [0.938, 0.984] | exploratory |
| SM-4 (article Recall@5) | B_thr | all\|stage=fused | n=976 | 0.932 | [0.912, 0.950] | exploratory |
| SM-4 (article Recall@5) | B_thr | all\|stage=rerank | n=417 | 0.961 | [0.938, 0.984] | exploratory |
| SM-4 (article Recall@5) | B_thr | all\|stage=context | n=416 | 0.961 | [0.938, 0.985] | exploratory |
| SM-4 (article Recall@5) | V0 | all\|stage=fused | n=976 | 0.843 | [0.813, 0.872] | exploratory |
| SM-4 (article Recall@5) | V0 | all\|stage=rerank | n=0 |  |  | exploratory |
| SM-4 (article Recall@5) | V0 | all\|stage=context | n=417 | 0.832 | [0.776, 0.879] | exploratory |
| SM-4 (article Recall@5) | V5a | all\|stage=fused | n=976 | 0.932 | [0.912, 0.950] | exploratory |
| SM-4 (article Recall@5) | V5a | all\|stage=rerank | n=417 | 0.961 | [0.938, 0.984] | exploratory |
| SM-4 (article Recall@5) | V5a | all\|stage=context | n=417 | 0.961 | [0.938, 0.984] | exploratory |
| SM-4 (article Recall@5) | V5b | all\|stage=fused | n=976 | 0.932 | [0.912, 0.950] | exploratory |
| SM-4 (article Recall@5) | V5b | all\|stage=rerank | n=417 | 0.961 | [0.938, 0.984] | exploratory |
| SM-4 (article Recall@5) | V5b | all\|stage=context | n=417 | 0.961 | [0.938, 0.984] | exploratory |
| SM-4 (article Recall@5) | B0 | all\|stage=fused | n=0 |  |  | exploratory |
| SM-4 (article Recall@5) | B0 | all\|stage=rerank | n=0 |  |  | exploratory |
| SM-4 (article Recall@5) | B0 | all\|stage=context | n=0 |  |  | exploratory |
| SM-5 (citation precision) | B_prompt | all | 1058/1349 | 78.4% | [76.2%, 80.5%] | exploratory |
| SM-6 | B_prompt | all | 0/1369, upper bound ≈ 3/1369 | 0.0% | [0.0%, 0.3%] | exploratory |
| SM-5 (citation precision) | V6 | all | 1065/1356 | 78.5% | [76.3%, 80.6%] | exploratory |
| SM-6 | V6 | all | 0/1377, upper bound ≈ 3/1377 | 0.0% | [0.0%, 0.3%] | exploratory |
| SM-5 (citation precision) | V6_shadow | all | 1065/1356 | 78.5% | [76.3%, 80.6%] | exploratory |
| SM-6 | V6_shadow | all | 0/1377, upper bound ≈ 3/1377 | 0.0% | [0.0%, 0.3%] | exploratory |
| SM-5 (citation precision) | V3 | all | 1223/1631 | 75.0% | [72.8%, 77.0%] | exploratory |
| SM-6 | V3 | all | 0/1773, upper bound ≈ 3/1773 | 0.0% | [0.0%, 0.2%] | exploratory |
| SM-5 (citation precision) | B_thr | all | 1218/1623 | 75.0% | [72.9%, 77.1%] | exploratory |
| SM-6 | B_thr | all | 0/1684, upper bound ≈ 3/1684 | 0.0% | [0.0%, 0.2%] | exploratory |
| SM-5 (citation precision) | V0 | all | 203/1231 | 16.5% | [14.5%, 18.7%] | exploratory |
| SM-6 | V0 | all | 0/1301, upper bound ≈ 3/1301 | 0.0% | [0.0%, 0.3%] | exploratory |
| SM-5 (citation precision) | V5a | all | 1127/1504 | 74.9% | [72.7%, 77.1%] | exploratory |
| SM-6 | V5a | all | 0/1626, upper bound ≈ 3/1626 | 0.0% | [0.0%, 0.2%] | exploratory |
| SM-5 (citation precision) | V5b | all | 1063/1432 | 74.2% | [71.9%, 76.4%] | exploratory |
| SM-6 | V5b | all | 0/1551, upper bound ≈ 3/1551 | 0.0% | [0.0%, 0.2%] | exploratory |
| SM-5 (citation precision) | B0 | all | 0/0 |  |  | exploratory |
| SM-6 | B0 | all | 0/0 |  |  | exploratory |

## SM-12 (key-fact coverage)

| metric | arm | stratum | k/N | value | 95% CI | status |
|---|---|---|---|---|---|---|
| SM-12 | B_prompt | all | 285/869 | 32.8% | [28.1%, 37.8%] | exploratory |
| SM-12 | V6 | all | 288/879 | 32.8% | [27.9%, 37.8%] | exploratory |
| SM-12 | V6_shadow | all | 288/879 | 32.8% | [27.9%, 37.8%] | exploratory |
| SM-12 | V3 | all | 294/879 | 33.4% | [28.6%, 38.5%] | exploratory |
| SM-12 | B_thr | all | 293/879 | 33.3% | [28.5%, 38.4%] | exploratory |
| SM-12 | V0 | all | 236/879 | 26.8% | [22.6%, 31.3%] | exploratory |
| SM-12 | V5a | all | 282/879 | 32.1% | [27.4%, 36.9%] | exploratory |
| SM-12 | V5b | all | 268/879 | 30.5% | [25.9%, 35.3%] | exploratory |
| SM-12 | B0 | all | 245/879 | 27.9% | [23.4%, 32.5%] | exploratory |

## Parse failures

Listed per stage and arm; these items are excluded from SM-1, SM-2 and SM-C1 (never counted as unsupported).

- B_prompt: 0/1039 items with a parse failure
- V6: 0/1039 items with a parse failure
- V6_shadow: 0/1039 items with a parse failure
- V3: 0/1039 items with a parse failure
- B_thr: 0/1039 items with a parse failure
- V0: 0/1039 items with a parse failure
- V5a: 0/1039 items with a parse failure
- V5b: 0/1039 items with a parse failure
- B0: 0/1039 items with a parse failure

## Cost: estimate vs actual

Estimate: addendum section E5 rows F (Test, once) and BL (B-thr, B-prompt), quoted. These are pre-V6 figures (computed for 11 LLM configurations and a per-answer checker call) and are not recomputed.

| item | optimized (USD) | unoptimized (USD) |
|---|---|---|
| E5 row F | 5.60 | 9.70 |
| E5 row BL | 0.70 | 1.30 |
| estimate (F + BL) | 6.30 | 11.00 |
| actual (sum of cost_usd, 9 runs) | 2.817949 | 2.817949 |
| delta (actual - estimate) | -3.48 | -8.18 |

| arm | run_id | cost_usd | price_tier | cache_hits |
|---|---|---|---|---|
| B_prompt | test-B_prompt-20261201T163351Z-a92ce064 | 0.886923 | off_peak | {"embed": 0, "generate": 0, "rerank": 0, "retrieve": 0, "retrieve_dense": 0, "retrieve_sparse": 0, "split": 0} |
| V6 | test-V6-20261201T190508Z-bd97b60a | 0.007105 | off_peak | {"embed": 1034, "generate": 475, "rerank": 475, "retrieve": 1034, "retrieve_dense": 1034, "retrieve_sparse": 1034, "split": 1039} |
| V6_shadow | test-V6_shadow-20261201T192111Z-7c14aa17 | 0.132124 | off_peak | {"embed": 1039, "generate": 480, "ground": 0, "rerank": 480, "retrieve": 1039, "retrieve_dense": 1039, "retrieve_sparse": 1039, "split": 1039} |
| V3 | test-V3-20261201T201702Z-8c9233c2 | 0.477267 | off_peak | {"embed": 1039, "generate": 0, "rerank": 480, "retrieve": 1039, "retrieve_dense": 1039, "retrieve_sparse": 1039, "split": 1039} |
| B_thr | test-B_thr-20261201T205445Z-4cded2c9 | 0.000000 | off_peak | {"embed": 1039, "generate": 435, "rerank": 480, "retrieve": 1039, "retrieve_dense": 1039, "retrieve_sparse": 1039, "split": 1039} |
| V0 | test-V0-20261201T211015Z-0b1c11cf | 1.014619 | off_peak | {"embed": 1039, "generate": 0, "retrieve": 0, "retrieve_dense": 0, "split": 1039} |
| V5a | test-V5a-20261201T220022Z-10fa3a7c | 0.147484 | off_peak | {"embed": 1039, "generate": 480, "ground": 0, "rerank": 480, "retrieve": 1039, "retrieve_dense": 1039, "retrieve_sparse": 1039, "split": 1039} |
| V5b | test-V5b-20261201T230135Z-80988ca5 | 0.000000 | off_peak | {"embed": 1039, "generate": 480, "ground": 449, "rerank": 480, "retrieve": 1039, "retrieve_dense": 1039, "retrieve_sparse": 1039, "split": 1039} |
| B0 | test-B0-20261201T231703Z-ae3df84a | 0.152427 | off_peak | {"generate": 0, "split": 1039} |

## Grading

- ai_graded_claims=400
- ai_judge=available
- calibration_n=0
- checker_calibration_claims=0
- checker_human=not_available
- checker_human_source=calibration_sample
- checker_missing_verdict=0
- date=2026-12-02
- false_fail=0
- false_fail_denominator=0
- false_fail_rate=None
- false_pass=0
- false_pass_denominator=0
- false_pass_rate=None
- human_graded_claims=0
- judge_calibrated=false
- kappa_4class=None
- kappa_4class_ci_high=None
- kappa_4class_ci_low=None
- kappa_4class_n=0
- kappa_binary=None
- kappa_binary_ci_high=None
- kappa_binary_ci_low=None
- kappa_binary_n=0
- kappa_threshold=0.6
- min_ai_claims=400
- min_calibration=100
- percent_agreement_4class=None
- percent_agreement_binary=None
- run_id=test-V6_shadow-20261201T192111Z-7c14aa17
- sample_id=test-V6_shadow-seed20261201
- sm1_claimable=false

- V6_shadow: AI-judged, human-calibrated on 0 Claims; ai_graded_claims=400; human_graded_claims=0 (counted apart, never summed); sm1_claimable=false; claimed=false

## Exclusions

- B_prompt retrieval_only: 558 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+538))
- B_prompt errors / internal: 5 (alqac_0995, alqac_1029, v2-cov-001, v2-para-015, v2-para-016)
- B_prompt stage_missing / context: 563 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+543))
- B_prompt stage_missing / fused: 5 (alqac_0995, alqac_1029, v2-cov-001, v2-para-015, v2-para-016)
- B_prompt stage_missing / rerank: 563 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+543))
- B_prompt exception_fact_unmapped: 2 (e2-002, e2-003)
- B_prompt sm11_part_unmapped: 6 (v2-par-030:p1, w2-par-004:p2, w2-par-008:p1, w2-par-009:p1, w2-par-014:p2, w2-par-019:p2)
- V6 retrieval_only: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- V6 stage_missing / context: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- V6 stage_missing / fused: 0
- V6 stage_missing / rerank: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- V6 exception_fact_unmapped: 2 (e2-002, e2-003)
- V6 sm11_part_unmapped: 6 (v2-par-030:p1, w2-par-004:p2, w2-par-008:p1, w2-par-009:p1, w2-par-014:p2, w2-par-019:p2)
- V6_shadow retrieval_only: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- V6_shadow stage_missing / context: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- V6_shadow stage_missing / fused: 0
- V6_shadow stage_missing / rerank: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- V6_shadow exception_fact_unmapped: 2 (e2-002, e2-003)
- V6_shadow sm11_part_unmapped: 6 (v2-par-030:p1, w2-par-004:p2, w2-par-008:p1, w2-par-009:p1, w2-par-014:p2, w2-par-019:p2)
- V3 retrieval_only: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- V3 stage_missing / context: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- V3 stage_missing / fused: 0
- V3 stage_missing / rerank: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- V3 choice_missing: 1 (alqac_0447)
- V3 exception_fact_unmapped: 2 (e2-002, e2-003)
- V3 sm11_part_unmapped: 6 (v2-par-030:p1, w2-par-004:p2, w2-par-008:p1, w2-par-009:p1, w2-par-014:p2, w2-par-019:p2)
- B_thr retrieval_only: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- B_thr stage_missing / context: 560 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+540))
- B_thr stage_missing / fused: 0
- B_thr stage_missing / rerank: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- B_thr choice_missing: 1 (alqac_0447)
- B_thr exception_fact_unmapped: 2 (e2-002, e2-003)
- B_thr sm11_part_unmapped: 6 (v2-par-030:p1, w2-par-004:p2, w2-par-008:p1, w2-par-009:p1, w2-par-014:p2, w2-par-019:p2)
- V0 retrieval_only: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- V0 stage_missing / context: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- V0 stage_missing / fused: 0
- V0 stage_missing / rerank: 976 (alqac_0001, alqac_0002, alqac_0003, alqac_0005, alqac_0006, alqac_0007, alqac_0009, alqac_0010, alqac_0011, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, … (+956))
- V0 choice_missing: 5 (alqac_0002, alqac_0085, alqac_0182, alqac_0325, alqac_0504)
- V0 exception_fact_unmapped: 2 (e2-002, e2-003)
- V0 sm11_part_unmapped: 6 (v2-par-030:p1, w2-par-004:p2, w2-par-008:p1, w2-par-009:p1, w2-par-014:p2, w2-par-019:p2)
- V5a retrieval_only: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- V5a stage_missing / context: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- V5a stage_missing / fused: 0
- V5a stage_missing / rerank: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- V5a choice_missing: 1 (alqac_0447)
- V5a exception_fact_unmapped: 2 (e2-002, e2-003)
- V5a sm11_part_unmapped: 6 (v2-par-030:p1, w2-par-004:p2, w2-par-008:p1, w2-par-009:p1, w2-par-014:p2, w2-par-019:p2)
- V5b retrieval_only: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- V5b stage_missing / context: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- V5b stage_missing / fused: 0
- V5b stage_missing / rerank: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- V5b choice_missing: 1 (alqac_0447)
- V5b exception_fact_unmapped: 2 (e2-002, e2-003)
- V5b sm11_part_unmapped: 6 (v2-par-030:p1, w2-par-004:p2, w2-par-008:p1, w2-par-009:p1, w2-par-014:p2, w2-par-019:p2)
- B0 retrieval_only: 559 (alqac_0001, alqac_0003, alqac_0005, alqac_0006, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, alqac_0024, alqac_0025, alqac_0028, alqac_0030, alqac_0032, … (+539))
- B0 stage_missing / context: 976 (alqac_0001, alqac_0002, alqac_0003, alqac_0005, alqac_0006, alqac_0007, alqac_0009, alqac_0010, alqac_0011, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, … (+956))
- B0 stage_missing / fused: 976 (alqac_0001, alqac_0002, alqac_0003, alqac_0005, alqac_0006, alqac_0007, alqac_0009, alqac_0010, alqac_0011, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, … (+956))
- B0 stage_missing / rerank: 976 (alqac_0001, alqac_0002, alqac_0003, alqac_0005, alqac_0006, alqac_0007, alqac_0009, alqac_0010, alqac_0011, alqac_0012, alqac_0013, alqac_0015, alqac_0016, alqac_0017, alqac_0018, alqac_0019, alqac_0020, alqac_0021, alqac_0022, alqac_0023, … (+956))
- B0 exception_fact_unmapped: 2 (e2-002, e2-003)
- B0 sm11_part_unmapped: 6 (v2-par-030:p1, w2-par-004:p2, w2-par-008:p1, w2-par-009:p1, w2-par-014:p2, w2-par-019:p2)
