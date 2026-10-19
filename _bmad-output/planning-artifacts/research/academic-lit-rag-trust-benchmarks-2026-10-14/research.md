---
title: 'academic-lit research: RAG trust benchmarks and free-tier stack limits'
type: 'academic-lit'
topic: 'Published hallucination, abstention, citation and retrieval numbers; Supabase/Vercel limits'
decision: 'Set evidence-based quality targets stricter than the published baseline; confirm free-tier stack'
source: 'run'
status: complete
preset: 'standard'
validation: 'normal'
created: '2026-10-14'
updated: '2026-10-14'
---

# Academic-lit research: RAG trust benchmarks and stack limits

**Decision this research serves:** set numeric targets for the Vietnamese legal RAG that are grounded in published results and stricter than them. Confirm the free-tier stack.

## Executive summary

- **Legal RAG still hallucinates a lot.**
  - Commercial legal research tools hallucinate on 17–33% of responses [1].
  - The best research legal RAG systems in 2026 are below 10% per response; the worst are near 50% [2].
- **Abstention is unsolved.** The best negative-rejection rate in RGB is 45% [3]. AbstentionBench reports that scale does not fix it [3b].
- **Citation quality is limited.** The best ALCE citation recall/precision is about 85/82 on ASQA [4].
- **Vietnamese legal retrieval** (VLSP 2025 DRILL, 59,636 documents) tops out at a recall of about 0.74–0.77. The BM25 + bge-reranker baseline reaches 0.63 [5].
- **The stack fits the free tier** with care: 500 MB DB, a pause after 7 days, HNSW up to 2,000 dims with `vector` [6]. Vercel Hobby allows 300 s functions and non-commercial use only [7].

## Targets (dev set, final ladder rung)

| Metric | Published baseline | Target | Why stricter / why feasible |
|---|---|---|---|
| Hallucination, per response (any claim shown as supported but unsupported) | 17–33% commercial [1]; best research below 10% [2] | **≤ 5%** | Half the best published legal RAG. Feasible because V5 gates every claim and the system may refuse. A per-claim rate is reported as secondary |
| Correct refusal on unanswerable | best 45% (RGB, model alone) [3] | **≥ 16/18 dev (≈ 89%), ≥ 30/35 dev+test (≈ 86%)** | The system refuses using retrieval scores plus a grounding check, not the model's own judgement |
| False refusal on answerable | no comparable number found | **≤ 10%** | Principle: errors cost asymmetrically. A wrong answer costs about twice as much as a false refusal, so this target is twice the hallucination target |
| Citation precision (cited article supports the claim) | best ≈ 82% (ALCE) [4] | **≥ 90%** | Unsupported citations are dropped by V5 |
| Retrieval Recall@5, article level | VLSP best ≈ 0.74–0.77; two-stage baseline 0.63 [5] | **≥ 0.80**, and a clear gain over V0 | The corpus is about 1,000× smaller than DRILL's. The metrics are not directly comparable, so this is a sanity bar |
| Repealed-law citation without a version signal | n/a | **0** | Enforced by metadata (by design) |
| Answer accuracy | n/a | report only | Expert ALQAC difficulty is uneven |

Caveats:
- Each published number uses a different definition of a hallucination: per response vs per summary, and incorrect vs ungrounded. Vectara's 2–3% [8] is a summarization floor and is not comparable.
- RGB and ALCE use 2023-era models.
- The targets are pre-registered. They may be revised once after V0, with the reason recorded.

## Stack findings

- **Supabase Free:** 500 MB DB, 500 MB RAM, 2 projects, pause after 7 days of low activity. HNSW needs pgvector ≥ 0.7. It supports up to 2,000 dims with `vector` and 4,000 with `halfvec`. The hybrid-search guide uses RRF (k = 50) [6].
- **Keyword search:** there is no Vietnamese full-text config. BM25 (`pg_search`) is not an installable extension on Supabase. Use the `simple` config. Do not use `unaccent`, because stripping tones merges distinct words (unverified). Test `pg_trgm`.
- **Storage:** about 4 bytes per dimension for `vector` and 2 bytes for `halfvec` (unverified; check the pgvector README). Use 1024 dims and `halfvec`, keep one experiment table at a time, and drop old ones.
- **Vercel Hobby:** 300 s max function duration, non-commercial use only [7]. Fine for a thesis.

## Open questions

- CRAG, the "Know Your Limits" survey, RAGTruth per-model rates, ALQAC score tables, and Zalo legal retrieval results were not retrieved.
- No credible production RAGAS faithfulness numbers were found.

## Sources (accessed 2026-10-14)

1. Magesh et al., Hallucination-Free? — https://arxiv.org/abs/2405.20362 (JELS 22, 2025-06)
2. Das, Abualhaija, Bianculli, How Much Do Legal RAG Systems Still Hallucinate? — https://arxiv.org/abs/2608.14210
3. RGB — https://arxiv.org/abs/2309.01431 ; 3b. AbstentionBench — https://arxiv.org/abs/2506.09038
4. ALCE — https://arxiv.org/abs/2305.14627
5. VLSP 2025 DRILL overview — https://aclanthology.org/2025.vlsp-1.16
6. Supabase pricing / HNSW / hybrid search — https://supabase.com/pricing ; https://supabase.com/docs/guides/ai/vector-indexes/hnsw-indexes ; https://supabase.com/docs/guides/ai/hybrid-search
7. Vercel Hobby — https://vercel.com/docs/plans/hobby
8. Vectara HHEM leaderboard — https://github.com/vectara/hallucination-leaderboard
