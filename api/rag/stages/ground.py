"""One checker batch over resolved claims, with mode-dependent selection."""
from dataclasses import dataclass, field
import json
from typing import Literal
from uuid import UUID

from rag.chunks import HydratedChunk
from rag.contracts import Verdict
from rag.model_ports import Checker, TokenUsage
from rag.pipeline_schemas import ClaimDraft, GroundOutput, GroundVerdict
from rag.prompts import PromptDocument, build, load_prompt
from rag.structured import ParseFailure, call_structured


@dataclass(frozen=True)
class ResolvedClaim:
    claim_id: str
    draft: ClaimDraft


@dataclass(frozen=True)
class ClaimResult:
    claim: ResolvedClaim
    verdict: Verdict
    support_chunk_ids: list[UUID]
    clause: str | None


@dataclass(frozen=True)
class DroppedClaim:
    claim_id: str
    reason: Literal["unsupported", "contradicted", "no_support"]


@dataclass(frozen=True)
class GroundOutcome:
    results: list[ClaimResult] = field(default_factory=list)
    grounded: list[ClaimResult] = field(default_factory=list)
    dropped: list[DroppedClaim] = field(default_factory=list)
    support_out_of_context: int = 0
    usage: TokenUsage = field(default_factory=TokenUsage)
    parse_failure: bool = False


@dataclass(frozen=True)
class RawVerdicts:
    """The checker's raw answer: the cacheable part of the grounding check."""

    verdicts: list[GroundVerdict] = field(default_factory=list)
    usage: TokenUsage = field(default_factory=TokenUsage)
    parse_failure: bool = False


def check_verdicts(
    resolved: list[ResolvedClaim],
    context: dict[UUID, HydratedChunk],
    checker: Checker,
) -> RawVerdicts:
    """Make the one checker batch call; the verdicts are mode-independent."""
    payload = {"claims": [
        {"claim_id": row.claim_id, "part_id": row.draft.part_id,
         "kind": row.draft.kind.value, "text": row.draft.text}
        for row in resolved
    ]}
    prompt = build(
        load_prompt("ground"), question=json.dumps(payload, ensure_ascii=False),
        documents=[PromptDocument(id=str(chunk.chunk_id), text=chunk.text)
                   for chunk in context.values()],
    )
    output = call_structured(checker, GroundOutput, prompt, stage="ground",
                             context={"claim_ids": [row.claim_id for row in resolved]})
    if isinstance(output, ParseFailure):
        return RawVerdicts(usage=output.usage, parse_failure=True)
    return RawVerdicts(list(output.value.verdicts), output.usage)


def select_verdicts(
    raw: RawVerdicts,
    resolved: list[ResolvedClaim],
    context: dict[UUID, HydratedChunk],
    *,
    mode: Literal["observe", "enforce"],
) -> GroundOutcome:
    """Turn raw verdicts into results, grounded claims and drops for ``mode``."""
    if raw.parse_failure:
        return GroundOutcome(usage=raw.usage, parse_failure=True)
    verdicts = {row.claim_id: row for row in raw.verdicts}
    results, grounded, dropped = [], [], []
    foreign = 0
    for claim in resolved:
        row = verdicts[claim.claim_id]
        support = []
        for raw_id in row.support_chunk_ids:
            try:
                chunk_id = UUID(raw_id)
            except ValueError:
                foreign += 1
                continue
            if chunk_id not in context:
                foreign += 1
            elif chunk_id not in support:
                support.append(chunk_id)
        result = ClaimResult(claim, Verdict(row.verdict), support, row.clause)
        results.append(result)
        if row.verdict == "grounded" and any(context[key].article_ids for key in support):
            grounded.append(result)
        elif mode == "enforce":
            reason = row.verdict if row.verdict != "grounded" else "no_support"
            dropped.append(DroppedClaim(claim.claim_id, reason))
    return GroundOutcome(results, grounded, dropped, foreign, raw.usage)


def ground(
    resolved: list[ResolvedClaim],
    context: dict[UUID, HydratedChunk],
    checker: Checker,
    *,
    mode: Literal["observe", "enforce"],
) -> GroundOutcome:
    if not resolved:
        return GroundOutcome()
    return select_verdicts(check_verdicts(resolved, context, checker), resolved, context, mode=mode)
