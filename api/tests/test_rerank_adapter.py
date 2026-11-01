"""Jina reranker adapter over ``httpx.MockTransport``; order is validated before use."""

from __future__ import annotations

import json

import httpx
import pytest

from adapters.rerank import jina
from config.models import RoleConfig
from rag.model_ports import RerankRequest, RerankUnavailable

RERANKER = RoleConfig(
    provider="jina",
    model="jina-reranker-v2-base-multilingual",
    family="jina",
    price_ref="https://example.test/jina",
    selection_id="model-selection-2026-11-01",
)
DOCUMENTS = ["đoạn một", "đoạn hai", "đoạn ba"]


def _request(top_n: int | None = None) -> RerankRequest:
    return RerankRequest(query="câu hỏi", documents=DOCUMENTS, top_n=top_n)


def _adapter(handler) -> jina.JinaReranker:
    return jina.JinaReranker(
        RERANKER,
        "test-key",
        base_url="https://api.jina.ai/v1",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def _hits(*pairs: tuple[int, float]) -> dict:
    return {
        "results": [
            {"index": index, "relevance_score": score} for index, score in pairs
        ],
        "usage": {"total_tokens": 12},
    }


def test_jina_posts_the_model_query_documents_and_top_n() -> None:
    seen: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == "https://api.jina.ai/v1/rerank"
        assert request.headers["authorization"] == "Bearer test-key"
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=_hits((2, 0.9), (0, 0.4)))

    result = _adapter(handler).rerank(_request(top_n=2))
    assert [(hit.index, hit.relevance_score) for hit in result.results] == [
        (2, 0.9),
        (0, 0.4),
    ]
    assert result.usage.total_tokens == 12
    payload = seen[0]
    assert payload["model"] == "jina-reranker-v2-base-multilingual"
    assert payload["query"] == "câu hỏi"
    assert payload["documents"] == DOCUMENTS
    assert payload["top_n"] == 2


def test_jina_omits_top_n_when_not_requested() -> None:
    seen: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=_hits((0, 0.9), (1, 0.5), (2, 0.1)))

    result = _adapter(handler).rerank(_request())
    assert [hit.index for hit in result.results] == [0, 1, 2]
    assert "top_n" not in seen[0]


def test_jina_preserves_provider_order() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_hits((1, 0.8), (2, 0.7), (0, 0.6)))

    result = _adapter(handler).rerank(_request())
    assert [hit.index for hit in result.results] == [1, 2, 0]


def test_jina_retries_a_429_once() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, json={"detail": "rate limited"})
        return httpx.Response(200, json=_hits((0, 0.9), (1, 0.5), (2, 0.1)))

    result = _adapter(handler).rerank(_request())
    assert len(result.results) == 3
    assert calls == 2


def test_jina_does_not_retry_a_400_and_reports_the_detail() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(400, json={"detail": "model not found"})

    with pytest.raises(RerankUnavailable, match="model not found"):
        _adapter(handler).rerank(_request())
    assert calls == 1


def test_jina_retries_timeouts_twice_then_raises() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(RerankUnavailable, match="timed out"):
        _adapter(handler).rerank(_request())
    assert calls == 2


def test_jina_rejects_empty_or_missing_results() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"results": []})

    with pytest.raises(RerankUnavailable, match="no results"):
        _adapter(handler).rerank(_request())


def test_jina_rejects_more_results_than_requested() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_hits((0, 0.9), (1, 0.8), (2, 0.7)))

    with pytest.raises(RerankUnavailable, match="at most 2"):
        _adapter(handler).rerank(_request(top_n=2))


def test_jina_rejects_fewer_results_than_requested() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_hits((0, 0.9), (1, 0.5)))

    with pytest.raises(RerankUnavailable, match="expected 3"):
        _adapter(handler).rerank(_request())


def test_jina_rejects_a_duplicate_index() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_hits((0, 0.9), (0, 0.5), (1, 0.1)))

    with pytest.raises(RerankUnavailable, match="repeated"):
        _adapter(handler).rerank(_request())


def test_jina_rejects_an_out_of_range_index() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_hits((0, 0.9), (1, 0.5), (5, 0.1)))

    with pytest.raises(RerankUnavailable, match="outside"):
        _adapter(handler).rerank(_request())


def test_jina_rejects_a_boolean_index() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_hits((True, 0.9), (1, 0.5), (2, 0.1)))

    with pytest.raises(RerankUnavailable, match="invalid document index"):
        _adapter(handler).rerank(_request())


def test_jina_rejects_a_non_numeric_score() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"results": [
                {"index": 0, "relevance_score": "high"},
                {"index": 1, "relevance_score": 0.5},
                {"index": 2, "relevance_score": 0.1},
            ]},
        )

    with pytest.raises(RerankUnavailable, match="invalid relevance_score"):
        _adapter(handler).rerank(_request())


def test_jina_rejects_non_descending_scores() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_hits((0, 0.1), (1, 0.9), (2, 0.5)))

    with pytest.raises(RerankUnavailable, match="descending"):
        _adapter(handler).rerank(_request())


@pytest.mark.parametrize("score", [float("nan"), float("inf"), float("-inf")])
def test_jina_rejects_non_finite_scores(score: float) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.dumps(_hits((0, score), (1, 0.5), (2, 0.1)))
        return httpx.Response(200, content=body.encode("utf-8"))

    with pytest.raises(RerankUnavailable, match="non-finite"):
        _adapter(handler).rerank(_request())


def test_jina_rejects_a_non_object_result() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"results": [
                {"index": 0, "relevance_score": 0.9},
                "nope",
                {"index": 2, "relevance_score": 0.1},
            ]},
        )

    with pytest.raises(RerankUnavailable, match="non-object"):
        _adapter(handler).rerank(_request())


def test_jina_connect_requires_only_the_api_key_and_has_no_base_url_env() -> None:
    with pytest.raises(ValueError, match="JINA_API_KEY"):
        jina.connect({}, RERANKER)
    adapter = jina.connect(
        {"JINA_API_KEY": "key", "JINA_BASE_URL": "https://evil.test"}, RERANKER
    )
    assert adapter._base_url == "https://api.jina.ai/v1"
    assert adapter._config is RERANKER
