-- Story 3.9b: one durable row per ``/v1/ask``. The writer (``api/app/ask_log.py``)
-- inserts the row on the per-request connection *before* the terminal SSE frame is
-- flushed, so an ask whose log write succeeds leaves exactly one row; a failed
-- INSERT leaves none (the frozen no-row rule).
-- ``request_id`` is the primary key (its unique index is the request_id lookup index);
-- ``created_at`` is indexed for the operational queries. ``question_date_ignored``
-- from Story 3.9 is deliberately dropped: unprivileged fields are logged by name only
-- in ``ignored_fields``. ``usage`` is the full ``Usage`` JSONB and defaults to ``{}``;
-- an aborted run's row is inserted with ``usage = {}``.
-- Deliberately no FK and no conversations/messages tables (Story 3.13); ``message_id``
-- stays NULL until then.
-- Applied migrations are immutable: fix forward with 0011+.
-- Every table: RLS enabled, no policies, client roles revoked (deny by default); the
-- API reaches them with the service role / a direct connection only.

CREATE TABLE IF NOT EXISTS public.pipeline_log (
    request_id uuid PRIMARY KEY,
    user_id uuid,
    conversation_id uuid NOT NULL,
    message_id uuid,
    question text NOT NULL,
    rung text NOT NULL,
    config_hash text NOT NULL,
    git_commit text NOT NULL,
    corpus_version text NOT NULL,
    corpus_as_of timestamptz NOT NULL,
    question_date date NOT NULL,
    question_date_source text NOT NULL,
    domain text,
    parts jsonb,
    claims jsonb,
    gaps jsonb,
    answer_status text,
    degraded boolean NOT NULL,
    observe_only boolean NOT NULL,
    split_fallback boolean NOT NULL,
    retrieval jsonb,
    usage jsonb NOT NULL DEFAULT '{}'::jsonb,
    error_code text,
    stopped_after text,
    schema_version integer NOT NULL,
    ignored_fields text[] NOT NULL DEFAULT '{}',
    support_out_of_context integer NOT NULL DEFAULT 0,
    dropped_exceptions integer NOT NULL DEFAULT 0,
    gate_outcome text,
    cited_effective_status jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS pipeline_log_created_at_idx
    ON public.pipeline_log (created_at);

-- ---------------------------------------------------------------------------
-- RLS deny-by-default: enabled, no policies, client roles revoked.
-- ---------------------------------------------------------------------------
ALTER TABLE public.pipeline_log ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.pipeline_log FROM anon, authenticated;
