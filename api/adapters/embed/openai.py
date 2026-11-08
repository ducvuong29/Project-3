"""OpenAI-compatible embeddings adapter for the ``Embedder`` port (httpx only; no SDK).

Calls ``{base_url}/embeddings`` with the configured ``model`` and ``dimensions``
(``Qwen/Qwen3-Embedding-8B`` at 1024 on DeepInfra is the pin since 2026-11-08; OpenAI and
DeepInfra share this wire format, so each provider is one ``connect`` function).
``OPENAI_BASE_URL`` is env-only because the strict models config rejects unknown keys.
Every transport, rate-limit and API failure is :class:`EmbedderUnavailable`, so
``run_embed``'s existing three-attempt contract turns it into ``embed_failed``.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import httpx

from config.models import EmbeddingConfig
from rag.ports import EmbedderUnavailable

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_TIMEOUT_SECONDS = 60.0
_EMBEDDINGS_PATH = "/embeddings"


def connect(environ: Mapping[str, str], config: EmbeddingConfig) -> "OpenAIEmbedder":
    """Build the adapter from ``OPENAI_API_KEY`` / optional ``OPENAI_BASE_URL``."""
    api_key = (environ.get("OPENAI_API_KEY") or "").strip()
    if not api_key:
        raise ValueError("OPENAI_API_KEY is not set")
    base_url = (environ.get("OPENAI_BASE_URL") or "").strip() or DEFAULT_BASE_URL
    return OpenAIEmbedder(config, api_key, base_url=base_url)


DEEPINFRA_BASE_URL = "https://api.deepinfra.com/v1/openai"


def connect_deepinfra(environ: Mapping[str, str], config: EmbeddingConfig) -> "OpenAIEmbedder":
    """Same OpenAI-compatible wire format at DeepInfra; key from ``DEEPINFRA_API_KEY``."""
    api_key = (environ.get("DEEPINFRA_API_KEY") or "").strip()
    if not api_key:
        raise ValueError("DEEPINFRA_API_KEY is not set")
    return OpenAIEmbedder(config, api_key, base_url=DEEPINFRA_BASE_URL)


def _normalize(vector: Sequence[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0.0:
        return list(vector)
    return [value / norm for value in vector]


def _error_message(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return ""
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict) and isinstance(error.get("message"), str):
            return " ".join(error["message"].split())
    return ""


class OpenAIEmbedder:
    def __init__(
        self,
        config: EmbeddingConfig,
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

    @property
    def dimension(self) -> int:
        return self._config.dimension

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        request = {
            "model": self._config.model,
            "input": list(texts),
            "dimensions": self._config.dimension,
            "encoding_format": "float",
        }
        response = self._post(request)
        if response.status_code == 429:
            raise EmbedderUnavailable("embeddings API returned 429 (rate limited)")
        if response.status_code >= 500:
            raise EmbedderUnavailable(
                f"embeddings API returned {response.status_code}"
            )
        if response.status_code >= 400:
            detail = _error_message(response)
            suffix = f": {detail}" if detail else ""
            raise EmbedderUnavailable(
                f"embeddings API returned {response.status_code}{suffix}"
            )
        try:
            body = response.json()
        except ValueError as exc:
            raise EmbedderUnavailable(f"embeddings API returned invalid JSON: {exc}") from exc
        items = body.get("data") if isinstance(body, dict) else None
        if not isinstance(items, list) or len(items) != len(texts):
            received = len(items) if isinstance(items, list) else "no"
            raise EmbedderUnavailable(
                f"embeddings API returned {received} item(s) for {len(texts)} text(s)"
            )
        try:
            indexed = sorted(
                ((int(item["index"]), item) for item in items), key=lambda pair: pair[0]
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise EmbedderUnavailable(
                "embeddings API response has no integer index"
            ) from exc
        if [index for index, _ in indexed] != list(range(len(texts))):
            raise EmbedderUnavailable(
                "embeddings API returned duplicate or missing indices"
            )
        ordered = [item for _, item in indexed]
        vectors: list[list[float]] = []
        for item in ordered:
            embedding = item.get("embedding") if isinstance(item, dict) else None
            if not isinstance(embedding, list) or len(embedding) != self._config.dimension:
                size = len(embedding) if isinstance(embedding, list) else "no"
                raise EmbedderUnavailable(
                    f"embeddings API returned {size} dimension(s); "
                    f"expected {self._config.dimension}"
                )
            try:
                vector = [float(value) for value in embedding]
            except (TypeError, ValueError) as exc:
                raise EmbedderUnavailable(
                    f"embeddings API returned a non-numeric vector: {exc}"
                ) from exc
            vectors.append(_normalize(vector) if self._config.normalize else vector)
        return vectors

    def _post(self, request: dict[str, Any]) -> httpx.Response:
        headers = {"Authorization": f"Bearer {self._api_key}"}
        url = f"{self._base_url}{_EMBEDDINGS_PATH}"
        try:
            if self._client is None:
                with httpx.Client(timeout=self._timeout) as client:
                    return client.post(url, json=request, headers=headers)
            return self._client.post(url, json=request, headers=headers)
        except httpx.TimeoutException as exc:
            raise EmbedderUnavailable(f"embeddings API timed out: {exc}") from exc
        except httpx.HTTPError as exc:
            raise EmbedderUnavailable(f"embeddings API request failed: {exc}") from exc
