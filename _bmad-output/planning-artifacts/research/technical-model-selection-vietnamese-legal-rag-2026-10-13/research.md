---
title: 'technical research: model selection for Vietnamese legal RAG'
type: 'technical'
topic: 'Embedding, rerank, generator and grounding-checker models'
decision: 'Pick API models for each role; shortlist for in-house Recall/MRR bake-off'
source: 'run'
status: complete
preset: 'standard'
validation: 'normal'
created: '2026-10-13'
updated: '2026-10-13'
---

# Technical research: model selection for Vietnamese legal RAG

**Decision this research serves:** choose API models for embedding, rerank, answer generation/query rewrite, and the runtime grounding checker. The evaluation judge is out of scope (human + Claude).

## Executive summary

- **Cost does not decide anything.** Embedding the whole corpus costs under $1 with any candidate. Reranking is about $0.5–3/month at dev volume. A 50-question smoke run costs under $1 on DeepSeek or OpenAI nano models [1][2][3][4].
- **Quality evidence for Vietnamese per model is thin.** VN-MTEB, VLegal-Bench and VLSP DRiLL exist, but per-model scores were not retrievable. The final pick must come from an in-house bake-off on the dev set.
- **Pick:**
  - Generator and rewriter: `deepseek-flash`.
  - Grounding checker: `gpt-5.4-nano` (Structured Outputs, cross-family).
  - Embedding: bake-off between Qwen3-Embedding-8B (truncated to ≤2000 dims) and BGE-M3, with OpenAI `text-embedding-3-large` as the reference.
  - Rerank: bake-off between hosted bge-reranker-v2-m3 and Voyage rerank-2.5, with RRF-only as the baseline.

## Requirements frame

- **Hard gates:** API-hosted; Vietnamese support; vectors ≤2000 dims (pgvector HNSW); callable from Node/TS.
- **Weights:** Vietnamese/legal quality 40%, cost 25% (token-heavy roles go to DeepSeek), latency 15%, determinism and JSON reliability 10%, vendor risk 10%.

## Embedding

| Candidate | Price /1M | Dims | Evidence |
|---|---|---|---|
| Qwen3-Embedding-8B (DeepInfra) | $0.01 | 32–4096 (MRL, truncate to 1024–1536) | Vendor claims MTEB multilingual 70.58 [3]; a VN legal LoRA fine-tune exists |
| BGE-M3 (DeepInfra) | $0.01 | 1024 | Multilingual, dense+sparse, 8k ctx [3] |
| OpenAI text-embedding-3-large | ≤$0.13 | 3072 (truncatable) | No VN numbers retrieved |
| Voyage-4 / Gemini Embedding 2 / Jina v5 | $0.06 / $0.20 / n/a | n/a / n/a / 1024 | No VN numbers retrieved |

Cohere Embed showed only dedicated hosting on its pricing page, so it was cut (unverified).

## Rerank

| Option | Cost (~6k queries/mo) | Latency | Quality evidence | Complexity |
|---|---|---|---|---|
| RRF only | $0 | ~0 | Normalized RRF works for VN legal (abstract only) | Lowest |
| Hosted bge-reranker-v2-m3 | ~$0.5 | ~100s ms (unverified) | VN fine-tune: legal acc@1 0.79 vs 0.57 embedder-only [5] | Low |
| Voyage rerank-2.5 / lite | $1–3, inside the 200M free tokens [4] | unverified | VN not documented | Low |
| Cohere rerank v4 | per-search price unverified | unverified | officially multilingual | Low |
| Jina reranker v3.5 | free tier, then per-token | ~156 ms/100 docs (vendor) | multilingual; CC-BY-NC license | Low |
| LLM reranker (DeepSeek) | low $, but seconds of latency | seconds | RankGPT strong on BEIR with GPT-4-class models | Medium (parsing, fallback) |
| Local CPU cross-encoder | $0 | likely slow (unverified) | — | High |

## LLMs

| Model | In / cached / out $/1M | Context | JSON |
|---|---|---|---|
| deepseek-flash (peak; off-peak is half) | 0.30 / 0.006 / 1.20 | 1M | json_object, no strict schema; may return empty content |
| deepseek-v4-pro (peak) | 1.32 / 0.044 / 3.96 | 1M | json_object |
| gpt-5.4-nano | 0.20 / 0.02 / 1.25 | 400K | Structured Outputs |
| gpt-5-mini | 0.25 / 0.025 / 2.00 | n/a | n/a |

Sources: [1], [2]. MiniCheck shows that small dedicated checkers can match GPT-4 on grounding checks at much lower cost (medium confidence). No Vietnamese evidence was found.

## Verdict

- **Generator and rewriter:** `deepseek-flash`, run off-peak for batch eval. Runner-up: `deepseek-v4-pro` if answer quality fails on the dev set.
- **Grounding checker:** `gpt-5.4-nano`, chosen because it is cross-family and has strict JSON. Runner-up: `gpt-5-mini` if nano disagrees with the human labels on more than ~15% of claims.
- **Embedding and rerank:** decided by the bake-off. Reversibility hedge: keep each provider behind a small adapter interface.
- **Strongest argument against the pick:** DeepSeek's JSON mode is not schema-strict. That is why the checker stays on OpenAI.

## Open questions

- Per-model Vietnamese scores (VN-MTEB, VLegal-Bench tables, EACL 2026 "Which Works Best for Vietnamese?").
- Cohere and Jina per-unit pricing; DeepSeek peak hours; DeepSeek thinking-mode defaults.
- **Staleness:** refresh before acting after 2027-04.

## Sources (accessed 2026-10-13)

1. DeepSeek pricing — https://api-docs.deepseek.com/quick_start/pricing ; JSON mode — https://api-docs.deepseek.com/guides/json_mode
2. OpenAI pricing — https://developers.openai.com/api/docs/pricing ; gpt-5.4-nano — https://developers.openai.com/api/docs/models/gpt-5.4-nano
3. DeepInfra Qwen3-Embedding-8B — https://deepinfra.com/Qwen/Qwen3-Embedding-8B ; BGE-M3 — https://deepinfra.com/BAAI/bge-m3
4. Voyage pricing — https://docs.voyageai.com/docs/pricing
5. AITeamVN Vietnamese_Reranker — https://huggingface.co/AITeamVN/Vietnamese_Reranker
6. Cohere rerank — https://docs.cohere.com/docs/rerank ; Jina reranker — https://jina.ai/reranker
7. RankGPT — https://arxiv.org/abs/2304.09542 ; VN legal RAG — https://arxiv.org/abs/2409.13699 ; MiniCheck — https://arxiv.org/abs/2404.10774 ; VN-MTEB — https://arxiv.org/abs/2507.21500 ; VLegal-Bench — https://arxiv.org/abs/2512.14554
