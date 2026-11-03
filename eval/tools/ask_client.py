"""Eval-side client for the served eval-only ``POST /v1/ask`` stream (Story 3.3c).

The client takes an injected ``httpx.Client`` so tests can use
``httpx.ASGITransport`` or ``httpx.MockTransport``. It parses SSE frames into
``AskEvent`` models, validates the whole stream with ``rag.contracts.validate_stream``
and measures the client-side time to the first ``status`` frame. It talks to the
backend only over HTTP; it never imports ``rag.pipeline`` or ``rag.stages``.
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

# The eval suite runs with ``pythonpath = ../api tools``; a direct CLI invocation
# from the repository root does not, so make ``rag`` importable here too.
_API_ROOT = Path(__file__).resolve().parents[2] / "api"
if str(_API_ROOT) not in sys.path:
    sys.path.insert(0, str(_API_ROOT))

import httpx
from pydantic import ValidationError

from rag.contracts import AskEvent, StreamError, validate_stream

_EVAL_KEY_HEADER = "X-Eval-Key"


@dataclass(frozen=True)
class AskOutcome:
    """One ``/v1/ask`` request, parsed and validated.

    ``events`` holds the frames that parsed as ``AskEvent`` models (all of them
    when the stream is valid). ``error`` is set for an HTTP error, malformed SSE,
    a Pydantic validation failure or a stream that breaks the grammar. ``error``
    does not mean the request failed semantically: an ``error`` terminal event is
    a valid stream and is left for the caller to interpret. ``first_status_s`` is
    the client-observed seconds from request start to the first ``status`` frame,
    or ``None`` when no status frame arrived.
    """

    events: list[AskEvent] = field(default_factory=list)
    http_status: int | None = None
    error: str | None = None
    first_status_s: float | None = None


def _headers(jwt: str, eval_key: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {jwt}",
        _EVAL_KEY_HEADER: eval_key,
        "Accept": "text/event-stream",
    }


def _frame(event: str | None, data: list[str]) -> dict[str, Any]:
    if event is None:
        raise ValueError("data frame without an event name")
    if not data:
        raise ValueError(f"event {event!r} has no data line")
    try:
        payload = json.loads("\n".join(data))
    except json.JSONDecodeError as exc:
        raise ValueError(f"event {event!r} data is not JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"event {event!r} data must be a JSON object")
    if payload.get("type") != event:
        raise ValueError(
            f"event name {event!r} does not match data.type {payload.get('type')!r}"
        )
    return payload


def iter_sse_frames(lines: Iterable[str]) -> Iterable[dict[str, Any]]:
    """Yield one dict per complete SSE frame; a truncated final frame is an error."""
    event: str | None = None
    data: list[str] = []
    for raw in lines:
        line = raw.rstrip("\r")
        if line == "":
            if event is not None or data:
                yield _frame(event, data)
            event, data = None, []
            continue
        if line.startswith(":"):
            continue
        if line.startswith("event:"):
            event = line[len("event:"):].strip()
            continue
        if line.startswith("data:"):
            value = line[len("data:"):]
            data.append(value[1:] if value.startswith(" ") else value)
            continue
        # ``id:`` and ``retry:`` are valid SSE fields this stream never uses.
    if event is not None or data:
        raise ValueError("stream ended without a blank line after the last frame")


def parse_sse_text(text: str) -> list[dict[str, Any]]:
    """Parse recorded SSE text into frame dicts (useful for tests and fixtures)."""
    return list(iter_sse_frames(text.splitlines()))


def _error_code(body: str) -> str:
    """The ``code`` of an API error envelope, or a short fallback for 422 bodies."""
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return "unknown"
    if not isinstance(payload, dict):
        return "unknown"
    code = payload.get("code")
    if isinstance(code, str) and code:
        return code
    detail = payload.get("detail")
    if isinstance(detail, list) and detail and isinstance(detail[0], dict):
        first = detail[0]
        return str(first.get("type") or first.get("msg") or "validation_error")
    return "unknown"


def stream_ask(
    client: httpx.Client,
    body: dict[str, Any],
    *,
    jwt: str,
    eval_key: str,
) -> AskOutcome:
    """POST one ask body and return its parsed, validated event stream."""
    start = time.perf_counter()
    frames: list[dict[str, Any]] = []
    first_status_s: float | None = None
    error: str | None = None
    status: int | None = None
    try:
        with client.stream(
            "POST",
            "/v1/ask",
            json=body,
            headers=_headers(jwt, eval_key),
        ) as response:
            status = response.status_code
            if status != 200:
                text = response.read().decode("utf-8", "replace")
                return AskOutcome(
                    events=[],
                    http_status=status,
                    error=f"http {status}: {_error_code(text)}",
                    first_status_s=None,
                )
            try:
                for frame in iter_sse_frames(response.iter_lines()):
                    frames.append(frame)
                    if first_status_s is None and frame.get("type") == "status":
                        first_status_s = time.perf_counter() - start
            except ValueError as exc:
                error = f"invalid SSE stream: {exc}"
    except httpx.HTTPError as exc:
        return AskOutcome(
            events=[],
            http_status=status,
            error=f"{type(exc).__name__}: {exc}",
            first_status_s=first_status_s,
        )

    if error is None:
        try:
            validate_stream(frames)
        except StreamError as exc:
            error = str(exc)

    events: list[AskEvent] = []
    for frame in frames:
        try:
            events.append(AskEvent.model_validate(frame))
        except ValidationError:
            break
    return AskOutcome(
        events=events,
        http_status=status,
        error=error,
        first_status_s=first_status_s,
    )
