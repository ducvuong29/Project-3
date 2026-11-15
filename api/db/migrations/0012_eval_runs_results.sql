-- Story 4.1: evaluation run records. ``eval_runs`` is one row per runner invocation
-- (tier, rung, config, corpus version + fingerprint, frozen question-set hash, cost);
-- ``eval_results`` is one row per evaluated question, linked to the ask log by
-- ``request_id``.
-- ``request_id`` deliberately has NO foreign key to ``pipeline_log``: a log row is
-- anonymized, never deleted (0010 rule), and the join is made in queries. The
-- ``(run_id, question_id)`` unique index leads with ``run_id``, so it also serves the
-- per-run lookups and no second ``run_id`` index is created; ``request_id`` is indexed
-- for the pipeline_log join.
-- ``config_hash`` is NOT NULL: the runner inserts the run row as ``running`` with an
-- empty value and fills it in from the first ``meta`` event.
-- Applied migrations are immutable: fix forward with 0013+.
-- Every table: RLS enabled, no policies, client roles revoked (deny by default); the
-- runner reaches them with a direct connection only.

CREATE TABLE IF NOT EXISTS public.eval_runs (
    run_id text PRIMARY KEY,
    tier text NOT NULL CHECK (tier IN ('smoke', 'dev', 'retrieval_gate', 'test')),
    rung text NOT NULL,
    config_hash text NOT NULL,
    git_commit text NOT NULL,
    corpus_version text NOT NULL,
    corpus_fingerprint text NOT NULL,
    question_set_sha256 text NOT NULL,
    freeze_tag text,
    freeze_manifest_sha256 text,
    run_date timestamptz NOT NULL DEFAULT now(),
    scope text NOT NULL CHECK (scope IN ('all', 'civil_family')),
    sm2_override boolean NOT NULL DEFAULT false,
    cost_usd numeric(12, 6) NOT NULL DEFAULT 0,
    cache_hits jsonb NOT NULL DEFAULT '{}'::jsonb,
    status text NOT NULL CHECK (status IN ('running', 'completed', 'failed'))
);

CREATE TABLE IF NOT EXISTS public.eval_results (
    run_id text NOT NULL REFERENCES public.eval_runs (run_id) ON DELETE CASCADE,
    question_id text NOT NULL,
    request_id uuid NOT NULL,
    answer_status text,
    degraded boolean NOT NULL,
    parse_failures jsonb NOT NULL DEFAULT '{}'::jsonb,
    error_code text,
    stop_after text,
    record jsonb NOT NULL,
    UNIQUE (run_id, question_id)
);

CREATE INDEX IF NOT EXISTS eval_results_request_id_idx
    ON public.eval_results (request_id);

-- ---------------------------------------------------------------------------
-- RLS deny-by-default: enabled, no policies, client roles revoked.
-- ---------------------------------------------------------------------------
ALTER TABLE public.eval_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.eval_results ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.eval_runs FROM anon, authenticated;
REVOKE ALL ON public.eval_results FROM anon, authenticated;
