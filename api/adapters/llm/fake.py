"""Deterministic generator/checker fakes for unit tests (no provider call)."""
from __future__ import annotations

from collections.abc import Sequence

from rag.model_ports import (
    CheckerUnavailable,
    GenerateRequest,
    GenerateResult,
    GeneratorUnavailable,
    StructuredRequest,
    StructuredResponse,
    TokenUsage,
)


class FakeGenerator:
    """Returns queued results in order; ``fail`` raises before the queue is consumed."""

    def __init__(
        self,
        results: Sequence[GenerateResult | str] | None = None,
        *,
        fail: bool = False,
    ) -> None:
        self._results = list(results or [])
        self.fail = fail
        self.calls = 0
        self.requests: list[GenerateRequest] = []

    def generate_stream(self, request: GenerateRequest) -> GenerateResult:
        self.calls += 1
        self.requests.append(request)
        if self.fail:
            raise GeneratorUnavailable("FakeGenerator configured to fail")
        if not self._results:
            return GenerateResult(text="", ttft_ms=0.0)
        result = self._results.pop(0)
        return result if isinstance(result, GenerateResult) else GenerateResult(
            text=result, ttft_ms=0.0
        )


class FakeChecker:
    """Returns queued raw answers in order; the default answer is ``{}``."""

    def __init__(self, raws: Sequence[str] | None = None, *, fail: bool = False, usage: Sequence[TokenUsage] | None = None) -> None:
        self._raws = list(raws or [])
        self._usage = list(usage or [])
        self.fail = fail
        self.calls = 0
        self.requests: list[StructuredRequest] = []

    def check_batch(self, request: StructuredRequest) -> StructuredResponse:
        self.calls += 1
        self.requests.append(request)
        if self.fail:
            raise CheckerUnavailable("FakeChecker configured to fail")
        raw = self._raws.pop(0) if self._raws else "{}"
        return StructuredResponse(raw=raw, usage=self._usage.pop(0) if self._usage else TokenUsage())
