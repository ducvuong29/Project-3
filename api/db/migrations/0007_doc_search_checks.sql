-- Story 2.3b: verify search checks and the job's replacement/succession metadata.
-- Applied migrations are immutable: fix forward with 0008+.
-- Every table: RLS enabled, no policies, client roles revoked (deny by default); the
-- API reaches them with the service role / a direct connection only.

-- ---------------------------------------------------------------------------
-- doc_search_checks: one row per test question of one verify run. Verify deletes the
-- document's rows and inserts the fresh set in one transaction; no uniqueness
-- constraint (one worker per job, delete-then-insert per run).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.doc_search_checks (
    check_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    doc_id uuid NOT NULL REFERENCES public.documents (doc_id) ON DELETE CASCADE,
    question text NOT NULL,
    expected_article text NOT NULL,
    hit_before boolean NOT NULL,
    hit_after boolean NOT NULL,
    rank_before integer,
    rank_after integer,
    status text NOT NULL CHECK (status IN ('stable', 'warn')),
    summary_hits integer NOT NULL,
    summary_total integer NOT NULL,
    checked_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS doc_search_checks_doc_id_idx
    ON public.doc_search_checks (doc_id);

-- ---------------------------------------------------------------------------
-- ingest_jobs: replacement/succession intent. The upload path (2.6a) and the seed (2.4)
-- write these; 2.3b only reads them. The expiry date is required with (and only used
-- with) succeeds_law_id; date validity is validated in code at verify entry.
-- ---------------------------------------------------------------------------
ALTER TABLE public.ingest_jobs
    ADD COLUMN IF NOT EXISTS test_questions jsonb NOT NULL DEFAULT '[]',
    ADD COLUMN IF NOT EXISTS replaces_doc_id uuid,
    ADD COLUMN IF NOT EXISTS succeeds_law_id text,
    ADD COLUMN IF NOT EXISTS succeeds_expiry_date date;

DO $$
BEGIN
    ALTER TABLE public.ingest_jobs
        ADD CONSTRAINT ingest_jobs_succeeds_pair
        CHECK (succeeds_law_id IS NULL OR succeeds_expiry_date IS NOT NULL);
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

-- ---------------------------------------------------------------------------
-- RLS deny-by-default: enabled, no policies, client roles revoked.
-- ---------------------------------------------------------------------------
ALTER TABLE public.doc_search_checks ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.doc_search_checks FROM anon, authenticated;
REVOKE ALL ON SEQUENCE public.doc_search_checks_check_id_seq FROM anon, authenticated;
