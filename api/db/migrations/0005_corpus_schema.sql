-- Story 2.2a: corpus schema (documents, chunks, vocab, chunk_terms, corpus_versions,
-- corpus_version_docs). Applied migrations are immutable: fix forward with 0006+.
-- Every table: RLS enabled, no policies, client roles revoked (deny by default); the
-- API reaches them with the service role / a direct connection only.
--
-- The dense dimension below is a literal because migrations are static. It must equal
-- api/config/models.yaml `embedding.dimension` (tests/test_models_config.py asserts it).
-- Changing the embedder dimension is a NEW migration: see README.md in this folder.

CREATE SCHEMA IF NOT EXISTS extensions;
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions;

-- ---------------------------------------------------------------------------
-- documents
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.documents (
    doc_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    law_id text NOT NULL,
    source_file text,
    title_vi text NOT NULL,
    domain text NOT NULL,
    doc_type text NOT NULL,
    issued_date date NOT NULL,
    effective_date date NOT NULL,
    expiry_date date,
    replaced_by text,
    succeeds_law_id text,
    content_hash text NOT NULL,
    -- Never 'failed': a failed ingest leaves only its ingest_jobs row.
    status text NOT NULL DEFAULT 'processing' CHECK (status IN ('processing', 'ready', 'replaced')),
    -- Uploader email (the seed uses OPERATOR_EMAIL); supersedes the AD ER "uuid".
    uploaded_by text,
    uploaded_at timestamptz NOT NULL DEFAULT now(),
    deleted_at timestamptz,
    pages_unindexed integer NOT NULL DEFAULT 0,
    pages_unindexed_pages integer[] NOT NULL DEFAULT '{}',
    -- No check ties replaced_by to expiry_date: manifest rows may carry replaced_by alone
    -- (upload validation is Story 2.6a).
    CONSTRAINT documents_expiry_not_before_effective
        CHECK (expiry_date IS NULL OR expiry_date >= effective_date),
    CONSTRAINT documents_pages_unindexed_count
        CHECK (pages_unindexed = cardinality(pages_unindexed_pages))
);

-- AD-13: one ready live document per law number.
CREATE UNIQUE INDEX IF NOT EXISTS documents_ready_law_id_key
    ON public.documents (law_id) WHERE status = 'ready' AND deleted_at IS NULL;
-- A tombstoned row must not block re-uploading the same bytes.
CREATE UNIQUE INDEX IF NOT EXISTS documents_live_content_hash_key
    ON public.documents (content_hash) WHERE deleted_at IS NULL;

-- ---------------------------------------------------------------------------
-- chunks (Supabase is the source of truth for text and dense vectors)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.chunks (
    chunk_id uuid PRIMARY KEY,
    doc_id uuid NOT NULL REFERENCES public.documents (doc_id) ON DELETE CASCADE,
    layout text NOT NULL CHECK (layout IN ('fixed', 'article', 'article_bc')),
    ordinal integer NOT NULL CHECK (ordinal >= 0),
    article_ids text[] NOT NULL CHECK (cardinality(article_ids) >= 1),
    breadcrumb text NOT NULL DEFAULT '',
    article_title text NOT NULL DEFAULT '',
    text text NOT NULL,
    start_page integer NOT NULL,
    end_page integer NOT NULL,
    merge_record jsonb,
    dense extensions.halfvec(1024) NOT NULL,
    CONSTRAINT chunks_doc_layout_ordinal_key UNIQUE (doc_id, layout, ordinal),
    -- Pages are 1-based.
    CONSTRAINT chunks_page_span CHECK (start_page >= 1 AND end_page >= start_page)
);

-- ---------------------------------------------------------------------------
-- vocab: append-only term ids for the BM25 sparse vector (ids never change; gaps allowed).
-- integer fits Qdrant's uint32 sparse indices.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.vocab (
    tokenizer text NOT NULL CHECK (tokenizer IN ('word', 'syllable')),
    term text NOT NULL,
    term_id integer GENERATED ALWAYS AS IDENTITY UNIQUE,
    PRIMARY KEY (tokenizer, term)
);

-- ---------------------------------------------------------------------------
-- chunk_terms: per-chunk term frequencies as {term_id: tf}
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.chunk_terms (
    chunk_id uuid NOT NULL REFERENCES public.chunks (chunk_id) ON DELETE CASCADE,
    tokenizer text NOT NULL CHECK (tokenizer IN ('word', 'syllable')),
    dl integer NOT NULL CHECK (dl >= 0),
    counts jsonb NOT NULL CHECK (jsonb_typeof(counts) = 'object'),
    PRIMARY KEY (chunk_id, tokenizer)
);

-- ---------------------------------------------------------------------------
-- corpus_versions (AD-10) + snapshot_status (Story 2.9b)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.corpus_versions (
    name text NOT NULL,
    layout text NOT NULL CHECK (layout IN ('fixed', 'article', 'article_bc')),
    tokenizer text NOT NULL CHECK (tokenizer IN ('word', 'syllable')),
    fingerprint text,
    k1 double precision NOT NULL DEFAULT 1.2 CHECK (k1 >= 0),
    b double precision NOT NULL DEFAULT 0.75 CHECK (b >= 0 AND b <= 1),
    avgdl double precision NOT NULL DEFAULT 0 CHECK (avgdl >= 0),
    built_at timestamptz NOT NULL DEFAULT now(),
    -- Arrays allow a snapshot split into several parts.
    snapshot_names text[],
    snapshot_paths text[],
    snapshot_sha256 text[],
    snapshot_status text,
    git_tag text,
    freeze_manifest_sha256 text,
    frozen_at timestamptz,
    PRIMARY KEY (name, layout, tokenizer)
);

-- ---------------------------------------------------------------------------
-- corpus_version_docs: members of a frozen version. Intentionally no FK on `name`
-- (corpus_versions has a composite key). ON DELETE RESTRICT backs tombstoning: a member
-- document can never be hard-deleted, so Story 2.3b cleanup only deletes non-members.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.corpus_version_docs (
    name text NOT NULL,
    doc_id uuid NOT NULL REFERENCES public.documents (doc_id) ON DELETE RESTRICT,
    PRIMARY KEY (name, doc_id)
);
-- Backs the RESTRICT check and "which versions contain this document".
CREATE INDEX IF NOT EXISTS corpus_version_docs_doc_id_idx ON public.corpus_version_docs (doc_id);

-- ---------------------------------------------------------------------------
-- RLS deny-by-default: enabled, no policies, client roles revoked.
-- ---------------------------------------------------------------------------
ALTER TABLE public.documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.vocab ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chunk_terms ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.corpus_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.corpus_version_docs ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.documents FROM anon, authenticated;
REVOKE ALL ON public.chunks FROM anon, authenticated;
REVOKE ALL ON public.vocab FROM anon, authenticated;
REVOKE ALL ON public.chunk_terms FROM anon, authenticated;
REVOKE ALL ON public.corpus_versions FROM anon, authenticated;
REVOKE ALL ON public.corpus_version_docs FROM anon, authenticated;
REVOKE ALL ON SEQUENCE public.vocab_term_id_seq FROM anon, authenticated;
