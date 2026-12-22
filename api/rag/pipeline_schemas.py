"""Pydantic shapes of the pipeline's structured LLM outputs (AD-17).

These are validated from the model's JSON text; a validation error is a parse
failure. Strings are AD-7-normalized before validation, matching the contract
models.
"""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationInfo, field_validator, model_validator

from rag.contracts import ClaimKind
from rag.text import nfc

FOLLOW_UP_MAX = 3
FOLLOW_UP_MAX_CHARS = 200

NfcStr = Annotated[str, BeforeValidator(lambda value: nfc(value) if isinstance(value, str) else value)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SplitPart(_Model):
    part_id: NfcStr = Field(min_length=1)
    text: NfcStr = Field(min_length=1)
    topic: NfcStr | None = None


class SplitOutput(_Model):
    parts: list[SplitPart] = Field(min_length=1, max_length=5)

    @model_validator(mode="after")
    def _unique_part_ids(self) -> SplitOutput:
        ids = [part.part_id for part in self.parts]
        if len(ids) != len(set(ids)):
            raise ValueError("part_id values must be unique")
        return self


class ClaimDraft(_Model):
    part_id: NfcStr = Field(min_length=1)
    kind: ClaimKind
    text: NfcStr = Field(min_length=1)
    cited_chunk_ids: list[NfcStr]


class PartSufficiency(_Model):
    part_id: NfcStr = Field(min_length=1)
    insufficient: bool


class ClaimsOutput(_Model):
    claims: list[ClaimDraft]
    parts: list[PartSufficiency] = Field(default_factory=list)
    # Story 4.4a: filled only when the prompt carries the eval framing; the pipeline
    # validates it against the request's option keys.
    choice: NfcStr | None = None
    # Up to FOLLOW_UP_MAX suggested next questions (abstain prompt v2). Best effort: a
    # malformed or oversized list is trimmed, never a parse failure of the answer.
    follow_ups: list[NfcStr] = Field(default_factory=list)

    @field_validator("follow_ups", mode="before")
    @classmethod
    def _lenient_follow_ups(cls, value: object) -> list[str]:
        if not isinstance(value, list):
            return []
        cleaned: list[str] = []
        for item in value:
            text = nfc(item).strip() if isinstance(item, str) else ""
            if text and len(text) <= FOLLOW_UP_MAX_CHARS and text not in cleaned:
                cleaned.append(text)
        return cleaned[:FOLLOW_UP_MAX]

    @model_validator(mode="after")
    def _unique_sufficiency_part_ids(self) -> ClaimsOutput:
        ids = [part.part_id for part in self.parts]
        if len(ids) != len(set(ids)):
            raise ValueError("sufficiency part_id values must be unique")
        return self


class GroundVerdict(_Model):
    claim_id: NfcStr = Field(min_length=1)
    verdict: Literal["grounded", "unsupported", "contradicted"]
    support_chunk_ids: list[str]
    clause: NfcStr | None


class GroundOutput(_Model):
    verdicts: list[GroundVerdict]

    @model_validator(mode="after")
    def _exact_claim_ids(self, info: ValidationInfo) -> GroundOutput:
        ids = [row.claim_id for row in self.verdicts]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate claim_id")
        if info.context is not None and "claim_ids" in info.context:
            if set(ids) != set(info.context["claim_ids"]):
                raise ValueError("verdict claim_ids must exactly match the resolved drafts")
        return self
