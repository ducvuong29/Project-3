-- Story 4.6a: Test-run gate support on ``eval_runs``.
-- ``frozen_files_sha256`` stores the canonical-LF git-blob hash of each frozen question file
-- (master, dev, test, smoke, split_manifest, FREEZE.sha256) as {path: sha256}, written for
-- every tier so any run can be traced to the exact frozen set.
-- ``price_tier`` ('peak' | 'off_peak') is the DeepSeek price tier the run started in; a resumed
-- run is priced with the stored value, not the tier at resume time.
-- The partial unique index makes the once-only confirmatory Test run a database rule: one
-- ``tier = 'test'`` row per (rung, corpus_version), ever. A failed or interrupted Test run
-- is therefore resumed (same run_id), never restarted.
-- Nullable column, no default: older rows stay valid and artifacts for them re-render
-- unchanged. Applied migrations are immutable; this one only adds.

ALTER TABLE public.eval_runs
    ADD COLUMN IF NOT EXISTS frozen_files_sha256 jsonb,
    ADD COLUMN IF NOT EXISTS price_tier text CHECK (price_tier IN ('peak', 'off_peak'));

CREATE UNIQUE INDEX IF NOT EXISTS eval_runs_test_once_idx
    ON public.eval_runs (rung, corpus_version)
    WHERE tier = 'test';
