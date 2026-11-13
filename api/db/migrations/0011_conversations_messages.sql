-- Story 3.13a: server-side conversation history (FR-19 persistence, FR-20, NFR-1).
-- ``conversations`` and ``messages`` belong to one user; both cascade from auth.users and
-- messages cascade from their conversation, so deleting a conversation removes its turns.
-- The API keeps its direct DATABASE_URL connection and scopes every query by the caller id
-- explicitly; the RLS policies below are the defence in depth for the Supabase client path
-- (PostgREST / supabase-js): ``authenticated`` sees and deletes only its own rows, and
-- ``anon`` has no access at all. Writes and deletes happen only through the API (a direct
-- client DELETE would skip the ``pipeline_log`` anonymization), so ``authenticated`` is
-- granted SELECT and nothing else; the FOR ALL policy is inert for other commands.
-- ``messages.answer_payload`` is a display snapshot ({payload_version: 1, claims, gaps,
-- trust_summary, suggestions, status_counts, interpretation, reminders}); no pipeline stage
-- reads it (client-sent history stays authoritative).
-- ``pipeline_log.question`` and ``user_id`` become nullable so deleting history can
-- anonymize the log rows (question = NULL, user_id = NULL) while keeping ``request_id``.
-- ``pipeline_log.message_id`` stays an unconstrained uuid: the row outlives the message.
-- Applied migrations are immutable: fix forward with 0012+.

CREATE TABLE IF NOT EXISTS public.conversations (
    conversation_id uuid PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    title text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.messages (
    message_id uuid PRIMARY KEY,
    conversation_id uuid NOT NULL
        REFERENCES public.conversations (conversation_id) ON DELETE CASCADE,
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    role text NOT NULL CHECK (role IN ('user', 'assistant')),
    content text NOT NULL,
    answer_status text CHECK (answer_status IN ('fully', 'partial', 'refused')),
    error_code text,
    citations jsonb NOT NULL DEFAULT '[]'::jsonb,
    answer_payload jsonb,
    corpus_as_of date,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS conversations_user_updated_idx
    ON public.conversations (user_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS messages_conversation_order_idx
    ON public.messages (conversation_id, created_at, message_id);
CREATE INDEX IF NOT EXISTS pipeline_log_conversation_idx
    ON public.pipeline_log (conversation_id);
CREATE INDEX IF NOT EXISTS pipeline_log_user_idx
    ON public.pipeline_log (user_id);

ALTER TABLE public.pipeline_log ALTER COLUMN question DROP NOT NULL;
ALTER TABLE public.pipeline_log ALTER COLUMN user_id DROP NOT NULL;

-- ---------------------------------------------------------------------------
-- RLS: per-user policy for ``authenticated``; ``anon`` revoked.
-- ---------------------------------------------------------------------------
ALTER TABLE public.conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.messages ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.conversations FROM anon, authenticated;
REVOKE ALL ON public.messages FROM anon, authenticated;
GRANT SELECT ON public.conversations TO authenticated;
GRANT SELECT ON public.messages TO authenticated;

DROP POLICY IF EXISTS conversations_owner ON public.conversations;
CREATE POLICY conversations_owner ON public.conversations
    FOR ALL TO authenticated
    USING ((SELECT auth.uid()) = user_id)
    WITH CHECK ((SELECT auth.uid()) = user_id);

DROP POLICY IF EXISTS messages_owner ON public.messages;
CREATE POLICY messages_owner ON public.messages
    FOR ALL TO authenticated
    USING ((SELECT auth.uid()) = user_id)
    WITH CHECK ((SELECT auth.uid()) = user_id);
