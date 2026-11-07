"""DeepSeek generator adapter (httpx only; SSE stream buffered before returning).

The port promises complete text or one typed error, so a cut stream is retried once and then
discarded; no partial text ever leaves this module. ``DEEPSEEK_BASE_URL`` is env-only because
the strict models config rejects unknown keys.
"""
from __future__ import annotations

import json
import time
from collections.abc import Mapping
from typing import Any

import httpx

from config.models import RoleConfig
from rag.model_ports import (
    GenerateRequest,
    GenerateResult,
    GeneratorUnavailable,
    TokenUsage,
)

DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_TIMEOUT_SECONDS = 120.0
_CHAT_PATH = "/chat/completions"


class _Retryable(Exception):
    """Transient failure; ``generate_stream`` retries it exactly once."""


def connect(environ: Mapping[str, str], config: RoleConfig) -> "DeepSeekGenerator":
    """Build the adapter from ``DEEPSEEK_API_KEY`` / optional ``DEEPSEEK_BASE_URL``."""
    api_key = (environ.get("DEEPSEEK_API_KEY") or "").strip()
    if not api_key:
        raise ValueError("DEEPSEEK_API_KEY is not set")
    base_url = (environ.get("DEEPSEEK_BASE_URL") or "").strip() or DEFAULT_BASE_URL
    return DeepSeekGenerator(config, api_key, base_url=base_url)


def _error_text(error: Any) -> str:
    if isinstance(error, dict):
        message = error.get("message")
        if isinstance(message, str) and message.strip():
            return " ".join(message.split())
    if isinstance(error, str) and error.strip():
        return " ".join(error.split())
    return "unknown error"


def _error_message(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return ""
    if isinstance(body, dict):
        if "error" in body:
            return _error_text(body["error"])
        message = body.get("message")
        if isinstance(message, str):
            return " ".join(message.split())
    return ""


def _count(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


def _usage(data: Any) -> TokenUsage:
    if not isinstance(data, dict):
        return TokenUsage()
    return TokenUsage(
        prompt_tokens=_count(data.get("prompt_tokens")),
        completion_tokens=_count(data.get("completion_tokens")),
        total_tokens=_count(data.get("total_tokens")),
    )


class DeepSeekGenerator:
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

    def generate_stream(self, request: GenerateRequest) -> GenerateResult:
        for attempt in range(2):
            try:
                return self._one(request)
            except _Retryable as exc:
                if attempt == 1:
                    raise GeneratorUnavailable(str(exc)) from exc
        raise AssertionError("unreachable")

    def _one(self, request: GenerateRequest) -> GenerateResult:
        payload: dict[str, Any] = {
            "model": self._config.model,
            "messages": [message.model_dump() for message in request.messages],
            "temperature": 0,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if self._config.thinking is not None:
            payload["thinking"] = {"type": self._config.thinking}
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Accept": "text/event-stream",
        }
        url = f"{self._base_url}{_CHAT_PATH}"
        started = time.perf_counter()
        try:
            if self._client is None:
                with httpx.Client(timeout=self._timeout) as client:
                    with client.stream("POST", url, json=payload, headers=headers) as response:
                        return self._consume(response, started)
            with self._client.stream("POST", url, json=payload, headers=headers) as response:
                return self._consume(response, started)
        except (_Retryable, GeneratorUnavailable):
            raise
        except httpx.TimeoutException as exc:
            raise _Retryable(f"DeepSeek API timed out: {exc}") from exc
        except httpx.HTTPError as exc:
            raise _Retryable(f"DeepSeek API request failed: {exc}") from exc

    def _consume(self, response: httpx.Response, started: float) -> GenerateResult:
        if response.status_code != 200:
            # A streamed error response is not read yet; read it before ``.json()`` so a
            # 400/401 raises ``GeneratorUnavailable`` instead of ``ResponseNotRead``.
            response.read()
            detail = _error_message(response)
            suffix = f": {detail}" if detail else ""
            message = f"DeepSeek API returned {response.status_code}{suffix}"
            if response.status_code == 429 or response.status_code >= 500:
                raise _Retryable(message)
            raise GeneratorUnavailable(message)

        parts: list[str] = []
        usage = TokenUsage()
        finish_reason: str | None = None
        first_token_ms: float | None = None
        done = False
        for line in response.iter_lines():
            line = line.strip()
            if not line or not line.startswith("data:"):
                continue
            payload = line[len("data:"):].strip()
            if payload == "[DONE]":
                done = True
                break
            try:
                chunk = json.loads(payload)
            except json.JSONDecodeError as exc:
                raise _Retryable(f"DeepSeek API sent invalid SSE data: {exc}") from exc
            if not isinstance(chunk, dict):
                raise _Retryable("DeepSeek API sent a non-object SSE chunk")
            if "error" in chunk:
                raise GeneratorUnavailable(
                    f"DeepSeek API stream error: {_error_text(chunk['error'])}"
                )
            if "usage" in chunk:
                usage = _usage(chunk["usage"])
            choices = chunk.get("choices")
            if not isinstance(choices, list) or not choices:
                continue
            choice = choices[0]
            if not isinstance(choice, dict):
                continue
            finish = choice.get("finish_reason")
            if finish:
                finish_reason = str(finish)
            delta = choice.get("delta")
            content = delta.get("content") if isinstance(delta, dict) else None
            if isinstance(content, str) and content:
                if first_token_ms is None:
                    first_token_ms = (time.perf_counter() - started) * 1000.0
                parts.append(content)
        if not done:
            raise _Retryable("DeepSeek stream ended before [DONE]")
        elapsed = (time.perf_counter() - started) * 1000.0
        return GenerateResult(
            text="".join(parts),
            ttft_ms=first_token_ms if first_token_ms is not None else elapsed,
            usage=usage,
            finish_reason=finish_reason,
        )
