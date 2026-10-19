# Stack r1 (accessed 2026-10-14)
- Supabase Free: 500MB DB, 1GB storage, 5GB egress, shared CPU/500MB RAM, 2 active free projects — supabase.com/pricing, billing docs — high
- Pause after 7 days low activity; restore from dashboard — supabase.com/docs/guides/deployment/going-into-prod — high
- HNSW needs pgvector ≥0.7.0; dims ≤2000 vector, ≤4000 halfvec — supabase.com/docs/guides/ai/vector-indexes/hnsw-indexes — high
- Hybrid search guide: RRF k=50, tsvector english + GIN, HNSW — supabase.com/docs/guides/ai/hybrid-search — high
- No Vietnamese FTS guidance in Supabase docs — high (silence)
- pg_search (BM25) via ParadeDB logical replica, not installable ext on Supabase — med
- Vercel Hobby: 300s function max, non-commercial only, 1M invocations — vercel.com/docs/plans/hobby (2026-09-14) — high
Unverified: vector storage ~4 B/dim (halfvec 2 B/dim); no VN FTS config; unaccent harms tones.
Risk: 60k×1536 dims ≈370MB raw → use halfvec/1024 dims, one experiment table at a time.
