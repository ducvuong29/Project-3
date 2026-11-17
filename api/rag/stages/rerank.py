"""Per-Part reranking with a whole-request fused fallback."""
from dataclasses import dataclass, field, replace
import logging
from math import isfinite
from uuid import UUID

from rag.chunks import HydratedChunk
from rag.config import RungConfig
from rag.contracts import Part
from rag.model_ports import RerankRequest, Reranker, TokenUsage
from rag.ports import Hit

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RerankOutcome:
    ranked: list[tuple[Hit, HydratedChunk]]
    degraded: bool = False
    nonfinite: bool = False
    top_score: float | None = None
    usage: TokenUsage = field(default_factory=TokenUsage)


def rerank_parts(
    parts: list[Part],
    part_hits: dict[str, list[Hit]],
    fetched: dict[UUID, HydratedChunk],
    config: RungConfig,
    reranker: Reranker,
) -> RerankOutcome:
    fused: dict[UUID, Hit] = {}
    for found in part_hits.values():
        for hit in found:
            if hit.chunk_id in fetched:
                previous = fused.get(hit.chunk_id)
                if previous is None or hit.score > previous.score:
                    fused[hit.chunk_id] = hit
    fallback = sorted(fused.values(), key=lambda hit: (-hit.score, str(hit.chunk_id)))

    used = [0, 0]  # prompt and completion tokens the provider reported, across Parts

    def usage() -> TokenUsage:
        return TokenUsage(prompt_tokens=used[0], completion_tokens=used[1], total_tokens=sum(used))

    def failed(nonfinite: bool = False) -> RerankOutcome:
        return RerankOutcome(
            [(hit, fetched[hit.chunk_id]) for hit in fallback[:config.top_k]],
            degraded=True, nonfinite=nonfinite, usage=usage(),
        )

    union: dict[UUID, tuple[int, Hit]] = {}
    degraded = False
    top_score = None
    try:
        for part in parts:
            pool = [hit for hit in part_hits.get(part.part_id, []) if hit.chunk_id in fetched]
            pool = pool[:config.rerank_pool_size]
            if not pool:
                continue
            result = reranker.rerank(RerankRequest(
                query=part.text, documents=[fetched[hit.chunk_id].text for hit in pool],
                top_n=len(pool),
            ))
            used[0] += result.usage.prompt_tokens
            used[1] += result.usage.completion_tokens
            seen: set[int] = set()
            candidates: list[tuple[int, Hit]] = []
            for ranked in result.results:
                if not isfinite(ranked.relevance_score):
                    return failed(nonfinite=True)
                if ranked.index >= len(pool) or ranked.index in seen:
                    return failed()
                seen.add(ranked.index)
                top_score = max(top_score, ranked.relevance_score) if top_score is not None else ranked.relevance_score
                candidates.append((0, replace(pool[ranked.index], score=ranked.relevance_score)))
            if len(seen) < len(pool):
                degraded = True
                candidates.extend((1, hit) for index, hit in enumerate(pool) if index not in seen)
            for tier, hit in candidates:
                previous = union.get(hit.chunk_id)
                if previous is None or (tier, -hit.score) < (previous[0], -previous[1].score):
                    union[hit.chunk_id] = (tier, hit)
    except Exception as exc:
        logger.exception("rerank failed; using whole-request fused fallback")
        return failed(nonfinite=getattr(exc, "nonfinite", False))
    # Stable ties preserve each Part's fused order for unranked pool chunks.
    ranked = sorted(union.values(), key=lambda item: (item[0], -item[1].score))
    return RerankOutcome(
        [(hit, fetched[hit.chunk_id]) for _, hit in ranked[:config.top_k]],
        degraded=degraded, top_score=top_score, usage=usage(),
    )
