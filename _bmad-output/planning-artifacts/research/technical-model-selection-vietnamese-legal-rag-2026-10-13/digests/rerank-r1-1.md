# Rerank r1 (accessed 2026-10-13)
- Cohere rerank-v4.0-pro/fast multilingual; v3.5 4096 ctx — docs.cohere.com/docs/rerank — high
- Cohere search unit = 1 query ≤100 docs, >500 tok split; per-search price not extracted — cohere.com/pricing — unverified price
- Jina reranker v3.5 (0.6B, multilingual listwise), free tier 100 RPM; CC-BY-NC 4.0; ~156ms/100 docs@256 tok vendor — jina.ai/reranker — med
- Voyage rerank-2.5 $0.05/1M, lite $0.02/1M, 200M free — docs.voyageai.com/docs/pricing — high price; Vietnamese undocumented
- bge-reranker-v2-m3 hosted ~$0.01/1M (aggregator) — low-med
- RankGPT: prompted LLMs competitive/better than supervised rerankers on BEIR — arXiv 2304.09542 — high
- Vietnamese legal RAG: normalized RRF + LLM-feedback rerank — arXiv 2409.13699 — med, no numbers
- AITeamVN/Vietnamese_Reranker (bge-reranker-v2-m3 fine-tune, Apache 2.0), legal acc@1 0.7944 vs BGE-M3 0.5682; MRR@10 0.8672 Zalo legal — HF — med self-reported
- VLSP DRILL top teams: learning-to-rank w/ LLM features — arXiv 2507.14619 — med
Cost @6k queries/month×30 cand×300 tok ≈54M tok: bge hosted ~$0.5, Voyage $1–3 (inside free tier).
