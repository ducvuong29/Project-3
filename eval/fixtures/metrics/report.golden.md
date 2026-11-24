# Evidence report

## Provenance

| run_id | rung | tier | corpus_version | config_hash | git_commit | question_set_sha256 |
|---|---|---|---|---|---|---|
| run-v3 | V3 | dev | corpus-v1 |  |  | abc |
| run-v5a | V5a | dev | corpus-v1 |  |  | abc |

## Retrieval per stage

| metric | arm | stratum | k/N | value | 95% CI | note |
|---|---|---|---|---|---|---|
| hit@5 | V3 | all\|stage=fused | 1/1 | 100.0% | [20.7%, 100.0%] |  |
| recall@5 | V3 | all\|stage=fused | n=1 | 1.000 | [1.000, 1.000] |  |
| mrr@5 | V3 | all\|stage=fused | n=1 | 0.500 | [0.500, 0.500] |  |
| hit@5 | V3 | type=everyday\|stage=fused | 1/1 | 100.0% | [20.7%, 100.0%] | descriptive |
| recall@5 | V3 | type=everyday\|stage=fused | n=1 | 1.000 | [1.000, 1.000] | descriptive |
| mrr@5 | V3 | type=everyday\|stage=fused | n=1 | 0.500 | [0.500, 0.500] | descriptive |
| hit@5 | V3 | all\|stage=rerank | 1/1 | 100.0% | [20.7%, 100.0%] |  |
| recall@5 | V3 | all\|stage=rerank | n=1 | 1.000 | [1.000, 1.000] |  |
| mrr@5 | V3 | all\|stage=rerank | n=1 | 1.000 | [1.000, 1.000] |  |
| hit@5 | V3 | type=everyday\|stage=rerank | 1/1 | 100.0% | [20.7%, 100.0%] | descriptive |
| recall@5 | V3 | type=everyday\|stage=rerank | n=1 | 1.000 | [1.000, 1.000] | descriptive |
| mrr@5 | V3 | type=everyday\|stage=rerank | n=1 | 1.000 | [1.000, 1.000] | descriptive |
| hit@5 | V3 | all\|stage=context | 1/1 | 100.0% | [20.7%, 100.0%] |  |
| recall@5 | V3 | all\|stage=context | n=1 | 1.000 | [1.000, 1.000] |  |
| mrr@5 | V3 | all\|stage=context | n=1 | 1.000 | [1.000, 1.000] |  |
| hit@5 | V3 | type=everyday\|stage=context | 1/1 | 100.0% | [20.7%, 100.0%] | descriptive |
| recall@5 | V3 | type=everyday\|stage=context | n=1 | 1.000 | [1.000, 1.000] | descriptive |
| mrr@5 | V3 | type=everyday\|stage=context | n=1 | 1.000 | [1.000, 1.000] | descriptive |
| hit@5 | V3 | all\|stage=dense\|stage_missing |  |  |  | descriptive |
| recall@5 | V3 | all\|stage=dense\|stage_missing |  |  |  | descriptive |
| mrr@5 | V3 | all\|stage=dense\|stage_missing |  |  |  | descriptive |
| hit@5 | V3 | all\|stage=sparse\|stage_missing |  |  |  | descriptive |
| recall@5 | V3 | all\|stage=sparse\|stage_missing |  |  |  | descriptive |
| mrr@5 | V3 | all\|stage=sparse\|stage_missing |  |  |  | descriptive |
| hit@5 | V5a | all\|stage=fused | 1/1 | 100.0% | [20.7%, 100.0%] |  |
| recall@5 | V5a | all\|stage=fused | n=1 | 1.000 | [1.000, 1.000] |  |
| mrr@5 | V5a | all\|stage=fused | n=1 | 0.500 | [0.500, 0.500] |  |
| hit@5 | V5a | type=everyday\|stage=fused | 1/1 | 100.0% | [20.7%, 100.0%] | descriptive |
| recall@5 | V5a | type=everyday\|stage=fused | n=1 | 1.000 | [1.000, 1.000] | descriptive |
| mrr@5 | V5a | type=everyday\|stage=fused | n=1 | 0.500 | [0.500, 0.500] | descriptive |
| hit@5 | V5a | all\|stage=rerank | 1/1 | 100.0% | [20.7%, 100.0%] |  |
| recall@5 | V5a | all\|stage=rerank | n=1 | 1.000 | [1.000, 1.000] |  |
| mrr@5 | V5a | all\|stage=rerank | n=1 | 1.000 | [1.000, 1.000] |  |
| hit@5 | V5a | type=everyday\|stage=rerank | 1/1 | 100.0% | [20.7%, 100.0%] | descriptive |
| recall@5 | V5a | type=everyday\|stage=rerank | n=1 | 1.000 | [1.000, 1.000] | descriptive |
| mrr@5 | V5a | type=everyday\|stage=rerank | n=1 | 1.000 | [1.000, 1.000] | descriptive |
| hit@5 | V5a | all\|stage=context | 1/1 | 100.0% | [20.7%, 100.0%] |  |
| recall@5 | V5a | all\|stage=context | n=1 | 1.000 | [1.000, 1.000] |  |
| mrr@5 | V5a | all\|stage=context | n=1 | 1.000 | [1.000, 1.000] |  |
| hit@5 | V5a | type=everyday\|stage=context | 1/1 | 100.0% | [20.7%, 100.0%] | descriptive |
| recall@5 | V5a | type=everyday\|stage=context | n=1 | 1.000 | [1.000, 1.000] | descriptive |
| mrr@5 | V5a | type=everyday\|stage=context | n=1 | 1.000 | [1.000, 1.000] | descriptive |
| hit@5 | V5a | all\|stage=dense\|stage_missing |  |  |  | descriptive |
| recall@5 | V5a | all\|stage=dense\|stage_missing |  |  |  | descriptive |
| mrr@5 | V5a | all\|stage=dense\|stage_missing |  |  |  | descriptive |
| hit@5 | V5a | all\|stage=sparse\|stage_missing |  |  |  | descriptive |
| recall@5 | V5a | all\|stage=sparse\|stage_missing |  |  |  | descriptive |
| mrr@5 | V5a | all\|stage=sparse\|stage_missing |  |  |  | descriptive |

## Answer status (3x3 matrix, refusals, TF/MC)

| metric | arm | stratum | k/N | value | 95% CI | note |
|---|---|---|---|---|---|---|
| matrix | V3 | gold=answerable\|status=fully | 2/5 | 40.0% |  | descriptive |
| matrix | V3 | gold=answerable\|status=partial | 1/5 | 20.0% |  | descriptive |
| matrix | V3 | gold=answerable\|status=refused | 2/5 | 40.0% |  | descriptive |
| matrix | V3 | gold=unanswerable\|status=fully | 1/2 | 50.0% |  | descriptive |
| matrix | V3 | gold=unanswerable\|status=partial | 0/2, upper bound ≈ 3/2 | 0.0% |  | descriptive |
| matrix | V3 | gold=unanswerable\|status=refused | 1/2 | 50.0% |  | descriptive |
| matrix | V3 | gold=partial\|status=fully | 0/1, upper bound ≈ 3/1 | 0.0% |  | descriptive |
| matrix | V3 | gold=partial\|status=partial | 0/1, upper bound ≈ 3/1 | 0.0% |  | descriptive |
| matrix | V3 | gold=partial\|status=refused | 1/1 | 100.0% |  | descriptive |
| SM-2 | V3 | all | 1/2 | 50.0% | [9.5%, 90.5%] |  |
| SM-2 | V3 | domain=civil_family | 0/0 |  |  | descriptive |
| leakage | V3 | all | 1/2 | 50.0% | [9.5%, 90.5%] |  |
| SM-C1 | V3 | all | 2/5 | 40.0% | [11.8%, 76.9%] |  |
| partial_refused | V3 | all | 1/1 | 100.0% | [20.7%, 100.0%] | descriptive |
| tf_mc_exact | V3 | all | 1/2 | 50.0% | [9.5%, 90.5%] |  |
| tf_mc_exact | V3 | type=true_false | 1/1 | 100.0% | [20.7%, 100.0%] | descriptive |
| tf_mc_exact | V3 | type=multiple_choice | 0/1, upper bound ≈ 3/1 | 0.0% | [0.0%, 79.3%] | descriptive |
| SM-C2 | V3 | all | 1/9 | 11.1% | [2.0%, 43.5%] | descriptive |
| SM-C3_chars_mean | V3 | all | n=9 | 8.333 |  | descriptive |
| SM-C3_chars_median | V3 | all | n=9 | 5.000 |  | descriptive |
| SM-C3_claims_mean | V3 | all | n=9 | 0.556 |  | descriptive |
| SM-C3_claims_median | V3 | all | n=9 | 1.000 |  | descriptive |
| matrix | V5a | gold=answerable\|status=fully | 3/5 | 60.0% |  | descriptive |
| matrix | V5a | gold=answerable\|status=partial | 1/5 | 20.0% |  | descriptive |
| matrix | V5a | gold=answerable\|status=refused | 1/5 | 20.0% |  | descriptive |
| matrix | V5a | gold=unanswerable\|status=fully | 1/2 | 50.0% |  | descriptive |
| matrix | V5a | gold=unanswerable\|status=partial | 0/2, upper bound ≈ 3/2 | 0.0% |  | descriptive |
| matrix | V5a | gold=unanswerable\|status=refused | 1/2 | 50.0% |  | descriptive |
| matrix | V5a | gold=partial\|status=fully | 0/1, upper bound ≈ 3/1 | 0.0% |  | descriptive |
| matrix | V5a | gold=partial\|status=partial | 0/1, upper bound ≈ 3/1 | 0.0% |  | descriptive |
| matrix | V5a | gold=partial\|status=refused | 1/1 | 100.0% |  | descriptive |
| SM-2 | V5a | all | 1/2 | 50.0% | [9.5%, 90.5%] |  |
| SM-2 | V5a | domain=civil_family | 0/0 |  |  | descriptive |
| leakage | V5a | all | 1/2 | 50.0% | [9.5%, 90.5%] |  |
| SM-C1 | V5a | all | 1/5 | 20.0% | [3.6%, 62.4%] |  |
| partial_refused | V5a | all | 1/1 | 100.0% | [20.7%, 100.0%] | descriptive |
| tf_mc_exact | V5a | all | 1/2 | 50.0% | [9.5%, 90.5%] |  |
| tf_mc_exact | V5a | type=true_false | 1/1 | 100.0% | [20.7%, 100.0%] | descriptive |
| tf_mc_exact | V5a | type=multiple_choice | 0/1, upper bound ≈ 3/1 | 0.0% | [0.0%, 79.3%] | descriptive |
| SM-C2 | V5a | all | 1/9 | 11.1% | [2.0%, 43.5%] | descriptive |
| SM-C3_chars_mean | V5a | all | n=9 | 11.111 |  | descriptive |
| SM-C3_chars_median | V5a | all | n=9 | 7.000 |  | descriptive |
| SM-C3_claims_mean | V5a | all | n=9 | 0.667 |  | descriptive |
| SM-C3_claims_median | V5a | all | n=9 | 1.000 |  | descriptive |

## SM-1 (unsupported Claim rate)

sm1: not_graded

## Key facts (SM-8, SM-12)

| metric | arm | stratum | k/N | value | 95% CI | note |
|---|---|---|---|---|---|---|
| SM-8 | V3 | all | 1/3 | 33.3% | [6.1%, 79.2%] | descriptive |
| SM-8 | V3 | status=fully | 1/1 | 100.0% | [20.7%, 100.0%] | descriptive |
| SM-8 | V3 | status=partial | 0/0 |  |  | descriptive |
| SM-8 | V3 | status=refused | 0/2, upper bound ≈ 3/2 | 0.0% | [0.0%, 65.8%] | descriptive |
| SM-12 | V3 | all | 2/4 | 50.0% | [0.0%, 100.0%] |  |
| SM-8 | V5a | all | 2/3 | 66.7% | [20.8%, 93.9%] | descriptive |
| SM-8 | V5a | status=fully | 2/2 | 100.0% | [34.2%, 100.0%] | descriptive |
| SM-8 | V5a | status=partial | 0/0 |  |  | descriptive |
| SM-8 | V5a | status=refused | 0/1, upper bound ≈ 3/1 | 0.0% | [0.0%, 79.3%] | descriptive |
| SM-12 | V5a | all | 3/4 | 75.0% | [0.0%, 100.0%] |  |

keyfact_judge: not_available (script rows only)

## Citations, SM-6, SM-7

| metric | arm | stratum | k/N | value | 95% CI | note |
|---|---|---|---|---|---|---|
| citation_precision | V3 | all | 1/1 | 100.0% | [20.7%, 100.0%] |  |
| citation_recall | V3 | all | 1/7 | 14.3% | [2.6%, 51.3%] |  |
| SM-6 | V3 | all | 0/1, upper bound ≈ 3/1 | 0.0% | [0.0%, 79.3%] |  |
| citations_hitting_distractor | V3 | version | 0/0 |  |  | descriptive |
| SM-7 | V3 | all\|baseline | 0/0 |  |  |  |
| citation_precision | V5a | all | 1/1 | 100.0% | [20.7%, 100.0%] |  |
| citation_recall | V5a | all | 1/7 | 14.3% | [2.6%, 51.3%] |  |
| SM-6 | V5a | all | 0/1, upper bound ≈ 3/1 | 0.0% | [0.0%, 79.3%] |  |
| citations_hitting_distractor | V5a | version | 0/0 |  |  | descriptive |
| SM-7 | V5a | all\|baseline | 0/0 |  |  |  |

## Parts (SM-10, SM-11, SM-12)

| metric | arm | stratum | k/N | value | 95% CI | note |
|---|---|---|---|---|---|---|
| SM-11 | V3 | all | 1/5 | 20.0% | [3.6%, 62.4%] |  |
| SM-11_claim_dropped | V3 | all | 1/5 | 20.0% | [3.6%, 62.4%] |  |
| SM-11 | V5a | all | 0/5, upper bound ≈ 3/5 | 0.0% | [0.0%, 43.4%] |  |
| SM-11_claim_dropped | V5a | all | 1/5 | 20.0% | [3.6%, 62.4%] |  |

## Paired comparisons

### V3 vs V5a (dev, preregistered=true; runs run-v3, run-v5a)

| metric | stratum | n | diff (second - first) | 95% CI | a_only/b_only | p | n_dropped | note |
|---|---|---|---|---|---|---|---|---|
| hit@5 | all\|stage=fused | 1 | +0.000 | [0.000, 0.000] | 0/0 | 1.0000 | 0 |  |
| recall@5 | all\|stage=fused | 1 | +0.000 | [0.000, 0.000] |  |  | 0 |  |
| mrr@5 | all\|stage=fused | 1 | +0.000 | [0.000, 0.000] |  |  | 0 |  |
| hit@5 | all\|stage=rerank | 1 | +0.000 | [0.000, 0.000] | 0/0 | 1.0000 | 0 |  |
| recall@5 | all\|stage=rerank | 1 | +0.000 | [0.000, 0.000] |  |  | 0 |  |
| mrr@5 | all\|stage=rerank | 1 | +0.000 | [0.000, 0.000] |  |  | 0 |  |
| hit@5 | all\|stage=context | 1 | +0.000 | [0.000, 0.000] | 0/0 | 1.0000 | 0 |  |
| recall@5 | all\|stage=context | 1 | +0.000 | [0.000, 0.000] |  |  | 0 |  |
| mrr@5 | all\|stage=context | 1 | +0.000 | [0.000, 0.000] |  |  | 0 |  |
| SM-2 | all | 2 | +0.000 | [0.000, 0.000] | 0/0 | 1.0000 | 0 |  |
| SM-C1 | all | 5 | -0.200 | [-0.600, 0.000] | 1/0 | 1.0000 | 0 |  |
| SM-11 | all | 5 | -0.200 | [-0.600, 0.000] | 1/0 | 1.0000 | 0 |  |
| SM-12 | all | 3 | +0.250 | [0.000, 1.000] |  | 0.5944 | 0 |  |
| SM-8 | all | 3 | +0.333 | [0.000, 1.000] | 0/1 | 1.0000 | 0 | descriptive |
| tf_mc_exact | all | 2 | +0.000 | [0.000, 0.000] | 0/0 | 1.0000 | 0 | descriptive |
| SM-C2 | all | 9 | +0.000 | [0.000, 0.000] | 0/0 | 1.0000 | 0 | descriptive |

## Grading

ai_judge: not_available; sm1_claimable=false (no `agreement-<date>.json`).

No graded Claims: sm1: not_graded.

## RAGAS

ragas: moved_to_thesis_phase

## B1 manual case study

b1: not_available

## Exclusions

- V3 retrieval_only: 1 (ro)
- V3 parse_failures / ground: 1 (pf)
- V3 errors / internal: 1 (e1)
- V3 stage_missing / context: 8 (a2, e1, p1, pf, ro, t1, t2, t3)
- V3 stage_missing / fused: 8 (a2, e1, p1, pf, ro, t1, t2, t3)
- V3 stage_missing / rerank: 8 (a2, e1, p1, pf, ro, t1, t2, t3)
- V3 choice_missing: 1 (t3)
- V5a retrieval_only: 1 (ro)
- V5a parse_failures / ground: 1 (pf)
- V5a errors / internal: 1 (e1)
- V5a stage_missing / context: 8 (a2, e1, p1, pf, ro, t1, t2, t3)
- V5a stage_missing / fused: 8 (a2, e1, p1, pf, ro, t1, t2, t3)
- V5a stage_missing / rerank: 8 (a2, e1, p1, pf, ro, t1, t2, t3)
- V5a choice_missing: 1 (t3)
