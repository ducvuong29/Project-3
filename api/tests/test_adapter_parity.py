"""Registry/role parity and the model-id-change-with-fakes acceptance check."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import httpx
import pytest

from adapters import registry
from adapters.embed.openai import OpenAIEmbedder
from adapters.llm.deepseek import DeepSeekGenerator
from adapters.llm.fake import FakeChecker
from adapters.llm.openai_checker import OpenAIChecker
from adapters.rerank.fake import FakeReranker
from adapters.rerank.deepinfra import DeepInfraReranker
from config.models import (
    DEFAULT_MODELS_PATH,
    ROLE_NAMES,
    ConfigError,
    EmbeddingConfig,
    load_model_roles,
)
from rag.model_ports import GenerateRequest, Message, RerankRequest, StructuredRequest

ENV = {
    "OPENAI_API_KEY": "openai-key",
    "DEEPSEEK_API_KEY": "deepseek-key",
    "DEEPINFRA_API_KEY": "deepinfra-key",
}


def test_registry_connectors_cover_exactly_the_model_roles() -> None:
    assert set(registry._CONNECTORS) == set(ROLE_NAMES)
    assert registry._CONNECTORS["embedding"]["openai"] is registry.embed_openai.connect
    assert registry._CONNECTORS["embedding"]["deepinfra"] is registry.embed_openai.connect_deepinfra
    assert registry._CONNECTORS["generator"]["deepseek"] is registry.deepseek.connect
    assert registry._CONNECTORS["checker"]["openai"] is registry.openai_checker.connect
    assert (
        registry._CONNECTORS["checker"]["deepinfra"]
        is registry.openai_checker.connect_deepinfra
    )
    assert registry._CONNECTORS["reranker"]["deepinfra"] is registry.deepinfra.connect


def test_resolve_builds_each_shipped_role() -> None:
    assert isinstance(registry.resolve("embedding", ENV), OpenAIEmbedder)
    assert isinstance(registry.resolve("generator", ENV), DeepSeekGenerator)
    assert isinstance(registry.resolve("checker", ENV), OpenAIChecker)
    assert isinstance(registry.resolve("reranker", ENV), DeepInfraReranker)


def test_unknown_role_is_rejected_before_the_config_is_read(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="unknown model role"):
        registry.resolve("retriever", ENV, path=tmp_path / "missing.yaml")


def test_unknown_provider_is_rejected_and_lists_known_providers() -> None:
    roles = load_model_roles()
    with pytest.raises(ConfigError, match="unknown provider") as caught:
        registry.build(
            "generator", replace(roles.generator, provider="nope"), ENV
        )
    assert "deepseek" in str(caught.value)


def test_build_embedding_uses_the_loaded_vector_keys_and_replaces_the_pin() -> None:
    params = EmbeddingConfig(
        provider="openai", model="old-model", dimension=1024, normalize=True, batch_size=64
    )
    role = load_model_roles().embedding
    adapter = registry.build("embedding", role, ENV, embedding_params=params)
    assert isinstance(adapter, OpenAIEmbedder)
    assert adapter._config.model == role.model
    assert adapter._config.dimension == 1024


def _sse(*chunks: dict) -> str:
    return "".join(f"data: {json.dumps(chunk)}\n\n" for chunk in chunks) + "data: [DONE]\n\n"


def test_model_id_change_through_the_registry_keeps_outputs_identical(
    tmp_path: Path, monkeypatch
) -> None:
    text = DEFAULT_MODELS_PATH.read_text(encoding="utf-8")
    changed = (
        text.replace("  model: deepseek-flash", "  model: deepseek-flash-2027")
        .replace("  model: Qwen/Qwen3-235B-A22B-Instruct-2507", "  model: Qwen/Qwen3-235B-A22B-Instruct-2507-2027")
        .replace("  model: Qwen/Qwen3-Reranker-4B", "  model: Qwen/Qwen3-Reranker-0.6B")
    )
    path = tmp_path / "models.yaml"
    path.write_text(changed, encoding="utf-8")

    before = load_model_roles()
    after = load_model_roles(path)
    assert before.generator.model != after.generator.model
    assert before.checker.model != after.checker.model
    assert before.reranker.model != after.reranker.model

    payloads: dict[str, list[dict]] = {"generator": [], "checker": [], "reranker": []}

    def generator_handler(request: httpx.Request) -> httpx.Response:
        payloads["generator"].append(json.loads(request.content))
        return httpx.Response(
            200,
            text=_sse(
                {"choices": [{"delta": {"content": "cùng đầu ra"}, "finish_reason": None}]},
                {"choices": [{"delta": {}, "finish_reason": "stop"}]},
            ),
        )

    def checker_handler(request: httpx.Request) -> httpx.Response:
        payloads["checker"].append(json.loads(request.content))
        return httpx.Response(
            200, json={"choices": [{"message": {"content": '{"grounded": true}'}}]}
        )

    def reranker_handler(request: httpx.Request) -> httpx.Response:
        payloads["reranker"].append(str(request.url).split("/inference/")[1])
        return httpx.Response(
            200, json={"scores": [0.9]}
        )

    def generator_connect(environ, config):
        return DeepSeekGenerator(
            config,
            "key",
            client=httpx.Client(transport=httpx.MockTransport(generator_handler)),
        )

    def checker_connect(environ, config):
        return OpenAIChecker(
            config,
            "key",
            client=httpx.Client(transport=httpx.MockTransport(checker_handler)),
        )

    def reranker_connect(environ, config):
        return DeepInfraReranker(
            config,
            "key",
            client=httpx.Client(transport=httpx.MockTransport(reranker_handler)),
        )

    monkeypatch.setitem(registry._CONNECTORS["generator"], "deepseek", generator_connect)
    monkeypatch.setitem(registry._CONNECTORS["checker"], "deepinfra", checker_connect)
    monkeypatch.setitem(registry._CONNECTORS["reranker"], "deepinfra", reranker_connect)

    def run(roles):
        generator = registry.build("generator", roles.generator, ENV)
        text = generator.generate_stream(
            GenerateRequest(messages=[Message(role="user", content="q")])
        ).text
        checker = registry.build("checker", roles.checker, ENV)
        raw = checker.check_batch(
            StructuredRequest(prompt="p", json_schema={"type": "object"})
        ).raw
        reranker = registry.build("reranker", roles.reranker, ENV)
        hits = [
            (hit.index, hit.relevance_score)
            for hit in reranker.rerank(
                RerankRequest(query="q", documents=["a"])
            ).results
        ]
        return text, raw, hits

    assert run(before) == run(after) == ("cùng đầu ra", '{"grounded": true}', [(0, 0.9)])
    assert [payload["model"] for payload in payloads["generator"]] == [
        before.generator.model,
        after.generator.model,
    ]
    assert [payload["model"] for payload in payloads["checker"]] == [
        before.checker.model,
        after.checker.model,
    ]
    assert payloads["reranker"] == [
        before.reranker.model,
        after.reranker.model,
    ]


def test_fakes_honour_their_ports_and_knobs() -> None:
    checker = FakeChecker(['{"grounded": true}'])
    response = checker.check_batch(
        StructuredRequest(prompt="p", json_schema={"type": "object"})
    )
    assert response.raw == '{"grounded": true}'

    reranker = FakeReranker([0.2, 0.9, 0.5])
    top_two = reranker.rerank(RerankRequest(query="q", documents=["a", "b", "c"], top_n=2))
    assert [(hit.index, hit.relevance_score) for hit in top_two.results] == [
        (1, 0.9),
        (2, 0.5),
    ]
    everything = reranker.rerank(RerankRequest(query="q", documents=["a", "b", "c"]))
    assert len(everything.results) == 3


def test_deepinfra_embedding_connect_uses_its_own_key_and_base_url() -> None:
    from adapters.embed.openai import DEEPINFRA_BASE_URL, connect_deepinfra

    config = EmbeddingConfig(
        provider="deepinfra", model="m", dimension=1024, normalize=True, batch_size=64
    )
    adapter = connect_deepinfra({"DEEPINFRA_API_KEY": "k"}, config)
    assert isinstance(adapter, OpenAIEmbedder)
    assert adapter._base_url == DEEPINFRA_BASE_URL
    with pytest.raises(ValueError, match="DEEPINFRA_API_KEY") as caught:
        connect_deepinfra({"OPENAI_API_KEY": "sk-x", "DEEPINFRA_API_KEY": " "}, config)
    assert "sk-x" not in str(caught.value)
