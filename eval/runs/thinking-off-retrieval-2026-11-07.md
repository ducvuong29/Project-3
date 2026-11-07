# thinking-off-retrieval-2026-11-07

Descriptive paired candidate minus baseline V3 rerank Dev comparison.

Rule: MRR and Recall@5 mean delta >= -0.01; 0 failed and 0 degraded candidate items.

Paired n=484; candidate failed=0; candidate degraded=0.
Outcome: **accepted**

| Metric | Mean delta | Wins | Losses | Ties |
|---|---:|---:|---:|---:|
| recall | 0.005509641873278236 | 8 | 5 | 471 |
| mrr | -0.002307162534435262 | 6 | 6 | 472 |

| Run | rerank_ms p50 | rerank_ms p95 | llm_tokens p50 | llm_tokens p95 | llm_tokens total |
|---|---:|---:|---:|---:|---:|
| baseline | 2676 | 7788 | 644 | 3362 | 511950 |
| candidate | 2832 | 8951 | 396 | 618 | 203020 |

| Run | git_commit | config_hash |
|---|---|---|
| baseline | 7b62a87fbd2584a1c0789298a50ec4657c8dc71b | af6d6327fa3aded24fb7ba6e0924732fb52ac07647621fdcebfea7e1aa668445 |
| candidate | d5128e98158b1074b07427d45e34e60940a78f17 | 6cbe8d9e7735090476f8eb92c62434a48ab6817d12194692a748806c5919c908 |
