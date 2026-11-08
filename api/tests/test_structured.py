"""call_structured: validate with Pydantic, retry once, return ParseFailure (never raise)."""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest
from pydantic import BaseModel, ConfigDict, Field

from adapters.llm.fake import FakeChecker, FakeGenerator
from rag.model_ports import (
    CheckerUnavailable,
    GenerateResult,
    GeneratorUnavailable,
    TokenUsage,
)
from rag.structured import (
    ParseFailure,
    StructuredGeneration,
    call_structured,
    generate_structured,
)


class Verdict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grounded: bool
    citations: list[int] = Field(default_factory=list)


GOOD = '{"grounded": true, "citations": [1, 2]}'


def test_valid_first_answer_is_parsed_with_one_port_call() -> None:
    checker = FakeChecker([GOOD])
    result = call_structured(checker, Verdict, "judge this", stage="verify")
    assert isinstance(result, StructuredGeneration)
    assert result.value.grounded is True
    assert checker.calls == 1


def test_request_carries_the_schema_name_and_pydantic_json_schema() -> None:
    checker = FakeChecker([GOOD])
    call_structured(checker, Verdict, "judge this", stage="verify")
    request = checker.requests[0]
    assert request.prompt == "judge this"
    assert request.schema_name == "Verdict"
    assert request.json_schema == Verdict.model_json_schema()


def test_invalid_then_valid_retries_once_and_parses() -> None:
    checker = FakeChecker(['{"grounded": "maybe"}', GOOD])
    result = call_structured(checker, Verdict, "judge this", stage="verify")
    assert isinstance(result, StructuredGeneration)
    assert checker.calls == 2


def test_invalid_twice_returns_a_parse_failure_with_verbatim_raw() -> None:
    checker = FakeChecker(
        ['{"grounded": "maybe"}', '{"grounded": true, "citations": "none"}']
    )
    result = call_structured(checker, Verdict, "judge this", stage="verify")
    assert isinstance(result, ParseFailure)
    assert result.stage == "verify"
    assert result.raw == '{"grounded": true, "citations": "none"}'
    assert "citations" in result.reason
    assert checker.calls == 2


def test_non_json_is_a_parse_failure_reporting_the_json_error() -> None:
    checker = FakeChecker(["not json", "still not json"])
    result = call_structured(checker, Verdict, "judge this", stage="verify")
    assert isinstance(result, ParseFailure)
    assert result.raw == "still not json"
    assert "json_invalid" in result.reason


def test_parse_failure_is_frozen() -> None:
    failure = ParseFailure(stage="verify", reason="r", raw="{}")
    with pytest.raises(FrozenInstanceError):
        failure.reason = "other"


def test_checker_unavailability_propagates_and_is_not_parsed_away() -> None:
    checker = FakeChecker([GOOD], fail=True)
    with pytest.raises(CheckerUnavailable):
        call_structured(checker, Verdict, "judge this", stage="verify")
    assert checker.calls == 1


def test_the_port_is_called_at_most_twice_even_with_more_answers_queued() -> None:
    checker = FakeChecker(["bad", "bad", GOOD])
    result = call_structured(checker, Verdict, "judge this", stage="verify")
    assert isinstance(result, ParseFailure)
    assert checker.calls == 2


# --------------------------------------------------------- generate_structured


def _usage(prompt: int, completion: int, total: int) -> TokenUsage:
    return TokenUsage(
        prompt_tokens=prompt, completion_tokens=completion, total_tokens=total
    )


def test_generate_structured_returns_the_value_ttft_and_usage() -> None:
    generator = FakeGenerator(
        [GenerateResult(text=GOOD, ttft_ms=12.5, usage=_usage(3, 4, 7))]
    )
    result = generate_structured(generator, Verdict, "judge this", stage="generate")
    assert isinstance(result, StructuredGeneration)
    assert result.value == Verdict(grounded=True, citations=[1, 2])
    assert result.ttft_ms == 12.5
    assert result.usage == _usage(3, 4, 7)
    assert generator.calls == 1
    assert generator.requests[0].messages[0].content == "judge this"


def test_generate_structured_retries_once_and_sums_both_attempts() -> None:
    generator = FakeGenerator(
        [
            GenerateResult(text='{"grounded": "maybe"}', ttft_ms=10.0, usage=_usage(1, 2, 3)),
            GenerateResult(text=GOOD, ttft_ms=20.0, usage=_usage(4, 5, 9)),
        ]
    )
    result = generate_structured(generator, Verdict, "judge this", stage="generate")
    assert isinstance(result, StructuredGeneration)
    assert result.ttft_ms == 10.0
    assert result.usage == _usage(5, 7, 12)
    assert generator.calls == 2


def test_generate_structured_invalid_twice_carries_ttft_and_summed_usage() -> None:
    generator = FakeGenerator(
        [
            GenerateResult(text="not json", ttft_ms=10.0, usage=_usage(1, 2, 3)),
            GenerateResult(text="still not json", ttft_ms=20.0, usage=_usage(4, 5, 9)),
        ]
    )
    result = generate_structured(generator, Verdict, "judge this", stage="generate")
    assert isinstance(result, ParseFailure)
    assert result.stage == "generate"
    assert result.raw == "still not json"
    assert result.ttft_ms == 10.0
    assert result.usage == _usage(5, 7, 12)
    assert generator.calls == 2


def test_generate_structured_propagates_generator_unavailability() -> None:
    generator = FakeGenerator([GOOD], fail=True)
    with pytest.raises(GeneratorUnavailable):
        generate_structured(generator, Verdict, "judge this", stage="generate")
    assert generator.calls == 1
