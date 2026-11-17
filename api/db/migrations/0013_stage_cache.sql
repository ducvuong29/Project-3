-- Story 4.3: the eval-only stage cache (AD-16). One row per (stage, prefix chain,
-- question id, corpus fingerprint[, question date]) key; the pipeline reads and writes it
-- only for an X-Eval-Key request with stage_cache=true on a named frozen corpus.
-- ``key`` is the SHA-256 hex of a canonical JSON key (rag/stage_keys.py).
-- The primary key is the only index: every access is a point lookup by key, and there is
-- no TTL job (a row is about 10-100 KB; the frozen eval sets bound the table).
-- Applied migrations are immutable: fix forward with 0014+.
-- RLS enabled, no policies, client roles revoked (deny by default); the API reaches the
-- table with its direct connection only.

CREATE TABLE IF NOT EXISTS public.stage_cache (
    key text PRIMARY KEY CHECK (key ~ '^[0-9a-f]{64}$'),
    stage text NOT NULL,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.stage_cache ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.stage_cache FROM anon, authenticated;
