"""Model ports: exactly three Protocols, frozen Pydantic I/O, one typed error per port."""

from __future__ import annotations

import inspect

import pytest
from pydantic import ValidationError

from adapters.llm.fake import FakeChecker, FakeGenerator
from adapters.rerank.fake import FakeReranker
from rag import model_ports
from rag.model_ports import (
    CheckerUnavailable,
    GenerateRequest,
    GenerateResult,
    Generator,
    GeneratorUnavailable,
    Message,
    RerankHit,
    RerankRequest,
    RerankResult,
    Reranker,
    RerankUnavailable,
    StructuredRequest,
    StructuredResponse,
    TokenUsage,
)


def _protocols() -> list[type]:
    return [
        value
        for value in vars(model_ports).values()
        if inspect.isclass(value)
        and getattr(value, "_is_protocol", False)
        and value is not model_ports.Protocol
    ]


def test_there_are_exactly_three_ports_with_one_method_each() -> None:
    protocols = {protocol.__name__: protocol for protocol in _protocols()}
    assert set(protocols) == {"Generator", "Checker", "Reranker"}
    assert [name for name in vars(Generator) if not name.startswith("_")] == ["generate_stream"]
    assert [name for name in vars(model_ports.Checker) if not name.startswith("_")] == [
        "check_batch"
    ]
    assert [name for name in vars(Reranker) if not name.startswith("_")] == ["rerank"]


@pytest.mark.parametrize(
    "error, code",
    [
        (GeneratorUnavailable, "generator_unavailable"),
        (CheckerUnavailable, "checker_unavailable"),
        (RerankUnavailable, "rerank_unavailable"),
    ],
)
def test_each_port_has_one_typed_error_with_a_code(error: type[Exception], code: str) -> None:
    assert issubclass(error, Exception)
    assert not issubclass(error, ValueError)
    assert error("boom").code == code


def test_generate_request_defaults_to_temperature_zero() -> None:
    request = GenerateRequest(messages=[Message(role="user", content="hi")])
    assert request.temperature == 0.0
    assert request.max_tokens is None


@pytest.mark.parametrize(
    "messages, temperature, max_tokens, message",
    [
        ([], 0.0, None, "messages must not be empty"),
        ([Message(role="user", content="hi")], 1.0, None, "temperature must be 0"),
        ([Message(role="user", content="hi")], 0.0, 0, "greater than 0"),
        ([{"role": "tool", "content": "x"}], 0.0, None, "role"),
    ],
)
def test_generate_request_rejects_invalid_input(
    messages, temperature, max_tokens, message
) -> None:
    with pytest.raises(ValidationError, match=message):
        GenerateRequest(messages=messages, temperature=temperature, max_tokens=max_tokens)


def test_generate_result_requires_a_non_negative_ttft_and_defaults_usage() -> None:
    result = GenerateResult(text="ok", ttft_ms=12.5)
    assert result.usage == TokenUsage()
    assert result.finish_reason is None
    with pytest.raises(ValidationError):
        GenerateResult(text="ok", ttft_ms=-1)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"prompt_tokens": -1},
        {"completion_tokens": -1},
        {"total_tokens": -1},
    ],
)
def test_token_usage_rejects_negative_counts(kwargs) -> None:
    with pytest.raises(ValidationError):
        TokenUsage(**kwargs)


@pytest.mark.parametrize(
    "factory, message",
    [
        (lambda: StructuredRequest(prompt="", json_schema={"type": "object"}), "prompt"),
        (lambda: StructuredRequest(prompt="p", json_schema={}), "json_schema"),
        (lambda: StructuredRequest(prompt="p", json_schema={"type": "object"}, max_output_tokens=0), "greater than 0"),
        (lambda: RerankRequest(query="", documents=["a"]), "query"),
        (lambda: RerankRequest(query="q", documents=[]), "documents"),
        (lambda: RerankRequest(query="q", documents=["a"], top_n=0), "greater than 0"),
        (lambda: RerankHit(index=-1, relevance_score=0.5), "greater than or equal to 0"),
    ],
)
def test_request_models_reject_invalid_input(factory, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        factory()


def test_models_are_frozen_and_forbid_extra_fields() -> None:
    request = GenerateRequest(messages=[Message(role="user", content="hi")])
    with pytest.raises(ValidationError, match="frozen"):
        request.temperature = 1.0
    with pytest.raises(ValidationError, match="extra"):
        GenerateRequest(messages=[Message(role="user", content="hi")], extra=1)
    with pytest.raises(ValidationError, match="extra"):
        StructuredResponse(raw="{}", extra=1)
    with pytest.raises(ValidationError, match="extra"):
        RerankResult(results=[], extra=1)


def test_fake_ports_return_the_port_shapes() -> None:
    generator = FakeGenerator(["xin chào"])
    generated = generator.generate_stream(
        GenerateRequest(messages=[Message(role="user", content="hi")])
    )
    assert generated == GenerateResult(text="xin chào", ttft_ms=0.0)

    checker = FakeChecker(['{"ok": true}'])
    checked = checker.check_batch(StructuredRequest(prompt="p", json_schema={"type": "object"}))
    assert checked == StructuredResponse(raw='{"ok": true}')

    reranker = FakeReranker([0.1, 0.9])
    reranked = reranker.rerank(RerankRequest(query="q", documents=["a", "b"], top_n=1))
    assert [hit.index for hit in reranked.results] == [1]


def test_fake_generator_failure_does_not_consume_the_scripted_queue() -> None:
    generator = FakeGenerator(["first"], fail=True)
    request = GenerateRequest(messages=[Message(role="user", content="hi")])
    with pytest.raises(GeneratorUnavailable):
        generator.generate_stream(request)
    generator.fail = False
    assert generator.generate_stream(request).text == "first"
