"""Deterministic reranker fake for unit tests (honours ``top_n``)."""
from __future__ import annotations

from collections.abc import Sequence

from rag.model_ports import RerankHit, RerankRequest, RerankResult, RerankUnavailable


class FakeReranker:
    """Ranks documents by a supplied score list (or descending document index)."""

    def __init__(self, scores: Sequence[float] | None = None, *, fail: bool = False) -> None:
        self._scores = list(scores or [])
        self.fail = fail
        self.calls = 0
        self.requests: list[RerankRequest] = []

    def rerank(self, request: RerankRequest) -> RerankResult:
        self.calls += 1
        self.requests.append(request)
        if self.fail:
            raise RerankUnavailable("FakeReranker configured to fail")
        if self._scores:
            scores = list(self._scores[: len(request.documents)])
            scores.extend([0.0] * (len(request.documents) - len(scores)))
        else:
            scores = [float(len(request.documents) - position) for position in range(len(request.documents))]
        ranked = sorted(range(len(request.documents)), key=lambda index: (-scores[index], index))
        limit = request.top_n if request.top_n is not None else len(ranked)
        hits = [
            RerankHit(index=index, relevance_score=scores[index])
            for index in ranked[:limit]
        ]
        return RerankResult(results=hits)
