"""Pure final selection, coverage, notes and registry-backed answer copy."""
from collections.abc import Sequence, Set
from dataclasses import dataclass, replace
from datetime import date
from typing import Literal
from uuid import UUID

from rag.chunks import HydratedChunk
from rag.contracts import AnswerStatus, Citation, ClaimKind, GapKind, Part, TrustSummary, Verdict
from rag.effective import EffectiveStatus, effective_status_at
from rag.messages_vi import COMPOSE_VI, trust_summary
from rag.stages.ground import DroppedClaim
from rag.pipeline_schemas import ClaimDraft
from rag.status import compute


@dataclass(frozen=True)
class ComposedClaim:
    claim_id: str
    draft: ClaimDraft
    citations: list[Citation]
    verdict: Verdict

    @property
    def part_id(self) -> str:
        return self.draft.part_id

    @property
    def kind(self) -> ClaimKind:
        return self.draft.kind


@dataclass(frozen=True)
class ComposedGap:
    part_id: str | None
    kind: GapKind
    text: str


@dataclass(frozen=True)
class ComposeOutcome:
    claims: list[ComposedClaim]
    gaps: list[ComposedGap]
    answer_status: AnswerStatus
    trust_summary: TrustSummary
    suggestions: list[str]
    dropped_exceptions: int = 0


def topic_for(part: Part, topics: dict[str, str]) -> str:
    topic = topics.get(part.part_id, "").strip()
    if topic:
        return topic
    text = part.text.rstrip().rstrip("?").rstrip()
    return text[:1].lower() + text[1:]


def compose(
    parts: list[Part], rows: list[ComposedClaim], context: dict[UUID, HydratedChunk],
    *, question_date: date, mode: Literal["off", "observe", "enforce"],
    dropped: Sequence[DroppedClaim] = (), empty_parts: Set[str] = frozenset(),
    insufficient: Set[str] = frozenset(), domain: str | None = None,
    topics: dict[str, str] | None = None, closed_book: bool = False,
) -> ComposeOutcome:
    topics = topics or {}
    claims, gaps = [], []
    dropped_ids = {row.claim_id for row in dropped}
    dropped_parts = []
    dropped_exceptions = 0
    valid_parts = {part.part_id for part in parts}
    for row in rows:
        if row.part_id not in valid_parts:
            continue
        citations = []
        for citation in row.citations:
            chunk = context.get(citation.chunk_id)
            if chunk is None:
                continue
            try:
                in_window = effective_status_at(chunk.effective_date, chunk.expiry_date, question_date) == EffectiveStatus.in_force
            except ValueError:
                in_window = False
            if in_window:
                citations.append(citation)
        rejected = (not closed_book and not citations) or row.part_id in empty_parts or row.part_id in insufficient
        if mode == "enforce":
            rejected = rejected or row.verdict != Verdict.grounded or row.claim_id in dropped_ids
        if rejected:
            if row.kind == ClaimKind.exception:
                dropped_exceptions += 1
            elif mode == "enforce" and row.part_id not in empty_parts and row.part_id not in insufficient:
                dropped_parts.append(row.part_id)
            continue
        claims.append(replace(row, citations=citations))
    covered = {row.part_id for row in claims if row.kind == ClaimKind.answer}
    noted_docs = set()
    for part in parts:
        topic = topic_for(part, topics)
        text = COMPOSE_VI["gap_about_topic"].format(topic=topic)
        gaps.extend(ComposedGap(part.part_id, GapKind.claim_dropped, text)
                    for part_id in dropped_parts if part_id == part.part_id)
        if part.part_id not in covered and part.part_id not in dropped_parts:
            gaps.append(ComposedGap(part.part_id, GapKind.part_not_found, text))
        for row in claims:
            if row.part_id != part.part_id:
                continue
            for citation in row.citations:
                chunk = context[citation.chunk_id]
                if chunk.doc_id not in noted_docs and chunk.pages_unindexed > 0:
                    gaps.append(ComposedGap(part.part_id, GapKind.pages_unindexed,
                                           COMPOSE_VI["pages_unindexed"].format(N=chunk.pages_unindexed)))
                    noted_docs.add(chunk.doc_id)
    counting = {gap.part_id for gap in gaps if gap.kind in (GapKind.part_not_found, GapKind.claim_dropped)}
    if domain is not None and counting:
        gaps.append(ComposedGap(None, GapKind.domain_limited, COMPOSE_VI["domain_limited"]))
    status = compute(parts, claims, gaps)
    separator = COMPOSE_VI["topic_separator"]
    summary = trust_summary(status, closed_book=closed_book,
        found=separator.join(topic_for(part, topics) for part in parts if part.part_id in covered),
        missing=separator.join(topic_for(part, topics) for part in parts if part.part_id in counting))
    suggestions = ([COMPOSE_VI["suggestion"]] if not closed_book and status != AnswerStatus.fully else [])
    return ComposeOutcome(claims, gaps, status, summary, suggestions, dropped_exceptions)
