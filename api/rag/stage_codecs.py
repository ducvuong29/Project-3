"""JSON payload codecs for the cacheable stages (Story 4.3).

Each codec turns one stage result into JSON and back. ``encode`` returns ``None`` for a
result that must not be stored; ``decode`` returns ``None`` for a payload that no longer
fits the request (the cache then treats it as a miss). A decoded result carries no token
usage, because a cache hit pays for nothing.

Retrieval lists and the rerank order keep ``(chunk_id, score)`` only; hydrate re-fetches the
text from Supabase.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from rag.chunks import HydratedChunk
from rag.model_ports import TokenUsage
from rag.pipeline_schemas import ClaimDraft, GroundOutput, SplitOutput
from rag.ports import Hit
from rag.stages.ground import RawVerdicts
from rag.stages.rerank import RerankOutcome
from rag.structured import ParseFailure, StructuredGeneration


@dataclass(frozen=True)
class GeneratedDrafts:
    """The generate stage's output of record: drafts plus the parts the model found insufficient."""

    drafts: list[ClaimDraft]
    insufficient: frozenset[str] = frozenset()
    choice: str | None = None  # the raw eval-mode choice of the primary generate call (4.4a)
    follow_ups: tuple[str, ...] = ()  # suggested next questions of the primary generate call


class SplitCodec:
    def encode(self, value: Any) -> Any | None:
        if isinstance(value, ParseFailure):
            return None
        return value.value.model_dump(mode="json")

    def decode(self, data: Any) -> StructuredGeneration[SplitOutput] | None:
        return StructuredGeneration(
            value=SplitOutput.model_validate(data), ttft_ms=0.0, usage=TokenUsage()
        )


class EmbedCodec:
    def __init__(self, expected: int) -> None:
        self._expected = expected

    def encode(self, value: list[list[float]]) -> Any | None:
        return [list(vector) for vector in value]

    def decode(self, data: Any) -> list[list[float]] | None:
        if not isinstance(data, list) or len(data) != self._expected:
            return None
        return [[float(x) for x in vector] for vector in data]


def _rows(hits: list[Hit]) -> list[list[Any]]:
    return [[str(hit.chunk_id), hit.score] for hit in hits]


def _hits(rows: Any) -> list[Hit]:
    return [Hit(chunk_id=UUID(chunk_id), score=float(score), payload=None) for chunk_id, score in rows]


class PartHitsCodec:
    """``{part_id: [Hit]}`` for the fused list and the two observation legs."""

    def __init__(self, part_ids: Sequence[str]) -> None:
        self._part_ids = list(part_ids)

    def encode(self, value: Mapping[str, list[Hit]]) -> Any | None:
        return {part_id: _rows(hits) for part_id, hits in value.items()}

    def decode(self, data: Any) -> dict[str, list[Hit]] | None:
        if not isinstance(data, dict) or not set(data) <= set(self._part_ids):
            return None
        # jsonb does not keep key order; restore the Part order the pipeline iterates in.
        return {part_id: _hits(data[part_id]) for part_id in self._part_ids if part_id in data}


class RerankCodec:
    def __init__(self, fetched: Mapping[UUID, HydratedChunk]) -> None:
        self._fetched = fetched

    def encode(self, value: RerankOutcome) -> Any | None:
        if value.degraded:
            return None
        return {
            "ranked": [[str(hit.chunk_id), hit.score] for hit, _ in value.ranked],
            "top_score": value.top_score,
        }

    def decode(self, data: Any) -> RerankOutcome | None:
        hits = _hits(data["ranked"])
        if any(hit.chunk_id not in self._fetched for hit in hits):
            return None  # the hydrated set changed (sync fault): recompute
        top = data.get("top_score")
        return RerankOutcome(
            [(hit, self._fetched[hit.chunk_id]) for hit in hits],
            top_score=None if top is None else float(top),
        )


class GenerateCodec:
    def encode(self, value: GeneratedDrafts | None) -> Any | None:
        if value is None:
            return None
        return {
            "drafts": [draft.model_dump(mode="json") for draft in value.drafts],
            "insufficient": sorted(value.insufficient),
            "choice": value.choice,
            "follow_ups": list(value.follow_ups),
        }

    def decode(self, data: Any) -> GeneratedDrafts | None:
        return GeneratedDrafts(
            [ClaimDraft.model_validate(row) for row in data["drafts"]],
            frozenset(data["insufficient"]),
            data.get("choice"),
            tuple(data.get("follow_ups", [])),
        )


class GroundCodec:
    """Raw checker verdicts; ``mode`` selection runs after the lookup (V5b replays V5a)."""

    def __init__(self, claim_ids: Collection[str]) -> None:
        self._claim_ids = list(claim_ids)

    def encode(self, value: RawVerdicts) -> Any | None:
        if value.parse_failure:
            return None
        return {"verdicts": [row.model_dump(mode="json") for row in value.verdicts]}

    def decode(self, data: Any) -> RawVerdicts | None:
        output = GroundOutput.model_validate(data, context={"claim_ids": self._claim_ids})
        return RawVerdicts(list(output.verdicts), TokenUsage())
