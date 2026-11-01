"""Jina reranker adapter (httpx only).

The response is validated before it reaches the pipeline: provider order is preserved, but
missing results, repeated/out-of-range indexes, non-numeric scores and non-descending scores
are all :class:`RerankUnavailable`. There is no ``JINA_BASE_URL`` knob; the base URL is a
constructor argument for tests only.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

import httpx

from config.models import RoleConfig
from rag.model_ports import RerankHit, RerankRequest, RerankResult, RerankUnavailable, TokenUsage

DEFAULT_BASE_URL = "https://api.jina.ai/v1"
DEFAULT_TIMEOUT_SECONDS = 60.0
_RERANK_PATH = "/rerank"


class _Retryable(Exception):
    """Transient failure; ``rerank`` retries it exactly once."""


def connect(environ: Mapping[str, str], config: RoleConfig) -> "JinaReranker":
    """Build the adapter from ``JINA_API_KEY``."""
    api_key = (environ.get("JINA_API_KEY") or "").strip()
    if not api_key:
        raise ValueError("JINA_API_KEY is not set")
    return JinaReranker(config, api_key)


def _error_message(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return ""
    if isinstance(body, dict):
        detail = body.get("detail")
        if isinstance(detail, str) and detail.strip():
            return " ".join(detail.split())
        error = body.get("error")
        if isinstance(error, dict) and isinstance(error.get("message"), str):
            return " ".join(error["message"].split())
        if isinstance(error, str) and error.strip():
            return " ".join(error.split())
    return ""


def _count(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


class JinaReranker:
    def __init__(
        self,
        config: RoleConfig,
        api_key: str,
        *,
        base_url: str = DEFAULT_BASE_URL,
        client: httpx.Client | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self._config = config
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._client = client
        self._timeout = timeout

    def rerank(self, request: RerankRequest) -> RerankResult:
        for attempt in range(2):
            try:
                return self._one(request)
            except _Retryable as exc:
                if attempt == 1:
                    raise RerankUnavailable(str(exc)) from exc
        raise AssertionError("unreachable")

    def _one(self, request: RerankRequest) -> RerankResult:
        payload: dict[str, Any] = {
            "model": self._config.model,
            "query": request.query,
            "documents": request.documents,
        }
        if request.top_n is not None:
            payload["top_n"] = request.top_n
        headers = {"Authorization": f"Bearer {self._api_key}"}
        url = f"{self._base_url}{_RERANK_PATH}"
        try:
            if self._client is None:
                with httpx.Client(timeout=self._timeout) as client:
                    response = client.post(url, json=payload, headers=headers)
            else:
                response = self._client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            raise _Retryable(f"rerank API timed out: {exc}") from exc
        except httpx.HTTPError as exc:
            raise _Retryable(f"rerank API request failed: {exc}") from exc

        if response.status_code != 200:
            detail = _error_message(response)
            suffix = f": {detail}" if detail else ""
            message = f"rerank API returned {response.status_code}{suffix}"
            if response.status_code == 429 or response.status_code >= 500:
                raise _Retryable(message)
            raise RerankUnavailable(message)
        try:
            body = response.json()
        except ValueError as exc:
            raise RerankUnavailable(f"rerank API returned invalid JSON: {exc}") from exc
        if not isinstance(body, dict):
            raise RerankUnavailable("rerank API returned invalid JSON: not an object")
        return self._parse(body, request)

    def _parse(self, body: dict[str, Any], request: RerankRequest) -> RerankResult:
        results = body.get("results")
        if not isinstance(results, list) or not results:
            raise RerankUnavailable("rerank API returned no results")
        requested = request.top_n if request.top_n is not None else len(request.documents)
        expected = min(requested, len(request.documents))
        if len(results) > expected:
            raise RerankUnavailable(
                f"rerank API returned {len(results)} results, expected at most {expected}"
            )
        if len(results) < expected:
            raise RerankUnavailable(
                f"rerank API returned {len(results)} results, expected {expected}"
            )
        hits: list[RerankHit] = []
        seen: set[int] = set()
        for result in results:
            if not isinstance(result, dict):
                raise RerankUnavailable("rerank API returned a non-object result")
            index = result.get("index")
            if isinstance(index, bool) or not isinstance(index, int):
                raise RerankUnavailable(f"rerank API returned invalid document index {index!r}")
            if not 0 <= index < len(request.documents):
                raise RerankUnavailable(
                    f"rerank API returned document index {index} outside "
                    f"0..{len(request.documents) - 1}"
                )
            if index in seen:
                raise RerankUnavailable(f"rerank API repeated document index {index}")
            seen.add(index)
            score = result.get("relevance_score")
            if isinstance(score, bool) or not isinstance(score, (int, float)):
                raise RerankUnavailable(
                    f"rerank API returned invalid relevance_score {score!r} for index {index}"
                )
            if not math.isfinite(float(score)):
                raise RerankUnavailable(
                    f"rerank API returned non-finite relevance_score {score!r} "
                    f"for index {index}"
                )
            hits.append(RerankHit(index=index, relevance_score=float(score)))
        scores = [hit.relevance_score for hit in hits]
        if scores != sorted(scores, reverse=True):
            raise RerankUnavailable("rerank API results are not in descending score order")
        usage_data = body.get("usage")
        usage = TokenUsage()
        if isinstance(usage_data, dict):
            usage = TokenUsage(total_tokens=_count(usage_data.get("total_tokens")))
        return RerankResult(results=hits, usage=usage)
