# Dev rehearsal report (format check)

- Labels: `corpus v1`, `project3-confirmatory` (Dev rehearsal: not a confirmatory result)
- tier: dev
- The corpus v2 experiment is a separate thesis-phase experiment, not a re-run of this confirmatory run.
- Statistics: CIs are unadjusted 95%; Holm applies to the p-values of the primary table only; every other metric and comparison is exploratory and strata are descriptive.

## Provenance

| run_id | rung | tier | corpus_version | config_hash | git_commit | question_set_sha256 | freeze_tag | run_date | price_tier |
|---|---|---|---|---|---|---|---|---|---|
| dev-B_prompt-20261124T085041Z-c70394a4 | B_prompt | dev | v1.0 | 68922a99751090f6593b6e8b2b016c49967780aa4a3918f41d2f7dd23534528f | e6637ccd9257e979646fd87bbc36621095f98cda | 082da9aa5e204fa7fbb30610479e002c2c77914188707bca1063d54261afaa07 | null | 2026-11-24T08:50:41.204371Z | peak (derived from run_date; no stored price_tier) |
| dev-V6-20261124T085924Z-5ce58129 | V6 | dev | v1.0 | 68922a99751090f6593b6e8b2b016c49967780aa4a3918f41d2f7dd23534528f | e6637ccd9257e979646fd87bbc36621095f98cda | 082da9aa5e204fa7fbb30610479e002c2c77914188707bca1063d54261afaa07 | null | 2026-11-24T08:59:24.396503Z | peak (derived from run_date; no stored price_tier) |
| dev-V6_shadow-20261124T124726Z-d943f9b1 | V6_shadow | dev | v1.0 | c3928d3ee009e3bd9afaeefb958ffc24a69931727a78d4723c483fa92acaf905 | e6637ccd9257e979646fd87bbc36621095f98cda | 082da9aa5e204fa7fbb30610479e002c2c77914188707bca1063d54261afaa07 | null | 2026-11-24T12:47:26.372073Z | off_peak (derived from run_date; no stored price_tier) |
| dev-V3-20261124T125551Z-77fe733f | V3 | dev | v1.0 | 8125936620695a1f32cdf87c358f9d355ab874129b50d989d8d8ce458def61ea | e6637ccd9257e979646fd87bbc36621095f98cda | 082da9aa5e204fa7fbb30610479e002c2c77914188707bca1063d54261afaa07 | null | 2026-11-24T12:55:51.688779Z | off_peak (derived from run_date; no stored price_tier) |
| dev-B_thr-20261124T130419Z-59eac51b | B_thr | dev | v1.0 | 9792f31db79ae80476ece075ce41c8d4f90c91e2e7e026ee9cd5b21cac2d67c5 | e6637ccd9257e979646fd87bbc36621095f98cda | 082da9aa5e204fa7fbb30610479e002c2c77914188707bca1063d54261afaa07 | null | 2026-11-24T13:04:19.121394Z | off_peak (derived from run_date; no stored price_tier) |
| dev-V0-20261124T131255Z-4c36a54c | V0 | dev | v1.0 | a9b2677a3bb4e556eff8233b51463e6ecb8285da187b4289e0136a006ac166a9 | e6637ccd9257e979646fd87bbc36621095f98cda | 082da9aa5e204fa7fbb30610479e002c2c77914188707bca1063d54261afaa07 | null | 2026-11-24T13:12:55.286240Z | off_peak (derived from run_date; no stored price_tier) |
| dev-V5a-20261124T134226Z-8510dcf6 | V5a | dev | v1.0 | 2bd12364dc77ae8b41282b29b22ae7d09deb380547626a18f76a93d172983f59 | e6637ccd9257e979646fd87bbc36621095f98cda | 082da9aa5e204fa7fbb30610479e002c2c77914188707bca1063d54261afaa07 | null | 2026-11-24T13:42:26.911481Z | off_peak (derived from run_date; no stored price_tier) |
| dev-V5b-20261124T135105Z-105c620c | V5b | dev | v1.0 | c67511cc419df9437db7059d27876b364206402514adbfc940729b321aad5900 | e6637ccd9257e979646fd87bbc36621095f98cda | 082da9aa5e204fa7fbb30610479e002c2c77914188707bca1063d54261afaa07 | null | 2026-11-24T13:51:05.898098Z | off_peak (derived from run_date; no stored price_tier) |
| dev-B0-20261124T135933Z-3cdeeafd | B0 | dev | v1.0 | 99eb9929124eb1b45671c3923dd99bbd90172671407ad5f2840b9e2e204f25db | e6637ccd9257e979646fd87bbc36621095f98cda | 082da9aa5e204fa7fbb30610479e002c2c77914188707bca1063d54261afaa07 | null | 2026-11-24T13:59:33.153669Z | off_peak (derived from run_date; no stored price_tier) |

Peak price tier: B_prompt, V6. `run_date` is the run's `started_at` (UTC).

## Primary metric per D8 pair (Holm, family of 8, alpha=0.05)

| pair (diff = second - first) | primary metric | n | diff | 95% CI (unadjusted) | a_only/b_only | p (raw) | p (Holm) | H0 at 0.05 |
|---|---|---|---|---|---|---|---|---|
| V6 vs B_thr | SM-2 | 43 | -0.093 | [-0.186, -0.023] | 4/0 | 0.1250 | 0.5000 | no |
| V6 vs V5b | SM-12 | 160 | -0.052 | [-0.094, -0.015] |  | 0.0030 | 0.0150 | reject |
| V5a vs V5b | SM-C1 | 200 | +0.020 | [0.005, 0.040] | 0/4 | 0.1250 | 0.5000 | no |
| V0 vs V3 | SM-12 | 160 | +0.065 | [0.036, 0.100] |  | 0.0001 | 0.0007 | reject |
| V3 vs V6 | SM-2 | 43 | +0.419 | [0.279, 0.558] | 0/18 | 0.0000 | 0.0001 | reject |
| V0 vs B0 | SM-12 | 160 | +0.085 | [0.041, 0.134] |  | 0.0002 | 0.0012 | reject |
| V3 vs B0 | SM-12 | 160 | +0.020 | [-0.016, 0.060] |  | 0.3372 | 0.6744 | no |
| V6 vs B0 | SM-12 | 160 | +0.000 | [-0.031, 0.031] |  | 1.0000 | 1.0000 | no |

### Identity check (outside Holm)

V6 vs B_prompt: 0 discordant items of 527 (same `config_hash` by construction; expected 0).

## D8 pairs on SM-1, SM-2, SM-C1, SM-11, SM-12

SM-1 is `not_graded` where an arm has no AI-graded Claims.

### V6 vs B_prompt (runs dev-V6-20261124T085924Z-5ce58129, dev-B_prompt-20261124T085041Z-c70394a4)

| metric | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | status |
|---|---|---|---|---|---|---|---|
| SM-1 | not_graded |  |  |  |  |  | identity check |
| SM-2 | 43 | +0.000 | [0.000, 0.000] | 0/0 | 1.0000 | 0 | identity check |
| SM-C1 | 200 | +0.000 | [0.000, 0.000] | 0/0 | 1.0000 | 0 | identity check |
| SM-11 | 200 | +0.000 | [0.000, 0.000] | 0/0 | 1.0000 | 0 | identity check |
| SM-12 | 160 | +0.000 | [0.000, 0.000] |  | 1.0000 | 0 | identity check |

### V6 vs B_thr (runs dev-V6-20261124T085924Z-5ce58129, dev-B_thr-20261124T130419Z-59eac51b)

| metric | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | status |
|---|---|---|---|---|---|---|---|
| SM-1 | not_graded |  |  |  |  |  | exploratory |
| SM-2 | 43 | -0.093 | [-0.186, -0.023] | 4/0 | 0.1250 | 0 | primary (Holm) |
| SM-C1 | 200 | -0.015 | [-0.045, 0.015] | 6/3 | 0.5078 | 0 | exploratory |
| SM-11 | 200 | -0.005 | [-0.040, 0.030] | 7/6 | 1.0000 | 0 | exploratory |
| SM-12 | 160 | -0.022 | [-0.058, 0.008] |  | 0.2084 | 0 | exploratory |

### V6 vs V5b (runs dev-V6-20261124T085924Z-5ce58129, dev-V5b-20261124T135105Z-105c620c)

| metric | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | status |
|---|---|---|---|---|---|---|---|
| SM-1 | not_graded |  |  |  |  |  | exploratory |
| SM-2 | 43 | -0.372 | [-0.512, -0.233] | 16/0 | 0.0000 | 0 | exploratory |
| SM-C1 | 200 | -0.015 | [-0.045, 0.015] | 7/4 | 0.5488 | 0 | exploratory |
| SM-11 | 200 | -0.025 | [-0.060, 0.005] | 8/3 | 0.2266 | 0 | exploratory |
| SM-12 | 160 | -0.052 | [-0.094, -0.015] |  | 0.0030 | 0 | primary (Holm) |

### V5a vs V5b (runs dev-V5a-20261124T134226Z-8510dcf6, dev-V5b-20261124T135105Z-105c620c)

| metric | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | status |
|---|---|---|---|---|---|---|---|
| SM-1 | not_graded |  |  |  |  |  | exploratory |
| SM-2 | 43 | +0.000 | [0.000, 0.000] | 0/0 | 1.0000 | 0 | exploratory |
| SM-C1 | 200 | +0.020 | [0.005, 0.040] | 0/4 | 0.1250 | 0 | primary (Holm) |
| SM-11 | 200 | -0.035 | [-0.065, -0.010] | 7/0 | 0.0156 | 0 | exploratory |
| SM-12 | 160 | -0.015 | [-0.036, 0.000] |  | 0.0908 | 0 | exploratory |

### V0 vs V3 (runs dev-V0-20261124T131255Z-4c36a54c, dev-V3-20261124T125551Z-77fe733f)

| metric | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | status |
|---|---|---|---|---|---|---|---|
| SM-1 | not_graded |  |  |  |  |  | exploratory |
| SM-2 | 43 | -0.163 | [-0.279, -0.070] | 7/0 | 0.0156 | 0 | exploratory |
| SM-C1 | 200 | -0.155 | [-0.210, -0.105] | 31/0 | 0.0000 | 0 | exploratory |
| SM-11 | 200 | -0.195 | [-0.255, -0.140] | 40/1 | 0.0000 | 0 | exploratory |
| SM-12 | 160 | +0.065 | [0.036, 0.100] |  | 0.0001 | 0 | primary (Holm) |

### V3 vs V6 (runs dev-V3-20261124T125551Z-77fe733f, dev-V6-20261124T085924Z-5ce58129)

| metric | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | status |
|---|---|---|---|---|---|---|---|
| SM-1 | not_graded |  |  |  |  |  | exploratory |
| SM-2 | 43 | +0.419 | [0.279, 0.558] | 0/18 | 0.0000 | 0 | primary (Holm) |
| SM-C1 | 200 | +0.035 | [0.010, 0.060] | 0/7 | 0.0156 | 0 | exploratory |
| SM-11 | 200 | +0.025 | [-0.005, 0.060] | 3/8 | 0.2266 | 0 | exploratory |
| SM-12 | 160 | +0.020 | [-0.011, 0.056] |  | 0.2798 | 0 | exploratory |

### V0 vs B0 (runs dev-V0-20261124T131255Z-4c36a54c, dev-B0-20261124T135933Z-3cdeeafd)

| metric | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | status |
|---|---|---|---|---|---|---|---|
| SM-1 | not_graded |  |  |  |  |  | exploratory |
| SM-2 | 43 | -0.674 | [-0.814, -0.535] | 29/0 | 0.0000 | 0 | exploratory |
| SM-C1 | 200 | -0.155 | [-0.210, -0.105] | 31/0 | 0.0000 | 0 | exploratory |
| SM-11 | 200 | -0.205 | [-0.265, -0.150] | 42/1 | 0.0000 | 0 | exploratory |
| SM-12 | 160 | +0.085 | [0.041, 0.134] |  | 0.0002 | 0 | primary (Holm) |

### V3 vs B0 (runs dev-V3-20261124T125551Z-77fe733f, dev-B0-20261124T135933Z-3cdeeafd)

| metric | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | status |
|---|---|---|---|---|---|---|---|
| SM-1 | not_graded |  |  |  |  |  | exploratory |
| SM-2 | 43 | -0.512 | [-0.651, -0.372] | 22/0 | 0.0000 | 0 | exploratory |
| SM-C1 | 200 | +0.000 | [0.000, 0.000] | 0/0 | 1.0000 | 0 | exploratory |
| SM-11 | 200 | -0.010 | [-0.030, 0.010] | 3/1 | 0.6250 | 0 | exploratory |
| SM-12 | 160 | +0.020 | [-0.016, 0.060] |  | 0.3372 | 0 | primary (Holm) |

### V6 vs B0 (runs dev-V6-20261124T085924Z-5ce58129, dev-B0-20261124T135933Z-3cdeeafd)

| metric | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | status |
|---|---|---|---|---|---|---|---|
| SM-1 | not_graded |  |  |  |  |  | exploratory |
| SM-2 | 43 | -0.930 | [-1.000, -0.837] | 40/0 | 0.0000 | 0 | exploratory |
| SM-C1 | 200 | -0.035 | [-0.060, -0.010] | 7/0 | 0.0156 | 0 | exploratory |
| SM-11 | 200 | -0.035 | [-0.070, 0.000] | 10/3 | 0.0923 | 0 | exploratory |
| SM-12 | 160 | +0.000 | [-0.031, 0.031] |  | 1.0000 | 0 | primary (Holm) |

## SM-1 (error rate of shown Claims)

SM-1 is graded on the V6_shadow run; its records equal V6's except meta (verified on Dev in Story 4.4d), so it stands for V6.

sm1: not_graded (no AI-graded Claims for any arm); sm1_claimable=false; human calibration pending.

## SM-2 (correct refusal of unanswerable items) and leakage

| metric | arm | stratum | k/N | value | 95% CI | status |
|---|---|---|---|---|---|---|
| SM-2 | B_prompt | all | 40/43 | 93.0% | [81.4%, 97.6%] | exploratory |
| SM-2 | B_prompt | domain=civil_family | 13/16 | 81.2% | [57.0%, 93.4%] | descriptive |
| leakage | B_prompt | all | 3/43 | 7.0% | [2.4%, 18.6%] | exploratory |
| SM-2 | V6 | all | 40/43 | 93.0% | [81.4%, 97.6%] | exploratory |
| SM-2 | V6 | domain=civil_family | 13/16 | 81.2% | [57.0%, 93.4%] | descriptive |
| leakage | V6 | all | 3/43 | 7.0% | [2.4%, 18.6%] | exploratory |
| SM-2 | V6_shadow | all | 40/43 | 93.0% | [81.4%, 97.6%] | exploratory |
| SM-2 | V6_shadow | domain=civil_family | 13/16 | 81.2% | [57.0%, 93.4%] | descriptive |
| leakage | V6_shadow | all | 3/43 | 7.0% | [2.4%, 18.6%] | exploratory |
| SM-2 | V3 | all | 22/43 | 51.2% | [36.8%, 65.4%] | exploratory |
| SM-2 | V3 | domain=civil_family | 3/16 | 18.8% | [6.6%, 43.0%] | descriptive |
| leakage | V3 | all | 21/43 | 48.8% | [34.6%, 63.2%] | exploratory |
| SM-2 | B_thr | all | 36/43 | 83.7% | [70.0%, 91.9%] | exploratory |
| SM-2 | B_thr | domain=civil_family | 10/16 | 62.5% | [38.6%, 81.5%] | descriptive |
| leakage | B_thr | all | 7/43 | 16.3% | [8.1%, 30.0%] | exploratory |
| SM-2 | V0 | all | 29/43 | 67.4% | [52.5%, 79.5%] | exploratory |
| SM-2 | V0 | domain=civil_family | 7/16 | 43.8% | [23.1%, 66.8%] | descriptive |
| leakage | V0 | all | 14/43 | 32.6% | [20.5%, 47.5%] | exploratory |
| SM-2 | V5a | all | 24/43 | 55.8% | [41.1%, 69.6%] | exploratory |
| SM-2 | V5a | domain=civil_family | 3/16 | 18.8% | [6.6%, 43.0%] | descriptive |
| leakage | V5a | all | 19/43 | 44.2% | [30.4%, 58.9%] | exploratory |
| SM-2 | V5b | all | 24/43 | 55.8% | [41.1%, 69.6%] | exploratory |
| SM-2 | V5b | domain=civil_family | 3/16 | 18.8% | [6.6%, 43.0%] | descriptive |
| leakage | V5b | all | 19/43 | 44.2% | [30.4%, 58.9%] | exploratory |
| SM-2 | B0 | all | 0/43, upper bound ≈ 3/43 | 0.0% | [0.0%, 8.2%] | exploratory |
| SM-2 | B0 | domain=civil_family | 0/16, upper bound ≈ 3/16 | 0.0% | [0.0%, 19.4%] | descriptive |
| leakage | B0 | all | 43/43 | 100.0% | [91.8%, 100.0%] | exploratory |

## 3x3 refusal matrix

**B_prompt** (rows: gold answerability; columns: Answer Status; descriptive)

| gold / status | fully | partial | refused |
|---|---|---|---|
| answerable | 190/200 | 3/200 | 7/200 |
| unanswerable | 2/43 | 1/43 | 40/43 |
| partial | 0/15, upper bound ≈ 3/15 | 15/15 | 0/15, upper bound ≈ 3/15 |

**V6** (rows: gold answerability; columns: Answer Status; descriptive)

| gold / status | fully | partial | refused |
|---|---|---|---|
| answerable | 190/200 | 3/200 | 7/200 |
| unanswerable | 2/43 | 1/43 | 40/43 |
| partial | 0/15, upper bound ≈ 3/15 | 15/15 | 0/15, upper bound ≈ 3/15 |

**V6_shadow** (rows: gold answerability; columns: Answer Status; descriptive)

| gold / status | fully | partial | refused |
|---|---|---|---|
| answerable | 190/200 | 3/200 | 7/200 |
| unanswerable | 2/43 | 1/43 | 40/43 |
| partial | 0/15, upper bound ≈ 3/15 | 15/15 | 0/15, upper bound ≈ 3/15 |

**V3** (rows: gold answerability; columns: Answer Status; descriptive)

| gold / status | fully | partial | refused |
|---|---|---|---|
| answerable | 195/200 | 5/200 | 0/200, upper bound ≈ 3/200 |
| unanswerable | 17/43 | 4/43 | 22/43 |
| partial | 2/15 | 13/15 | 0/15, upper bound ≈ 3/15 |

**B_thr** (rows: gold answerability; columns: Answer Status; descriptive)

| gold / status | fully | partial | refused |
|---|---|---|---|
| answerable | 191/200 | 5/200 | 4/200 |
| unanswerable | 6/43 | 1/43 | 36/43 |
| partial | 2/15 | 13/15 | 0/15, upper bound ≈ 3/15 |

**V0** (rows: gold answerability; columns: Answer Status; descriptive)

| gold / status | fully | partial | refused |
|---|---|---|---|
| answerable | 156/200 | 13/200 | 31/200 |
| unanswerable | 12/43 | 2/43 | 29/43 |
| partial | 1/15 | 14/15 | 0/15, upper bound ≈ 3/15 |

**V5a** (rows: gold answerability; columns: Answer Status; descriptive)

| gold / status | fully | partial | refused |
|---|---|---|---|
| answerable | 188/200 | 12/200 | 0/200, upper bound ≈ 3/200 |
| unanswerable | 13/43 | 6/43 | 24/43 |
| partial | 2/15 | 13/15 | 0/15, upper bound ≈ 3/15 |

**V5b** (rows: gold answerability; columns: Answer Status; descriptive)

| gold / status | fully | partial | refused |
|---|---|---|---|
| answerable | 156/200 | 40/200 | 4/200 |
| unanswerable | 13/43 | 6/43 | 24/43 |
| partial | 2/15 | 13/15 | 0/15, upper bound ≈ 3/15 |

**B0** (rows: gold answerability; columns: Answer Status; descriptive)

| gold / status | fully | partial | refused |
|---|---|---|---|
| answerable | 197/200 | 3/200 | 0/200, upper bound ≈ 3/200 |
| unanswerable | 43/43 | 0/43, upper bound ≈ 3/43 | 0/43, upper bound ≈ 3/43 |
| partial | 15/15 | 0/15, upper bound ≈ 3/15 | 0/15, upper bound ≈ 3/15 |

## SM-C1 (false refusal of answerable items)

| metric | arm | stratum | k/N | value | 95% CI | status |
|---|---|---|---|---|---|---|
| SM-C1 | B_prompt | all | 7/200 | 3.5% | [1.7%, 7.0%] | exploratory |
| SM-C1 | V6 | all | 7/200 | 3.5% | [1.7%, 7.0%] | exploratory |
| SM-C1 | V6_shadow | all | 7/200 | 3.5% | [1.7%, 7.0%] | exploratory |
| SM-C1 | V3 | all | 0/200, upper bound ≈ 3/200 | 0.0% | [0.0%, 1.9%] | exploratory |
| SM-C1 | B_thr | all | 4/200 | 2.0% | [0.8%, 5.0%] | exploratory |
| SM-C1 | V0 | all | 31/200 | 15.5% | [11.1%, 21.2%] | exploratory |
| SM-C1 | V5a | all | 0/200, upper bound ≈ 3/200 | 0.0% | [0.0%, 1.9%] | exploratory |
| SM-C1 | V5b | all | 4/200 | 2.0% | [0.8%, 5.0%] | exploratory |
| SM-C1 | B0 | all | 0/200, upper bound ≈ 3/200 | 0.0% | [0.0%, 1.9%] | exploratory |

## SM-4, SM-5, SM-6

| metric | arm | stratum | k/N | value | 95% CI | status |
|---|---|---|---|---|---|---|
| SM-4 (article Recall@5) | B_prompt | all\|stage=fused | n=484 | 0.905 | [0.866, 0.940] | exploratory |
| SM-4 (article Recall@5) | B_prompt | all\|stage=rerank | n=215 | 0.947 | [0.918, 0.974] | exploratory |
| SM-4 (article Recall@5) | B_prompt | all\|stage=context | n=215 | 0.947 | [0.918, 0.974] | exploratory |
| SM-4 (article Recall@5) | V6 | all\|stage=fused | n=484 | 0.905 | [0.866, 0.940] | exploratory |
| SM-4 (article Recall@5) | V6 | all\|stage=rerank | n=215 | 0.947 | [0.918, 0.974] | exploratory |
| SM-4 (article Recall@5) | V6 | all\|stage=context | n=215 | 0.947 | [0.918, 0.974] | exploratory |
| SM-4 (article Recall@5) | V6_shadow | all\|stage=fused | n=484 | 0.905 | [0.866, 0.940] | exploratory |
| SM-4 (article Recall@5) | V6_shadow | all\|stage=rerank | n=215 | 0.947 | [0.918, 0.974] | exploratory |
| SM-4 (article Recall@5) | V6_shadow | all\|stage=context | n=215 | 0.947 | [0.918, 0.974] | exploratory |
| SM-4 (article Recall@5) | V3 | all\|stage=fused | n=484 | 0.905 | [0.866, 0.940] | exploratory |
| SM-4 (article Recall@5) | V3 | all\|stage=rerank | n=215 | 0.947 | [0.918, 0.974] | exploratory |
| SM-4 (article Recall@5) | V3 | all\|stage=context | n=215 | 0.947 | [0.918, 0.974] | exploratory |
| SM-4 (article Recall@5) | B_thr | all\|stage=fused | n=484 | 0.905 | [0.866, 0.940] | exploratory |
| SM-4 (article Recall@5) | B_thr | all\|stage=rerank | n=215 | 0.947 | [0.918, 0.974] | exploratory |
| SM-4 (article Recall@5) | B_thr | all\|stage=context | n=211 | 0.951 | [0.922, 0.978] | exploratory |
| SM-4 (article Recall@5) | V0 | all\|stage=fused | n=484 | 0.879 | [0.842, 0.912] | exploratory |
| SM-4 (article Recall@5) | V0 | all\|stage=rerank | n=0 |  |  | exploratory |
| SM-4 (article Recall@5) | V0 | all\|stage=context | n=215 | 0.847 | [0.787, 0.902] | exploratory |
| SM-4 (article Recall@5) | V5a | all\|stage=fused | n=484 | 0.905 | [0.866, 0.940] | exploratory |
| SM-4 (article Recall@5) | V5a | all\|stage=rerank | n=215 | 0.947 | [0.918, 0.974] | exploratory |
| SM-4 (article Recall@5) | V5a | all\|stage=context | n=215 | 0.947 | [0.918, 0.974] | exploratory |
| SM-4 (article Recall@5) | V5b | all\|stage=fused | n=484 | 0.905 | [0.866, 0.940] | exploratory |
| SM-4 (article Recall@5) | V5b | all\|stage=rerank | n=215 | 0.947 | [0.918, 0.974] | exploratory |
| SM-4 (article Recall@5) | V5b | all\|stage=context | n=215 | 0.947 | [0.918, 0.974] | exploratory |
| SM-4 (article Recall@5) | B0 | all\|stage=fused | n=0 |  |  | exploratory |
| SM-4 (article Recall@5) | B0 | all\|stage=rerank | n=0 |  |  | exploratory |
| SM-4 (article Recall@5) | B0 | all\|stage=context | n=0 |  |  | exploratory |
| SM-5 (citation precision) | B_prompt | all | 567/746 | 76.0% | [72.8%, 78.9%] | exploratory |
| SM-6 | B_prompt | all | 0/765, upper bound ≈ 3/765 | 0.0% | [0.0%, 0.5%] | exploratory |
| SM-5 (citation precision) | V6 | all | 567/746 | 76.0% | [72.8%, 78.9%] | exploratory |
| SM-6 | V6 | all | 0/765, upper bound ≈ 3/765 | 0.0% | [0.0%, 0.5%] | exploratory |
| SM-5 (citation precision) | V6_shadow | all | 567/746 | 76.0% | [72.8%, 78.9%] | exploratory |
| SM-6 | V6_shadow | all | 0/765, upper bound ≈ 3/765 | 0.0% | [0.0%, 0.5%] | exploratory |
| SM-5 (citation precision) | V3 | all | 650/879 | 73.9% | [70.9%, 76.7%] | exploratory |
| SM-6 | V3 | all | 0/973, upper bound ≈ 3/973 | 0.0% | [0.0%, 0.4%] | exploratory |
| SM-5 (citation precision) | B_thr | all | 642/855 | 75.1% | [72.1%, 77.9%] | exploratory |
| SM-6 | B_thr | all | 0/903, upper bound ≈ 3/903 | 0.0% | [0.0%, 0.4%] | exploratory |
| SM-5 (citation precision) | V0 | all | 99/661 | 15.0% | [12.5%, 17.9%] | exploratory |
| SM-6 | V0 | all | 0/728, upper bound ≈ 3/728 | 0.0% | [0.0%, 0.5%] | exploratory |
| SM-5 (citation precision) | V5a | all | 599/821 | 73.0% | [69.8%, 75.9%] | exploratory |
| SM-6 | V5a | all | 0/911, upper bound ≈ 3/911 | 0.0% | [0.0%, 0.4%] | exploratory |
| SM-5 (citation precision) | V5b | all | 579/794 | 72.9% | [69.7%, 75.9%] | exploratory |
| SM-6 | V5b | all | 0/882, upper bound ≈ 3/882 | 0.0% | [0.0%, 0.4%] | exploratory |
| SM-5 (citation precision) | B0 | all | 0/0 |  |  | exploratory |
| SM-6 | B0 | all | 0/0 |  |  | exploratory |

## SM-12 (key-fact coverage)

| metric | arm | stratum | k/N | value | 95% CI | status |
|---|---|---|---|---|---|---|
| SM-12 | B_prompt | all | 142/460 | 30.9% | [24.1%, 37.9%] | exploratory |
| SM-12 | V6 | all | 142/460 | 30.9% | [24.1%, 37.9%] | exploratory |
| SM-12 | V6_shadow | all | 142/460 | 30.9% | [24.1%, 37.9%] | exploratory |
| SM-12 | V3 | all | 133/460 | 28.9% | [22.7%, 35.5%] | exploratory |
| SM-12 | B_thr | all | 132/460 | 28.7% | [22.5%, 35.3%] | exploratory |
| SM-12 | V0 | all | 103/460 | 22.4% | [16.7%, 28.4%] | exploratory |
| SM-12 | V5a | all | 125/460 | 27.2% | [21.3%, 33.5%] | exploratory |
| SM-12 | V5b | all | 118/460 | 25.7% | [20.1%, 31.4%] | exploratory |
| SM-12 | B0 | all | 142/460 | 30.9% | [24.5%, 37.4%] | exploratory |

## Parse failures

Listed per stage and arm; these items are excluded from SM-1, SM-2 and SM-C1 (never counted as unsupported).

- B_prompt: 0/527 items with a parse failure
- V6: 0/527 items with a parse failure
- V6_shadow: 0/527 items with a parse failure
- V3: 0/527 items with a parse failure
- B_thr: 0/527 items with a parse failure
- V0: 0/527 items with a parse failure
- V5a: 0/527 items with a parse failure
- V5b: 0/527 items with a parse failure
- B0: 0/527 items with a parse failure

## Cost: estimate vs actual

Dev rehearsal: this section is a format check only (warm stage cache; cost is not comparable to the Test estimate).

Estimate: addendum section E5 rows F (Test, once) and BL (B-thr, B-prompt), quoted. These are pre-V6 figures (computed for 11 LLM configurations and a per-answer checker call) and are not recomputed.

| item | optimized (USD) | unoptimized (USD) |
|---|---|---|
| E5 row F | 5.60 | 9.70 |
| E5 row BL | 0.70 | 1.30 |
| estimate (F + BL) | 6.30 | 11.00 |
| actual (sum of cost_usd, 9 runs) | 0.643845 | 0.643845 |
| delta (actual - estimate) | -5.66 | -10.36 |

| arm | run_id | cost_usd | price_tier | cache_hits |
|---|---|---|---|---|
| B_prompt | dev-B_prompt-20261124T085041Z-c70394a4 | 0.000000 | peak (derived from run_date; no stored price_tier) | {"embed": 527, "generate": 258, "rerank": 258, "retrieve": 527, "retrieve_dense": 527, "retrieve_sparse": 527, "split": 527} |
| V6 | dev-V6-20261124T085924Z-5ce58129 | 0.000000 | peak (derived from run_date; no stored price_tier) | {"embed": 527, "generate": 258, "rerank": 258, "retrieve": 527, "retrieve_dense": 527, "retrieve_sparse": 527, "split": 527} |
| V6_shadow | dev-V6_shadow-20261124T124726Z-d943f9b1 | 0.000000 | off_peak (derived from run_date; no stored price_tier) | {"embed": 527, "generate": 258, "ground": 222, "rerank": 258, "retrieve": 527, "retrieve_dense": 527, "retrieve_sparse": 527, "split": 527} |
| V3 | dev-V3-20261124T125551Z-77fe733f | 0.000000 | off_peak (derived from run_date; no stored price_tier) | {"embed": 527, "generate": 258, "rerank": 258, "retrieve": 527, "retrieve_dense": 527, "retrieve_sparse": 527, "split": 527} |
| B_thr | dev-B_thr-20261124T130419Z-59eac51b | 0.000000 | off_peak (derived from run_date; no stored price_tier) | {"embed": 527, "generate": 220, "rerank": 258, "retrieve": 527, "retrieve_dense": 527, "retrieve_sparse": 527, "split": 527} |
| V0 | dev-V0-20261124T131255Z-4c36a54c | 0.559208 | off_peak (derived from run_date; no stored price_tier) | {"embed": 527, "generate": 0, "retrieve": 0, "retrieve_dense": 0, "split": 527} |
| V5a | dev-V5a-20261124T134226Z-8510dcf6 | 0.000000 | off_peak (derived from run_date; no stored price_tier) | {"embed": 527, "generate": 258, "ground": 236, "rerank": 258, "retrieve": 527, "retrieve_dense": 527, "retrieve_sparse": 527, "split": 527} |
| V5b | dev-V5b-20261124T135105Z-105c620c | 0.000000 | off_peak (derived from run_date; no stored price_tier) | {"embed": 527, "generate": 258, "ground": 236, "rerank": 258, "retrieve": 527, "retrieve_dense": 527, "retrieve_sparse": 527, "split": 527} |
| B0 | dev-B0-20261124T135933Z-3cdeeafd | 0.084637 | off_peak (derived from run_date; no stored price_tier) | {"generate": 0, "split": 527} |

## Grading

ai_judge: not_available; sm1_claimable=false (no `agreement-<date>.json`).

No graded Claims: sm1: not_graded.

## Exclusions

- B_prompt retrieval_only: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- B_prompt stage_missing / context: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- B_prompt stage_missing / fused: 0
- B_prompt stage_missing / rerank: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- B_prompt exception_fact_unmapped: 1 (e2-004)
- B_prompt sm11_part_unmapped: 6 (v2-par-029:p1, w2-par-021:p1, w2-par-021:p2, w2-par-026:p1, w2-par-026:p2, w2-par-028:p2)
- V6 retrieval_only: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- V6 stage_missing / context: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- V6 stage_missing / fused: 0
- V6 stage_missing / rerank: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- V6 exception_fact_unmapped: 1 (e2-004)
- V6 sm11_part_unmapped: 6 (v2-par-029:p1, w2-par-021:p1, w2-par-021:p2, w2-par-026:p1, w2-par-026:p2, w2-par-028:p2)
- V6_shadow retrieval_only: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- V6_shadow stage_missing / context: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- V6_shadow stage_missing / fused: 0
- V6_shadow stage_missing / rerank: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- V6_shadow exception_fact_unmapped: 1 (e2-004)
- V6_shadow sm11_part_unmapped: 6 (v2-par-029:p1, w2-par-021:p1, w2-par-021:p2, w2-par-026:p1, w2-par-026:p2, w2-par-028:p2)
- V3 retrieval_only: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- V3 stage_missing / context: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- V3 stage_missing / fused: 0
- V3 stage_missing / rerank: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- V3 exception_fact_unmapped: 1 (e2-004)
- V3 sm11_part_unmapped: 6 (v2-par-029:p1, w2-par-021:p1, w2-par-021:p2, w2-par-026:p1, w2-par-026:p2, w2-par-028:p2)
- B_thr retrieval_only: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- B_thr stage_missing / context: 273 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+253))
- B_thr stage_missing / fused: 0
- B_thr stage_missing / rerank: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- B_thr choice_missing: 1 (alqac_0287)
- B_thr exception_fact_unmapped: 1 (e2-004)
- B_thr sm11_part_unmapped: 6 (v2-par-029:p1, w2-par-021:p1, w2-par-021:p2, w2-par-026:p1, w2-par-026:p2, w2-par-028:p2)
- V0 retrieval_only: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- V0 stage_missing / context: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- V0 stage_missing / fused: 0
- V0 stage_missing / rerank: 484 (alqac_0004, alqac_0008, alqac_0014, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, … (+464))
- V0 choice_missing: 1 (alqac_0347)
- V0 exception_fact_unmapped: 1 (e2-004)
- V0 sm11_part_unmapped: 6 (v2-par-029:p1, w2-par-021:p1, w2-par-021:p2, w2-par-026:p1, w2-par-026:p2, w2-par-028:p2)
- V5a retrieval_only: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- V5a stage_missing / context: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- V5a stage_missing / fused: 0
- V5a stage_missing / rerank: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- V5a exception_fact_unmapped: 1 (e2-004)
- V5a sm11_part_unmapped: 6 (v2-par-029:p1, w2-par-021:p1, w2-par-021:p2, w2-par-026:p1, w2-par-026:p2, w2-par-028:p2)
- V5b retrieval_only: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- V5b stage_missing / context: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- V5b stage_missing / fused: 0
- V5b stage_missing / rerank: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- V5b exception_fact_unmapped: 1 (e2-004)
- V5b sm11_part_unmapped: 6 (v2-par-029:p1, w2-par-021:p1, w2-par-021:p2, w2-par-026:p1, w2-par-026:p2, w2-par-028:p2)
- B0 retrieval_only: 269 (alqac_0004, alqac_0008, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, alqac_0071, … (+249))
- B0 stage_missing / context: 484 (alqac_0004, alqac_0008, alqac_0014, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, … (+464))
- B0 stage_missing / fused: 484 (alqac_0004, alqac_0008, alqac_0014, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, … (+464))
- B0 stage_missing / rerank: 484 (alqac_0004, alqac_0008, alqac_0014, alqac_0026, alqac_0027, alqac_0029, alqac_0033, alqac_0034, alqac_0036, alqac_0042, alqac_0045, alqac_0047, alqac_0048, alqac_0050, alqac_0051, alqac_0052, alqac_0056, alqac_0057, alqac_0065, alqac_0067, … (+464))
- B0 exception_fact_unmapped: 1 (e2-004)
- B0 sm11_part_unmapped: 6 (v2-par-029:p1, w2-par-021:p1, w2-par-021:p2, w2-par-026:p1, w2-par-026:p2, w2-par-028:p2)
