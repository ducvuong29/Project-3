-- Story 2.6a: the upload path. ``upload_urls`` is the server record of every signed
-- upload URL issued by POST /v1/documents/upload-url: the document id and the pinned
-- file name, byte size and SHA-256 hex the POST must match. The 2-hour window is
-- enforced here (``expires_at``), not by the storage platform (storage3 takes no TTL).
-- Single-use: the first POST that finds the object sets ``consumed_at``.
-- ``documents.file_name``/``file_size`` record the pinned metadata for uploaded rows;
-- seeded rows keep NULL. Applied migrations are immutable: fix forward with 0010+.
-- Every table: RLS enabled, no policies, client roles revoked (deny by default); the
-- API reaches them with the service role / a direct connection only.

CREATE TABLE IF NOT EXISTS public.upload_urls (
    doc_id uuid PRIMARY KEY,
    file_name text NOT NULL,
    file_size bigint NOT NULL,
    content_hash text NOT NULL,
    expires_at timestamptz NOT NULL,
    created_by text NOT NULL,
    consumed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.documents
    ADD COLUMN IF NOT EXISTS file_name text,
    ADD COLUMN IF NOT EXISTS file_size bigint;

-- ---------------------------------------------------------------------------
-- RLS deny-by-default: enabled, no policies, client roles revoked.
-- ---------------------------------------------------------------------------
ALTER TABLE public.upload_urls ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.upload_urls FROM anon, authenticated;
