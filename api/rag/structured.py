"""Structured-output helper: validate, retry exactly once, then a side-effect-free failure.

``call_structured`` and ``generate_structured`` own no storage, network or logging side
effects. A provider outage is not a parse failure and is never swallowed:
:class:`CheckerUnavailable` / :class:`GeneratorUnavailable` propagate.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Generic, TypeVar

from pydantic import BaseModel, ValidationError

from rag.model_ports import (
    Checker,
    GenerateRequest,
    Generator,
    Message,
    StructuredRequest,
    TokenUsage,
)

SchemaT = TypeVar("SchemaT", bound=BaseModel)


@dataclass(frozen=True)
class ParseFailure:
    """The second raw answer could not be validated; ``raw`` is verbatim and unmodified.

    ``ttft_ms``/``usage`` carry what the provider already reported, so a failed
    generation stage still accounts for its calls and first-token latency.
    """

    stage: str
    reason: str
    raw: str
    ttft_ms: float = 0.0
    usage: TokenUsage = field(default_factory=TokenUsage)


@dataclass(frozen=True)
class StructuredGeneration(Generic[SchemaT]):
    """A validated generation plus the provider data the pipeline records."""

    value: SchemaT
    ttft_ms: float
    usage: TokenUsage


@dataclass(frozen=True)
class _Attempt:
    raw: str
    usage: TokenUsage
    ttft_ms: float


def _reason(exc: ValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return "validation failed"
    first = errors[0]
    location = ".".join(str(part) for part in first.get("loc", ())) or "<root>"
    message = " ".join(str(first.get("msg", "invalid")).split())
    return f"{first.get('type', 'invalid')} at {location}: {message}"


def _parse_with_retry(
    produce: Callable[[], _Attempt],
    schema: type[SchemaT],
    *,
    stage: str,
    context: Mapping | None = None,
) -> tuple[SchemaT | ParseFailure, list[_Attempt]]:
    """Make at most two attempts; return the parsed value or the second failure."""
    attempts: list[_Attempt] = []
    failure: ParseFailure | None = None
    for _ in range(2):
        attempt = produce()
        attempts.append(attempt)
        try:
            return schema.model_validate_json(attempt.raw, context=context), attempts
        except ValidationError as exc:
            failure = ParseFailure(stage=stage, reason=_reason(exc), raw=attempt.raw)
    assert failure is not None
    return failure, attempts


def _sum_usage(attempts: list[_Attempt]) -> TokenUsage:
    return TokenUsage(
        prompt_tokens=sum(attempt.usage.prompt_tokens for attempt in attempts),
        completion_tokens=sum(attempt.usage.completion_tokens for attempt in attempts),
        total_tokens=sum(attempt.usage.total_tokens for attempt in attempts),
    )


def call_structured(
    port: Checker,
    schema: type[SchemaT],
    prompt: str,
    *,
    stage: str,
    context: Mapping | None = None,
) -> StructuredGeneration[SchemaT] | ParseFailure:
    """Ask ``port`` for ``schema`` as JSON; retry once on validation failure.

    Returns the parsed model and provider usage on success, otherwise a :class:`ParseFailure`
    carrying the second answer's raw text. Provider unavailability is not caught.
    """
    request = StructuredRequest(
        prompt=prompt,
        schema_name=schema.__name__,
        json_schema=schema.model_json_schema(),
    )

    def produce() -> _Attempt:
        response = port.check_batch(request)
        return _Attempt(raw=response.raw, usage=response.usage, ttft_ms=0.0)

    result, attempts = _parse_with_retry(produce, schema, stage=stage, context=context)
    usage = _sum_usage(attempts)
    if isinstance(result, ParseFailure):
        return ParseFailure(stage=result.stage, reason=result.reason, raw=result.raw, usage=usage)
    return StructuredGeneration(value=result, ttft_ms=0.0, usage=usage)


def generate_structured(
    generator: Generator,
    schema: type[SchemaT],
    prompt: str,
    *,
    stage: str,
) -> StructuredGeneration[SchemaT] | ParseFailure:
    """Generate ``schema`` as JSON with the generator port; retry once.

    ``ttft_ms`` is the first attempt's time to first token; ``usage`` sums every
    attempt actually made. Provider unavailability is not caught.
    """
    request = GenerateRequest(messages=[Message(role="user", content=prompt)])

    def produce() -> _Attempt:
        response = generator.generate_stream(request)
        return _Attempt(raw=response.text, usage=response.usage, ttft_ms=response.ttft_ms)

    result, attempts = _parse_with_retry(produce, schema, stage=stage)
    if isinstance(result, ParseFailure):
        return ParseFailure(
            stage=result.stage,
            reason=result.reason,
            raw=result.raw,
            ttft_ms=attempts[0].ttft_ms,
            usage=_sum_usage(attempts),
        )
    return StructuredGeneration(
        value=result,
        ttft_ms=attempts[0].ttft_ms,
        usage=_sum_usage(attempts),
    )
