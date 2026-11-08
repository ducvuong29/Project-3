"""DeepSeek generator and OpenAI checker adapters over ``httpx.MockTransport``."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Literal

import httpx
import pytest
from pydantic import BaseModel, ConfigDict, Field

from adapters.llm import deepseek, openai_checker
from config.models import RoleConfig
from rag.model_ports import (
    CheckerUnavailable,
    GenerateRequest,
    GeneratorUnavailable,
    Message,
    StructuredRequest,
)

GENERATOR = RoleConfig(
    provider="deepseek",
    model="deepseek-flash",
    family="deepseek",
    price_ref="https://example.test/deepseek",
    selection_id="model-selection-2026-11-01",
)
CHECKER = RoleConfig(
    provider="openai",
    model="gpt-5.4-nano",
    family="openai",
    price_ref="https://example.test/openai",
    selection_id="model-selection-2026-11-01",
)
REQUEST = GenerateRequest(messages=[Message(role="user", content="Xin chào")])


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def _sse(*chunks: dict) -> str:
    return "".join(f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n" for chunk in chunks) + (
        "data: [DONE]\n\n"
    )


def _generator(*, handler, base_url: str = "https://api.deepseek.com/v1") -> deepseek.DeepSeekGenerator:
    return deepseek.DeepSeekGenerator(
        GENERATOR, "test-key", base_url=base_url, client=_client(handler)
    )


# --- DeepSeek generator -------------------------------------------------------------------


def test_deepseek_streams_text_usage_ttft_and_finish_reason() -> None:
    seen: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == "https://api.deepseek.com/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer test-key"
        seen.append(json.loads(request.content))
        return httpx.Response(
            200,
            text=_sse(
                {"choices": [{"delta": {"content": "Xin "}, "finish_reason": None}]},
                {"choices": [{"delta": {"content": "chào"}, "finish_reason": None}]},
                {"choices": [{"delta": {}, "finish_reason": "stop"}]},
                {"choices": [], "usage": {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5}},
            ),
        )

    result = _generator(handler=handler).generate_stream(REQUEST)
    assert result.text == "Xin chào"
    assert result.finish_reason == "stop"
    assert result.usage.prompt_tokens == 3
    assert result.usage.completion_tokens == 2
    assert result.usage.total_tokens == 5
    assert result.ttft_ms >= 0
    payload = seen[0]
    assert payload["model"] == "deepseek-flash"
    assert payload["messages"] == [{"role": "user", "content": "Xin chào"}]
    assert payload["temperature"] == 0
    assert payload["stream"] is True
    assert payload["stream_options"] == {"include_usage": True}
    assert "max_tokens" not in payload


@pytest.mark.parametrize(
    "thinking, expected",
    [("disabled", {"type": "disabled"}), ("enabled", {"type": "enabled"}), (None, None)],
)
def test_deepseek_sends_the_configured_thinking_field_only_when_set(thinking, expected) -> None:
    seen: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, text=_sse({"choices": [{"delta": {}, "finish_reason": "stop"}]}))

    config = replace(GENERATOR, thinking=thinking)
    adapter = deepseek.DeepSeekGenerator(
        config, "test-key", client=_client(handler)
    )
    adapter.generate_stream(REQUEST)
    if expected is None:
        assert "thinking" not in seen[0]
    else:
        assert seen[0]["thinking"] == expected


def test_deepseek_sends_max_tokens_when_requested() -> None:
    seen: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, text=_sse({"choices": [{"delta": {}, "finish_reason": "stop"}]}))

    request = GenerateRequest(
        messages=[Message(role="user", content="hi")], max_tokens=64
    )
    _generator(handler=handler).generate_stream(request)
    assert seen[0]["max_tokens"] == 64


def test_deepseek_retries_a_500_once_then_succeeds() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(500, json={"error": {"message": "upstream"}})
        return httpx.Response(200, text=_sse({"choices": [{"delta": {"content": "ok"}, "finish_reason": "stop"}]}))

    result = _generator(handler=handler).generate_stream(REQUEST)
    assert result.text == "ok"
    assert calls == 2


def test_deepseek_retries_a_truncated_stream_once_then_raises_without_partial_text() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            text='data: {"choices": [{"delta": {"content": "partial"}, "finish_reason": null}]}\n\n',
        )

    with pytest.raises(GeneratorUnavailable, match=r"ended before \[DONE\]"):
        _generator(handler=handler).generate_stream(REQUEST)
    assert calls == 2


def test_deepseek_does_not_retry_a_400_and_reports_the_provider_message() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(400, json={"error": {"message": "unknown model"}})

    with pytest.raises(GeneratorUnavailable, match="unknown model"):
        _generator(handler=handler).generate_stream(REQUEST)
    assert calls == 1


def test_deepseek_reads_a_streamed_400_body_without_retrying() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        body = json.dumps({"error": {"message": "bad request"}}).encode("utf-8")
        return httpx.Response(400, stream=httpx.ByteStream(body))

    with pytest.raises(GeneratorUnavailable, match="bad request"):
        _generator(handler=handler).generate_stream(REQUEST)
    assert calls == 1


def test_deepseek_in_stream_error_is_terminal_and_not_retried() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            text=_sse({"error": {"message": "stream exploded"}}, {"choices": []}),
        )

    with pytest.raises(GeneratorUnavailable, match="stream exploded"):
        _generator(handler=handler).generate_stream(REQUEST)
    assert calls == 1


def test_deepseek_retries_timeouts_twice_then_raises() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(GeneratorUnavailable, match="timed out"):
        _generator(handler=handler).generate_stream(REQUEST)
    assert calls == 2


def test_deepseek_retries_invalid_sse_once_then_raises() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, text="data: not-json\n\ndata: [DONE]\n\n")

    with pytest.raises(GeneratorUnavailable, match="invalid SSE data"):
        _generator(handler=handler).generate_stream(REQUEST)
    assert calls == 2


def test_deepseek_finish_without_content_returns_empty_text() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, text=_sse({"choices": [{"delta": {}, "finish_reason": "stop"}]})
        )

    result = _generator(handler=handler).generate_stream(REQUEST)
    assert result.text == ""
    assert result.ttft_ms >= 0


def test_deepseek_connect_reads_only_environment_keys() -> None:
    with pytest.raises(ValueError, match="DEEPSEEK_API_KEY"):
        deepseek.connect({}, GENERATOR)
    adapter = deepseek.connect(
        {"DEEPSEEK_API_KEY": "key", "DEEPSEEK_BASE_URL": "https://proxy.test/v1/"},
        GENERATOR,
    )
    assert adapter._base_url == "https://proxy.test/v1"
    assert adapter._config is GENERATOR


def test_deepseek_default_base_url() -> None:
    adapter = deepseek.connect({"DEEPSEEK_API_KEY": "key"}, GENERATOR)
    assert adapter._base_url == "https://api.deepseek.com/v1"


# --- OpenAI checker -----------------------------------------------------------------------


class Citation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    article: str
    score: int = Field(default=0, ge=0, le=1)


class Verdict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grounded: bool
    citations: list[Citation] = Field(default_factory=list)


class LiteralVerdict(BaseModel):
    mode: Literal["only"]


class TupleVerdict(BaseModel):
    pair: tuple[int, str]


def _checker(*, handler, base_url: str = "https://api.openai.com/v1") -> openai_checker.OpenAIChecker:
    return openai_checker.OpenAIChecker(
        CHECKER, "test-key", base_url=base_url, client=_client(handler)
    )


def _structured() -> StructuredRequest:
    return StructuredRequest(
        prompt="judge this",
        schema_name="Verdict",
        json_schema=Verdict.model_json_schema(),
    )


def _chat(content, *, model: str = "gpt-5.4-nano") -> dict:
    return {
        "model": model,
        "choices": [{"message": {"content": content}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14},
    }


def test_openai_checker_posts_a_strict_schema_and_returns_the_raw_answer() -> None:
    seen: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == "https://api.openai.com/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer test-key"
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=_chat('{"grounded": true, "citations": []}'))

    result = _checker(handler=handler).check_batch(_structured())
    assert result.raw == '{"grounded": true, "citations": []}'
    assert result.model == "gpt-5.4-nano"
    assert result.usage.total_tokens == 14
    payload = seen[0]
    assert payload["model"] == "gpt-5.4-nano"
    assert payload["temperature"] == 0
    format_ = payload["response_format"]
    assert format_["type"] == "json_schema"
    assert format_["json_schema"]["name"] == "Verdict"
    assert format_["json_schema"]["strict"] is True
    schema = format_["json_schema"]["schema"]
    assert schema["required"] == ["grounded", "citations"]
    assert schema["additionalProperties"] is False


def test_openai_ground_output_round_trips_strict_nested_schema_and_usage():
    from rag.pipeline_schemas import GroundOutput
    from rag.structured import StructuredGeneration, call_structured

    seen = []
    verdict = {"claim_id": "c1", "verdict": "contradicted", "support_chunk_ids": [], "clause": None}
    def handler(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=_chat(json.dumps({"verdicts": [verdict]})))

    result = call_structured(_checker(handler=handler), GroundOutput, "check the claim", stage="ground",
                             context={"claim_ids": ["c1"]})
    assert isinstance(result, StructuredGeneration)
    assert result.value.model_dump() == {"verdicts": [verdict]}
    assert result.usage.prompt_tokens == 10 and result.usage.completion_tokens == 4
    assert result.usage.total_tokens == 14 and result.ttft_ms == 0
    assert len(seen) == 1
    format_ = seen[0]["response_format"]["json_schema"]
    assert format_["name"] == "GroundOutput" and format_["strict"] is True
    schema = format_["schema"]
    assert schema["additionalProperties"] is False and schema["required"] == ["verdicts"]
    assert schema["properties"]["verdicts"]["items"] == {"$ref": "#/$defs/GroundVerdict"}
    nested = schema["$defs"]["GroundVerdict"]
    assert nested["additionalProperties"] is False
    assert nested["required"] == ["claim_id", "verdict", "support_chunk_ids", "clause"]
    assert nested["properties"]["clause"]["anyOf"] == [{"type": "string"}, {"type": "null"}]
    assert nested["properties"]["verdict"]["enum"] == ["grounded", "unsupported", "contradicted"]


def test_openai_strict_schema_is_all_required_and_strips_unsupported_keywords() -> None:
    strict = openai_checker.strict_json_schema(Verdict.model_json_schema())
    assert strict["required"] == ["grounded", "citations"]
    assert strict["additionalProperties"] is False
    assert "title" not in strict
    citation = strict["$defs"]["Citation"]
    assert citation["required"] == ["article", "score"]
    assert citation["additionalProperties"] is False
    assert "minimum" not in citation["properties"]["score"]
    assert "maximum" not in citation["properties"]["score"]
    assert "default" not in citation["properties"]["score"]


def test_openai_strict_schema_converts_const_and_tuple_prefix_items() -> None:
    literal = openai_checker.strict_json_schema(LiteralVerdict.model_json_schema())
    mode = literal["properties"]["mode"]
    assert mode["enum"] == ["only"]
    assert "const" not in mode

    tuple_schema = openai_checker.strict_json_schema(TupleVerdict.model_json_schema())
    pair = tuple_schema["properties"]["pair"]
    assert "prefixItems" not in pair
    assert pair["items"] == {"anyOf": [{"type": "integer"}, {"type": "string"}]}
    assert "minItems" not in pair and "maxItems" not in pair


def test_openai_checker_joins_text_content_parts() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_chat(
                [
                    {"type": "text", "text": '{"grounded": '},
                    {"type": "text", "text": "true, \"citations\": []}"},
                ]
            ),
        )

    result = _checker(handler=handler).check_batch(_structured())
    assert result.raw == '{"grounded": true, "citations": []}'


def test_openai_checker_rejects_empty_content() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_chat("   "))

    with pytest.raises(CheckerUnavailable, match="empty"):
        _checker(handler=handler).check_batch(_structured())


@pytest.mark.parametrize("choice", [None, "not-an-object", 3])
def test_openai_checker_rejects_a_non_object_choice(choice) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [choice]})

    with pytest.raises(CheckerUnavailable, match="non-object choice"):
        _checker(handler=handler).check_batch(_structured())


def test_openai_checker_retries_a_429_once() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, json={"error": {"message": "rate limited"}})
        return httpx.Response(200, json=_chat('{"grounded": true}'))

    result = _checker(handler=handler).check_batch(_structured())
    assert result.raw == '{"grounded": true}'
    assert calls == 2


def test_openai_checker_does_not_retry_a_400() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(400, json={"error": {"message": "bad schema"}})

    with pytest.raises(CheckerUnavailable, match="bad schema"):
        _checker(handler=handler).check_batch(_structured())
    assert calls == 1


def test_openai_checker_retries_timeouts_twice_then_raises() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(CheckerUnavailable, match="timed out"):
        _checker(handler=handler).check_batch(_structured())
    assert calls == 2


def test_openai_checker_rejects_an_invalid_response_body() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html>not json</html>")

    with pytest.raises(CheckerUnavailable, match="invalid JSON"):
        _checker(handler=handler).check_batch(_structured())


def test_openai_checker_sends_max_completion_tokens_only_when_requested() -> None:
    seen: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=_chat('{"grounded": true}'))

    request = StructuredRequest(
        prompt="p",
        json_schema={"type": "object", "properties": {"grounded": {"type": "boolean"}}},
        max_output_tokens=32,
    )
    _checker(handler=handler).check_batch(request)
    assert seen[0]["max_completion_tokens"] == 32


def test_openai_checker_connect_reads_only_environment_keys() -> None:
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        openai_checker.connect({}, CHECKER)
    adapter = openai_checker.connect(
        {"OPENAI_API_KEY": "key", "OPENAI_BASE_URL": "https://proxy.test/v1/"},
        CHECKER,
    )
    assert adapter._base_url == "https://proxy.test/v1"


def test_deepinfra_checker_connect_reads_only_its_own_key() -> None:
    with pytest.raises(ValueError, match="DEEPINFRA_API_KEY"):
        openai_checker.connect_deepinfra({"OPENAI_API_KEY": "key"}, CHECKER)
    with pytest.raises(ValueError, match="DEEPINFRA_API_KEY"):
        openai_checker.connect_deepinfra({"DEEPINFRA_API_KEY": "  "}, CHECKER)
    adapter = openai_checker.connect_deepinfra({"DEEPINFRA_API_KEY": "key"}, CHECKER)
    assert adapter._base_url == "https://api.deepinfra.com/v1/openai"
