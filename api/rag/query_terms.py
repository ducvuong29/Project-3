"""Read-only query vocabulary lookup and the AD-8 sparse query vector."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Protocol

import psycopg

from rag.ingest.sparse import query_vector
from rag.ingest.vocab import _SELECT
from rag.ports import SparseVector
from rag.text import tokenize


class TermLookup(Protocol):
    def lookup(self, tokenizer: str, terms: Iterable[str]) -> dict[str, int]: ...


class PostgresTermLookup:
    def __init__(self, conn: psycopg.Connection) -> None:
        self.conn = conn

    def lookup(self, tokenizer: str, terms: Iterable[str]) -> dict[str, int]:
        unique = sorted(set(terms))
        if not unique:
            return {}
        return dict(self.conn.execute(_SELECT, (tokenizer, unique)).fetchall())


class InMemoryTermLookup:
    def __init__(self, vocab: Mapping[str, Mapping[str, int]] | None = None) -> None:
        self.vocab = vocab or {}

    def lookup(self, tokenizer: str, terms: Iterable[str]) -> dict[str, int]:
        vocab = self.vocab.get(tokenizer, {})
        return {term: vocab[term] for term in set(terms) if term in vocab}


def sparse_query(
    texts: Sequence[str], tokenizer: str, lookup: TermLookup
) -> list[SparseVector | None]:
    """Tokenize all Parts, look up once, silently drop OOV terms."""
    tokens = [tokenize(text, tokenizer) for text in texts]
    ids = lookup.lookup(tokenizer, {term for terms in tokens for term in terms})
    vectors = [query_vector(ids[term] for term in terms if term in ids) for terms in tokens]
    return [SparseVector(tuple(vector), tuple(vector.values())) if vector else None for vector in vectors]
