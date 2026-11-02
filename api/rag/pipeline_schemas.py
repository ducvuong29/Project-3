"""Pydantic shapes of the pipeline's structured LLM outputs (AD-17).

These are validated from the model's JSON text; a validation error is a parse
failure. Strings are AD-7-normalized before validation, matching the contract
models.
"""
from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from rag.contracts import ClaimKind
from rag.text import nfc

NfcStr = Annotated[str, BeforeValidator(lambda value: nfc(value) if isinstance(value, str) else value)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SplitPart(_Model):
    part_id: NfcStr = Field(min_length=1)
    text: NfcStr = Field(min_length=1)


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


class ClaimsOutput(_Model):
    claims: list[ClaimDraft]
