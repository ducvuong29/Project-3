"""Story 3.3c: the eval-side ``/v1/ask`` SSE client.

Every test uses ``httpx.MockTransport``; no socket is opened and no model is
called. The recorded SSE fixtures are the same streams the contract test
validates.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import httpx
import pytest
from ask_client import (
    AskOutcome,
    iter_sse_frames,
    parse_sse_text,
    stream_ask,
)
from rag.contracts import SCHEMA_VERSION, AskEvent

EVAL = Path(__file__).resolve().parents[1]
FIXTURES = EVAL / "tests" / "fixtures"


def _fixture(name: str) -> bytes:
    return (FIXTURES / f"{name}.sse").read_bytes()


def _client(handler) -> httpx.Client:
    return httpx.Client(
        transport=httpx.MockTransport(handler), base_url="http://ask.test"
    )


def _sse(frames: list[dict]) -> bytes:
    return "".join(
        f"event: {frame['type']}\ndata: {json.dumps(frame)}\n\n" for frame in frames
    ).encode("utf-8")


def _meta(seq: int = 1) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "request_id": "00000000-0000-4000-8000-000000000001",
        "seq": seq,
        "type": "meta",
        "rung": "V0",
        "config_hash": "cfg-test",
        "git_commit": "abc123",
        "corpus_version": "live",
        "corpus_as_of": "2026-10-01T00:00:00Z",
        "question_date": "2025-06-01",
        "question_date_source": "request",
        "observe_only": False,
    }


def _handler(
    body: bytes,
    *,
    seen: list[dict] | None = None,
    status: int = 200,
):
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(
                {
                    "method": request.method,
                    "path": request.url.path,
                    "headers": {key.lower(): value for key, value in request.headers.items()},
                    "body": json.loads(request.content or b"{}"),
                }
            )
        return httpx.Response(
            status, content=body, headers={"content-type": "text/event-stream"}
        )

    return handler


def test_stream_ask_parses_a_recorded_valid_stream():
    seen: list[dict] = []
    handler = _handler(_fixture("stop_after_retrieve"), seen=seen)
    with _client(handler) as client:
        outcome = stream_ask(
            client,
            {"question": "Thời hiệu khởi kiện là bao lâu?"},
            jwt="jwt-token",
            eval_key="eval-key",
        )

    assert outcome.error is None
    assert outcome.http_status == 200
    assert [event.root.type for event in outcome.events] == [
        "meta",
        "status",
        "retrieved",
        "debug",
        "final",
    ]
    assert all(isinstance(event, AskEvent) for event in outcome.events)
    assert outcome.first_status_s is not None
    assert 0 <= outcome.first_status_s < 5
    assert seen[0]["method"] == "POST"
    assert seen[0]["path"] == "/v1/ask"
    assert seen[0]["headers"]["authorization"] == "Bearer jwt-token"
    assert seen[0]["headers"]["x-eval-key"] == "eval-key"
    assert seen[0]["body"]["question"].startswith("Thời hiệu")


def test_stream_ask_leaves_a_valid_error_terminal_for_the_caller():
    with _client(_handler(_fixture("meta_error"))) as client:
        outcome = stream_ask(client, {"question": "x"}, jwt="j", eval_key="k")
    assert outcome.error is None
    assert outcome.events[-1].root.type == "error"
    assert outcome.first_status_s is None


def test_stream_ask_reports_http_error_status_and_code():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            403, json={"code": "forbidden", "message_vi": "Không có quyền", "retryable": False}
        )

    with _client(handler) as client:
        outcome = stream_ask(client, {"question": "x"}, jwt="j", eval_key="wrong")
    assert outcome == AskOutcome([], 403, "http 403: forbidden", None)


def test_stream_ask_reports_a_422_detail_type():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(422, json={"detail": [{"type": "json_invalid", "msg": "bad"}]})

    with _client(handler) as client:
        outcome = stream_ask(client, {"question": "x"}, jwt="j", eval_key="k")
    assert outcome.http_status == 422
    assert outcome.error == "http 422: json_invalid"
    assert outcome.events == []


def test_stream_ask_flags_a_missing_terminal_without_scoring_it():
    body = _sse([_meta()])
    with _client(_handler(body)) as client:
        outcome = stream_ask(client, {"question": "x"}, jwt="j", eval_key="k")
    assert outcome.error is not None
    assert "exactly one terminal" in outcome.error
    assert [event.root.type for event in outcome.events] == ["meta"]


def test_stream_ask_flags_a_grammar_break():
    status = {
        "schema_version": SCHEMA_VERSION,
        "request_id": "00000000-0000-4000-8000-000000000001",
        "seq": 2,
        "type": "status",
        "step": "retrieve",
    }
    body = _sse([_meta(), status])
    with _client(_handler(body)) as client:
        outcome = stream_ask(client, {"question": "x"}, jwt="j", eval_key="k")
    assert outcome.error is not None
    assert "exactly one terminal" in outcome.error


def test_stream_ask_flags_a_frame_name_mismatch():
    body = b'event: status\ndata: {"type": "meta", "seq": 1}\n\n'
    with _client(_handler(body)) as client:
        outcome = stream_ask(client, {"question": "x"}, jwt="j", eval_key="k")
    assert outcome.error is not None
    assert "invalid SSE stream" in outcome.error
    assert outcome.events == []


def test_stream_ask_reports_a_transport_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    with _client(handler) as client:
        outcome = stream_ask(client, {"question": "x"}, jwt="j", eval_key="k")
    assert outcome.http_status is None
    assert outcome.error is not None and "ConnectError" in outcome.error
    assert outcome.events == []
    assert outcome.first_status_s is None


def test_stream_ask_measures_a_slow_time_to_first_status():
    body = _fixture("stop_after_retrieve")

    def handler(request: httpx.Request) -> httpx.Response:
        time.sleep(0.25)
        return httpx.Response(
            200, content=body, headers={"content-type": "text/event-stream"}
        )

    with _client(handler) as client:
        outcome = stream_ask(client, {"question": "x"}, jwt="j", eval_key="k")
    assert outcome.error is None
    assert outcome.first_status_s is not None
    assert outcome.first_status_s >= 0.2


def test_stream_ask_keeps_first_status_time_when_the_stream_breaks():
    status = {
        "schema_version": SCHEMA_VERSION,
        "request_id": "00000000-0000-4000-8000-000000000001",
        "seq": 2,
        "type": "status",
        "step": "retrieve",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        def chunks():
            yield _sse([_meta()])
            yield _sse([status])
            raise httpx.ReadError("stream broke", request=request)

        return httpx.Response(
            200, content=chunks(), headers={"content-type": "text/event-stream"}
        )

    with _client(handler) as client:
        outcome = stream_ask(client, {"question": "x"}, jwt="j", eval_key="k")
    assert outcome.error is not None and "ReadError" in outcome.error
    assert outcome.first_status_s is not None
    assert outcome.first_status_s >= 0


def test_parse_sse_text_matches_the_incremental_parser():
    text = _fixture("stop_after_retrieve").decode("utf-8")
    assert parse_sse_text(text) == list(iter_sse_frames(text.splitlines()))
    assert parse_sse_text(text)[0]["type"] == "meta"


def test_parse_sse_text_rejects_a_truncated_frame():
    with pytest.raises(ValueError, match="without a blank line"):
        parse_sse_text('event: meta\ndata: {"type": "meta"}')
