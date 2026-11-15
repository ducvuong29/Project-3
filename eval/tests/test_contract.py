"""Stream contract: SSE fixtures, the OpenAPI schema and the grammar validator.

Fixtures are generated from the models (``eval/scripts/make_fixture.py``); these
tests prove they parse as SSE, satisfy both ``rag.contracts`` and the exported
``api/openapi.json``, and that every grammar rule has a failing case.
"""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from rag.contracts import StreamError, validate_stream

EVAL = Path(__file__).resolve().parents[1]
FIXTURES = EVAL / "tests" / "fixtures"
OPENAPI = EVAL.parent / "api" / "openapi.json"

_spec = importlib.util.spec_from_file_location("make_fixture", EVAL / "scripts" / "make_fixture.py")
assert _spec is not None and _spec.loader is not None
make_fixture = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(make_fixture)


def parse_sse(text: str) -> list[dict]:
    events = []
    for block in text.strip("\n").split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines())
        data = json.loads(fields["data"])
        assert fields["event"] == data["type"], "SSE event: name must equal data.type"
        events.append(data)
    return events


def load(name: str) -> list[dict]:
    return parse_sse((FIXTURES / f"{name}.sse").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def event_validator() -> Draft202012Validator:
    components = json.loads(OPENAPI.read_text(encoding="utf-8"))["components"]
    return Draft202012Validator({"$ref": "#/components/schemas/AskEvent", "components": components})


FIXTURE_NAMES = sorted(path.stem for path in FIXTURES.glob("*.sse"))


def test_the_five_valid_streams_exist():
    assert FIXTURE_NAMES == ["clarify", "full_answer", "full_answer_debug", "meta_error", "stop_after_retrieve"]


@pytest.mark.parametrize("name", FIXTURE_NAMES)
def test_fixture_is_current(name):
    expected = make_fixture.render_all()[f"{name}.sse"]
    assert (FIXTURES / f"{name}.sse").read_bytes() == expected.encode("utf-8")


@pytest.mark.parametrize("name", FIXTURE_NAMES)
def test_fixture_passes_contract_and_openapi_schema(name, event_validator):
    events = load(name)
    validate_stream(events)
    for event in events:
        errors = list(event_validator.iter_errors(event))
        assert not errors, errors[0].message


def test_an_answered_final_carries_counts_and_documents():
    answered = 0
    for name in FIXTURE_NAMES:
        final = load(name)[-1]
        if final["type"] == "final" and final["answer_status"] is not None:
            answered += 1
            assert final["status_counts"] is not None, name
            assert final["documents_searched"] is not None, name
    assert answered >= 1


def test_validate_accepts_models_and_dicts_alike():
    models = make_fixture.build_streams()["full_answer"]
    assert [event.seq for event in validate_stream(models)] == list(range(1, 10))


def test_schema_rejects_a_foreign_schema_version(event_validator):
    event = copy.deepcopy(load("meta_error")[0])
    event["schema_version"] = make_fixture.SCHEMA_VERSION + 1
    assert list(event_validator.iter_errors(event))
    with pytest.raises(StreamError, match="invalid event"):
        validate_stream([event])


def _full() -> list[dict]:
    return load("full_answer")


def _reseq(events: list[dict]) -> list[dict]:
    for index, event in enumerate(events, start=1):
        event["seq"] = index
    return events


def _move_debug_after_final() -> list[dict]:
    events = load("stop_after_retrieve")
    events[3], events[4] = events[4], events[3]
    return _reseq(events)


def _clarify_with_claim() -> list[dict]:
    events = load("clarify")
    events.insert(2, copy.deepcopy(next(e for e in _full() if e["type"] == "claim")))
    return _reseq(events)


def _error_after_claim() -> list[dict]:
    events = _full()
    final = events.pop()
    events.append({**events[0], "type": "error", "code": "internal", "message_vi": "x", "retryable": False})
    for key in ("rung", "config_hash", "git_commit", "corpus_version", "corpus_as_of",
                "question_date", "question_date_source", "observe_only", "conversation_id"):
        events[-1].pop(key)
    assert final["type"] == "final"
    return _reseq(events)


def _two_terminals() -> list[dict]:
    events = _full()
    events.append(copy.deepcopy(events[-1]))
    return _reseq(events)


def _seq_gap() -> list[dict]:
    events = _full()
    events[3]["seq"] = 99
    return events


def _seq_zero() -> list[dict]:
    events = _full()
    events[0]["seq"] = 0
    return events


def _seq_starts_at_two() -> list[dict]:
    events = _full()
    for event in events:
        event["seq"] += 1
    return events


def _second_meta() -> list[dict]:
    events = _full()
    events.insert(1, copy.deepcopy(events[0]))
    return _reseq(events)


def _second_retrieved() -> list[dict]:
    events = _full()
    events.insert(5, copy.deepcopy(events[4]))
    return _reseq(events)


def _second_debug() -> list[dict]:
    events = load("stop_after_retrieve")
    events.insert(3, copy.deepcopy(events[3]))
    return _reseq(events)


def _parts_after_retrieved() -> list[dict]:
    events = _full()
    events.insert(5, copy.deepcopy(events[2]))
    return _reseq(events)


def _unknown_type() -> list[dict]:
    events = _full()
    events[1]["type"] = "mystery"
    return events


def _stopped_with_status() -> list[dict]:
    events = load("stop_after_retrieve")
    events[-1]["answer_status"] = "fully"
    return events


def _two_request_ids() -> list[dict]:
    events = _full()
    events[2]["request_id"] = "00000000-0000-4000-8000-000000000002"
    return events


def _status_after_claim() -> list[dict]:
    events = _full()
    status = copy.deepcopy(events[1])
    events.insert(7, status)
    return _reseq(events)


def _retrieved_before_parts() -> list[dict]:
    events = _full()
    events[2], events[4] = events[4], events[2]
    return _reseq(events)


def _meta_not_first() -> list[dict]:
    events = _full()
    events[0], events[1] = events[1], events[0]
    return _reseq(events)


def _no_terminal() -> list[dict]:
    return _full()[:-1]


def _terminal_not_last() -> list[dict]:
    events = _full()
    events[-1], events[-2] = events[-2], events[-1]
    return _reseq(events)


@pytest.mark.parametrize(
    "build, message",
    [
        (lambda: [], "empty stream"),
        (_error_after_claim, "error must not follow a claim"),
        (_two_terminals, "exactly one terminal"),
        (_no_terminal, "exactly one terminal"),
        (_terminal_not_last, "terminal event must be last"),
        (_move_debug_after_final, "terminal event must be last"),
        (_seq_gap, "seq must run 1..n"),
        (_seq_zero, "seq"),
        (_seq_starts_at_two, "seq must run 1..n"),
        (_second_meta, "meta must appear exactly once"),
        (_second_retrieved, "at most one retrieved"),
        (_second_debug, "at most one debug"),
        (_parts_after_retrieved, "parts must come before retrieved"),
        (_clarify_with_claim, "clarify stream must contain no claim"),
        (_unknown_type, "invalid event"),
        (_stopped_with_status, "answer_status=null"),
        (_two_request_ids, "request_id must be identical"),
        (_status_after_claim, "only allowed before the first claim"),
        (_retrieved_before_parts, "parts must come before retrieved"),
        (_meta_not_first, "meta must be the first"),
    ],
)
def test_grammar_breaks_name_the_rule(build, message):
    with pytest.raises(StreamError, match=message):
        validate_stream(build())


def test_debug_must_directly_precede_the_terminal():
    events = load("stop_after_retrieve")
    status = {**events[1]}
    events.insert(4, status)
    with pytest.raises(StreamError, match="debug must come immediately before"):
        validate_stream(_reseq(events))


def test_final_with_stopped_after_forbids_claims():
    events = load("stop_after_retrieve")
    claim = copy.deepcopy(next(e for e in _full() if e["type"] == "claim"))
    events.insert(3, claim)
    with pytest.raises(StreamError, match="stopped_after must have no claim"):
        validate_stream(_reseq(events))
