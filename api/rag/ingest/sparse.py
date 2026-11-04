"""BM25 sparse weights (AD-8), computed client-side.

weight = tf * (k1 + 1) / (tf + k1 * (1 - b + b * dl / avgdl))

Documents carry no IDF: the collection's ``sparse_bm25`` vector has no modifier (Qdrant's own
IDF counts stale point versions, qdrant#6735). The query vector is the unique term ids, each
weighted by the Lucene IDF computed from Supabase ready-chunk statistics.

``avgdl == 0`` and ``tf == 0`` give 0.0 by design: callers index only after ``avgdl`` is
computed over the version's chunks. NaN, infinite or negative inputs raise ``ValueError``
before anything is returned (hence before anything is written).
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass


def _check(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number, got {value!r}")
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be finite and >= 0, got {value!r}")
    return float(value)


@dataclass(frozen=True)
class Bm25Params:
    k1: float
    b: float
    avgdl: float

    def __post_init__(self) -> None:
        for name in ("k1", "b", "avgdl"):
            _check(name, getattr(self, name))
        if self.b > 1:
            raise ValueError(f"b must be <= 1, got {self.b!r}")


MAX_TERM_ID = 2**32 - 1  # Qdrant sparse indices are uint32


def _check_term_id(term_id: object) -> None:
    if isinstance(term_id, bool) or not isinstance(term_id, int) or not 0 <= term_id <= MAX_TERM_ID:
        raise ValueError(f"term id must be an int in 0..{MAX_TERM_ID}, got {term_id!r}")


def bm25_weight(tf: float, dl: float, params: Bm25Params) -> float:
    tf, dl = _check("tf", tf), _check("dl", dl)
    if tf == 0 or params.avgdl == 0:
        return 0.0
    norm = 1 - params.b + params.b * dl / params.avgdl
    return tf * (params.k1 + 1) / (tf + params.k1 * norm)


def document_vector(counts: Mapping[int, float], dl: float, params: Bm25Params) -> dict[int, float]:
    """``{term_id: weight}`` for one chunk, zero weights omitted. All inputs are validated first."""
    _check("dl", dl)
    for term_id, tf in counts.items():
        _check_term_id(term_id)
        _check(f"tf[{term_id}]", tf)
    weights = ((term_id, bm25_weight(tf, dl, params)) for term_id, tf in counts.items())
    return {term_id: w for term_id, w in weights if w > 0.0}


def idf(n: int, df: int) -> float:
    """Lucene/Qdrant IDF ``ln(1 + (n - df + 0.5) / (df + 0.5))``; positive for ``0 <= df <= n``."""
    if isinstance(n, bool) or isinstance(df, bool) or not (0 <= df <= n):
        raise ValueError(f"need 0 <= df <= n, got df={df!r}, n={n!r}")
    return math.log1p((n - df + 0.5) / (df + 0.5))


def query_vector(term_ids: Iterable[int], n: int, df: Mapping[int, int]) -> dict[int, float]:
    """Unique term ids weighted by their IDF over ``n`` chunks (repeats do not count twice).

    A term missing from ``df`` occurs in no counted chunk (df 0)."""
    ids = list(term_ids)
    for term_id in ids:  # validated before de-duplication: True == 1 would otherwise collapse
        _check_term_id(term_id)
    return {term_id: idf(n, df.get(term_id, 0)) for term_id in sorted(set(ids))}
