"""DeepInfra HTTP request, validation and retry contract."""
import json
import httpx
import pytest
from adapters.rerank import deepinfra
from config.models import load_model_roles
from rag.model_ports import RerankRequest, RerankUnavailable

REQUEST = RerankRequest(query="question", documents=["a", "b", "c"])

def adapter(handler):
    return deepinfra.DeepInfraReranker(load_model_roles().reranker, "key",
        client=httpx.Client(transport=httpx.MockTransport(handler)))

def test_broadcast_instruction_sorting_top_n_and_usage():
    def handler(request):
        assert str(request.url) == "https://api.deepinfra.com/v1/inference/Qwen/Qwen3-Reranker-0.6B"
        assert request.headers["authorization"] == "bearer key"
        assert json.loads(request.content) == {
            "queries": [REQUEST.query], "documents": REQUEST.documents,
            "instruction": "Given a Vietnamese legal question, retrieve the provisions of Vietnamese law that answer it",
        }
        return httpx.Response(200, json={"scores": [.4, .9, .1], "input_tokens": 12})
    result = adapter(handler).rerank(REQUEST.model_copy(update={"top_n": 2}))
    assert [(hit.index, hit.relevance_score) for hit in result.results] == [(1, .9), (0, .4)]
    assert result.usage.prompt_tokens == result.usage.total_tokens == 12
    assert len(adapter(handler).rerank(REQUEST).results) == 3

@pytest.mark.parametrize("body", [{}, [], {"scores": []}, {"scores": [.1]},
    {"scores": [.1, "bad", .2]}, {"scores": [.1, True, .2]}, {"scores": [.1, -1, .2]},
    {"scores": [.1, 2, .2]}, *({"scores": [.1, value, .2]} for value in
                             [float("nan"), float("inf"), float("-inf")])])
def test_bad_body_is_unavailable(body):
    with pytest.raises(RerankUnavailable):
        adapter(lambda request: httpx.Response(200, content=json.dumps(body))).rerank(REQUEST)

@pytest.mark.parametrize("failure", [429, 503, "timeout", "transport"])
@pytest.mark.parametrize("recover", [False, True])
def test_transient_failures_retry_exactly_once(failure, recover):
    calls = []
    def handler(request):
        calls.append(request)
        if recover and len(calls) == 2:
            return httpx.Response(200, json={"scores": [.4, .9, .1]})
        if failure == "timeout":
            raise httpx.ReadTimeout("slow", request=request)
        if failure == "transport":
            raise httpx.ConnectError("down", request=request)
        return httpx.Response(failure)
    if recover:
        assert len(adapter(handler).rerank(REQUEST).results) == 3
    else:
        with pytest.raises(RerankUnavailable):
            adapter(handler).rerank(REQUEST)
    assert len(calls) == 2

def test_4xx_does_not_retry_and_reports_detail():
    calls = []
    def handler(request):
        calls.append(request)
        return httpx.Response(400, json={"detail": "model not found"})
    with pytest.raises(RerankUnavailable, match="model not found"):
        adapter(handler).rerank(REQUEST)
    assert len(calls) == 1

def test_invalid_json_and_missing_key():
    with pytest.raises(RerankUnavailable, match="invalid JSON"):
        adapter(lambda request: httpx.Response(200, text="bad")).rerank(REQUEST)
    with pytest.raises(ValueError, match="DEEPINFRA_API_KEY"):
        deepinfra.connect({}, load_model_roles().reranker)
    instance = deepinfra.connect({"DEEPINFRA_API_KEY": "key", "DEEPINFRA_BASE_URL": "https://evil.test"},
                                load_model_roles().reranker)
    assert instance._base_url == deepinfra.DEFAULT_BASE_URL
