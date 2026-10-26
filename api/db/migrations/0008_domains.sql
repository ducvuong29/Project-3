-- Story 2.4: the corpus's legal domains. The seed inserts the 13 values (12 legal domains
-- plus ``khac``); Epic 3's /v1/domains reads them. There is deliberately no FK from
-- documents.domain: the manifest is validated in code before any write.
-- Applied migrations are immutable: fix forward with 0009+.
-- Every table: RLS enabled, no policies, client roles revoked (deny by default); the
-- API reaches them with the service role / a direct connection only.

CREATE TABLE IF NOT EXISTS public.domains (
    name text PRIMARY KEY
);

-- ---------------------------------------------------------------------------
-- RLS deny-by-default: enabled, no policies, client roles revoked.
-- ---------------------------------------------------------------------------
ALTER TABLE public.domains ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.domains FROM anon, authenticated;
