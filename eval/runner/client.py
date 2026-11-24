"""Per-item ``POST /v1/ask`` over HTTP, with a raw-frame event-type pre-check."""

from __future__ import annotations

from typing import Any

import httpx
from ask_client import _headers, iter_sse_frames
from rag.contracts import AskEvent, StreamError, validate_stream

from runner.errors import EventContractError, RunAborted
from runner.plan import canonical_json

EVENT_TYPES = frozenset(
    {"meta", "status", "parts", "retrieved", "claim", "gap", "clarify", "final", "debug", "error"}
)


class Unauthorized(RunAborted):
    """``/v1/ask`` answered 401: the access token expired or was rejected."""


class Transient(RunAborted):
    """A timeout or dropped connection calling ``/v1/ask``; the item may be retried."""


class ServerBusy(Transient):
    """``/v1/ask`` answered 429 or 5xx; retried with backoff like any transient failure."""


def parse_frames(frames: list[dict[str, Any]]) -> list[Any]:
    """Pre-check each raw frame's ``type``, then validate the stream grammar."""
    for frame in frames:
        if frame.get("type") not in EVENT_TYPES:
            raise EventContractError(frame.get("seq"), f"unknown event type {frame.get('type')!r}")
    try:
        validate_stream(frames)
        return [AskEvent.model_validate(f).root for f in frames]
    except (StreamError, ValueError) as exc:
        raise RunAborted(f"invalid stream: {' '.join(str(exc).split())[:200]}") from exc


def ask(client: httpx.Client, body: dict[str, Any], *, jwt: str, eval_key: str) -> list[Any]:
    """Send one canonical-JSON body; return the validated events or raise.

    ``RunAborted`` covers an HTTP failure or a broken stream, ``EventContractError`` an
    unknown event type. The error text never carries credentials.
    """
    headers = {**_headers(jwt, eval_key), "Content-Type": "application/json"}
    frames: list[dict[str, Any]] = []
    try:
        with client.stream("POST", "/v1/ask", content=canonical_json(body), headers=headers) as response:
            if response.status_code != 200:
                response.read()
                code = response.status_code
                error = Unauthorized if code == 401 else ServerBusy if code == 429 or code >= 500 else RunAborted
                raise error(f"http {response.status_code} from /v1/ask")
            try:
                for frame in iter_sse_frames(response.iter_lines()):
                    frames.append(frame)
                    if frame.get("type") not in EVENT_TYPES:
                        raise EventContractError(frame.get("seq"), f"unknown event type {frame.get('type')!r}")
            except ValueError as exc:
                raise RunAborted(f"invalid SSE stream: {exc}") from exc
    except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError) as exc:
        raise Transient(f"{type(exc).__name__} calling /v1/ask") from exc
    except httpx.HTTPError as exc:
        raise RunAborted(f"{type(exc).__name__} calling /v1/ask") from exc
    if not frames:
        raise RunAborted("empty stream")
    return parse_frames(frames)
