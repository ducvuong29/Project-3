"""Model ports of the RAG core: ``Generator``, ``Checker`` and ``Reranker``.

Provider SDKs and provider HTTP calls live only under ``adapters/``; this module declares the
surfaces and their Pydantic I/O, plus one typed unavailability per port. Ports are not wire
contracts, so they do not live in ``rag.contracts``.

Every request is immutable (``frozen=True, extra="forbid"``), and generation is fixed at
temperature 0: the product never samples.
"""
from __future__ import annotations

from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, field_validator


class GeneratorUnavailable(Exception):
    """The generator could not produce a complete stream (timeout, rate limit, cut stream)."""

    code = "generator_unavailable"


class CheckerUnavailable(Exception):
    """The checker could not answer (timeout, rate limit, server/API error)."""

    code = "checker_unavailable"


class RerankUnavailable(Exception):
    """The reranker could not return a complete order (timeout, rate limit, malformed order)."""

    code = "rerank_unavailable"

    def __init__(self, message: str, *, nonfinite: bool = False) -> None:
        super().__init__(message)
        self.nonfinite = nonfinite


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class TokenUsage(_Model):
    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)


class Message(_Model):
    role: Literal["system", "user", "assistant"]
    content: str


class GenerateRequest(_Model):
    messages: list[Message]
    temperature: float = 0.0
    max_tokens: int | None = Field(default=None, gt=0)

    @field_validator("messages")
    @classmethod
    def _messages_not_empty(cls, value: list[Message]) -> list[Message]:
        if not value:
            raise ValueError("messages must not be empty")
        return value

    @field_validator("temperature")
    @classmethod
    def _temperature_is_zero(cls, value: float) -> float:
        if value != 0:
            raise ValueError("temperature must be 0")
        return value


class GenerateResult(_Model):
    text: str
    ttft_ms: float = Field(ge=0)
    usage: TokenUsage = Field(default_factory=TokenUsage)
    finish_reason: str | None = None


class StructuredRequest(_Model):
    prompt: str = Field(min_length=1)
    schema_name: str = Field(default="structured_output", min_length=1)
    json_schema: dict[str, Any]
    max_output_tokens: int | None = Field(default=None, gt=0)

    @field_validator("json_schema")
    @classmethod
    def _schema_not_empty(cls, value: dict[str, Any]) -> dict[str, Any]:
        if not value:
            raise ValueError("json_schema must not be empty")
        return value


class StructuredResponse(_Model):
    raw: str
    usage: TokenUsage = Field(default_factory=TokenUsage)
    model: str | None = None


class RerankRequest(_Model):
    query: str = Field(min_length=1)
    documents: list[str]
    top_n: int | None = Field(default=None, gt=0)

    @field_validator("documents")
    @classmethod
    def _documents_not_empty(cls, value: list[str]) -> list[str]:
        if not value:
            raise ValueError("documents must not be empty")
        return value


class RerankHit(_Model):
    index: int = Field(ge=0)
    relevance_score: float


class RerankResult(_Model):
    results: list[RerankHit]
    usage: TokenUsage = Field(default_factory=TokenUsage)


class Generator(Protocol):
    def generate_stream(self, request: GenerateRequest) -> GenerateResult:
        """Return the complete text (buffered); raises :class:`GeneratorUnavailable`."""


class Checker(Protocol):
    def check_batch(self, request: StructuredRequest) -> StructuredResponse:
        """Return the raw structured answer; raises :class:`CheckerUnavailable`."""


class Reranker(Protocol):
    def rerank(self, request: RerankRequest) -> RerankResult:
        """Return a complete provider order; raises :class:`RerankUnavailable`."""
