"""OpenAI-compatible Structured Outputs checker adapter (httpx only; no OpenAI SDK).

Serves OpenAI and DeepInfra (same ``/chat/completions`` wire format); the provider only
changes the API key variable and base URL.

The provider schema is transformed for strict mode: every object gets
``additionalProperties: false`` and all of its properties in ``required``; keywords strict
mode rejects (numeric/string/array bounds, defaults, titles, ...) are removed. A
single-value ``const`` becomes a one-item ``enum``, and tuple ``prefixItems`` becomes a
union ``items`` schema (Pydantic still validates the exact tuple afterwards).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import httpx

from config.models import RoleConfig
from rag.model_ports import (
    CheckerUnavailable,
    StructuredRequest,
    StructuredResponse,
    TokenUsage,
)

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEEPINFRA_BASE_URL = "https://api.deepinfra.com/v1/openai"
DEFAULT_TIMEOUT_SECONDS = 120.0
_CHAT_PATH = "/chat/completions"

# Keywords OpenAI Structured Outputs strict mode rejects. ``$defs``/``$ref``/``anyOf``/
# ``allOf``/``description``/``enum`` stay; the rest is stripped recursively.
_UNSUPPORTED = frozenset(
    {
        "$schema", "$id", "$comment", "title", "default", "examples", "const",
        "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf",
        "minLength", "maxLength", "pattern", "format",
        "minItems", "maxItems", "uniqueItems", "prefixItems", "contains",
        "minProperties", "maxProperties", "patternProperties", "propertyNames",
        "unevaluatedProperties", "unevaluatedItems",
        "dependentRequired", "dependentSchemas", "not", "if", "then", "else",
        "discriminator", "xml", "externalDocs", "deprecated", "readOnly", "writeOnly",
    }
)


class _Retryable(Exception):
    """Transient failure; ``check_batch`` retries it exactly once."""


def connect(environ: Mapping[str, str], config: RoleConfig) -> "OpenAIChecker":
    """Build the adapter from ``OPENAI_API_KEY`` / optional ``OPENAI_BASE_URL``."""
    api_key = (environ.get("OPENAI_API_KEY") or "").strip()
    if not api_key:
        raise ValueError("OPENAI_API_KEY is not set")
    base_url = (environ.get("OPENAI_BASE_URL") or "").strip() or DEFAULT_BASE_URL
    return OpenAIChecker(config, api_key, base_url=base_url)


def connect_deepinfra(environ: Mapping[str, str], config: RoleConfig) -> "OpenAIChecker":
    """Same wire format at DeepInfra; key from ``DEEPINFRA_API_KEY``."""
    api_key = (environ.get("DEEPINFRA_API_KEY") or "").strip()
    if not api_key:
        raise ValueError("DEEPINFRA_API_KEY is not set")
    return OpenAIChecker(config, api_key, base_url=DEEPINFRA_BASE_URL)


def _error_message(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return ""
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict) and isinstance(error.get("message"), str):
            return " ".join(error["message"].split())
        if isinstance(error, str):
            return " ".join(error.split())
        message = body.get("message")
        if isinstance(message, str):
            return " ".join(message.split())
    return ""


def _strict(node: Any) -> Any:
    if not isinstance(node, dict):
        return node
    out = {key: _strict(value) for key, value in node.items() if key not in _UNSUPPORTED}
    if "const" in node and "enum" not in node:
        out["enum"] = [node["const"]]
    prefix = node.get("prefixItems")
    if isinstance(prefix, list) and prefix:
        transformed = [_strict(item) for item in prefix]
        if all(item == transformed[0] for item in transformed):
            out["items"] = transformed[0]
        else:
            out["items"] = {"anyOf": transformed}
    for key in ("properties", "$defs"):
        container = out.get(key)
        if isinstance(container, dict):
            out[key] = {name: _strict(value) for name, value in container.items()}
    if isinstance(out.get("items"), dict):
        out["items"] = _strict(out["items"])
    for key in ("anyOf", "allOf"):
        if isinstance(out.get(key), list):
            out[key] = [_strict(value) for value in out[key]]
    if out.get("type") == "object" or isinstance(out.get("properties"), dict):
        out["additionalProperties"] = False
        properties = out.get("properties")
        out["required"] = list(properties) if isinstance(properties, dict) else []
    return out


def strict_json_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Return the strict-mode form of a JSON schema (all properties required, no bounds)."""
    return _strict(schema)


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


def _content_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for part in content:
            if isinstance(part, dict) and part.get("type") == "text":
                text = part.get("text")
                if isinstance(text, str):
                    parts.append(text)
        return "".join(parts)
    return ""


class OpenAIChecker:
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

    def check_batch(self, request: StructuredRequest) -> StructuredResponse:
        for attempt in range(2):
            try:
                return self._one(request)
            except _Retryable as exc:
                if attempt == 1:
                    raise CheckerUnavailable(str(exc)) from exc
        raise AssertionError("unreachable")

    def _one(self, request: StructuredRequest) -> StructuredResponse:
        payload: dict[str, Any] = {
            "model": self._config.model,
            "messages": [{"role": "user", "content": request.prompt}],
            "temperature": 0,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": request.schema_name,
                    "strict": True,
                    "schema": strict_json_schema(request.json_schema),
                },
            },
        }
        if request.max_output_tokens is not None:
            payload["max_completion_tokens"] = request.max_output_tokens
        headers = {"Authorization": f"Bearer {self._api_key}"}
        url = f"{self._base_url}{_CHAT_PATH}"
        try:
            if self._client is None:
                with httpx.Client(timeout=self._timeout) as client:
                    response = client.post(url, json=payload, headers=headers)
            else:
                response = self._client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            raise _Retryable(f"checker API timed out: {exc}") from exc
        except httpx.HTTPError as exc:
            raise _Retryable(f"checker API request failed: {exc}") from exc

        if response.status_code != 200:
            detail = _error_message(response)
            suffix = f": {detail}" if detail else ""
            message = f"checker API returned {response.status_code}{suffix}"
            if response.status_code == 429 or response.status_code >= 500:
                raise _Retryable(message)
            raise CheckerUnavailable(message)
        try:
            body = response.json()
        except ValueError as exc:
            raise CheckerUnavailable(f"checker API returned invalid JSON: {exc}") from exc
        choices = body.get("choices") if isinstance(body, dict) else None
        first = choices[0] if isinstance(choices, list) and choices else None
        if not isinstance(first, dict):
            raise CheckerUnavailable("checker API returned a non-object choice")
        message = first.get("message")
        content = _content_text(message.get("content") if isinstance(message, dict) else None)
        if not content.strip():
            raise CheckerUnavailable("checker API returned empty content")
        model = body.get("model") if isinstance(body, dict) else None
        return StructuredResponse(
            raw=content,
            usage=_usage(body.get("usage") if isinstance(body, dict) else None),
            model=model if isinstance(model, str) else None,
        )
