"""Ingest stages: fetch -> gate -> parse -> chunk -> tokenize -> embed -> persist -> index.

Every stage is a plain function over the ports and a psycopg connection; the worker wires
them, records job state and owns the heartbeat. Gate and parse share :func:`run_parse`
because :func:`rag.ingest.parse.parse_pdf` (2.1a, pinned) applies both, in that order.

Failure codes are job constants, never HTTP codes. A stage maps its deterministic failures
to one of them; unexpected infrastructure errors propagate so the entrypoint exits non-zero
and the row stays reclaimable after its lease expires.
"""
from __future__ import annotations

import hashlib
import tempfile
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from rag.ports import (
    CollectionConfigMismatch,
    CollectionSpec,
    Embedder,
    IndexPoint,
    ObjectStore,
    ObjectStoreUnavailable,
    PointPayload,
    SearchIndex,
    SparseVector,
    parse_collection_name,
)
from rag.text import tokenize

from .article_index import ArticleIndex
from .chunk import Chunk, ChunkConfig, ChunkDocument, chunk
from .parse import IngestFailure, ParseResult, parse_pdf
from .sparse import Bm25Params, document_vector
from .vocab import term_ids

# --------------------------------------------------------------------------- #
# Failure codes and reasons
# --------------------------------------------------------------------------- #
CONTENT_HASH_MISMATCH = "content_hash_mismatch"
OBJECT_STORE_UNAVAILABLE = "object_store_unavailable"
CHUNK_FAILED = "chunk_failed"
TOKENIZE_FAILED = "tokenize_failed"
PARSE_ERROR = "parse_error"
EMBED_FAILED = "embed_failed"
PERSIST_FAILED = "persist_failed"
INDEX_FAILED = "index_failed"
DOCUMENT_NOT_FOUND = "document_not_found"

CONTENT_HASH_MISMATCH_REASON = "mã băm nội dung tệp tải lên không khớp"
OBJECT_STORE_UNAVAILABLE_REASON = "không tải được tệp từ kho lưu trữ"
CHUNK_FAILED_REASON = "không tạo được đoạn văn bản từ tài liệu"
TOKENIZE_FAILED_REASON = "không tách được từ cho đoạn văn bản"
PARSE_ERROR_REASON = "không xử lý được tệp PDF"
EMBED_FAILED_REASON = "không tạo được vector nhúng cho đoạn văn bản"
PERSIST_FAILED_REASON = "không lưu được đoạn văn bản vào cơ sở dữ liệu"
INDEX_FAILED_REASON = "không đánh chỉ mục được đoạn văn bản"
DOCUMENT_NOT_FOUND_REASON = "không tìm thấy tài liệu của công việc"

STORAGE_PREFIX = "documents"

# One embed call plus two retries.
EMBED_ATTEMPTS = 3

LayoutSpec = tuple[str, str]
DEFAULT_LAYOUTS: tuple[LayoutSpec, ...] = (("article_bc", "word"),)
# Story 2.4's full-set seed; only the production pair is ever indexed.
SEED_LAYOUTS: tuple[LayoutSpec, ...] = (
    ("fixed", "word"),
    ("article", "word"),
    ("article_bc", "word"),
    ("article_bc", "syllable"),
)

# parse_pdf's causes that are structural parse failures; the other no_articles_found
# causes (encrypted/zero_pages/no_headings) and the gate codes pass through unchanged.
_PARSE_ERROR_CAUSES = frozenset({"unreadable", "internal"})

# Deterministic stage failures become a terminal `failed` row with a code. Anything
# else (connection loss, Qdrant/store unavailable) is infrastructure and propagates.
_STAGE_ERRORS = (
    ValueError,
    KeyError,
    TypeError,
    IndexError,
    OverflowError,
    psycopg.DataError,
    psycopg.IntegrityError,
    psycopg.ProgrammingError,
)


def _describe(exc: BaseException) -> str:
    message = " ".join(str(exc).split())
    return f"{type(exc).__name__}: {message}" if message else type(exc).__name__


# --------------------------------------------------------------------------- #
# Data
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class IngestDocument:
    """The document columns the stages need; read once by the worker."""

    doc_id: UUID
    title: str
    law_id: str
    domain: str
    effective_date: date
    expiry_date: date | None
    content_hash: str


@dataclass(frozen=True)
class ChunkTerms:
    """One ``chunk_terms`` row: ``counts`` maps string term ids to term frequencies."""

    chunk_id: UUID
    tokenizer: str
    dl: int
    counts: dict[str, int]


# --------------------------------------------------------------------------- #
# Fetch
# --------------------------------------------------------------------------- #
def load_document(conn: psycopg.Connection, doc_id: UUID) -> IngestDocument:
    """Read the document row a queued job refers to (no creation, no status change)."""
    row = conn.execute(
        "SELECT doc_id, title_vi, law_id, domain, effective_date, expiry_date, content_hash "
        "FROM public.documents WHERE doc_id = %s",
        (doc_id,),
    ).fetchone()
    if row is None:
        raise IngestFailure(DOCUMENT_NOT_FOUND, DOCUMENT_NOT_FOUND_REASON, {"doc_id": str(doc_id)})
    return IngestDocument(
        doc_id=row[0],
        title=row[1],
        law_id=row[2],
        domain=row[3],
        effective_date=row[4],
        expiry_date=row[5],
        content_hash=row[6],
    )


def distinct_layouts(specs: Iterable[LayoutSpec]) -> tuple[str, ...]:
    """Layouts to chunk, first-seen order; one layout even when it has two tokenizers."""
    seen: dict[str, None] = {}
    for layout, _tokenizer in specs:
        seen.setdefault(layout, None)
    return tuple(seen)


def run_fetch(store: ObjectStore, document: IngestDocument) -> bytes:
    """Download ``documents/{doc_id}.pdf`` and verify the upload's SHA-256."""
    path = f"{STORAGE_PREFIX}/{document.doc_id}.pdf"
    try:
        data = store.download(path)
    except ObjectStoreUnavailable as exc:
        raise IngestFailure(
            OBJECT_STORE_UNAVAILABLE,
            OBJECT_STORE_UNAVAILABLE_REASON,
            {"path": path, "error": _describe(exc)},
        ) from exc
    expected = document.content_hash.strip().lower()
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected:
        raise IngestFailure(
            CONTENT_HASH_MISMATCH,
            CONTENT_HASH_MISMATCH_REASON,
            {"path": path, "expected": expected, "actual": actual},
        )
    return data


# --------------------------------------------------------------------------- #
# Gate + parse
# --------------------------------------------------------------------------- #
def run_parse(conn: psycopg.Connection, doc_id: UUID, data: bytes) -> ParseResult:
    """Run the pinned ``parse_pdf``; map unreadable/internal to ``parse_error``.

    Gate codes (``file_too_large``, ``no_text_layer``) and the remaining
    ``no_articles_found`` causes (encrypted/zero_pages/no_headings) pass through. On success
    the pages without a text layer are recorded on the document.
    """
    with tempfile.TemporaryDirectory(prefix="ingest-", ignore_cleanup_errors=True) as tmp:
        path = Path(tmp) / f"{doc_id}.pdf"
        path.write_bytes(data)
        try:
            result = parse_pdf(path)
        except IngestFailure as exc:
            cause = exc.detail.get("cause")
            if cause in _PARSE_ERROR_CAUSES:
                detail = dict(exc.detail)
                detail["parse_failure_code"] = exc.failure_code
                raise IngestFailure(PARSE_ERROR, PARSE_ERROR_REASON, detail) from exc
            raise
    pages = list(result.pages_without_text)
    try:
        conn.execute(
            "UPDATE public.documents SET pages_unindexed = %s, pages_unindexed_pages = %s WHERE doc_id = %s",
            (len(pages), pages, doc_id),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return result


# --------------------------------------------------------------------------- #
# Chunk
# --------------------------------------------------------------------------- #
def run_chunk(
    document: IngestDocument,
    index: ArticleIndex,
    layouts: Sequence[str],
    config: ChunkConfig,
) -> dict[str, list[Chunk]]:
    """Chunk the parsed document once per layout (the single 2.1b chunker)."""
    doc = ChunkDocument(doc_id=document.doc_id, title=document.title, index=index)
    out: dict[str, list[Chunk]] = {}
    try:
        for layout in layouts:
            out[layout] = chunk(doc, layout, config)
    except _STAGE_ERRORS as exc:
        raise IngestFailure(
            CHUNK_FAILED,
            CHUNK_FAILED_REASON,
            {"error": _describe(exc)},
        ) from exc
    return out


# --------------------------------------------------------------------------- #
# Tokenize
# --------------------------------------------------------------------------- #
def run_tokenize(
    conn: psycopg.Connection,
    chunks_by_layout: Mapping[str, Sequence[Chunk]],
    layouts: Sequence[LayoutSpec],
) -> list[ChunkTerms]:
    """Tokenize ``embedded_text`` per (layout, tokenizer); append-only vocab, then commit."""
    rows: list[ChunkTerms] = []
    try:
        for layout, tokenizer in layouts:
            pieces = chunks_by_layout.get(layout)
            if not pieces:
                continue
            tokens_by_chunk = {
                piece.chunk_id: tokenize(piece.embedded_text, tokenizer) for piece in pieces
            }
            vocabulary = term_ids(
                conn,
                tokenizer,
                [term for tokens in tokens_by_chunk.values() for term in tokens],
            )
            for piece in pieces:
                tokens = tokens_by_chunk[piece.chunk_id]
                counts = Counter(vocabulary[term] for term in tokens)
                rows.append(
                    ChunkTerms(
                        chunk_id=piece.chunk_id,
                        tokenizer=tokenizer,
                        dl=len(tokens),
                        counts={str(term): tf for term, tf in counts.items()},
                    )
                )
        conn.commit()
    except _STAGE_ERRORS as exc:
        conn.rollback()
        raise IngestFailure(
            TOKENIZE_FAILED,
            TOKENIZE_FAILED_REASON,
            {"error": _describe(exc)},
        ) from exc
    except Exception:
        conn.rollback()
        raise
    return rows


# --------------------------------------------------------------------------- #
# Embed
# --------------------------------------------------------------------------- #
class EmbedCache:
    """Process-scoped ``SHA-256(embedded_text) -> vector`` cache, injected via the worker deps."""

    def __init__(self) -> None:
        self._vectors: dict[str, tuple[float, ...]] = {}

    def get(self, key: str) -> tuple[float, ...] | None:
        return self._vectors.get(key)

    def put(self, key: str, vector: Sequence[float]) -> None:
        self._vectors[key] = tuple(vector)

    def __len__(self) -> int:
        return len(self._vectors)


def _text_key(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _embed_with_retries(embedder: Embedder, texts: Sequence[str]) -> list[list[float]]:
    """One embed call plus two retries; every failure becomes ``embed_failed``."""
    last: Exception | None = None
    for _attempt in range(EMBED_ATTEMPTS):
        try:
            vectors = list(embedder.embed(texts))
            if len(vectors) != len(texts):
                raise ValueError(f"embedder returned {len(vectors)} vector(s) for {len(texts)} text(s)")
            return vectors
        except Exception as exc:
            last = exc
    raise IngestFailure(
        EMBED_FAILED,
        EMBED_FAILED_REASON,
        {"attempts": EMBED_ATTEMPTS, "batch_size": len(texts), "error": _describe(last)},
    ) from last


def run_embed(
    chunks: Sequence[Chunk],
    embedder: Embedder,
    cache: EmbedCache,
    batch_size: int,
) -> dict[UUID, tuple[float, ...]]:
    """Embed the missing texts in batches of ``batch_size``, filling the injected cache."""
    keys: dict[UUID, str] = {}
    pending: dict[str, str] = {}
    for piece in chunks:
        key = _text_key(piece.embedded_text)
        keys[piece.chunk_id] = key
        if cache.get(key) is None:
            pending.setdefault(key, piece.embedded_text)
    order = list(pending.items())
    for start in range(0, len(order), batch_size):
        batch = order[start : start + batch_size]
        vectors = _embed_with_retries(embedder, [text for _, text in batch])
        for (key, _), vector in zip(batch, vectors, strict=True):
            cache.put(key, vector)
    dense: dict[UUID, tuple[float, ...]] = {}
    for piece in chunks:
        vector = cache.get(keys[piece.chunk_id])
        if vector is None:
            raise RuntimeError(f"embed cache lost vector for chunk {piece.chunk_id}")
        dense[piece.chunk_id] = vector
    return dense


# --------------------------------------------------------------------------- #
# Persist
# --------------------------------------------------------------------------- #
_CHUNK_INSERT = (
    "INSERT INTO public.chunks (chunk_id, doc_id, layout, ordinal, article_ids, breadcrumb, "
    "article_title, text, start_page, end_page, merge_record, dense) "
    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::extensions.halfvec) "
    "ON CONFLICT (chunk_id) DO UPDATE SET dense = EXCLUDED.dense"
)
_TERMS_INSERT = (
    "INSERT INTO public.chunk_terms (chunk_id, tokenizer, dl, counts) VALUES (%s, %s, %s, %s) "
    "ON CONFLICT (chunk_id, tokenizer) DO UPDATE SET dl = EXCLUDED.dl, counts = EXCLUDED.counts"
)


def _dense_literal(vector: Sequence[float]) -> str:
    return "[" + ",".join(f"{value:.8g}" for value in vector) + "]"


def run_persist(
    conn: psycopg.Connection,
    chunks: Sequence[Chunk],
    terms: Sequence[ChunkTerms],
    dense: Mapping[UUID, Sequence[float]],
) -> None:
    """Write chunks (with dense) and chunk_terms in ONE transaction and commit.

    The commit happens before the first point upsert (deferred-work #143), so a reader of
    Supabase never sees a point whose chunk row is not committed yet.
    """
    try:
        chunk_rows = [
            (
                piece.chunk_id,
                piece.doc_id,
                piece.layout,
                piece.ordinal,
                list(piece.article_ids),
                piece.breadcrumb,
                piece.article_title,
                piece.text,
                piece.start_page,
                piece.end_page,
                Jsonb(piece.merge_record) if piece.merge_record is not None else None,
                _dense_literal(dense[piece.chunk_id]),
            )
            for piece in chunks
        ]
        term_rows = [
            (row.chunk_id, row.tokenizer, row.dl, Jsonb(row.counts)) for row in terms
        ]
        cur = conn.cursor()
        cur.executemany(_CHUNK_INSERT, chunk_rows)
        cur.executemany(_TERMS_INSERT, term_rows)
        conn.commit()
    except _STAGE_ERRORS as exc:
        conn.rollback()
        raise IngestFailure(
            PERSIST_FAILED,
            PERSIST_FAILED_REASON,
            {"chunks": len(chunks), "terms": len(terms), "error": _describe(exc)},
        ) from exc
    except Exception:
        conn.rollback()
        raise


# --------------------------------------------------------------------------- #
# Index
# --------------------------------------------------------------------------- #
_CORPUS_VERSION_UPSERT = (
    "INSERT INTO public.corpus_versions (name, layout, tokenizer, avgdl) VALUES (%s, %s, %s, %s) "
    "ON CONFLICT (name, layout, tokenizer) DO UPDATE SET avgdl = EXCLUDED.avgdl "
    "WHERE public.corpus_versions.avgdl = 0"
)


def _avgdl(conn: psycopg.Connection, layout: str, tokenizer: str) -> float:
    row = conn.execute(
        "SELECT avg(t.dl) FROM public.chunk_terms t JOIN public.chunks c ON c.chunk_id = t.chunk_id "
        "WHERE c.layout = %s AND t.tokenizer = %s",
        (layout, tokenizer),
    ).fetchone()
    value = row[0] if row else None
    return float(value) if value is not None else 0.0


def run_index(
    conn: psycopg.Connection,
    index: SearchIndex,
    target: str,
    app_env: str,
    document: IngestDocument,
    chunks: Sequence[Chunk],
    terms: Sequence[ChunkTerms],
    dense: Mapping[UUID, Sequence[float]],
    dimension: int,
) -> int:
    """Fill/keep the target's corpus_versions row, then upsert staging points.

    ``chunks`` are the target layout's chunks and ``terms`` its tokenizer's chunk_terms.
    ``k1``/``b`` and a positive ``avgdl`` are never overwritten (AD-8); ingest only fills a
    zero ``avgdl``. The corpus_versions write commits before the first upsert (deferred-work
    #134). Returns the number of points upserted.
    """
    try:
        entry = parse_collection_name(target, app_env)
        avgdl = _avgdl(conn, entry.layout, entry.tokenizer)
        conn.execute(
            _CORPUS_VERSION_UPSERT,
            (entry.version, entry.layout, entry.tokenizer, avgdl),
        )
        row = conn.execute(
            "SELECT k1, b, avgdl FROM public.corpus_versions WHERE name = %s AND layout = %s AND tokenizer = %s",
            (entry.version, entry.layout, entry.tokenizer),
        ).fetchone()
        conn.commit()
        k1, b, stored_avgdl = row
        params = Bm25Params(float(k1), float(b), float(stored_avgdl))
        by_chunk = {term.chunk_id: term for term in terms}
        points: list[IndexPoint] = []
        for piece in chunks:
            term_row = by_chunk[piece.chunk_id]
            weights = document_vector(
                {int(key): tf for key, tf in term_row.counts.items()},
                term_row.dl,
                params,
            )
            term_ids_sorted = sorted(weights)
            points.append(
                IndexPoint(
                    chunk_id=piece.chunk_id,
                    dense=tuple(dense[piece.chunk_id]),
                    sparse=SparseVector(
                        tuple(term_ids_sorted),
                        tuple(weights[term_id] for term_id in term_ids_sorted),
                    ),
                    payload=PointPayload(
                        doc_id=document.doc_id,
                        law_id=document.law_id,
                        article_ids=tuple(piece.article_ids),
                        domain=document.domain,
                        lifecycle="staging",
                        effective_date=document.effective_date,
                        expiry_date=document.expiry_date,
                    ),
                )
            )
        index.ensure_collection(CollectionSpec(name=target, dimension=dimension))
        index.upsert(target, points)
        return len(points)
    except (CollectionConfigMismatch, *_STAGE_ERRORS) as exc:
        conn.rollback()
        raise IngestFailure(
            INDEX_FAILED,
            INDEX_FAILED_REASON,
            {"target": target, "error": _describe(exc)},
        ) from exc
    except Exception:
        conn.rollback()
        raise
