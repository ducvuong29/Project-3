"""Story 4.1: request bytes, stream parsing, records, event contract."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from ask_client import parse_sse_text
from conftest import FIXTURES, REAL_QUESTIONS, FakeServer
from rag.contracts import AskEvent
from runner.client import EVENT_TYPES, ask, parse_frames
from runner.errors import EventContractError, RunAborted
from runner.plan import build_plan
from runner.record import build_record, result_columns

GOLDEN = Path(__file__).resolve().parents[1] / "fixtures" / "runner"


def _events(name):
    return parse_frames(parse_sse_text((FIXTURES / f"{name}.sse").read_text(encoding="utf-8")))


def _golden(name) -> str:
    return (GOLDEN / name).read_text(encoding="utf-8")


def _dump(record) -> str:
    return json.dumps(record, sort_keys=True, ensure_ascii=False, indent=2) + "\n"


def test_request_body_equals_the_golden_bytes():
    plan = build_plan("dev", questions_dir=REAL_QUESTIONS, rung="V3", corpus_version="corpus-v1")
    item = next(i for i in plan.items if i.question_id == "sup-conv1#2")
    server = FakeServer()

    ask(server.client(), item.body, jwt="j", eval_key="k")

    assert server.bodies == [(GOLDEN / "request-dev.json").read_bytes()]


def test_request_carries_jwt_and_eval_key_headers():
    server = FakeServer()

    ask(server.client(), {"question": "x"}, jwt="the-jwt", eval_key="the-key")

    assert server.headers[0]["authorization"] == "Bearer the-jwt"
    assert server.headers[0]["x-eval-key"] == "the-key"


def test_fixture_streams_cover_all_ten_event_types():
    types = {e.type for name in ("full_answer_debug", "clarify", "meta_error") for e in _events(name)}

    assert types == EVENT_TYPES and len(types) == 10


def test_full_stream_record_equals_golden():
    item_history = json.loads((GOLDEN / "request-dev.json").read_text(encoding="utf-8"))["history"]

    record = build_record(_events("full_answer_debug"), history_sent=item_history, history_missing=False)

    assert _dump(record) == _golden("record-dev.json")


def test_clarify_record_equals_golden():
    record = build_record(_events("clarify"), history_sent=(), history_missing=True)

    assert _dump(record) == _golden("record-clarify.json")
    assert record["terminal"] == "clarify" and record["final"] is None


def test_error_record_equals_golden_and_is_a_stored_result_not_an_abort():
    record = build_record(_events("meta_error"), history_sent=(), history_missing=False)

    assert _dump(record) == _golden("record-error.json")
    assert result_columns(record, None)["error_code"] == "corpus_mismatch"


def test_debug_chunks_keep_the_nine_fields():
    record = build_record(_events("stop_after_retrieve"), history_sent=(), history_missing=False)

    assert set(record["debug_chunks"][0]) == {
        "chunk_id", "file", "law_id", "article_ids", "start_page", "end_page", "rank", "score", "stage",
    }


def test_record_never_holds_client_wall_clock_values():
    record = build_record(_events("full_answer"), history_sent=(), history_missing=False)

    assert "first_status_s" not in json.dumps(record)
    assert record["final"]["usage"]["timings_ms"]["total"] == 1200


def test_unknown_event_type_raises_naming_the_seq():
    server = FakeServer(odd_frame_on_call=1)

    with pytest.raises(EventContractError) as caught:
        ask(server.client(), {"question": "x"}, jwt="j", eval_key="k")

    assert caught.value.seq == 3 and "seq=3" in str(caught.value)


def test_http_error_is_an_abort_without_leaking_credentials():
    server = FakeServer(fail_on_call=1, status=502)

    with pytest.raises(RunAborted) as caught:
        ask(server.client(), {"question": "x"}, jwt="secret-jwt", eval_key="secret-key")

    assert "502" in str(caught.value) and "secret" not in str(caught.value)


def test_connection_error_is_an_abort():
    def boom(request):
        raise httpx.ConnectError("refused")

    client = httpx.Client(transport=httpx.MockTransport(boom), base_url="http://ask.test")

    with pytest.raises(RunAborted):
        ask(client, {"question": "x"}, jwt="j", eval_key="k")


def test_truncated_stream_is_an_abort():
    text = (FIXTURES / "full_answer.sse").read_text(encoding="utf-8")
    cut = text[: text.index("event: final")]
    client = httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, content=cut.encode("utf-8"))),
        base_url="http://ask.test",
    )

    with pytest.raises(RunAborted):
        ask(client, {"question": "x"}, jwt="j", eval_key="k")


def test_parsed_events_are_contract_models():
    assert all(AskEvent.model_validate(e.model_dump(mode="json")) for e in _events("full_answer"))


def test_record_keeps_the_debug_rerank_top_score():
    record = build_record(_events("full_answer_debug"), history_sent=(), history_missing=False)

    assert record["rerank_top_score"] == 0.75
    assert build_record(_events("full_answer"), history_sent=(), history_missing=False)["rerank_top_score"] is None
