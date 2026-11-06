"""Pure AD-4 answer status, shared by all pipeline refusal paths."""
from collections.abc import Sequence

from rag.contracts import AnswerStatus, AskEventClaim, AskEventGap, ClaimKind, GapKind, Part


def compute(
    parts: Sequence[Part], claims: Sequence[AskEventClaim], gaps: Sequence[AskEventGap]
) -> AnswerStatus:
    counting = [gap for gap in gaps if gap.kind in (GapKind.part_not_found, GapKind.claim_dropped)]
    missing = {gap.part_id for gap in counting if gap.kind == GapKind.part_not_found}
    answered = {
        claim.part_id for claim in claims
        if claim.kind == ClaimKind.answer and claim.part_id not in missing
    }
    covered = [part.part_id in answered for part in parts]
    if not any(covered):
        return AnswerStatus.refused
    if all(covered) and not counting:
        return AnswerStatus.fully
    return AnswerStatus.partial
