"""DeepInfra Qwen3 reranker adapter (httpx only)."""
from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

import httpx

from config.models import RoleConfig
from rag.model_ports import RerankHit, RerankRequest, RerankResult, RerankUnavailable, TokenUsage

DEFAULT_BASE_URL = "https://api.deepinfra.com/v1/inference"
DEFAULT_TIMEOUT_SECONDS = 60.0
INSTRUCTION = "Given a Vietnamese legal question, retrieve the provisions of Vietnamese law that answer it"


class _Retryable(Exception):
    """Transient failure; ``rerank`` retries it exactly once."""


def connect(environ: Mapping[str, str], config: RoleConfig) -> "DeepInfraReranker":
    """Build the adapter from ``DEEPINFRA_API_KEY``."""
    api_key = (environ.get("DEEPINFRA_API_KEY") or "").strip()
    if not api_key:
        raise ValueError("DEEPINFRA_API_KEY is not set")
    return DeepInfraReranker(config, api_key)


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


class DeepInfraReranker:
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
            "queries": [request.query],
            "instruction": INSTRUCTION,
            "documents": request.documents,
        }
        headers = {"Authorization": f"bearer {self._api_key}"}
        url = f"{self._base_url}/{self._config.model}"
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
        scores = body.get("scores")
        if not isinstance(scores, list) or len(scores) != len(request.documents):
            raise RerankUnavailable("rerank API scores length differs from documents")
        hits = []
        for index, score in enumerate(scores):
            if isinstance(score, bool) or not isinstance(score, (int, float)):
                raise RerankUnavailable("rerank API returned a non-numeric score")
            if not math.isfinite(score):
                raise RerankUnavailable("rerank API returned a non-finite score", nonfinite=True)
            if not 0 <= score <= 1:
                raise RerankUnavailable("rerank API score outside [0, 1]")
            hits.append(RerankHit(index=index, relevance_score=score))
        hits.sort(key=lambda hit: (-hit.relevance_score, hit.index))
        if request.top_n is not None:
            hits = hits[:request.top_n]
        count = _count(body.get("input_tokens"))
        return RerankResult(results=hits, usage=TokenUsage(prompt_tokens=count, total_tokens=count))
