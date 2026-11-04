"""Read-only query vocabulary/statistics lookup and the AD-8 IDF-weighted sparse query vector."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol

import psycopg

from rag.ingest.sparse import query_vector
from rag.ingest.vocab import _SELECT
from rag.ports import LIVE_VERSION, NON_PROD_VERSIONS, SparseVector, parse_collection_name
from rag.text import tokenize

# N and df over exactly the population of scripts/validate_bm25.py CHUNKS_SQL: chunks of the
# layout with chunk_terms of the tokenizer, ready and not tombstoned documents (live/dev/test);
# a frozen version counts all its members. Domain/date
# filters never change IDF. One round trip: the first row (term NULL) is N, the rest are df.
_STATS_HEAD = (
    "WITH pop AS (SELECT t.counts FROM public.chunks c "
    "JOIN public.documents d ON d.doc_id = c.doc_id "
    "JOIN public.chunk_terms t ON t.chunk_id = c.chunk_id AND t.tokenizer = %s "
    "WHERE c.layout = %s"
)
_STATS_LIVE = " AND d.status = 'ready' AND d.deleted_at IS NULL"
# A frozen collection serves every member point as ready (index_sync), so no status filter.
_STATS_MEMBERS = (
    " AND EXISTS (SELECT 1 FROM public.corpus_version_docs m WHERE m.name = %s AND m.doc_id = c.doc_id)"
)
_STATS_TAIL = (
    ") SELECT NULL::text, count(*) FROM pop "
    "UNION ALL SELECT k, count(*) FROM pop, unnest(%s::text[]) AS k "
    "WHERE jsonb_exists(pop.counts, k) GROUP BY k"
)


@dataclass(frozen=True)
class TermStats:
    """``n`` counted chunks and per-term-id document frequency."""

    n: int
    df: Mapping[int, int] = field(default_factory=dict)


class TermLookup(Protocol):
    def lookup(self, tokenizer: str, terms: Iterable[str]) -> dict[str, int]: ...

    def stats(self, collection: str, term_ids: Iterable[int]) -> TermStats: ...


class PostgresTermLookup:
    def __init__(self, conn: psycopg.Connection) -> None:
        self.conn = conn

    def lookup(self, tokenizer: str, terms: Iterable[str]) -> dict[str, int]:
        unique = sorted(set(terms))
        if not unique:
            return {}
        return dict(self.conn.execute(_SELECT, (tokenizer, unique)).fetchall())

    def stats(self, collection: str, term_ids: Iterable[int]) -> TermStats:
        target = parse_collection_name(collection, "prod")
        sql, params = _STATS_HEAD, [target.tokenizer, target.layout]
        if target.version == LIVE_VERSION or target.version in NON_PROD_VERSIONS:
            sql += _STATS_LIVE
        else:
            sql, params = sql + _STATS_MEMBERS, [*params, target.version]  # frozen: all members
        ids = sorted({str(term_id) for term_id in term_ids})
        rows = self.conn.execute(sql + _STATS_TAIL, (*params, ids)).fetchall()
        n = next((int(count) for term, count in rows if term is None), 0)
        return TermStats(n, {int(term): int(count) for term, count in rows if term is not None})


class InMemoryTermLookup:
    """``stats`` maps a collection name to its :class:`TermStats`; unknown collections are empty."""

    def __init__(
        self,
        vocab: Mapping[str, Mapping[str, int]] | None = None,
        stats: Mapping[str, TermStats] | None = None,
    ) -> None:
        self.vocab = vocab or {}
        self._stats = stats or {}

    def lookup(self, tokenizer: str, terms: Iterable[str]) -> dict[str, int]:
        vocab = self.vocab.get(tokenizer, {})
        return {term: vocab[term] for term in set(terms) if term in vocab}

    def stats(self, collection: str, term_ids: Iterable[int]) -> TermStats:
        known = self._stats.get(collection, TermStats(0))
        wanted = set(term_ids)
        return TermStats(known.n, {t: c for t, c in known.df.items() if t in wanted})


def sparse_query(
    texts: Sequence[str], tokenizer: str, lookup: TermLookup, collection: str
) -> list[SparseVector | None]:
    """Tokenize all Parts, look up vocab (and, if any term is known, statistics) once each.

    OOV terms are dropped silently; a Part with no known term gets ``None``."""
    tokens = [tokenize(text, tokenizer) for text in texts]
    ids = lookup.lookup(tokenizer, {term for terms in tokens for term in terms})
    if not ids:
        return [None] * len(texts)
    stats = lookup.stats(collection, ids.values())
    vectors = [
        query_vector((ids[term] for term in terms if term in ids), stats.n, stats.df) for terms in tokens
    ]
    return [SparseVector(tuple(vector), tuple(vector.values())) if vector else None for vector in vectors]
