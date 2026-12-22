-- Crawler review queue (spec-crawler-review-queue, decisions 1, 4, 9). A nightly crawl of
-- phapluat.gov.vn lands one row per portal document in ``crawl_candidates`` (metadata only; the
-- full HTML lives in object storage at ``content_storage_path``). An admin approves or rejects;
-- approve creates a ``documents`` row + ingest job like the upload path. So the worker can tell
-- an HTML source from an uploaded PDF, ``documents`` gains ``source_kind`` and ``source_url``.
-- ``giao_thong`` joins the domain catalogue (api/rag/domains.py mirrors it).
-- Applied migrations are immutable: fix forward with 0017+.
-- Every table: RLS enabled, no policies, client roles revoked (deny by default); the
-- API reaches them with the service role / a direct connection only.

-- Trigram search on title / law_id for the admin list (Supabase convention: extensions schema).
CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA extensions;

CREATE TABLE IF NOT EXISTS public.crawl_candidates (
    candidate_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    portal_id text NOT NULL UNIQUE,
    law_id text NOT NULL,
    title text NOT NULL,
    doc_type_name text,
    agency_name text,
    issue_date date,
    effective_date date,
    expiry_date date,
    eff_status text,
    portal_fields jsonb NOT NULL DEFAULT '[]'::jsonb,
    suggested_domain text NOT NULL DEFAULT 'khac',
    relations jsonb NOT NULL DEFAULT '{}'::jsonb,
    portal_updated_at timestamptz,
    content_storage_path text,
    content_sha256 text,
    n_articles integer CHECK (n_articles IS NULL OR n_articles >= 0),
    expected_source text CHECK (expected_source IS NULL OR expected_source IN ('provision_tree', 'parsed')),
    status text NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'rejected', 'ingested', 'failed')),
    already_in_corpus boolean NOT NULL DEFAULT false,
    doc_id uuid REFERENCES public.documents (doc_id) ON DELETE SET NULL,
    reviewed_by text,
    reviewed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- Admin list: filter by one of status / domain / doc type, newest issue date first (the
-- list uses offset pagination; these indexes serve the filter + order, not a keyset cursor).
CREATE INDEX IF NOT EXISTS crawl_candidates_status_issue_idx
    ON public.crawl_candidates (status, issue_date DESC, candidate_id);
CREATE INDEX IF NOT EXISTS crawl_candidates_domain_issue_idx
    ON public.crawl_candidates (suggested_domain, issue_date DESC, candidate_id);
CREATE INDEX IF NOT EXISTS crawl_candidates_doc_type_issue_idx
    ON public.crawl_candidates (doc_type_name, issue_date DESC, candidate_id);
-- Unfiltered list and issue-date range scans.
CREATE INDEX IF NOT EXISTS crawl_candidates_issue_idx
    ON public.crawl_candidates (issue_date DESC, candidate_id);
-- Substring search (ILIKE '%...%') on title and law_id.
CREATE INDEX IF NOT EXISTS crawl_candidates_title_trgm_idx
    ON public.crawl_candidates USING gin (title extensions.gin_trgm_ops);
CREATE INDEX IF NOT EXISTS crawl_candidates_law_id_trgm_idx
    ON public.crawl_candidates USING gin (law_id extensions.gin_trgm_ops);
-- FK lookup (and cheap ON DELETE SET NULL from documents).
CREATE INDEX IF NOT EXISTS crawl_candidates_doc_id_idx
    ON public.crawl_candidates (doc_id) WHERE doc_id IS NOT NULL;

-- ---------------------------------------------------------------------------
-- RLS deny-by-default: enabled, no policies, client roles revoked.
-- ---------------------------------------------------------------------------
ALTER TABLE public.crawl_candidates ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.crawl_candidates FROM anon, authenticated;

-- ---------------------------------------------------------------------------
-- documents: where the text came from. Existing rows are PDFs (the DEFAULT backfills them);
-- the inline CHECK is created with the column, so a re-run adds nothing and cannot fail.
-- ---------------------------------------------------------------------------
ALTER TABLE public.documents
    ADD COLUMN IF NOT EXISTS source_kind text NOT NULL DEFAULT 'pdf'
        CHECK (source_kind IN ('pdf', 'html')),
    ADD COLUMN IF NOT EXISTS source_url text;

-- ---------------------------------------------------------------------------
-- Domain catalogue: traffic law (spec decision 9).
-- ---------------------------------------------------------------------------
INSERT INTO public.domains (name) VALUES ('giao_thong') ON CONFLICT DO NOTHING;
