# Evidence report

## Provenance

| run_id | rung | tier | corpus_version | config_hash | git_commit | question_set_sha256 |
|---|---|---|---|---|---|---|
| run-v3 | V3 | dev | corpus-v1 |  |  | abc |
| run-parts | V5b | dev | corpus-v1 |  |  | abc |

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
| hit@5 | V5b | all\|stage=fused | 0/0 |  |  |  |
| recall@5 | V5b | all\|stage=fused | n=0 |  |  |  |
| mrr@5 | V5b | all\|stage=fused | n=0 |  |  |  |
| hit@5 | V5b | all\|stage=rerank | 0/0 |  |  |  |
| recall@5 | V5b | all\|stage=rerank | n=0 |  |  |  |
| mrr@5 | V5b | all\|stage=rerank | n=0 |  |  |  |
| hit@5 | V5b | all\|stage=context | 0/0 |  |  |  |
| recall@5 | V5b | all\|stage=context | n=0 |  |  |  |
| mrr@5 | V5b | all\|stage=context | n=0 |  |  |  |
| hit@5 | V5b | all\|stage=dense\|stage_missing |  |  |  | descriptive |
| recall@5 | V5b | all\|stage=dense\|stage_missing |  |  |  | descriptive |
| mrr@5 | V5b | all\|stage=dense\|stage_missing |  |  |  | descriptive |
| hit@5 | V5b | all\|stage=sparse\|stage_missing |  |  |  | descriptive |
| recall@5 | V5b | all\|stage=sparse\|stage_missing |  |  |  | descriptive |
| mrr@5 | V5b | all\|stage=sparse\|stage_missing |  |  |  | descriptive |

## Answer status (3x3 matrix, refusals, TF/MC)

| metric | arm | stratum | k/N | value | 95% CI | note |
|---|---|---|---|---|---|---|
| matrix | V3 | gold=answerable\|status=fully | 3/5 | 60.0% |  | descriptive |
| matrix | V3 | gold=answerable\|status=partial | 1/5 | 20.0% |  | descriptive |
| matrix | V3 | gold=answerable\|status=refused | 1/5 | 20.0% |  | descriptive |
| matrix | V3 | gold=unanswerable\|status=fully | 1/2 | 50.0% |  | descriptive |
| matrix | V3 | gold=unanswerable\|status=partial | 0/2, upper bound ≈ 3/2 | 0.0% |  | descriptive |
| matrix | V3 | gold=unanswerable\|status=refused | 1/2 | 50.0% |  | descriptive |
| matrix | V3 | gold=partial\|status=fully | 1/1 | 100.0% |  | descriptive |
| matrix | V3 | gold=partial\|status=partial | 0/1, upper bound ≈ 3/1 | 0.0% |  | descriptive |
| matrix | V3 | gold=partial\|status=refused | 0/1, upper bound ≈ 3/1 | 0.0% |  | descriptive |
| SM-2 | V3 | all | 1/2 | 50.0% | [9.5%, 90.5%] |  |
| SM-2 | V3 | domain=civil_family | 0/0 |  |  | descriptive |
| leakage | V3 | all | 1/2 | 50.0% | [9.5%, 90.5%] |  |
| SM-C1 | V3 | all | 1/5 | 20.0% | [3.6%, 62.4%] |  |
| partial_refused | V3 | all | 0/1, upper bound ≈ 3/1 | 0.0% | [0.0%, 79.3%] | descriptive |
| tf_mc_exact | V3 | all | 1/2 | 50.0% | [9.5%, 90.5%] |  |
| tf_mc_exact | V3 | type=true_false | 1/1 | 100.0% | [20.7%, 100.0%] | descriptive |
| tf_mc_exact | V3 | type=multiple_choice | 0/1, upper bound ≈ 3/1 | 0.0% | [0.0%, 79.3%] | descriptive |
| SM-C2 | V3 | all | 1/9 | 11.1% | [2.0%, 43.5%] | descriptive |
| SM-C3_chars_mean | V3 | all | n=9 | 11.889 |  | descriptive |
| SM-C3_chars_median | V3 | all | n=9 | 8.000 |  | descriptive |
| SM-C3_claims_mean | V3 | all | n=9 | 0.778 |  | descriptive |
| SM-C3_claims_median | V3 | all | n=9 | 1.000 |  | descriptive |
| matrix | V5b | gold=answerable\|status=fully | 0/0 |  |  | descriptive |
| matrix | V5b | gold=answerable\|status=partial | 0/0 |  |  | descriptive |
| matrix | V5b | gold=answerable\|status=refused | 0/0 |  |  | descriptive |
| matrix | V5b | gold=unanswerable\|status=fully | 0/0 |  |  | descriptive |
| matrix | V5b | gold=unanswerable\|status=partial | 0/0 |  |  | descriptive |
| matrix | V5b | gold=unanswerable\|status=refused | 0/0 |  |  | descriptive |
| matrix | V5b | gold=partial\|status=fully | 0/1, upper bound ≈ 3/1 | 0.0% |  | descriptive |
| matrix | V5b | gold=partial\|status=partial | 1/1 | 100.0% |  | descriptive |
| matrix | V5b | gold=partial\|status=refused | 0/1, upper bound ≈ 3/1 | 0.0% |  | descriptive |
| SM-2 | V5b | all | 0/0 |  |  |  |
| SM-2 | V5b | domain=civil_family | 0/0 |  |  | descriptive |
| leakage | V5b | all | 0/0 |  |  |  |
| SM-C1 | V5b | all | 0/0 |  |  |  |
| partial_refused | V5b | all | 0/1, upper bound ≈ 3/1 | 0.0% | [0.0%, 79.3%] | descriptive |
| tf_mc_exact | V5b | all | 0/0 |  |  |  |
| tf_mc_exact | V5b | type=true_false | 0/0 |  |  | descriptive |
| tf_mc_exact | V5b | type=multiple_choice | 0/0 |  |  | descriptive |
| SM-C2 | V5b | all | 1/1 | 100.0% | [20.7%, 100.0%] | descriptive |
| SM-C3_chars_mean | V5b | all | n=1 | 92.000 |  | descriptive |
| SM-C3_chars_median | V5b | all | n=1 | 92.000 |  | descriptive |
| SM-C3_claims_mean | V5b | all | n=1 | 3.000 |  | descriptive |
| SM-C3_claims_median | V5b | all | n=1 | 3.000 |  | descriptive |

## SM-1 (unsupported Claim rate)

| metric | arm | stratum | k/N | value | 95% CI | note |
|---|---|---|---|---|---|---|
| SM-1 | V3 | all\|ai_graded_claims=3\|human_calibrated=1 | 1/3 | 33.3% | [6.1%, 79.2%] |  |

- V3: claimed=false; parse-failure items excluded: 1 (pf)

## Key facts (SM-8, SM-12)

| metric | arm | stratum | k/N | value | 95% CI | note |
|---|---|---|---|---|---|---|
| SM-8 | V3 | all | 1/3 | 33.3% | [6.1%, 79.2%] | descriptive |
| SM-8 | V3 | status=fully | 1/3 | 33.3% | [6.1%, 79.2%] | descriptive |
| SM-8 | V3 | status=partial | 0/0 |  |  | descriptive |
| SM-8 | V3 | status=refused | 0/0 |  |  | descriptive |
| SM-12 | V3 | all | 2/4 | 50.0% | [0.0%, 100.0%] |  |
| SM-8 | V3 | all\|judge | 2/3 | 66.7% | [20.8%, 93.9%] | descriptive |
| SM-12 | V3 | all\|judge | 3/4 | 75.0% | [50.0%, 100.0%] |  |
| keyfact_disagreements | V3 | all\|judge | 3/4 | 75.0% | [30.1%, 95.4%] | descriptive |
| keyfact_human_resolved | V3 | all\|judge | 1/3 | 33.3% | [6.1%, 79.2%] | descriptive |
| SM-8 | V5b | all | 0/0 |  |  | descriptive |
| SM-8 | V5b | status=fully | 0/0 |  |  | descriptive |
| SM-8 | V5b | status=partial | 0/0 |  |  | descriptive |
| SM-8 | V5b | status=refused | 0/0 |  |  | descriptive |
| SM-12 | V5b | all | 0/0 |  |  |  |

## Citations, SM-6, SM-7

| metric | arm | stratum | k/N | value | 95% CI | note |
|---|---|---|---|---|---|---|
| citation_precision | V3 | all | 1/1 | 100.0% | [20.7%, 100.0%] |  |
| citation_recall | V3 | all | 1/7 | 14.3% | [2.6%, 51.3%] |  |
| SM-6 | V3 | all | 0/1, upper bound ≈ 3/1 | 0.0% | [0.0%, 79.3%] |  |
| citations_hitting_distractor | V3 | version | 0/0 |  |  | descriptive |
| SM-7 | V3 | all\|baseline | 0/0 |  |  |  |
| citation_precision | V5b | all | 0/0 |  |  |  |
| citation_recall | V5b | all | 0/1, upper bound ≈ 3/1 | 0.0% | [0.0%, 79.3%] |  |
| SM-6 | V5b | all | 0/0 |  |  |  |
| citations_hitting_distractor | V5b | version | 0/0 |  |  | descriptive |
| SM-7 | V5b | all\|baseline | 0/0 |  |  |  |

## Parts (SM-10, SM-11, SM-12)

| metric | arm | stratum | k/N | value | 95% CI | note |
|---|---|---|---|---|---|---|
| SM-11 | V3 | all | 1/5 | 20.0% | [3.6%, 62.4%] |  |
| SM-11_claim_dropped | V3 | all | 1/5 | 20.0% | [3.6%, 62.4%] |  |
| SM-11 | V5b | all | 0/0 |  |  |  |
| SM-11_claim_dropped | V5b | all | 0/0 |  |  |  |
| SM-10_split | V5b | all\|parts | 1/3 | 33.3% | [6.1%, 79.2%] | descriptive |
| SM-10_attribution | V5b | all\|parts | 1/2 | 50.0% | [9.5%, 90.5%] | descriptive |
| SM-11_part | V5b | all\|parts | 1/2 | 50.0% | [9.5%, 90.5%] |  |
| SM-11_part_claim_dropped | V5b | all\|parts | 0/2, upper bound ≈ 3/2 | 0.0% | [0.0%, 65.8%] |  |

SM-10 alignment (descriptive; for the human check):

| arm | question_id | gold_part_id | system_part_id | overlap | candidates |
|---|---|---|---|---|---|
| V5b | g1 | p1 | s1 | 1.00 | 1 |
| V5b | g1 | p2 | s2 | 1.00 | 2 |
| V5b | g1 | p3 | unmapped | 0.00 | 0 |

## Paired comparisons

No `*.compare.json` supplied.

## Grading

- judge_calibrated=true
- kappa=0.7
- sm1_claimable=false

- V3: AI-judged, human-calibrated on 1 Claims; ai_graded_claims=3; human_graded_claims=1 (counted apart, never summed); sm1_claimable=false; claimed=false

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
- V5b retrieval_only: 0
- V5b stage_missing / context: 1 (g1)
- V5b stage_missing / fused: 1 (g1)
- V5b stage_missing / rerank: 1 (g1)
- V5b sm11_part_unmapped: 1 (g1:p3)
