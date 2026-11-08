"""Schema-level checks for the ``/v1/ask`` contract (request, events, export)."""

from __future__ import annotations

from adapters.llm.fake import FakeChecker

from adapters.rerank.fake import FakeReranker

import importlib.util
import json
import logging
import unicodedata
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from adapters.embed.fake import FakeEmbedder
from app.ask_gate import Privilege, resolve_ask
from app.deps import ask as ask_deps
from app.deps.ask import AskServices, build_ask_services, build_env, get_ask_services
from app.deps.auth import JwtVerifier
from app.errors import ApiErrorResponse
from app.main import create_app
from app.routes.ask import sse_frames
from config.models import ConfigError
from config.settings import Settings, load_settings
from rag.chunks import HydratedChunk, InMemoryChunkStore
from rag.config import config_hash, load_rungs
from rag.contracts import (
    SCHEMA_VERSION,
    ApiError,
    AskEvent,
    AskEventClarify,
    AskEventError,
    AskEventFinal,
    AskEventMeta,
    AskRequest,
    Citation,
    Rung,
    Timings,
    validate_stream,
)
from rag.messages_vi import PIPELINE_VI
from rag.query_terms import InMemoryTermLookup
from rag.pipeline import PipelinePorts
from test_auth_guards import (
    FORBIDDEN,
    ISSUER,
    MISCONFIGURED,
    SUPABASE_URL,
    StubKeys,
    UNAUTHORIZED,
    with_role,
)
from test_pipeline import (
    EMPTY_CLAIMS,
    NON_VIETNAMESE,
    SPLIT_ONE,
    VI_QUESTION,
    ConstantCounter,
    RecordingIndex,
    ScriptedGenerator,
    claims_json,
    make_chunk,
    make_hit,
)

ROOT = Path(__file__).resolve().parents[2]
RID = "00000000-0000-4000-8000-000000000001"

_spec = importlib.util.spec_from_file_location("export_openapi", ROOT / "scripts" / "export_openapi.py")
assert _spec is not None and _spec.loader is not None
export_openapi = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(export_openapi)


def envelope(seq: int = 1, **extra):
    return {"schema_version": SCHEMA_VERSION, "request_id": RID, "seq": seq, **extra}


# ------------------------------------------------------------------- request


def test_minimal_body_applies_defaults():
    request = AskRequest.model_validate({"question": "Thời hiệu khởi kiện?"})
    assert request.history == []
    assert request.rung == "prod"
    assert request.corpus_version == "live"
    assert request.domain is None and request.question_date is None
    assert request.debug is False and request.stage_cache is False
    assert request.eval_mode is None and request.stop_after is None


@pytest.mark.parametrize(
    "body",
    [
        {"question": "x", "rung": "X"},
        {"question": "x", "stop_after": "foo"},
        {"question": "x", "history": [{"question": "q"}] * 4},
        {"question": "x", "history": None},
        {},
        {"question": ""},
        {"question": "   "},
        {"question": "x" * 2001},
        {"question": "x", "unknown": 1},
        {"question": "x", "question_date": "01/06/2025"},
        {"question": "x", "question_date": "20250601"},
        {"question": "x", "question_date": "2025-02-30"},
        {"question": "x", "question_date": "2025-06-01T00:00"},
        {"question": "x", "question_date": 20250601},
        {"question": "x", "history": [{"question": "q" * 2001}]},
        {"question": "x", "history": [{"question": "q", "answer": "a" * 8001}]},
        {"question": "x", "history": [{"question": "q", "extra": 1}]},
        {"question": "x", "eval_mode": {"options": ["a"], "other": 1}},
    ],
)
def test_bad_bodies_are_rejected(body):
    with pytest.raises(ValidationError):
        AskRequest.model_validate(body)


def test_python_date_is_accepted_but_datetime_is_not():
    assert AskRequest(question="x", question_date=date(2025, 6, 1)).question_date == date(2025, 6, 1)
    with pytest.raises(ValidationError):
        AskRequest(question="x", question_date=datetime(2025, 6, 1))


def test_length_boundaries_pass():
    AskRequest.model_validate(
        {"question": "x" * 2000, "history": [{"question": "q" * 2000, "answer": "a" * 8000}] * 3}
    )


def test_valid_iso_date_and_history_turn():
    request = AskRequest.model_validate(
        {"question": "x", "question_date": "2025-06-01", "history": [{"question": "q"}]}
    )
    assert request.question_date == date(2025, 6, 1)
    assert request.history[0].answer is None


def test_text_is_stored_nfc():
    decomposed = unicodedata.normalize("NFD", "Thời hiệu")
    assert decomposed != "Thời hiệu"
    request = AskRequest.model_validate(
        {
            "question": decomposed,
            "domain": decomposed,
            "history": [{"question": decomposed, "answer": decomposed}],
            "eval_mode": {"options": [decomposed]},
        }
    )
    assert request.question == "Thời hiệu"
    assert request.domain == "Thời hiệu"
    assert request.history[0].question == request.history[0].answer == "Thời hiệu"
    assert request.eval_mode.options == ["Thời hiệu"]


def test_nfcstr_repairs_pdf_artifacts_on_multiple_fields():
    nbsp = chr(0x00A0)
    request = AskRequest.model_validate({"question": "x", "domain": "Ðiều 5"})
    assert request.domain == "Điều 5"  # U+00D0 look-alike
    request = AskRequest.model_validate(
        {"question": "x", "history": [{"question": "q", "answer": f"Hợp{nbsp}đồng"}]}
    )
    assert request.history[0].answer == "Hợp đồng"  # NBSP -> normal space
    # Plain ``str`` fields are deliberately not normalized (narrowed contract comment).
    error = ApiError(code="internal", message_vi=f"Ðiều{nbsp}5", retryable=False)
    assert error.message_vi == f"Ðiều{nbsp}5"


def test_question_is_stripped():
    assert AskRequest.model_validate({"question": "  hỏi  "}).question == "hỏi"


# -------------------------------------------------------------------- events


def meta_payload(**extra):
    return envelope(
        1,
        type="meta",
        rung="prod",
        config_hash="h",
        git_commit="nogit:0",
        corpus_version="live",
        question_date="2025-06-01",
        question_date_source="today",
        observe_only=False,
        **extra,
    )


def test_rung_has_exactly_the_eleven_preset_names():
    assert {member.value for member in Rung} == {
        "B0", "V0", "V3", "V4", "V5a", "V5b",
        "V5a_v4", "V5b_v4", "B_thr", "B_prompt", "prod",
    }


def test_discriminator_picks_the_model_by_type():
    event = AskEvent.model_validate(meta_payload())
    assert isinstance(event.root, AskEventMeta)
    assert event.root.question_date == date(2025, 6, 1)
    assert event.root.request_id == UUID(RID)


def test_unknown_type_is_rejected():
    with pytest.raises(ValidationError):
        AskEvent.model_validate(envelope(1, type="mystery"))


@pytest.mark.parametrize(
    "patch",
    [
        {"schema_version": SCHEMA_VERSION + 1},
        {"schema_version": "1"},
        {"seq": 0},
        {"seq": -3},
        {"seq": "1"},
        {"seq": 1.0},
        {"seq": True},
        {"request_id": "not-a-uuid"},
        {"extra": 1},
        {"rung": "V9"},
        {"question_date_source": "never"},
    ],
)
def test_envelope_and_meta_enums_are_strict(patch):
    with pytest.raises(ValidationError):
        AskEvent.model_validate({**meta_payload(), **patch})


@pytest.mark.parametrize("key", ["schema_version", "request_id", "seq"])
def test_envelope_fields_are_required(key):
    payload = meta_payload()
    del payload[key]
    with pytest.raises(ValidationError):
        AskEvent.model_validate(payload)


def final_payload(**extra):
    return envelope(
        2,
        type="final",
        answer_status="fully",
        trust_summary={"emoji": "✅", "label": "Đủ căn cứ", "text": "ok"},
        corpus_as_of="2026-10-01T00:00:00Z",
        suggestions=[],
        degraded=False,
        usage={"timings_ms": {"total": 10}},
        **extra,
    )


def test_final_usage_has_the_ad17_timing_keys():
    assert set(Timings.model_fields) == {
        "lang_check", "split", "tokenize", "embed", "qdrant", "hydrate", "xref", "rerank",
        "gate", "context", "generate_ttft", "generate", "ground", "compose", "total",
        "time_to_first_status_ms",
    }
    final = AskEventFinal.model_validate(final_payload())
    assert final.usage.timings_ms.total == 10 and final.usage.timings_ms.embed is None
    assert final.usage.tokens == {} and final.usage.parse_failures == {} and final.usage.cache_hits == {}
    assert final.stopped_after is None and final.eval is None


def test_final_accepts_null_answer_status_and_rejects_unknown():
    AskEventFinal.model_validate({**final_payload(), "answer_status": None})
    with pytest.raises(ValidationError):
        AskEventFinal.model_validate({**final_payload(), "answer_status": "mostly"})


def test_final_carries_the_spine_payload():
    final = AskEventFinal.model_validate(
        {
            **final_payload(),
            "message_vi": "Vui lòng hỏi bằng tiếng Việt.",
            "status_counts": {
                "articles_checked": 3, "claims_checked": 2, "segments_retrieved": 10, "docs_retrieved": 2,
            },
            "interpretation": {"intro": "Câu hỏi gồm:", "items": ["ý 1"]},
            "documents_searched": ["Bộ luật Dân sự 2015"],
        }
    )
    assert final.trust_summary.label == "Đủ căn cứ"
    assert final.status_counts.docs_retrieved == 2
    assert final.corpus_as_of.utcoffset() is not None
    minimal = AskEventFinal.model_validate(final_payload())
    assert minimal.message_vi is None and minimal.status_counts is None
    assert minimal.interpretation is None and minimal.documents_searched is None


@pytest.mark.parametrize("corpus_as_of", [None, "2026-10-01T00:00:00", "yesterday"])
def test_final_requires_an_aware_corpus_as_of(corpus_as_of):
    payload = final_payload()
    if corpus_as_of is None:
        del payload["corpus_as_of"]
    else:
        payload["corpus_as_of"] = corpus_as_of
    with pytest.raises(ValidationError):
        AskEventFinal.model_validate(payload)


def test_final_requires_usage():
    payload = final_payload()
    del payload["usage"]
    with pytest.raises(ValidationError):
        AskEventFinal.model_validate(payload)


def test_clarify_has_no_answer_status():
    clarify = AskEventClarify.model_validate(envelope(2, type="clarify", question_vi="Ý bạn là gì?"))
    assert not hasattr(clarify, "answer_status")
    with pytest.raises(ValidationError):
        AskEventClarify.model_validate(envelope(2, type="clarify", question_vi="?", answer_status=None))


@pytest.mark.parametrize(
    "code", ["grounding_unavailable", "generation_failed", "corpus_mismatch", "layout_unavailable", "internal"]
)
def test_error_shape_and_codes(code):
    error = AskEventError.model_validate(
        envelope(2, type="error", code=code, message_vi="Lỗi", retryable=True)
    )
    assert error.code == code
    with pytest.raises(ValidationError):
        AskEventError.model_validate(envelope(2, type="error", code="nope", message_vi="x", retryable=True))


def test_citation_source_defaults_to_checker():
    citation = Citation.model_validate(
        {
            "chunk_id": RID,
            "doc_id": RID,
            "law_id": "l",
            "article_id": "1",
            "doc_number": "d",
            "effective_date": "2020-01-01",
            "display": "x",
        }
    )
    assert citation.source == "checker" and citation.clause is None and citation.version_note is None


# ------------------------------------------------------------------- export


EXPECTED_COMPONENTS = {
    "AskRequest", "Turn", "EvalMode", "AskEvent",
    "AskEventMeta", "AskEventStatus", "AskEventParts", "AskEventRetrieved", "AskEventClaim",
    "AskEventGap", "AskEventFinal", "AskEventClarify", "AskEventDebug", "AskEventError",
    "Part", "RetrievedArticle", "Citation", "TrustSummary", "StatusCounts", "Interpretation", "Timings", "Usage", "EvalResult",
    "DebugChunk", "Rung", "StopAfter", "Verdict", "QuestionDateSource", "Step", "AnswerStatus",
    "ClaimKind", "GapKind", "ErrorCode", "CitationSource",
    # Story 2.6a documents admin routes (mounted in create_app, so they are in the export).
    "UploadUrlRequest", "UploadUrlResponse", "TestQuestion", "DocumentCreateRequest",
    "DocumentCreateResponse", "ExistingDocument", "LawCheckResponse",
    # Story 2.6b read/delete routes and the public domain catalogue.
    "EffectiveStatus", "DocumentSummary", "DocumentListResponse", "DocumentDetail",
    "SearchCheckSummary", "JobStatusResponse", "DomainOption", "DomainsResponse",
    "HTTPValidationError", "ValidationError",
}


@pytest.fixture(scope="module")
def exported() -> dict:
    return export_openapi.build_openapi()


def test_component_names_are_exact(exported):
    assert set(exported["components"]["schemas"]) == EXPECTED_COMPONENTS


def test_ask_event_is_a_discriminated_one_of_all_ten_events(exported):
    ask_event = exported["components"]["schemas"]["AskEvent"]
    assert ask_event["discriminator"]["propertyName"] == "type"
    assert set(ask_event["discriminator"]["mapping"]) == {
        "meta", "status", "parts", "retrieved", "claim", "gap", "final", "clarify", "debug", "error"
    }
    assert len(ask_event["oneOf"]) == 10


def test_ask_route_is_documented_as_an_event_stream(exported):
    post = exported["paths"]["/v1/ask"]["post"]
    body = post["requestBody"]["content"]["application/json"]["schema"]
    assert body == {"$ref": "#/components/schemas/AskRequest"}
    stream = post["responses"]["200"]["content"]["text/event-stream"]["schema"]
    assert stream == {"$ref": "#/components/schemas/AskEvent"}


def test_openapi_version_is_the_schema_version(exported):
    assert exported["info"]["version"] == str(SCHEMA_VERSION)


def test_served_v1_ask_is_hidden_from_openapi_and_rejects_anonymous():
    app = create_app()
    assert "/v1/ask" not in app.openapi()["paths"]
    response = TestClient(app).post(
        "/v1/ask", json={"question": "x"}, headers={"X-Eval-Key": "any-key"}
    )
    assert response.status_code == 401
    assert response.json() == UNAUTHORIZED


def test_export_is_deterministic_and_matches_the_committed_file():
    first = export_openapi.render(export_openapi.build_openapi())
    second = export_openapi.render(export_openapi.build_openapi())
    assert first == second
    assert first.endswith("}\n") and "\r" not in first
    assert json.loads(first) == json.loads((ROOT / "api" / "openapi.json").read_text(encoding="utf-8"))
    assert (ROOT / "api" / "openapi.json").read_bytes() == first.encode("utf-8")


# --------------------------------------------------------------- served route

EVAL_KEY = "eval-route-secret"
USER_TOKEN = with_role("user")
ADMIN_TOKEN = with_role("admin")
ICT = ZoneInfo("Asia/Ho_Chi_Minh")
BUILT_AT = datetime(2026, 10, 1, tzinfo=timezone.utc)


class _CorpusConn:
    """The connection ``corpus_as_of`` reads and the frame generator closes."""

    def __init__(self, built_at: datetime | None = BUILT_AT) -> None:
        self.built_at = built_at
        self.closed = False
        self.statements: list[str] = []

    def execute(self, sql: str, params: tuple = ()) -> SimpleNamespace:
        self.statements.append(" ".join(sql.split()))
        return SimpleNamespace(fetchone=lambda: (self.built_at,))

    def close(self) -> None:
        self.closed = True


class _BrokenCorpusConn:
    """A connection whose corpus lookup fails (DB down / missing table)."""

    def execute(self, sql: str, params: tuple = ()) -> None:
        raise RuntimeError("db down")


class _FakeDbConn:
    """The minimal connection surface ``build_ask_services`` opens and closes."""

    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


def _settings() -> Settings:
    return load_settings(
        {"APP_ENV": "test", "SUPABASE_URL": SUPABASE_URL, "EVAL_KEY": EVAL_KEY}
    )


def _settings_without_eval_key() -> Settings:
    return load_settings({"APP_ENV": "test", "SUPABASE_URL": SUPABASE_URL})


def _pipeline_settings() -> Settings:
    return load_settings(
        {
            "APP_ENV": "test",
            "SUPABASE_URL": SUPABASE_URL,
            "DATABASE_URL": "postgresql://user:pass@db.example.test:5432/rag",
            "QDRANT_URL": "http://localhost:6333",
        }
    )


def _provider(services: AskServices) -> Any:
    def factory() -> AskServices:
        return services

    return factory


def _harness(
    *,
    generator: ScriptedGenerator | None = None,
    index: Any = None,
    embedder: Any = None,
    chunks: tuple[HydratedChunk, ...] = (),
    conn: _CorpusConn | None = None,
    settings: Settings | None = None,
    install: bool = True,
) -> tuple[FastAPI, _CorpusConn]:
    app = create_app(settings if settings is not None else _settings())
    app.state.verifier = JwtVerifier(ISSUER, "authenticated", StubKeys())
    corpus_conn = conn if conn is not None else _CorpusConn()
    if install:
        services = AskServices(
            ports=PipelinePorts(
                embedder=embedder if embedder is not None else FakeEmbedder(8),
                search_index=index if index is not None else RecordingIndex(),
                generator=generator if generator is not None else ScriptedGenerator(),
                chunks=InMemoryChunkStore(chunks),
                counter=ConstantCounter(1),
                terms=InMemoryTermLookup(),
                reranker=FakeReranker(),
                checker=FakeChecker(),
            ),
            conn=corpus_conn,
        )
        app.dependency_overrides[get_ask_services] = lambda: _provider(services)
    return app, corpus_conn


def _auth(token: str = USER_TOKEN, **headers: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", **headers}


def _eval_headers(token: str = USER_TOKEN) -> dict[str, str]:
    return _auth(token, **{"X-Eval-Key": EVAL_KEY})


def _body(**extra: Any) -> dict[str, Any]:
    return {"question": VI_QUESTION, **extra}


def _parse_frames(lines: list[str]) -> list[Any]:
    """Parse SSE lines, checking ``event:`` always equals the ``data.type``."""
    events: list[Any] = []
    name: str | None = None
    data: list[str] = []
    for line in lines:
        if line.startswith("event: "):
            name = line[len("event: "):]
        elif line.startswith("data: "):
            data.append(line[len("data: "):])
        elif line == "":
            if name is not None:
                assert data, "SSE frame without a data line"
                event = AskEvent.model_validate_json("\n".join(data)).root
                assert name == event.type
                events.append(event)
            name, data = None, []
    assert name is None and not data, "stream ended without a blank line"
    return events


def _read_stream(
    client: TestClient, body: dict[str, Any], headers: dict[str, str]
) -> tuple[list[Any], str]:
    with client.stream("POST", "/v1/ask", json=body, headers=headers) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        assert response.headers["cache-control"] == "no-cache"
        lines = list(response.iter_lines())
    events = _parse_frames(lines)
    validate_stream(events)
    assert [event.seq for event in events] == list(range(1, len(events) + 1))
    assert events[0].type == "meta"
    assert sum(event.type in {"final", "clarify", "error"} for event in events) == 1
    assert events[-1].type in {"final", "clarify", "error"}
    return events, "\n".join(lines)


def _types(events: list[Any]) -> list[str]:
    return [event.type for event in events]


def test_anonymous_is_401_even_with_an_eval_key():
    app, _ = _harness()
    with TestClient(app) as client:
        bare = client.post("/v1/ask", json=_body(rung="V0"))
        with_key = client.post(
            "/v1/ask", json=_body(rung="V0"), headers={"X-Eval-Key": EVAL_KEY}
        )
    assert bare.status_code == 401 and bare.json() == UNAUTHORIZED
    assert with_key.status_code == 401 and with_key.json() == UNAUTHORIZED


def test_signed_in_without_key_resolves_to_prod_and_is_409():
    app, _ = _harness()
    with TestClient(app) as client:
        response = client.post(
            "/v1/ask", json=_body(rung="V0", debug=True), headers=_auth()
        )
    assert response.status_code == 409
    assert response.json()["code"] == "rung_not_available"
    assert "V0" not in response.text and "debug" not in response.text


def test_eval_key_v0_streams_a_valid_grammar(monkeypatch, caplog):
    monkeypatch.setenv("GIT_COMMIT", "test-commit")
    clock_reads = []
    env_dates = []

    class FixedDateTime:
        @staticmethod
        def now(tz):
            clock_reads.append(tz)
            assert len(clock_reads) == 1
            return datetime(2026, 11, 2, 16, 59, 59, tzinfo=timezone.utc)

    def capture_env(*args):
        env = build_env(*args)
        env_dates.append(env.today)
        return env

    monkeypatch.setattr("app.routes.ask.datetime", FixedDateTime)
    monkeypatch.setattr("app.routes.ask.build_env", capture_env)
    chunk = make_chunk()
    generator = ScriptedGenerator(
        [
            SPLIT_ONE,
            claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
            EMPTY_CLAIMS,
        ]
    )
    index = RecordingIndex([[make_hit(chunk)]])
    app, conn = _harness(generator=generator, index=index, chunks=(chunk,))
    with caplog.at_level(logging.INFO):
        with TestClient(app) as client:
            events, raw = _read_stream(client, _body(rung="V0"), _eval_headers())
    meta = events[0]
    assert meta.rung == "V0"
    assert meta.git_commit == "test-commit"
    assert meta.config_hash == config_hash(
        resolve_ask(_body(rung="V0"), Privilege.eval, load_rungs()).config
    )
    assert meta.question_date == date(2026, 11, 2)
    assert clock_reads == [timezone.utc]
    assert env_dates == [meta.question_date]
    assert meta.question_date_source == "today"
    assert index.queries and all(
        query.collection.startswith("test__") for query in index.queries
    )
    claims = [event for event in events if event.type == "claim"]
    assert len(claims) == 1
    assert claims[0].citations[0].chunk_id == chunk.chunk_id
    final = events[-1]
    assert final.type == "final"
    assert final.answer_status == "fully"
    assert final.corpus_as_of == datetime(2026, 10, 1, tzinfo=ICT)
    assert EVAL_KEY not in raw
    assert conn.closed is True
    assert generator.calls == 3
    assert "ask stream ended" in caplog.text


def test_eval_key_b0_streams_without_retrieval():
    generator = ScriptedGenerator(
        [SPLIT_ONE, claims_json(("p1", "answer", "Câu trả lời.", []))]
    )
    app, _ = _harness(generator=generator)
    with TestClient(app) as client:
        events, _ = _read_stream(client, _body(rung="B0"), _eval_headers())
    assert "retrieved" not in _types(events)
    claims = [event for event in events if event.type == "claim"]
    assert len(claims) == 1 and claims[0].citations == []
    assert events[-1].answer_status == "fully"
    assert events[-1].trust_summary.label == "Đã trả lời"
    assert generator.calls == 2


def test_a_wrong_eval_key_is_403_and_never_logged(caplog):
    secret = "definitely-not-the-key"
    app, _ = _harness()
    with caplog.at_level(logging.DEBUG):
        with TestClient(app) as client:
            response = client.post(
                "/v1/ask", json=_body(rung="V0"), headers=_auth(**{"X-Eval-Key": secret})
            )
    assert response.status_code == 403 and response.json() == FORBIDDEN
    assert secret not in response.text
    assert secret not in caplog.text
    assert "X-Eval-Key rejected" in caplog.text


def test_an_unset_eval_key_rejects_every_sent_key():
    app, _ = _harness(settings=_settings_without_eval_key())
    with TestClient(app) as client:
        response = client.post(
            "/v1/ask", json=_body(rung="V0"), headers=_auth(**{"X-Eval-Key": "any-key"})
        )
    assert response.status_code == 403 and response.json() == FORBIDDEN


@pytest.mark.parametrize("key_state", ["wrong", "unset"])
@pytest.mark.parametrize("body_kind", ["malformed", "invalid-field"])
def test_a_key_rejection_precedes_body_validation(key_state, body_kind):
    settings = _settings() if key_state == "wrong" else _settings_without_eval_key()
    app, _ = _harness(settings=settings, install=False)
    headers = _auth(
        **{"X-Eval-Key": "wrong-key" if key_state == "wrong" else "any-key"}
    )
    with TestClient(app) as client:
        if body_kind == "malformed":
            response = client.post(
                "/v1/ask",
                content=b"{",
                headers={**headers, "Content-Type": "application/json"},
            )
        else:
            response = client.post(
                "/v1/ask", json={"question": "   ", "rung": "V0"}, headers=headers
            )
    assert response.status_code == 403
    assert response.json() == FORBIDDEN


def test_a_wrong_key_is_403_before_the_service_factory_runs():
    app, _ = _harness(settings=_settings(), install=False)
    with TestClient(app) as client:
        response = client.post(
            "/v1/ask", json=_body(rung="V0"), headers=_auth(**{"X-Eval-Key": "wrong-key"})
        )
    assert response.status_code == 403
    assert response.json() == FORBIDDEN


def test_an_unknown_rung_is_422_unknown_rung():
    app, _ = _harness()
    with TestClient(app) as client:
        response = client.post("/v1/ask", json=_body(rung="X"), headers=_eval_headers())
    assert response.status_code == 422
    assert response.json()["code"] == "unknown_rung"


def test_stop_after_and_debug_yield_one_debug_then_a_stopped_final():
    chunk = make_chunk()
    app, _ = _harness(
        generator=ScriptedGenerator([SPLIT_ONE]),
        index=RecordingIndex([[make_hit(chunk)]]),
        chunks=(chunk,),
    )
    with TestClient(app) as client:
        events, _ = _read_stream(
            client,
            _body(rung="V0", stop_after="retrieve", debug=True),
            _eval_headers(),
        )
    debug = [event for event in events if event.type == "debug"]
    assert len(debug) == 1 and events[-2].type == "debug"
    final = events[-1]
    assert final.type == "final"
    assert final.stopped_after == "retrieve"
    assert final.answer_status is None
    assert "claim" not in _types(events) and "gap" not in _types(events)


def test_a_port_outage_keeps_http_200_and_ends_with_internal_error():
    app, _ = _harness(
        generator=ScriptedGenerator([SPLIT_ONE]),
        embedder=FakeEmbedder(8, fail=True),
    )
    with TestClient(app) as client:
        events, _ = _read_stream(client, _body(rung="V0"), _eval_headers())
    error = events[-1]
    assert error.type == "error"
    assert error.code == "internal" and error.retryable is True


def test_admin_cannot_use_b0():
    app, _ = _harness()
    with TestClient(app) as client:
        response = client.post("/v1/ask", json=_body(rung="B0"), headers=_auth(ADMIN_TOKEN))
    assert response.status_code == 409
    assert response.json()["code"] == "rung_not_available"


def test_admin_with_a_valid_eval_key_can_stream_b0():
    generator = ScriptedGenerator(
        [SPLIT_ONE, claims_json(("p1", "answer", "Câu trả lời.", []))]
    )
    app, _ = _harness(generator=generator)
    with TestClient(app) as client:
        events, _ = _read_stream(client, _body(rung="B0"), _eval_headers(ADMIN_TOKEN))
    assert "retrieved" not in _types(events)
    assert events[-1].type == "final"
    assert events[-1].answer_status == "fully"


def test_the_eval_key_cannot_open_a_thesis_preset():
    app, _ = _harness()
    with TestClient(app) as client:
        response = client.post("/v1/ask", json=_body(rung="V4"), headers=_eval_headers())
    assert response.status_code == 409
    assert response.json()["code"] == "rung_not_available"


def test_admin_v0_honours_debug_but_ignores_stop_after():
    chunk = make_chunk()
    generator = ScriptedGenerator(
        [
            SPLIT_ONE,
            claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
            EMPTY_CLAIMS,
        ]
    )
    app, _ = _harness(
        generator=generator,
        index=RecordingIndex([[make_hit(chunk)]]),
        chunks=(chunk,),
    )
    with TestClient(app) as client:
        events, _ = _read_stream(
            client,
            _body(rung="V0", debug=True, stop_after="retrieve"),
            _auth(ADMIN_TOKEN),
        )
    assert "debug" in _types(events)
    assert "claim" in _types(events)
    final = events[-1]
    assert final.type == "final"
    assert final.stopped_after is None
    assert final.answer_status == "fully"


@pytest.mark.parametrize(
    "body",
    [
        {"question": "   ", "rung": "V0"},
        {"question": VI_QUESTION, "rung": "V0", "question_date": "2025-02-30"},
        {"question": VI_QUESTION, "rung": "V0", "history": [{"question": "q", "extra": 1}]},
        {"question": VI_QUESTION, "rung": "V0", "unknown": 1},
    ],
)
def test_an_invalid_field_is_a_standard_422(body):
    app, _ = _harness()
    with TestClient(app) as client:
        response = client.post("/v1/ask", json=body, headers=_eval_headers())
    assert response.status_code == 422
    assert "detail" in response.json() and "code" not in response.json()


@pytest.mark.parametrize("body", ["malformed", "non-object"])
def test_a_malformed_or_non_object_body_is_a_standard_422(body):
    app, _ = _harness()
    headers = _eval_headers()
    with TestClient(app) as client:
        if body == "malformed":
            response = client.post(
                "/v1/ask",
                content=b"{",
                headers={**headers, "Content-Type": "application/json"},
            )
        else:
            response = client.post("/v1/ask", json=[], headers=headers)
    assert response.status_code == 422
    assert "detail" in response.json() and "code" not in response.json()


def test_an_unprivileged_unconfigured_environment_is_409_not_500():
    app, _ = _harness(settings=_settings(), install=False)
    with TestClient(app) as client:
        response = client.post("/v1/ask", json=_body(rung="V0"), headers=_auth())
    assert response.status_code == 409
    assert response.json()["code"] == "rung_not_available"


def test_a_keyed_unconfigured_environment_is_500_internal():
    app, _ = _harness(settings=_settings(), install=False)
    with TestClient(app) as client:
        response = client.post("/v1/ask", json=_body(rung="V0"), headers=_eval_headers())
    assert response.status_code == 500 and response.json() == MISCONFIGURED


def test_a_broken_rung_config_does_not_crash_the_app(monkeypatch, caplog):
    def broken() -> None:
        raise ConfigError("broken rungs.yaml")

    monkeypatch.setattr("app.main.load_rungs", broken)
    with caplog.at_level(logging.ERROR):
        app = create_app(_settings())
        app.state.verifier = JwtVerifier(ISSUER, "authenticated", StubKeys())
        with TestClient(app) as client:
            health = client.get("/healthz")
            response = client.post(
                "/v1/ask", json=_body(rung="V0"), headers=_eval_headers()
            )
    assert health.status_code == 200
    assert response.status_code == 500
    assert response.json() == MISCONFIGURED
    assert "rung registry failed to load" in caplog.text


@pytest.mark.parametrize(
    ("environ", "expected_index_version"),
    [
        ({"APP_ENV": "dev"}, "dev"),
        ({"APP_ENV": "test"}, "test"),
        ({"APP_ENV": "prod", "SUPABASE_URL": SUPABASE_URL}, "live"),
    ],
)
def test_build_env_maps_app_env_and_defaults_git_commit(
    monkeypatch, environ, expected_index_version
):
    monkeypatch.delenv("GIT_COMMIT", raising=False)
    resolved = resolve_ask(_body(rung="V0"), Privilege.eval, load_rungs())
    today = date(2026, 11, 2)
    env = build_env(load_settings(environ), resolved, _CorpusConn(), today)
    assert env.index_version == expected_index_version
    assert env.git_commit == "unknown"
    assert env.today == today
    assert env.corpus_as_of == datetime(2026, 10, 1, tzinfo=ICT)
    assert env.config_hash == config_hash(resolved.config)


def test_build_env_maps_a_corpus_query_failure_to_internal(caplog):
    resolved = resolve_ask(_body(rung="V0"), Privilege.eval, load_rungs())
    with caplog.at_level(logging.ERROR):
        with pytest.raises(ApiErrorResponse) as caught:
            build_env(_settings(), resolved, _BrokenCorpusConn(), date(2026, 11, 2))
    assert caught.value.status_code == 500
    assert caught.value.error.model_dump(mode="json") == MISCONFIGURED
    assert "corpus version lookup failed" in caplog.text


def test_build_ask_services_maps_a_connect_failure_to_internal(monkeypatch, caplog):
    def fail(*args, **kwargs):
        raise OSError("db down")

    monkeypatch.setattr(ask_deps.psycopg, "connect", fail)
    with pytest.raises(ApiErrorResponse) as caught:
        build_ask_services(_pipeline_settings(), {}, ConstantCounter(1))
    assert caught.value.status_code == 500
    assert caught.value.error.model_dump(mode="json") == MISCONFIGURED
    assert "database connect failed" in caplog.text
    assert "OSError: db down" in caplog.text
    assert _pipeline_settings().database_url not in caplog.text


def test_build_ask_services_closes_the_connection_when_a_port_fails(monkeypatch, caplog):
    conn = _FakeDbConn()
    monkeypatch.setattr(ask_deps.psycopg, "connect", lambda *args, **kwargs: conn)

    def fail(role, environ):
        raise RuntimeError(f"cannot build {role}")

    monkeypatch.setattr(ask_deps.registry, "resolve", fail)
    with pytest.raises(ApiErrorResponse) as caught:
        build_ask_services(_pipeline_settings(), {}, ConstantCounter(1))
    assert conn.closed is True
    assert caught.value.status_code == 500
    assert caught.value.error.model_dump(mode="json") == MISCONFIGURED
    assert "port construction failed" in caplog.text
    assert "RuntimeError: cannot build" in caplog.text


def test_build_ask_services_builds_ports_with_the_cached_counter(monkeypatch):
    conn = _FakeDbConn()
    calls: dict[str, Any] = {}

    def connect(dsn, **kwargs):
        calls["dsn"] = dsn
        calls["kwargs"] = kwargs
        return conn

    monkeypatch.setattr(ask_deps.psycopg, "connect", connect)
    monkeypatch.setattr(
        ask_deps.registry, "resolve", lambda role, environ: f"adapter:{role}"
    )
    client = object()
    monkeypatch.setattr(ask_deps.qdrant_adapter, "connect", lambda url, key: client)
    monkeypatch.setattr(
        ask_deps.qdrant_adapter, "QdrantIndex", lambda wrapped: ("index", wrapped)
    )
    counter = ConstantCounter(7)
    services = build_ask_services(_pipeline_settings(), {}, counter)
    assert services.conn is conn and conn.closed is False
    assert services.ports.embedder == "adapter:embedding"
    assert services.ports.generator == "adapter:generator"
    assert services.ports.search_index == ("index", client)
    assert services.ports.counter is counter
    assert calls["dsn"] == "postgresql://user:pass@db.example.test:5432/rag"
    assert calls["kwargs"] == {"connect_timeout": 5}


def test_a_missing_corpus_version_is_500_logged_and_closes_the_connection(caplog):
    conn = _CorpusConn(built_at=None)
    app, _ = _harness(conn=conn)
    with caplog.at_level(logging.ERROR):
        with TestClient(app) as client:
            response = client.post(
                "/v1/ask", json=_body(rung="V0"), headers=_eval_headers()
            )
    assert response.status_code == 500 and response.json() == MISCONFIGURED
    assert "no corpus version built" in caplog.text
    assert conn.closed is True
    assert conn.statements == [
        "SELECT max(built_at) FROM public.corpus_versions WHERE name = 'live'"
    ]


def test_empty_retrieval_streams_a_refusal():
    app, _ = _harness(
        generator=ScriptedGenerator([SPLIT_ONE]), index=RecordingIndex([[]])
    )
    with TestClient(app) as client:
        events, _ = _read_stream(client, _body(rung="V0"), _eval_headers())
    retrieved = [event for event in events if event.type == "retrieved"]
    assert len(retrieved) == 1 and retrieved[0].articles == []
    assert "gap" in _types(events)
    assert events[-1].answer_status == "refused"


def test_a_non_vietnamese_question_streams_the_fixed_message():
    generator = ScriptedGenerator()
    app, _ = _harness(generator=generator)
    with TestClient(app) as client:
        events, _ = _read_stream(
            client, {"question": NON_VIETNAMESE, "rung": "V0"}, _eval_headers()
        )
    assert events[-1].type == "final"
    assert events[-1].message_vi == PIPELINE_VI["non_vietnamese"]
    assert generator.calls == 0


def test_a_frame_is_one_event_line_and_one_json_data_line():
    event = AskEvent.model_validate(meta_payload()).root
    frame = next(sse_frames([event], close=lambda: None))
    assert frame == f"event: meta\ndata: {event.model_dump_json()}\n\n"
    payload = json.loads(frame.split("data: ", 1)[1])
    assert payload["type"] == "meta" and payload["seq"] == 1


def test_closing_the_frame_generator_closes_the_connection():
    conn = _CorpusConn()
    event = AskEvent.model_validate(meta_payload()).root
    frames = sse_frames([event], close=conn.close)
    assert next(frames).startswith("event: meta\n")
    frames.close()
    assert conn.closed is True


def test_missing_rerank_key_builds_services_and_degrades_v3(monkeypatch, caplog):
    from adapters.rerank.unavailable import UnavailableReranker
    from test_pipeline import (run_case, make_config, make_chunk, ScriptedGenerator,
                              SPLIT_ONE, EMPTY_CLAIMS, final_of)
    conn = _FakeDbConn()
    monkeypatch.setattr(ask_deps.psycopg, "connect", lambda *a, **k: conn)
    original = ask_deps.registry.resolve
    def resolve(role, environ):
        if role == "reranker":
            return original(role, environ)
        return object()
    monkeypatch.setattr(ask_deps.registry, "resolve", resolve)
    monkeypatch.setattr(ask_deps.qdrant_adapter, "connect", lambda *a: object())
    monkeypatch.setattr(ask_deps.qdrant_adapter, "QdrantIndex", lambda client: object())
    services = build_ask_services(_pipeline_settings(), {}, ConstantCounter(1))
    assert isinstance(services.ports.reranker, UnavailableReranker)
    assert caplog.text.count("ask reranker unavailable") == 1
    chunk = make_chunk()
    for name in ("V0", "V3"):
        run = run_case(config=make_config(name), chunks=[chunk], reranker=services.ports.reranker,
            generator=ScriptedGenerator([SPLIT_ONE, EMPTY_CLAIMS, EMPTY_CLAIMS]))
        assert final_of(run.events).degraded == (name == "V3")
        assert run.result.degraded == (name == "V3")
    assert not conn.closed


@pytest.mark.parametrize("preset", ["V5b", "prod"])
def test_compose_stream_mixed_drops_window_notes_and_registry_payload(preset):
    from dataclasses import replace
    from rag.contracts import CitationSource, GapKind, Verdict
    from rag.effective import EffectiveStatus, effective_status_at
    from test_ground_stage import batch
    from test_pipeline import SPLIT_TWO, claims_of, gaps_of, make_config, run_case

    chunk = replace(make_chunk(), pages_unindexed=3)
    drafts = claims_json(("p1", "answer", "Có căn cứ.", []),
        ("p1", "answer", "Ý không được hỗ trợ.", []),
        ("p2", "answer", "Ý mâu thuẫn.", []),
        ("p2", "exception", "Ngoại lệ không có căn cứ.", []))
    checker = FakeChecker([batch(("c1", "grounded", [chunk.chunk_id]),
        ("c2", "unsupported", []), ("c3", "contradicted", []),
        ("c4", "unsupported", []))])
    case = run_case(config=make_config(preset), chunks=[chunk], checker=checker,
        index=RecordingIndex([[make_hit(chunk)], [make_hit(chunk)]]),
        generator=ScriptedGenerator([SPLIT_TWO, drafts, EMPTY_CLAIMS]))
    validate_stream(case.events)
    claims = claims_of(case.events)
    assert [claim.claim_id for claim in claims] == ["c1"]
    assert all(claim.verdict == Verdict.grounded and claim.citations for claim in claims)
    for claim in claims:
        for citation in claim.citations:
            assert citation.source == CitationSource.checker and citation.version_note is None
            assert citation.display_accessible.endswith(". Mở nguồn.")
            assert effective_status_at(chunk.effective_date, chunk.expiry_date, case.events[0].question_date) == EffectiveStatus.in_force
    assert [(gap.part_id, gap.kind) for gap in gaps_of(case.events)] == [
        ("p1", GapKind.claim_dropped), ("p1", GapKind.pages_unindexed), ("p2", GapKind.claim_dropped)]
    assert case.result.dropped_exceptions == 1
    assert case.events[-1].answer_status.value == "partial"
    payload = case.events[-1].model_dump_json()
    assert "%" not in payload and "confidence" not in payload


def test_compose_stream_empty_part_is_excluded_from_generate_payload():
    from test_pipeline import SPLIT_TWO, claims_of, gaps_of, make_config, run_case
    chunk = make_chunk()
    generator = ScriptedGenerator([SPLIT_TWO,
        claims_json(("p1", "answer", "Có căn cứ.", [chunk.chunk_id])), EMPTY_CLAIMS])
    case = run_case(config=make_config("V3"), chunks=[chunk], generator=generator,
                    index=RecordingIndex([[make_hit(chunk)], []]))
    for request in generator.requests[1:]:
        prompt = request.messages[0].content
        assert '<part id="p1">' in prompt and '<part id="p2">' not in prompt
    assert [claim.part_id for claim in claims_of(case.events)] == ["p1"]
    assert [gap.part_id for gap in gaps_of(case.events)] == ["p2"]
    validate_stream(case.events)


def test_b_prompt_stream_uses_abstain_prompt_and_per_part_insufficient():
    from test_pipeline import SPLIT_TWO, claims_of, gaps_of, make_config, run_case
    chunk = make_chunk()
    raw = json.loads(claims_json(("p1", "answer", "Có căn cứ.", [chunk.chunk_id])))
    raw["parts"] = [{"part_id": "p1", "insufficient": False}, {"part_id": "p2", "insufficient": True}]
    generator = ScriptedGenerator([SPLIT_TWO, json.dumps(raw), EMPTY_CLAIMS])
    checker = FakeChecker(fail=True)
    case = run_case(config=make_config("B_prompt"), chunks=[chunk], generator=generator, checker=checker,
        index=RecordingIndex([[make_hit(chunk)], [make_hit(chunk)]]))
    assert "Set insufficient=true" in generator.requests[1].messages[0].content
    assert checker.calls == 0 and case.result.timings.ground == 0
    assert all(claim.verdict.value == "unchecked" for claim in claims_of(case.events))
    assert [(gap.part_id, gap.kind.value) for gap in gaps_of(case.events)] == [("p2", "part_not_found")]
    validate_stream(case.events)


def test_compose_stream_out_of_window_checker_citation_is_dropped():
    from dataclasses import replace
    from test_ground_stage import batch
    from test_pipeline import SPLIT_ONE, claims_of, gaps_of, make_config, run_case
    chunk = replace(make_chunk(), expiry_date=date(2021, 1, 1))
    case = run_case(config=make_config("V5b"), chunks=[chunk],
        generator=ScriptedGenerator([SPLIT_ONE, claims_json(("p1", "answer", "Ý cũ.", [])), EMPTY_CLAIMS]),
        checker=FakeChecker([batch(("c1", "grounded", [chunk.chunk_id]))]))
    assert not claims_of(case.events)
    assert [gap.kind.value for gap in gaps_of(case.events)] == ["claim_dropped"]
    assert case.events[-1].answer_status.value == "refused"
    assert case.result.cited_effective_status == {}
    validate_stream(case.events)


def test_compose_stream_uses_structured_topics_in_gap_and_partial_summary():
    from test_pipeline import claims_of, gaps_of, make_config, run_case
    chunk = make_chunk()
    split = json.dumps({"parts": [
        {"part_id": "p1", "text": "Ai phải chịu án phí khi ly hôn?", "topic": "án phí ly hôn"},
        {"part_id": "p2", "text": "Ai được nuôi con sau ly hôn?", "topic": "quyền nuôi con"},
    ]}, ensure_ascii=False)
    case = run_case(config=make_config("V3"), chunks=[chunk],
        index=RecordingIndex([[make_hit(chunk)], []]),
        generator=ScriptedGenerator([split,
            claims_json(("p1", "answer", "Có căn cứ.", [chunk.chunk_id])), EMPTY_CLAIMS]))
    validate_stream(case.events)
    assert len(claims_of(case.events)) == 1
    assert [gap.text for gap in gaps_of(case.events)] == [
        "Không tìm thấy quy định trong các văn bản đã tra cứu về quyền nuôi con."]
    assert case.events[-1].trust_summary.text == (
        "Có căn cứ về án phí ly hôn. Chưa tìm thấy quy định về quyền nuôi con.")


def test_claims_output_rejects_duplicate_sufficiency_ids_and_keeps_optional_parts():
    from rag.pipeline_schemas import ClaimsOutput
    assert ClaimsOutput.model_validate({"claims": []}).parts == []
    assert ClaimsOutput.model_validate({"claims": [], "parts": []}).parts == []
    with pytest.raises(ValidationError, match="sufficiency part_id values must be unique"):
        ClaimsOutput.model_validate({"claims": [], "parts": [
            {"part_id": "p1", "insufficient": False}, {"part_id": "p1", "insufficient": True}]})


def test_b_prompt_retries_duplicate_sufficiency_ids_without_suppressing_answer():
    from test_pipeline import claims_of, gaps_of, make_config, run_case
    chunk = make_chunk()
    valid = json.loads(claims_json(("p1", "answer", "Có căn cứ.", [chunk.chunk_id])))
    valid["parts"] = [{"part_id": "p1", "insufficient": False}]
    invalid = {**valid, "parts": valid["parts"] + [{"part_id": "p1", "insufficient": True}]}
    generator = ScriptedGenerator([SPLIT_ONE, json.dumps(invalid), json.dumps(valid), EMPTY_CLAIMS])
    checker = FakeChecker(fail=True)
    case = run_case(config=make_config("B_prompt"), chunks=[chunk], generator=generator, checker=checker)
    validate_stream(case.events)
    assert generator.calls == 4 and checker.calls == 0
    assert [claim.text for claim in claims_of(case.events)] == ["Có căn cứ."]
    assert gaps_of(case.events) == []
    assert case.events[-1].answer_status.value == "fully"


def test_empty_retrieval_drafts_never_reach_checker_and_keep_eligible_ids():
    from html import unescape
    from test_ground_stage import batch
    from test_pipeline import SPLIT_TWO, claims_of, gaps_of, make_config, run_case
    chunk = make_chunk()
    checker = FakeChecker([batch(("c1", "grounded", [chunk.chunk_id]),
                                ("c3", "grounded", [chunk.chunk_id]))])
    case = run_case(config=make_config("V5b"), chunks=[chunk], checker=checker,
        index=RecordingIndex([[make_hit(chunk)], []]), generator=ScriptedGenerator([SPLIT_TWO,
            claims_json(("p1", "answer", "Ý thứ nhất.", []),
                        ("p2", "answer", "Ý không có nguồn riêng.", []),
                        ("p1", "answer", "Ý thứ hai.", [])), EMPTY_CLAIMS]))
    validate_stream(case.events)
    assert checker.calls == 1
    prompt = checker.requests[0].prompt
    payload = json.loads(unescape(prompt.split("<question>\n", 1)[1].split("\n</question>", 1)[0]))
    assert [(claim["claim_id"], claim["part_id"]) for claim in payload["claims"]] == [("c1", "p1"), ("c3", "p1")]
    assert [claim.claim_id for claim in claims_of(case.events)] == ["c1", "c3"]
    assert [(gap.part_id, gap.kind.value) for gap in gaps_of(case.events)] == [("p2", "part_not_found")]
    assert case.events[-1].answer_status.value == "partial"
