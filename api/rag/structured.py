"""Structured-output helper: validate, retry exactly once, then a side-effect-free failure.

``call_structured`` owns no storage, network or logging side effects. A provider outage is
not a parse failure and is never swallowed: :class:`CheckerUnavailable` propagates.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from rag.model_ports import Checker, StructuredRequest

SchemaT = TypeVar("SchemaT", bound=BaseModel)


@dataclass(frozen=True)
class ParseFailure:
    """The second raw answer could not be validated; ``raw`` is verbatim and unmodified."""

    stage: str
    reason: str
    raw: str


def _reason(exc: ValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return "validation failed"
    first = errors[0]
    location = ".".join(str(part) for part in first.get("loc", ())) or "<root>"
    message = " ".join(str(first.get("msg", "invalid")).split())
    return f"{first.get('type', 'invalid')} at {location}: {message}"


def call_structured(
    port: Checker,
    schema: type[SchemaT],
    prompt: str,
    *,
    stage: str,
) -> SchemaT | ParseFailure:
    """Ask ``port`` for ``schema`` as JSON; retry once on validation failure.

    Returns the parsed model on the first success, otherwise a :class:`ParseFailure`
    carrying the second answer's raw text. Provider unavailability is not caught.
    """
    request = StructuredRequest(
        prompt=prompt,
        schema_name=schema.__name__,
        json_schema=schema.model_json_schema(),
    )
    failure: ParseFailure | None = None
    for _ in range(2):
        response = port.check_batch(request)
        try:
            return schema.model_validate_json(response.raw)
        except ValidationError as exc:
            failure = ParseFailure(stage=stage, reason=_reason(exc), raw=response.raw)
    assert failure is not None
    return failure
