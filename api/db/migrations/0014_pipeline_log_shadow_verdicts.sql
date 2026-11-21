-- Story 4.4d: grounding=shadow logs the offline checker's verdicts here as
-- [{claim_id, verdict, support_ids}]; NULL for every other mode or when the checker failed.
-- Nullable column without a default is a catalog-only change (no table rewrite). RLS and
-- grants of pipeline_log are unchanged; Story 4.5 joins via eval_results.request_id.
ALTER TABLE public.pipeline_log ADD COLUMN IF NOT EXISTS shadow_verdicts jsonb;
