-- Story 2.3a: ingest job queue and document audit events. Applied migrations are
-- immutable: fix forward with 0007+.
-- Every table: RLS enabled, no policies, client roles revoked (deny by default); the
-- API reaches them with the service role / a direct connection only.

-- ---------------------------------------------------------------------------
-- ingest_jobs: one row per upload; the worker claims the oldest queued row (or a
-- running row whose lease expired) with FOR UPDATE SKIP LOCKED.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.ingest_jobs (
    job_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    -- No FK: the upload path and 2.3b cleanup own the documents row's lifetime.
    doc_id uuid NOT NULL,
    state text NOT NULL DEFAULT 'queued'
        CHECK (state IN ('queued', 'running', 'done', 'failed')),
    stage text,
    progress smallint CHECK (progress BETWEEN 0 AND 100),
    failure_code text,
    detail jsonb,
    heartbeat_at timestamptz,
    lease_expires_at timestamptz,
    attempts integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- The claim's predicate; partial so the queue scan does not read terminal rows.
CREATE INDEX IF NOT EXISTS ingest_jobs_queued_created_at_idx
    ON public.ingest_jobs (created_at) WHERE state = 'queued';
CREATE INDEX IF NOT EXISTS ingest_jobs_running_lease_expires_at_idx
    ON public.ingest_jobs (lease_expires_at) WHERE state = 'running';
-- 2.3b cleanup and the 2.6b duplicate check query by document.
CREATE INDEX IF NOT EXISTS ingest_jobs_doc_id_idx ON public.ingest_jobs (doc_id);

-- ---------------------------------------------------------------------------
-- doc_events: the audit trail. 2.3a writes only chunk_merge events, once per merged
-- chunk and only when a job succeeds.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.doc_events (
    event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- No FK: a failed upload's cleanup may remove the documents row first.
    doc_id uuid NOT NULL,
    event_type text NOT NULL,
    actor text,
    payload jsonb NOT NULL DEFAULT '{}',
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS doc_events_doc_id_idx ON public.doc_events (doc_id);

-- ---------------------------------------------------------------------------
-- RLS deny-by-default: enabled, no policies, client roles revoked.
-- ---------------------------------------------------------------------------
ALTER TABLE public.ingest_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.doc_events ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.ingest_jobs FROM anon, authenticated;
REVOKE ALL ON public.doc_events FROM anon, authenticated;
REVOKE ALL ON SEQUENCE public.doc_events_event_id_seq FROM anon, authenticated;
