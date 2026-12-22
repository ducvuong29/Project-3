"""Ingest stages: fetch -> gate -> parse -> chunk -> tokenize -> embed -> persist -> index
-> verify -> ready, plus the failure-only cleanup.

Every stage is a plain function over the ports and a psycopg connection; the worker wires
them, records job state and owns the heartbeat. Gate and parse share :func:`run_parse`
because :func:`rag.ingest.parse.parse_pdf` (2.1a, pinned) applies both, in that order.

Failure codes are job constants, never HTTP codes. A stage maps its deterministic failures
to one of them; unexpected infrastructure errors propagate so the entrypoint exits non-zero
and the row stays reclaimable after its lease expires.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
import tempfile
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from config.models import query_texts
from rag.ports import (
    CollectionConfigMismatch,
    CollectionSpec,
    Embedder,
    IndexPoint,
    ObjectStore,
    ObjectStoreUnavailable,
    PointPayload,
    SearchFilter,
    SearchIndex,
    SearchIndexUnavailable,
    SearchQuery,
    SparseVector,
    parse_collection_name,
)
from rag.text import norm_article_id, tokenize

from rag.source_kind import SOURCE_KIND_HTML, SOURCE_KIND_PDF

from .article_index import ArticleIndex
from .chunk import Chunk, ChunkConfig, ChunkDocument, chunk
from .expectations import ArticleCount
from .parse import IngestFailure, ParseResult, parse_pdf
from .parse_html import parse_html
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
EXPECTATION_MISSING = "expectation_missing"
ARTICLE_COUNT_MISMATCH = "article_count_mismatch"
SEARCH_INDEX_UNAVAILABLE = "search_index_unavailable"
VERIFY_FAILED = "verify_failed"
READY_FAILED = "ready_failed"
REPLACEMENT_TARGET_INVALID = "replacement_target_invalid"

CONTENT_HASH_MISMATCH_REASON = "mã băm nội dung tệp tải lên không khớp"
OBJECT_STORE_UNAVAILABLE_REASON = "không tải được tệp từ kho lưu trữ"
CHUNK_FAILED_REASON = "không tạo được đoạn văn bản từ tài liệu"
TOKENIZE_FAILED_REASON = "không tách được từ cho đoạn văn bản"
PARSE_ERROR_REASON = "không xử lý được tệp PDF"
EMBED_FAILED_REASON = "không tạo được vector nhúng cho đoạn văn bản"
PERSIST_FAILED_REASON = "không lưu được đoạn văn bản vào cơ sở dữ liệu"
INDEX_FAILED_REASON = "không đánh chỉ mục được đoạn văn bản"
DOCUMENT_NOT_FOUND_REASON = "không tìm thấy tài liệu của công việc"
EXPECTATION_MISSING_REASON = "không có số điều kỳ vọng cho văn bản"
ARTICLE_COUNT_MISMATCH_REASON = "số điều của văn bản không khớp với số điều kỳ vọng"
SEARCH_INDEX_UNAVAILABLE_REASON = "không truy vấn được chỉ mục tìm kiếm"
VERIFY_FAILED_REASON = "không kiểm tra được tài liệu"
READY_FAILED_REASON = "không đưa được tài liệu sang trạng thái sẵn sàng"
REPLACEMENT_TARGET_INVALID_REASON = "tài liệu được thay thế không hợp lệ"

STORAGE_PREFIX = "documents"

# One embed call plus two retries.
EMBED_ATTEMPTS = 3

LayoutSpec = tuple[str, str]
DEFAULT_LAYOUTS: tuple[LayoutSpec, ...] = (("article_bc", "word"),)
# Story 2.4's seed set after the 2026-10-30 ladder cut; only the production pair is indexed.
SEED_LAYOUTS: tuple[LayoutSpec, ...] = (
    ("fixed", "word"),
    ("article_bc", "word"),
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
    # 'pdf' (upload) or 'html' (crawler approve); selects the stored object and the parser.
    source_kind: str = SOURCE_KIND_PDF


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
        "SELECT doc_id, title_vi, law_id, domain, effective_date, expiry_date, content_hash, "
        "source_kind "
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
        source_kind=row[7],
    )


def distinct_layouts(specs: Iterable[LayoutSpec]) -> tuple[str, ...]:
    """Layouts to chunk, first-seen order; one layout even when it has two tokenizers."""
    seen: dict[str, None] = {}
    for layout, _tokenizer in specs:
        seen.setdefault(layout, None)
    return tuple(seen)


def storage_key(doc_id: UUID, source_kind: str) -> str:
    """``documents/{doc_id}.pdf`` for uploads, ``.html`` for crawler documents."""
    return f"{STORAGE_PREFIX}/{doc_id}.{SOURCE_KIND_HTML if source_kind == SOURCE_KIND_HTML else SOURCE_KIND_PDF}"


def run_fetch(store: ObjectStore, document: IngestDocument) -> bytes:
    """Download the document's stored object and verify its SHA-256."""
    path = storage_key(document.doc_id, document.source_kind)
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
def _parse_html_bytes(data: bytes) -> ParseResult:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise IngestFailure(
            PARSE_ERROR, PARSE_ERROR_REASON, {"cause": "html_decode", "error": _describe(exc)}
        ) from exc
    return parse_html(text)


def run_parse(
    conn: psycopg.Connection, doc_id: UUID, data: bytes, source_kind: str = SOURCE_KIND_PDF
) -> ParseResult:
    """Run the pinned ``parse_pdf`` (or ``parse_html`` for crawler documents).

    Maps unreadable/internal to ``parse_error``.

    Gate codes (``file_too_large``, ``no_text_layer``) and the remaining
    ``no_articles_found`` causes (encrypted/zero_pages/no_headings) pass through. On success
    the pages without a text layer are recorded on the document.
    """
    if source_kind == SOURCE_KIND_HTML:
        result = _parse_html_bytes(data)
    else:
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
_CACHE_FORMAT = 1
_CACHE_HEADER_KEYS = ("format", "provider", "model", "dimension")


class EmbedCache:
    """``SHA-256(embedded_text) -> vector`` cache, injected via the worker deps.

    ``save``/``load`` persist it as JSON with an embedding-config header (provider, model,
    dimension). Loading a file written under a different config returns an empty cache, so a
    later model change re-embeds instead of reusing stale vectors; a missing or malformed
    file is likewise an empty cache.
    """

    def __init__(self) -> None:
        self._vectors: dict[str, tuple[float, ...]] = {}

    def get(self, key: str) -> tuple[float, ...] | None:
        return self._vectors.get(key)

    def put(self, key: str, vector: Sequence[float]) -> None:
        self._vectors[key] = tuple(vector)

    def __len__(self) -> int:
        return len(self._vectors)

    def save(
        self,
        path: str | Path,
        *,
        provider: str,
        model: str,
        dimension: int,
    ) -> None:
        """Write the cache atomically, tagged with the embedding config that produced it."""
        payload = {
            "format": _CACHE_FORMAT,
            "provider": provider,
            "model": model,
            "dimension": dimension,
            "vectors": self._vectors,
        }
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + ".tmp")
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
        temporary.replace(path)

    @classmethod
    def load(
        cls,
        path: str | Path,
        *,
        provider: str,
        model: str,
        dimension: int,
    ) -> "EmbedCache":
        """Load a cache for this config; a stale header or malformed file yields an empty one."""
        cache = cls()
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            return cache
        if not isinstance(data, dict):
            return cache
        header = tuple(data.get(key) for key in _CACHE_HEADER_KEYS)
        if header != (_CACHE_FORMAT, provider, model, dimension):
            return cache
        vectors = data.get("vectors")
        if not isinstance(vectors, dict):
            return cache
        for key, vector in vectors.items():
            if (
                isinstance(key, str)
                and isinstance(vector, list)
                and len(vector) == dimension
                and all(
                    isinstance(value, (int, float))
                    and not isinstance(value, bool)
                    and math.isfinite(value)
                    for value in vector
                )
            ):
                cache.put(key, vector)
        return cache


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


# --------------------------------------------------------------------------- #
# Verify
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class TestQuestion:
    """One verify search check: the question text and the article it must retrieve."""

    question: str
    expected_article: str


_CHECK_INSERT = (
    "INSERT INTO public.doc_search_checks (doc_id, question, expected_article, hit_before, "
    "hit_after, rank_before, rank_after, status, summary_hits, summary_total) "
    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
)


def validate_test_questions(raw: object) -> tuple[TestQuestion, ...]:
    """Validate the job's ``test_questions`` payload; ``None`` or ``[]`` means no checks."""
    if raw is None:
        return ()
    if not isinstance(raw, (list, tuple)):
        raise IngestFailure(
            VERIFY_FAILED,
            VERIFY_FAILED_REASON,
            {"stage": "verify", "phase": "test_questions", "error": "test_questions must be a list"},
        )
    questions: list[TestQuestion] = []
    for position, item in enumerate(raw, start=1):
        if not isinstance(item, Mapping):
            raise IngestFailure(
                VERIFY_FAILED,
                VERIFY_FAILED_REASON,
                {
                    "stage": "verify",
                    "phase": "test_questions",
                    "question_index": position,
                    "error": "each test question must be an object",
                },
            )
        question = item.get("question")
        expected_article = item.get("expected_article")
        if not isinstance(question, str) or not question.strip():
            raise IngestFailure(
                VERIFY_FAILED,
                VERIFY_FAILED_REASON,
                {
                    "stage": "verify",
                    "phase": "test_questions",
                    "question_index": position,
                    "error": "question must be a non-empty string",
                },
            )
        if not isinstance(expected_article, str) or not expected_article.strip():
            raise IngestFailure(
                VERIFY_FAILED,
                VERIFY_FAILED_REASON,
                {
                    "stage": "verify",
                    "phase": "test_questions",
                    "question_index": position,
                    "error": "expected_article must be a non-empty string",
                },
            )
        questions.append(TestQuestion(question, expected_article))
    return tuple(questions)


def _validate_succession(
    document: IngestDocument,
    succeeds_law_id: str | None,
    succeeds_expiry_date: date | None,
) -> None:
    if (succeeds_law_id is None) != (succeeds_expiry_date is None):
        raise IngestFailure(
            VERIFY_FAILED,
            VERIFY_FAILED_REASON,
            {
                "stage": "verify",
                "phase": "succession",
                "cause": "incomplete_pair",
                "succeeds_law_id": succeeds_law_id,
                "succeeds_expiry_date": (
                    succeeds_expiry_date.isoformat() if succeeds_expiry_date is not None else None
                ),
            },
        )
    if succeeds_expiry_date is not None and succeeds_expiry_date < document.effective_date:
        raise IngestFailure(
            VERIFY_FAILED,
            VERIFY_FAILED_REASON,
            {
                "stage": "verify",
                "phase": "succession",
                "cause": "expiry_before_effective",
                "succeeds_expiry_date": succeeds_expiry_date.isoformat(),
                "effective_date": document.effective_date.isoformat(),
            },
        )


def _article_diff(article_index: ArticleIndex, expected: int) -> tuple[list[int], list[int]]:
    """Numeric article ids compared against 1..expected; non-numeric ids only count."""
    ids: set[int] = set()
    for article in article_index.articles:
        value = article.article_id
        if value.isascii() and value.isdigit():
            ids.add(int(value))
    wanted = set(range(1, expected + 1))
    return sorted(wanted - ids), sorted(ids - wanted)


def _embed_questions(
    embedder: Embedder,
    cache: EmbedCache,
    questions: Sequence[TestQuestion],
    query_prefix: str = "",
) -> list[tuple[float, ...]]:
    """Embed every not-yet-cached question in ONE batch and return the vectors in order.

    The embed input is ``query_prefix + question``; the cache key hashes that same text.
    """
    texts = query_texts(query_prefix, [question.question for question in questions])
    keys = [_text_key(text) for text in texts]
    pending: dict[str, str] = {}
    for text, key in zip(texts, keys, strict=True):
        if cache.get(key) is None:
            pending.setdefault(key, text)
    if pending:
        try:
            vectors = list(embedder.embed(list(pending.values())))
        except Exception as exc:
            raise IngestFailure(
                VERIFY_FAILED,
                VERIFY_FAILED_REASON,
                {
                    "stage": "verify",
                    "phase": "embed",
                    "questions": len(questions),
                    "error": _describe(exc),
                },
            ) from exc
        if len(vectors) != len(pending):
            raise IngestFailure(
                VERIFY_FAILED,
                VERIFY_FAILED_REASON,
                {
                    "stage": "verify",
                    "phase": "embed",
                    "questions": len(questions),
                    "error": (
                        f"embedder returned {len(vectors)} vector(s) for "
                        f"{len(pending)} question(s)"
                    ),
                },
            )
        for (key, _), vector in zip(pending.items(), vectors, strict=True):
            cache.put(key, vector)
    out: list[tuple[float, ...]] = []
    for key in keys:
        vector = cache.get(key)
        if vector is None:  # pragma: no cover - pending is filled above
            raise IngestFailure(
                VERIFY_FAILED,
                VERIFY_FAILED_REASON,
                {"stage": "verify", "phase": "embed", "error": "question vector missing"},
            )
        out.append(vector)
    return out


def _search_question(
    index: SearchIndex,
    collection: str,
    vector: Sequence[float],
    search_filter: SearchFilter,
    phase: str,
    question_index: int,
) -> list:
    """One dense top-5 search; adapter outage is ``search_index_unavailable``, never a warn."""
    try:
        query = SearchQuery(
            collection=collection,
            dense_vec=vector,
            fusion="none",
            filter=search_filter,
            limit=5,
        )
        return index.search(query)
    except SearchIndexUnavailable as exc:
        raise IngestFailure(
            SEARCH_INDEX_UNAVAILABLE,
            SEARCH_INDEX_UNAVAILABLE_REASON,
            {
                "stage": "verify",
                "phase": phase,
                "question_index": question_index,
                "error": _describe(exc),
            },
        ) from exc
    except _STAGE_ERRORS as exc:
        raise IngestFailure(
            VERIFY_FAILED,
            VERIFY_FAILED_REASON,
            {
                "stage": "verify",
                "phase": phase,
                "question_index": question_index,
                "error": _describe(exc),
            },
        ) from exc


def _rank(hits: Sequence, law_id: str, expected_article: str) -> int | None:
    """1-based position of the first top-5 hit carrying the article for this law.

    Both sides are canonicalized with ``norm_article_id``, so the admin may type
    ``"Điều 15"`` and still match a stored/article payload id of ``"15"``.
    """
    wanted = norm_article_id(expected_article)
    for position, hit in enumerate(hits[:5], start=1):
        if hit.payload.law_id == law_id and any(
            norm_article_id(article_id) == wanted
            for article_id in hit.payload.article_ids
        ):
            return position
    return None


def _search_checks(
    index: SearchIndex,
    embedder: Embedder,
    cache: EmbedCache,
    collection: str,
    document: IngestDocument,
    questions: Sequence[TestQuestion],
    query_prefix: str = "",
) -> list[tuple]:
    """Run the before/after checks and return ready-to-insert ``doc_search_checks`` tuples."""
    if not questions:
        return []
    vectors = _embed_questions(embedder, cache, questions, query_prefix)
    rows: list[tuple] = []
    for position, (question, vector) in enumerate(
        zip(questions, vectors, strict=True), start=1
    ):
        before = _search_question(
            index, collection, vector, SearchFilter(), "before", position
        )
        after = _search_question(
            index,
            collection,
            vector,
            SearchFilter(staging_doc_id=document.doc_id),
            "after",
            position,
        )
        rank_before = _rank(before, document.law_id, question.expected_article)
        rank_after = _rank(after, document.law_id, question.expected_article)
        rows.append(
            {
                "question": question.question,
                "expected_article": question.expected_article,
                "hit_before": rank_before is not None,
                "hit_after": rank_after is not None,
                "rank_before": rank_before,
                "rank_after": rank_after,
            }
        )
    summary_hits = sum(1 for row in rows if row["hit_after"])
    summary_total = len(rows)
    status = "stable" if summary_hits == summary_total else "warn"
    return [
        (
            document.doc_id,
            row["question"],
            row["expected_article"],
            row["hit_before"],
            row["hit_after"],
            row["rank_before"],
            row["rank_after"],
            status,
            summary_hits,
            summary_total,
        )
        for row in rows
    ]


def _write_verify(
    conn: psycopg.Connection,
    doc_id: UUID,
    payload: dict,
    check_rows: Sequence[tuple],
) -> None:
    """Replace this document's article-count event and search checks in ONE transaction."""
    try:
        conn.execute(
            "DELETE FROM public.doc_events WHERE doc_id = %s AND event_type = 'article_count_check'",
            (doc_id,),
        )
        conn.execute(
            "INSERT INTO public.doc_events (doc_id, event_type, actor, payload) "
            "VALUES (%s, 'article_count_check', 'system', %s)",
            (doc_id, Jsonb(payload)),
        )
        conn.execute("DELETE FROM public.doc_search_checks WHERE doc_id = %s", (doc_id,))
        if check_rows:
            conn.cursor().executemany(_CHECK_INSERT, check_rows)
        conn.commit()
    except _STAGE_ERRORS as exc:
        conn.rollback()
        raise IngestFailure(
            VERIFY_FAILED,
            VERIFY_FAILED_REASON,
            {"stage": "verify", "phase": "persist", "error": _describe(exc)},
        ) from exc
    except Exception:
        conn.rollback()
        raise


def run_verify(
    conn: psycopg.Connection,
    index: SearchIndex,
    embedder: Embedder,
    cache: EmbedCache,
    collection: str,
    document: IngestDocument,
    article_index: ArticleIndex,
    expectations: Mapping[str, ArticleCount],
    test_questions: object = None,
    *,
    succeeds_law_id: str | None = None,
    succeeds_expiry_date: date | None = None,
    query_prefix: str = "",
    expected_articles: int | None = None,
) -> None:
    """Article-count + per-question search checks; write the event and check rows last.

    HTML (crawler) documents skip the frozen CSV. Their expectation is ``expected_articles``
    (the approve endpoint's value) or, when absent, the parsed count itself. Both come from
    parsing the same HTML (the crawler counted articles with ``parse_html``), so this is a
    self-consistency check, not an independent completeness gate: the human review of the
    candidate is the gate (AD-20). The event records ``expected_source: "parsed"`` and
    ``article_check: "self_parsed"``.

    Skipped entirely when the document is already ``ready`` (a reclaimed job whose ready
    commit landed): the committed checks and events are preserved. The article-count check
    runs before the search checks, and the search checks use AD-5's verify-only filter.
    """
    row = conn.execute(
        "SELECT status FROM public.documents WHERE doc_id = %s", (document.doc_id,)
    ).fetchone()
    conn.commit()
    if row is None:
        raise IngestFailure(
            DOCUMENT_NOT_FOUND,
            DOCUMENT_NOT_FOUND_REASON,
            {"doc_id": str(document.doc_id), "stage": "verify"},
        )
    if row[0] == "ready":
        return

    questions = validate_test_questions(test_questions)
    _validate_succession(document, succeeds_law_id, succeeds_expiry_date)

    self_parsed = document.source_kind == SOURCE_KIND_HTML
    if self_parsed:
        count = len(article_index.articles) if expected_articles is None else expected_articles
        expectation = ArticleCount(count, count, None)
    else:
        expectation = expectations.get(document.law_id)
    if expectation is None:
        raise IngestFailure(
            EXPECTATION_MISSING,
            EXPECTATION_MISSING_REASON,
            {
                "stage": "verify",
                "law_id": document.law_id,
                "actual": len(article_index.articles),
            },
        )
    expected = expectation.expected
    actual = len(article_index.articles)
    missing, extra = _article_diff(article_index, expected)
    if actual == expected:
        result = "pass"
    elif expectation.exception_reason is not None:
        result = "exception"
    else:
        raise IngestFailure(
            ARTICLE_COUNT_MISMATCH,
            ARTICLE_COUNT_MISMATCH_REASON,
            {
                "stage": "verify",
                "law_id": document.law_id,
                "expected": expected,
                "actual": actual,
                "missing": missing,
                "extra": extra,
            },
        )

    check_rows = _search_checks(
        index, embedder, cache, collection, document, questions, query_prefix
    )
    payload = {
        "law_id": document.law_id,
        "expected": expected,
        "actual": actual,
        "missing": missing,
        "extra": extra,
        "exception_reason": expectation.exception_reason,
        "result": result,
    }
    if self_parsed:
        payload["expected_source"] = "parsed"
        payload["article_check"] = "self_parsed"
    _write_verify(conn, document.doc_id, payload, check_rows)


# --------------------------------------------------------------------------- #
# Ready
# --------------------------------------------------------------------------- #
def _insert_event(
    conn: psycopg.Connection,
    doc_id: UUID,
    event_type: str,
    actor: str,
    payload: dict | None = None,
) -> None:
    if payload is None:
        conn.execute(
            "INSERT INTO public.doc_events (doc_id, event_type, actor) VALUES (%s, %s, %s)",
            (doc_id, event_type, actor),
        )
    else:
        conn.execute(
            "INSERT INTO public.doc_events (doc_id, event_type, actor, payload) "
            "VALUES (%s, %s, %s, %s)",
            (doc_id, event_type, actor, Jsonb(payload)),
        )


def _ready_points(
    index: SearchIndex,
    collection: str,
    document: IngestDocument,
    replaces_doc_id: UUID | None,
) -> None:
    """Idempotent point operations; retries repeat them after a committed transaction."""
    try:
        if replaces_doc_id is not None:
            index.set_lifecycle(collection, "retired", doc_id=replaces_doc_id)
            index.delete(collection, doc_id=replaces_doc_id)
        index.set_lifecycle(collection, "ready", doc_id=document.doc_id)
    except _STAGE_ERRORS as exc:
        raise IngestFailure(
            READY_FAILED,
            READY_FAILED_REASON,
            {"stage": "ready", "phase": "points", "error": _describe(exc)},
        ) from exc


def _ready_plain(
    conn: psycopg.Connection,
    index: SearchIndex,
    collection: str,
    document: IngestDocument,
    actor: str,
) -> None:
    """Points ready first, then the upload event + status flip in ONE transaction (AD-5)."""
    _ready_points(index, collection, document, None)
    try:
        _insert_event(conn, document.doc_id, "upload", actor)
        conn.execute(
            "UPDATE public.documents SET status = 'ready' WHERE doc_id = %s",
            (document.doc_id,),
        )
        conn.commit()
    except _STAGE_ERRORS as exc:
        conn.rollback()
        raise IngestFailure(
            READY_FAILED,
            READY_FAILED_REASON,
            {"stage": "ready", "phase": "transaction", "error": _describe(exc)},
        ) from exc
    except Exception:
        conn.rollback()
        raise


def _ready_replacement(
    conn: psycopg.Connection,
    index: SearchIndex,
    collection: str,
    document: IngestDocument,
    replaces_doc_id: UUID,
    actor: str,
) -> None:
    """Validate the target, commit old→replaced/new→ready + events, then flip points (AD-13)."""
    target = conn.execute(
        "SELECT doc_id, law_id, status, deleted_at FROM public.documents WHERE doc_id = %s",
        (replaces_doc_id,),
    ).fetchone()
    conn.commit()
    cause: str | None = None
    if target is None:
        cause = "missing"
    elif target[0] == document.doc_id:
        cause = "same_document"
    elif target[1] != document.law_id:
        cause = "law_id_mismatch"
    elif target[3] is not None:
        cause = "deleted"
    elif target[2] != "ready":
        cause = "not_ready"
    if cause is not None:
        raise IngestFailure(
            REPLACEMENT_TARGET_INVALID,
            REPLACEMENT_TARGET_INVALID_REASON,
            {
                "stage": "ready",
                "phase": "validate",
                "cause": cause,
                "replaces_doc_id": str(replaces_doc_id),
                "law_id": document.law_id,
                "target_law_id": target[1] if target is not None else None,
                "target_status": target[2] if target is not None else None,
                "target_deleted": target[3] is not None if target is not None else None,
            },
        )
    old_doc_id = target[0]
    try:
        conn.execute(
            "UPDATE public.documents SET status = 'replaced' WHERE doc_id = %s",
            (old_doc_id,),
        )
        conn.execute(
            "UPDATE public.documents SET status = 'ready' WHERE doc_id = %s",
            (document.doc_id,),
        )
        _insert_event(conn, document.doc_id, "upload", actor)
        _insert_event(
            conn,
            document.doc_id,
            "replace",
            actor,
            {"replaces_doc_id": str(old_doc_id)},
        )
        conn.commit()
    except _STAGE_ERRORS as exc:
        conn.rollback()
        raise IngestFailure(
            READY_FAILED,
            READY_FAILED_REASON,
            {"stage": "ready", "phase": "transaction", "error": _describe(exc)},
        ) from exc
    except Exception:
        conn.rollback()
        raise
    _ready_points(index, collection, document, old_doc_id)


def _ready_succession(
    conn: psycopg.Connection,
    index: SearchIndex,
    collection: str,
    document: IngestDocument,
    succeeds_law_id: str,
    succeeds_expiry_date: date,
    actor: str,
) -> None:
    """Commit the old document's succession fields and the new status, then flip new points."""
    target = conn.execute(
        "SELECT doc_id FROM public.documents "
        "WHERE law_id = %s AND status = 'ready' AND deleted_at IS NULL",
        (succeeds_law_id,),
    ).fetchone()
    conn.commit()
    if target is None:
        raise IngestFailure(
            REPLACEMENT_TARGET_INVALID,
            REPLACEMENT_TARGET_INVALID_REASON,
            {
                "stage": "ready",
                "phase": "validate",
                "cause": "missing",
                "succeeds_law_id": succeeds_law_id,
            },
        )
    old_doc_id = target[0]
    try:
        conn.execute(
            "UPDATE public.documents SET replaced_by = %s, expiry_date = %s WHERE doc_id = %s",
            (document.law_id, succeeds_expiry_date, old_doc_id),
        )
        conn.execute(
            "UPDATE public.documents SET status = 'ready' WHERE doc_id = %s",
            (document.doc_id,),
        )
        _insert_event(conn, document.doc_id, "upload", actor)
        conn.commit()
    except _STAGE_ERRORS as exc:
        conn.rollback()
        raise IngestFailure(
            READY_FAILED,
            READY_FAILED_REASON,
            {"stage": "ready", "phase": "transaction", "error": _describe(exc)},
        ) from exc
    except Exception:
        conn.rollback()
        raise
    _ready_points(index, collection, document, None)


def run_ready(
    conn: psycopg.Connection,
    index: SearchIndex,
    collection: str,
    document: IngestDocument,
    *,
    replaces_doc_id: UUID | None = None,
    succeeds_law_id: str | None = None,
    succeeds_expiry_date: date | None = None,
) -> None:
    """Flip the new document ready, committing replacement/succession in one transaction.

    Validation runs first. When the document is already ``ready`` (a reclaimed job whose
    commit landed) the transaction and events are skipped; only the idempotent point
    operations run, so a post-commit crash converges without duplicate events or points.
    """
    if replaces_doc_id is not None and succeeds_law_id is not None:
        raise IngestFailure(
            READY_FAILED,
            READY_FAILED_REASON,
            {
                "stage": "ready",
                "phase": "validate",
                "cause": "conflicting_intent",
                "replaces_doc_id": str(replaces_doc_id),
                "succeeds_law_id": succeeds_law_id,
            },
        )
    if (succeeds_law_id is None) != (succeeds_expiry_date is None):
        raise IngestFailure(
            READY_FAILED,
            READY_FAILED_REASON,
            {"stage": "ready", "phase": "validate", "cause": "incomplete_pair"},
        )
    if succeeds_expiry_date is not None and succeeds_expiry_date < document.effective_date:
        raise IngestFailure(
            READY_FAILED,
            READY_FAILED_REASON,
            {"stage": "ready", "phase": "validate", "cause": "expiry_before_effective"},
        )

    row = conn.execute(
        "SELECT status, uploaded_by FROM public.documents WHERE doc_id = %s",
        (document.doc_id,),
    ).fetchone()
    conn.commit()
    if row is None:
        raise IngestFailure(
            DOCUMENT_NOT_FOUND,
            DOCUMENT_NOT_FOUND_REASON,
            {"doc_id": str(document.doc_id), "stage": "ready"},
        )
    status, uploaded_by = row
    actor = uploaded_by or "system"
    if status == "ready":
        _ready_points(index, collection, document, replaces_doc_id)
    elif replaces_doc_id is not None:
        _ready_replacement(
            conn, index, collection, document, replaces_doc_id, actor
        )
    elif succeeds_law_id is not None:
        _ready_succession(
            conn,
            index,
            collection,
            document,
            succeeds_law_id,
            succeeds_expiry_date,
            actor,
        )
    else:
        _ready_plain(conn, index, collection, document, actor)


# --------------------------------------------------------------------------- #
# Failure cleanup
# --------------------------------------------------------------------------- #
def mark_candidate(
    conn: psycopg.Connection, doc_id: UUID, status: str, failure_code: str | None = None
) -> None:
    """Move the crawl candidate ingested from ``doc_id`` to ``status`` (0 rows for uploads).

    ``failure_code`` (the job's failure code) is stored for ``failed`` and cleared otherwise.
    Executes on the caller's transaction; the caller commits.
    """
    conn.execute(
        "UPDATE public.crawl_candidates SET status = %s, failure_code = %s, updated_at = now() "
        "WHERE doc_id = %s",
        (status, failure_code if status == "failed" else None, doc_id),
    )


def _cleanup_log(message: str) -> None:
    print(f"cleanup: {message}", file=sys.stderr)


def run_cleanup(
    open_db: Callable[[str], AbstractContextManager[psycopg.Connection]],
    dsn: str,
    job_id: UUID,
    attempts: int,
    index: SearchIndex,
    store: ObjectStore,
    collection: str,
    failure_code: str | None = None,
) -> None:
    """Best-effort removal of a failed job's points, rows and stored object.

    Never raises. The ownership guard (``state='running'`` and the claimed ``attempts``)
    protects a reclaimed job's new owner; a ``ready`` document is a committed corpus change
    and is never touched. Storage is removed only after the Supabase delete block commits.
    """
    try:
        with open_db(dsn) as conn:
            job = conn.execute(
                "SELECT doc_id, state, attempts FROM public.ingest_jobs WHERE job_id = %s",
                (job_id,),
            ).fetchone()
            conn.commit()
            if job is None or job[1] != "running" or job[2] != attempts:
                return
            doc_id = job[0]
            document = conn.execute(
                "SELECT status, source_kind FROM public.documents WHERE doc_id = %s", (doc_id,)
            ).fetchone()
            conn.commit()
            if document is None or document[0] == "ready":
                return
            source_kind = document[1]
    except Exception as exc:
        _cleanup_log(f"cannot read job/document state: {_describe(exc)}")
        return

    try:
        index.delete(collection, doc_id=doc_id)
    except Exception as exc:
        _cleanup_log(f"cannot delete points for {doc_id}: {_describe(exc)}")

    try:
        with open_db(dsn) as conn:
            conn.execute(
                "DELETE FROM public.doc_search_checks WHERE doc_id = %s", (doc_id,)
            )
            conn.execute("DELETE FROM public.doc_events WHERE doc_id = %s", (doc_id,))
            conn.execute(
                "DELETE FROM public.chunk_terms WHERE chunk_id IN "
                "(SELECT chunk_id FROM public.chunks WHERE doc_id = %s)",
                (doc_id,),
            )
            conn.execute("DELETE FROM public.chunks WHERE doc_id = %s", (doc_id,))
            # Before the delete: crawl_candidates.doc_id is SET NULL once the row is gone.
            mark_candidate(conn, doc_id, "failed", failure_code)
            conn.execute("DELETE FROM public.documents WHERE doc_id = %s", (doc_id,))
            conn.commit()
    except Exception as exc:
        # Do not remove the Storage object: the retry may still need it (review BH-9).
        _cleanup_log(f"cannot delete rows for {doc_id}: {_describe(exc)}")
        return

    try:
        store.remove([storage_key(doc_id, source_kind)])
    except Exception as exc:
        _cleanup_log(f"cannot remove stored object for {doc_id}: {_describe(exc)}")
