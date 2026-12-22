-- Crawler bookkeeping (spec-crawler-review-queue, decisions 3 and 7). The nightly crawl walks
-- the portal sitemap; ``crawl_seen`` remembers every portal id it already decided on
-- (candidate / skipped because the document is local (provincial) / skipped because its type is
-- not wanted / parse error) so those ids are not re-fetched every night.
-- ``sitemap_lastmod`` is the portal's lastmod at decision time, ``detail`` the reason.
-- ``crawl_candidates.failure_code`` keeps the ingest worker's failure code of a failed candidate.
-- ``crawl_candidates.last_checked_at`` orders the re-check of pending/rejected/failed rows (oldest first);
-- ``crawl_candidates.reject_reason`` stores the admin's rejection reason.
-- Applied migrations are immutable: fix forward with 0018+.
-- Every table: RLS enabled, no policies, client roles revoked (deny by default); the
-- crawler reaches it with a direct service connection only.

CREATE TABLE IF NOT EXISTS public.crawl_seen (
    portal_id text PRIMARY KEY,
    outcome text NOT NULL
        CHECK (outcome IN ('candidate', 'skipped_local', 'skipped_type', 'error')),
    sitemap_lastmod date,
    detail jsonb NOT NULL DEFAULT '{}'::jsonb,
    first_seen_at timestamptz NOT NULL DEFAULT now(),
    last_seen_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.crawl_seen ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.crawl_seen FROM anon, authenticated;

-- Re-check order: the least recently checked pending/rejected/failed candidate first;
-- ``reject_reason`` is the admin's free-text reason when a candidate is rejected.
ALTER TABLE public.crawl_candidates
    ADD COLUMN IF NOT EXISTS last_checked_at timestamptz,
    ADD COLUMN IF NOT EXISTS reject_reason text,
    ADD COLUMN IF NOT EXISTS failure_code text;

CREATE INDEX IF NOT EXISTS crawl_candidates_recheck_idx
    ON public.crawl_candidates (last_checked_at NULLS FIRST)
    WHERE status IN ('pending', 'rejected', 'failed');
