"""Schema-level checks for the ``/v1/ask`` contract (request, events, export)."""

from __future__ import annotations

from adapters.llm.fake import FakeChecker

from adapters.rerank.fake import FakeReranker

import asyncio
import importlib.util
import json
import logging
import threading
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from adapters.embed.fake import FakeEmbedder
from app.ask_gate import Privilege, resolve_ask
from app.ask_log import AskLogWriter, _user_uuid, logged_frames
from app.deps import ask as ask_deps
from app.deps.ask import (
    AskServices,
    build_ask_services,
    build_env,
    get_ask_services,
    get_ownership_conn_factory,
)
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
from rag.effective import today_ict
from rag.messages_vi import PIPELINE_VI
from rag.query_terms import InMemoryTermLookup
from rag.pipeline import PipelineEnv, PipelinePorts, run_pipeline
from rag.ports import CollectionNotFound
from rag.stage_cache import InMemoryStageStore, PostgresStageStore
from test_auth_guards import (
    FORBIDDEN,
    ISSUER,
    MISCONFIGURED,
    SUB,
    SUPABASE_URL,
    StubKeys,
    UNAUTHORIZED,
    with_role,
)
from test_pipeline import (
    EMPTY_CLAIMS,
    NON_VIETNAMESE,
    SPLIT_ONE,
    SPLIT_TWO,
    VI_QUESTION,
    VI_QUESTION_2,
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
    assert request.conversation_id is None  # optional: the gate generates the id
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
        {"question": "x", "history": [{"role": "user", "content": "q"}] * 4},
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
        {"question": "x", "history": [{"role": "user", "content": "q" * 8001}]},
        {"question": "x", "history": [{"question": "q"}]},
        {"question": "x", "history": [{"question": "q", "answer": "a"}]},
        {"question": "x", "history": [{"role": "system", "content": "q"}]},
        {"question": "x", "history": [{"role": "user"}]},
        {"question": "x", "history": [{"role": "user", "content": "q", "extra": 1}]},
        {"question": "x", "eval_mode": {"options": ["a"], "other": 1}},
        {"question": "x", "conversation_id": "not-a-uuid"},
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
        {"question": "x" * 2000, "history": [{"role": "user", "content": "q" * 8000}] * 3}
    )


def test_valid_iso_date_and_history_turn():
    request = AskRequest.model_validate(
        {
            "question": "x",
            "question_date": "2025-06-01",
            "history": [{"role": "user", "content": "q"}, {"role": "assistant", "content": "a"}],
        }
    )
    assert request.question_date == date(2025, 6, 1)
    assert [(turn.role, turn.content) for turn in request.history] == [
        ("user", "q"),
        ("assistant", "a"),
    ]


def test_text_is_stored_nfc():
    decomposed = unicodedata.normalize("NFD", "Thời hiệu")
    assert decomposed != "Thời hiệu"
    request = AskRequest.model_validate(
        {
            "question": decomposed,
            "domain": decomposed,
            "history": [{"role": "user", "content": decomposed}],
            "eval_mode": {"options": [
                {"key": "A", "text": decomposed}, {"key": "B", "text": decomposed},
            ]},
        }
    )
    assert request.question == "Thời hiệu"
    assert request.domain == "Thời hiệu"
    assert request.history[0].content == "Thời hiệu"
    assert [option.text for option in request.eval_mode.options] == ["Thời hiệu"] * 2


def test_nfcstr_repairs_pdf_artifacts_on_multiple_fields():
    nbsp = chr(0x00A0)
    request = AskRequest.model_validate({"question": "x", "domain": "Ðiều 5"})
    assert request.domain == "Điều 5"  # U+00D0 look-alike
    request = AskRequest.model_validate(
        {"question": "x", "history": [{"role": "assistant", "content": f"Hợp{nbsp}đồng"}]}
    )
    assert request.history[0].content == "Hợp đồng"  # NBSP -> normal space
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
        corpus_as_of="2026-10-01T00:00:00Z",
        question_date="2025-06-01",
        question_date_source="today",
        observe_only=False,
        **extra,
    )


@pytest.mark.parametrize("corpus_as_of", [None, "2026-10-01T00:00:00", "yesterday"])
def test_meta_requires_an_aware_corpus_as_of(corpus_as_of):
    payload = meta_payload()
    if corpus_as_of is None:
        del payload["corpus_as_of"]
    else:
        payload["corpus_as_of"] = corpus_as_of
    with pytest.raises(ValidationError):
        AskEventMeta.model_validate(payload)


def test_rung_has_exactly_the_fourteen_preset_names():
    assert {member.value for member in Rung} == {
        "B0", "V0", "V3", "V4", "V5a", "V5b",
        "V5a_v4", "V5b_v4", "B_thr", "B_prompt", "V6", "V6_shadow", "V6_v4", "prod",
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
        "lang_check", "small_talk", "split", "tokenize", "embed", "qdrant", "hydrate", "xref", "rerank",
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
    "AskRequest", "Turn", "EvalMode", "EvalOption", "AskEvent",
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
    # Story 3.12a article route.
    "ClauseSpan", "ArticleResponse",
    # Story 3.13a conversation routes.
    "MessageRole", "StoredClaim", "StoredGap", "AnswerPayload", "ConversationSummary",
    "ConversationList", "MessageItem", "MessagePage",
    # Crawler review queue (B4).
    "CandidateItemError", "CrawlCandidateSummary", "CrawlCandidateListResponse", "FacetValue",
    "CrawlCandidateFacets", "RelationItem", "RelationGroup", "RelationsSummary",
    "CrawlCandidateDetail", "CandidateApproveRequest", "CandidateRejectRequest",
    "CandidateResult", "CandidateBatchResponse",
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


_UNSET = object()


class _ConversationLocks:
    """The conversation advisory locks one fake Postgres connection set shares."""

    def __init__(self) -> None:
        self._held: set[object] = set()
        self._mutex = threading.Lock()

    def acquire(self, key: object) -> bool:
        with self._mutex:
            if key in self._held:
                return False
            self._held.add(key)
            return True

    def release(self, key: object) -> None:
        with self._mutex:
            self._held.discard(key)

    def held(self) -> set[object]:
        with self._mutex:
            return set(self._held)


class _CorpusConn:
    """The connection the corpus lookups, the log row and the lock read, then close."""

    def __init__(
        self,
        built_at: datetime | None = BUILT_AT,
        version_row: object = _UNSET,
        *,
        fail: bool = False,
        fail_insert: bool = False,
        fail_append: bool = False,
        owned: bool = True,
        vanished: bool = False,
        locks: _ConversationLocks | None = None,
    ) -> None:
        self.built_at = built_at
        self.fail_append = fail_append
        self.owned = owned
        self.vanished = vanished
        self.appends: list[tuple[str, tuple]] = []
        self.transactions = 0
        self.version_row = version_row
        self.fail = fail
        self.fail_insert = fail_insert
        self.locks = locks
        self._held: list[object] = []
        self.closed = False
        self.lock_keys: list[object] = []
        self.statements: list[str] = []
        self.params: list[tuple] = []
        self.writes: list[tuple] = []

    def execute(self, sql: str, params: tuple = ()) -> SimpleNamespace:
        statement = " ".join(sql.split())
        if statement.startswith("SELECT pg_try_advisory_lock"):
            key = params[0]
            locked = True if self.locks is None else self.locks.acquire(key)
            if locked:
                self._held.append(key)
                self.lock_keys.append(key)
            return SimpleNamespace(fetchone=lambda: (locked,))
        if statement.startswith("INSERT INTO public.pipeline_log"):
            if self.fail_insert:
                raise RuntimeError("insert failed")
            self.writes.append(params)
            return SimpleNamespace(rowcount=1)
        if statement.startswith("SELECT 1 FROM public.conversations"):
            row = (1,) if self.owned else None
            return SimpleNamespace(fetchone=lambda: row)
        if " public.conversations" in statement or " public.messages" in statement or (
            statement.startswith(
                ("UPDATE public.pipeline_log SET message_id", "UPDATE public.pipeline_log SET question")
            )
        ):
            if self.fail_append:
                raise RuntimeError("append failed")
            self.appends.append((statement, params))
            row = None if self.vanished else (params[0],)
            return SimpleNamespace(fetchone=lambda: row)
        self.statements.append(statement)
        self.params.append(params)
        if self.fail:
            raise RuntimeError("db down")
        row = (self.built_at,) if self.version_row is _UNSET else self.version_row
        return SimpleNamespace(fetchone=lambda: row)

    @contextmanager
    def transaction(self) -> Iterator[None]:
        self.transactions += 1
        yield

    def close(self) -> None:
        if self.locks is not None:
            for key in self._held:
                self.locks.release(key)
            self._held.clear()
        self.closed = True


class _BrokenCorpusConn:
    """A connection whose corpus lookup fails (DB down / missing table)."""

    def execute(self, sql: str, params: tuple = ()) -> None:
        raise RuntimeError("db down")


class _FakeDbConn:
    """The minimal connection surface ``build_ask_services`` opens and closes."""

    def __init__(self) -> None:
        self.autocommit = False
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


class _OwnershipConn:
    """The ownership-check connection: reads through ``conn`` and leaves it open."""

    def __init__(self, conn: Any) -> None:
        self._conn = conn

    def execute(self, sql: str, params: tuple = ()) -> Any:
        return self._conn.execute(sql, params)

    def close(self) -> None:
        pass


def _provider(services: AskServices) -> Any:
    def factory() -> AskServices:
        return services

    return factory


def _services(
    *,
    generator: ScriptedGenerator | None = None,
    index: Any = None,
    embedder: Any = None,
    chunks: tuple[HydratedChunk, ...] = (),
    conn: _CorpusConn | None = None,
    checker: Any = None,
) -> AskServices:
    return AskServices(
        ports=PipelinePorts(
            embedder=embedder if embedder is not None else FakeEmbedder(8),
            search_index=index if index is not None else RecordingIndex(),
            generator=generator if generator is not None else ScriptedGenerator(),
            chunks=InMemoryChunkStore(chunks),
            counter=ConstantCounter(1),
            terms=InMemoryTermLookup(),
            reranker=FakeReranker(),
            checker=checker if checker is not None else FakeChecker(),
        ),
        conn=conn if conn is not None else _CorpusConn(),
    )


def _harness(
    *,
    generator: ScriptedGenerator | None = None,
    index: Any = None,
    embedder: Any = None,
    chunks: tuple[HydratedChunk, ...] = (),
    conn: _CorpusConn | None = None,
    checker: Any = None,
    settings: Settings | None = None,
    install: bool = True,
) -> tuple[FastAPI, _CorpusConn]:
    app = create_app(settings if settings is not None else _settings())
    app.state.verifier = JwtVerifier(ISSUER, "authenticated", StubKeys())
    corpus_conn = conn if conn is not None else _CorpusConn()
    if install:
        services = _services(
            generator=generator,
            index=index,
            embedder=embedder,
            chunks=chunks,
            conn=corpus_conn,
            checker=checker,
        )
        app.dependency_overrides[get_ask_services] = lambda: _provider(services)
        app.dependency_overrides[get_ownership_conn_factory] = lambda: (
            lambda: _OwnershipConn(corpus_conn)
        )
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


def _prod_case():
    """A user JWT, a checker-approved claim and the ports the prod (V6) rung needs; the checker must never be called."""
    from test_ground_stage import batch

    chunk = make_chunk()
    generator = ScriptedGenerator(
        [
            SPLIT_ONE,
            claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
            EMPTY_CLAIMS,
        ]
    )
    checker = FakeChecker([batch(("c1", "grounded", [chunk.chunk_id]))])
    app, conn = _harness(
        generator=generator,
        index=RecordingIndex([[make_hit(chunk)]]),
        chunks=(chunk,),
        checker=checker,
    )
    return app, conn, chunk, generator


def test_a_citizen_streams_the_prod_path():
    app, conn, chunk, generator = _prod_case()
    with TestClient(app) as client:
        events, _ = _read_stream(client, _body(), _auth())
    meta = events[0]
    assert meta.rung == "prod"
    assert meta.config_hash == config_hash(load_rungs()["prod"])
    assert load_rungs()["prod"].grounding == "off"
    assert meta.corpus_version == "live"
    assert meta.question_date == today_ict()
    assert meta.question_date_source == "today"
    assert meta.corpus_as_of == datetime(2026, 10, 1, tzinfo=ICT)
    assert meta.observe_only is False
    claims = [event for event in events if event.type == "claim"]
    assert len(claims) == 1 and claims[0].citations
    assert claims[0].verdict == "unchecked"
    assert all(citation.source == "generator" for citation in claims[0].citations)
    final = events[-1]
    assert final.type == "final"
    assert final.answer_status == "fully"
    assert final.status_counts.claims_checked == 0
    assert final.documents_searched == ["Luật TN 2020"]
    assert final.interpretation is None
    assert "debug" not in _types(events)
    assert generator.calls == 3
    assert conn.closed is True


AD17_TIMING_KEYS = {
    "lang_check", "small_talk", "split", "tokenize", "embed", "qdrant", "hydrate", "xref", "rerank",
    "gate", "context", "generate_ttft", "generate", "ground", "compose", "total",
}


def test_a_served_prod_final_carries_the_exact_timing_key_set():
    app, _, _, _ = _prod_case()
    with TestClient(app) as client:
        events, raw = _read_stream(client, _body(), _auth())
    assert events[0].rung == "prod"
    final_json = next(
        json.loads(line[len("data: "):])
        for line in raw.splitlines()
        if line.startswith("data: ") and '"type":"final"' in line.replace(" ", "")
    )
    timings = final_json["usage"]["timings_ms"]
    assert set(timings) == AD17_TIMING_KEYS | {"time_to_first_status_ms"}
    assert all(type(value) is int and value >= 0 for value in timings.values()), timings


def test_the_pipeline_clock_is_a_monotonic_perf_counter():
    import inspect
    import time

    from rag.pipeline import run_pipeline

    assert inspect.signature(run_pipeline).parameters["clock"].default is time.perf_counter
    assert time.get_clock_info("perf_counter").monotonic is True


def test_a_citizen_eval_field_soup_runs_prod_live_and_today():
    app, _, _, generator = _prod_case()
    with TestClient(app) as client:
        events, raw = _read_stream(
            client,
            _body(
                rung="V0",
                corpus_version="v1",
                question_date="2019-03-04",
                debug=True,
                eval_mode=EVAL_MODE_BODY,
                stop_after="rerank",
                stage_cache=True,
            ),
            _auth(),
        )
    meta = events[0]
    assert meta.rung == "prod"
    assert meta.corpus_version == "live"
    assert meta.question_date == today_ict()
    assert meta.question_date_source == "today"
    assert "debug" not in _types(events)
    assert "2019-03-04" not in raw
    final = events[-1]
    assert final.type == "final"
    assert final.answer_status == "fully"
    assert final.stopped_after is None
    assert generator.calls == 3


@pytest.mark.parametrize(
    ("moment", "expected_date"),
    [
        (datetime(2026, 11, 2, 16, 59, 59, tzinfo=timezone.utc), date(2026, 11, 2)),
        (datetime(2026, 11, 2, 17, 0, 0, tzinfo=timezone.utc), date(2026, 11, 3)),
    ],
)
def test_eval_key_v0_streams_a_valid_grammar(
    monkeypatch, caplog, moment, expected_date
):
    monkeypatch.setenv("GIT_COMMIT", "test-commit")
    clock_reads = []
    env_dates = []

    class FixedDateTime:
        @staticmethod
        def now(tz):
            clock_reads.append(tz)
            assert len(clock_reads) == 1
            return moment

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
    assert meta.question_date == expected_date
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


def test_a_multi_part_answer_carries_the_interpretation():
    first = make_chunk(text="Điều 1. Nội dung.")
    second = make_chunk(text="Điều 2. Nội dung.")
    generator = ScriptedGenerator(
        [
            SPLIT_TWO,
            claims_json(
                ("p1", "answer", "Ý thứ nhất.", [first.chunk_id]),
                ("p2", "answer", "Ý thứ hai.", [second.chunk_id]),
            ),
            EMPTY_CLAIMS,
        ]
    )
    app, _ = _harness(
        generator=generator,
        index=RecordingIndex([[make_hit(first)], [make_hit(second)]]),
        chunks=(first, second),
    )
    with TestClient(app) as client:
        events, _ = _read_stream(client, _body(rung="V0"), _eval_headers())
    final = events[-1]
    assert final.type == "final"
    assert final.answer_status == "fully"
    assert final.interpretation.intro == "Hiểu câu hỏi là:"
    assert final.interpretation.items == [VI_QUESTION, VI_QUESTION_2]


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


@pytest.mark.parametrize("headers", ["eval", "admin", "none"])
def test_an_unknown_rung_is_422_unknown_rung(headers):
    app, _ = _harness()
    request_headers = {
        "eval": _eval_headers(),
        "admin": _auth(ADMIN_TOKEN),
        "none": _auth(),
    }[headers]
    with TestClient(app) as client:
        response = client.post("/v1/ask", json=_body(rung="X"), headers=request_headers)
    assert response.status_code == 422
    assert response.json()["code"] == "unknown_rung"


EVAL_MODE_BODY = {"options": [{"key": "A", "text": "Một"}, {"key": "B", "text": "Hai"}]}


def _choice_claims(chunk, choice):
    drafts = json.loads(claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])))
    return json.dumps({**drafts, "choice": choice}, ensure_ascii=False)


@pytest.mark.parametrize("headers", ["eval", "admin"])
def test_a_privileged_caller_with_eval_mode_gets_final_eval_choice(headers):
    chunk = make_chunk()
    generator = ScriptedGenerator([SPLIT_ONE, _choice_claims(chunk, "B"), EMPTY_CLAIMS])
    app, _ = _harness(generator=generator, index=RecordingIndex([[make_hit(chunk)]]), chunks=(chunk,))
    request_headers = _eval_headers() if headers == "eval" else _auth(ADMIN_TOKEN)
    with TestClient(app) as client:
        events, _ = _read_stream(
            client, _body(rung="V0", eval_mode=EVAL_MODE_BODY), request_headers
        )
    final = events[-1]
    assert final.type == "final"
    assert final.eval.choice == "B"
    assert generator.calls == 3  # same call count as without eval_mode


def test_a_privileged_caller_without_eval_mode_has_no_final_eval():
    chunk = make_chunk()
    generator = ScriptedGenerator([SPLIT_ONE, _choice_claims(chunk, "B"), EMPTY_CLAIMS])
    app, _ = _harness(generator=generator, index=RecordingIndex([[make_hit(chunk)]]), chunks=(chunk,))
    with TestClient(app) as client:
        events, _ = _read_stream(client, _body(rung="V0"), _eval_headers())
    assert events[-1].eval is None


def test_a_citizen_eval_mode_is_ignored_and_final_eval_is_absent():
    app, _, chunk, generator = _prod_case()
    with TestClient(app) as client:
        events, _ = _read_stream(client, _body(eval_mode=EVAL_MODE_BODY), _auth())
    assert events[-1].eval is None
    assert events[0].type == "meta"


@pytest.mark.parametrize("headers", ["eval", "admin", "none"])
@pytest.mark.parametrize("question", ["", "   ", "x" * 2001])
def test_a_blank_or_overlong_question_is_422_invalid_question(headers, question):
    app, _ = _harness()
    request_headers = {
        "eval": _eval_headers(),
        "admin": _auth(ADMIN_TOKEN),
        "none": _auth(),
    }[headers]
    with TestClient(app) as client:
        response = client.post(
            "/v1/ask", json={"question": question}, headers=request_headers
        )
    assert response.status_code == 422
    assert response.json() == {
        "code": "invalid_question",
        "message_vi": "Câu hỏi cần có từ 1 đến 2.000 ký tự.",
        "retryable": False,
    }


def test_a_two_thousand_character_question_is_accepted():
    app, _ = _harness()
    with TestClient(app) as client:
        events, _ = _read_stream(
            client, {"question": "x" * 2000, "rung": "V0"}, _eval_headers()
        )
    assert events[-1].type == "final"
    assert events[-1].message_vi == PIPELINE_VI["non_vietnamese"]


@pytest.mark.parametrize(
    ("requested", "expected"),
    [("retrieve", "retrieve"), ("rerank", "retrieve"), ("context", "context")],
)
def test_stop_after_and_debug_yield_one_debug_then_a_stopped_final(requested, expected):
    chunk = make_chunk()
    app, _ = _harness(
        generator=ScriptedGenerator([SPLIT_ONE]),
        index=RecordingIndex([[make_hit(chunk)]]),
        chunks=(chunk,),
    )
    with TestClient(app) as client:
        events, _ = _read_stream(
            client,
            _body(rung="V0", stop_after=requested, debug=True),
            _eval_headers(),
        )
    debug = [event for event in events if event.type == "debug"]
    assert len(debug) == 1 and events[-2].type == "debug"
    final = events[-1]
    assert final.type == "final"
    assert final.stopped_after == expected
    assert final.answer_status is None
    assert "claim" not in _types(events) and "gap" not in _types(events)


FINGERPRINT = "sha256:deadbeef"


class _VersionIndex(RecordingIndex):
    """A search index whose collection existence and metadata the test controls."""

    def __init__(
        self,
        responses=None,
        *,
        exists: bool = True,
        metadata: dict | None = None,
        exists_error: Exception | None = None,
        metadata_error: Exception | None = None,
    ) -> None:
        super().__init__(responses)
        self.exists = exists
        self.metadata = (
            {"fingerprint": FINGERPRINT} if metadata is None else dict(metadata)
        )
        self.exists_error = exists_error
        self.metadata_error = metadata_error
        self.metadata_calls: list[str] = []

    def collection_exists(self, name):
        if self.exists_error is not None:
            raise self.exists_error
        return self.exists

    def collection_metadata(self, name):
        self.metadata_calls.append(name)
        if self.metadata_error is not None:
            raise self.metadata_error
        return dict(self.metadata)


def test_an_unknown_named_corpus_version_is_409_corpus_mismatch():
    conn = _CorpusConn(version_row=None)
    app, _ = _harness(conn=conn)
    with TestClient(app) as client:
        response = client.post(
            "/v1/ask",
            json=_body(rung="V0", corpus_version="v9"),
            headers=_eval_headers(),
        )
    assert response.status_code == 409
    assert response.json() == {
        "code": "corpus_mismatch",
        "message_vi": "Phiên bản dữ liệu này chưa được hỗ trợ.",
        "retryable": False,
    }
    assert conn.params == [("v9", "fixed", "word")]
    assert conn.closed is True


@pytest.mark.parametrize("version_row", [(None, BUILT_AT), ("sha256:other", BUILT_AT)])
def test_a_fingerprint_mismatch_is_409_corpus_mismatch(version_row):
    index = _VersionIndex()
    conn = _CorpusConn(version_row=version_row)
    app, _ = _harness(index=index, conn=conn)
    with TestClient(app) as client:
        response = client.post(
            "/v1/ask",
            json=_body(rung="V0", corpus_version="v1.0"),
            headers=_eval_headers(),
        )
    assert response.status_code == 409
    assert response.json()["code"] == "corpus_mismatch"
    assert index.metadata_calls == ["v1.0__fixed__word"]
    assert conn.closed is True


def test_a_named_version_with_a_missing_collection_streams_layout_unavailable():
    index = _VersionIndex(exists=False)
    app, _ = _harness(
        index=index, conn=_CorpusConn(version_row=(FINGERPRINT, BUILT_AT))
    )
    with TestClient(app) as client:
        events, _ = _read_stream(
            client, _body(rung="V0", corpus_version="v1.0"), _eval_headers()
        )
    assert index.metadata_calls == []
    error = events[-1]
    assert error.type == "error"
    assert error.code == "layout_unavailable" and error.retryable is False
    assert "claim" not in _types(events)


def test_a_named_corpus_version_selects_its_collection_and_reports_built_at():
    chunk = make_chunk()
    index = _VersionIndex([[make_hit(chunk)]])
    conn = _CorpusConn(version_row=(FINGERPRINT, BUILT_AT))
    app, _ = _harness(
        generator=ScriptedGenerator([SPLIT_ONE]),
        index=index,
        chunks=(chunk,),
        conn=conn,
    )
    with TestClient(app) as client:
        events, _ = _read_stream(
            client,
            _body(rung="V0", corpus_version="v2.0", stop_after="retrieve"),
            _eval_headers(),
        )
    meta = events[0]
    assert meta.corpus_version == "v2.0"
    assert meta.corpus_as_of == BUILT_AT.astimezone(ICT)
    assert {query.collection for query in index.queries} == {"v2.0__fixed__word"}
    assert index.metadata_calls == ["v2.0__fixed__word"]
    assert conn.params == [("v2.0", "fixed", "word")]
    assert events[-1].stopped_after == "retrieve"


def test_a_named_version_on_the_no_layout_rung_reads_the_latest_row_only():
    index = _VersionIndex()
    conn = _CorpusConn(version_row=(FINGERPRINT, BUILT_AT))
    generator = ScriptedGenerator(
        [SPLIT_ONE, claims_json(("p1", "answer", "Câu trả lời.", []))]
    )
    app, _ = _harness(generator=generator, index=index, conn=conn)
    with TestClient(app) as client:
        events, _ = _read_stream(
            client, _body(rung="B0", corpus_version="v1.0"), _eval_headers()
        )
    meta = events[0]
    assert meta.corpus_version == "v1.0"
    assert meta.corpus_as_of == BUILT_AT.astimezone(ICT)
    assert conn.params == [("v1.0",)]
    assert index.metadata_calls == []


def test_a_named_version_lookup_failure_is_500_misconfigured():
    conn = _CorpusConn(version_row=(FINGERPRINT, BUILT_AT), fail=True)
    app, _ = _harness(conn=conn)
    with TestClient(app) as client:
        response = client.post(
            "/v1/ask",
            json=_body(rung="V0", corpus_version="v1.0"),
            headers=_eval_headers(),
        )
    assert response.status_code == 500
    assert response.json() == MISCONFIGURED
    assert conn.closed is True


def test_a_fingerprint_collection_lookup_error_is_500_misconfigured():
    index = _VersionIndex(exists_error=RuntimeError("index down"))
    app, _ = _harness(
        index=index, conn=_CorpusConn(version_row=(FINGERPRINT, BUILT_AT))
    )
    with TestClient(app) as client:
        response = client.post(
            "/v1/ask",
            json=_body(rung="V0", corpus_version="v1.0"),
            headers=_eval_headers(),
        )
    assert response.status_code == 500
    assert response.json() == MISCONFIGURED


def test_a_metadata_collection_not_found_is_tolerated():
    chunk = make_chunk()
    index = _VersionIndex(
        [[make_hit(chunk)]], metadata_error=CollectionNotFound("gone")
    )
    app, _ = _harness(
        generator=ScriptedGenerator([SPLIT_ONE]),
        index=index,
        chunks=(chunk,),
        conn=_CorpusConn(version_row=(FINGERPRINT, BUILT_AT)),
    )
    with TestClient(app) as client:
        events, _ = _read_stream(
            client,
            _body(rung="V0", corpus_version="v1.0", stop_after="retrieve"),
            _eval_headers(),
        )
    assert index.metadata_calls == ["v1.0__fixed__word"]
    assert events[-1].type == "final"
    assert events[-1].stopped_after == "retrieve"


def test_a_fingerprint_metadata_error_is_500_misconfigured():
    index = _VersionIndex(metadata_error=RuntimeError("bad metadata"))
    app, _ = _harness(
        index=index, conn=_CorpusConn(version_row=(FINGERPRINT, BUILT_AT))
    )
    with TestClient(app) as client:
        response = client.post(
            "/v1/ask",
            json=_body(rung="V0", corpus_version="v1.0"),
            headers=_eval_headers(),
        )
    assert response.status_code == 500
    assert response.json() == MISCONFIGURED


def test_an_invalid_collection_name_is_409_corpus_mismatch():
    index = _VersionIndex()
    conn = _CorpusConn(version_row=(FINGERPRINT, BUILT_AT))
    app, _ = _harness(index=index, conn=conn)
    with TestClient(app) as client:
        response = client.post(
            "/v1/ask",
            json=_body(rung="V0", corpus_version="v1!"),
            headers=_eval_headers(),
        )
    assert response.status_code == 409
    assert response.json()["code"] == "corpus_mismatch"
    assert conn.params == [("v1!", "fixed", "word")]
    assert index.metadata_calls == []


def test_admin_honours_a_named_corpus_version():
    chunk = make_chunk()
    index = _VersionIndex([[make_hit(chunk)]])
    conn = _CorpusConn(version_row=(FINGERPRINT, BUILT_AT))
    generator = ScriptedGenerator(
        [
            SPLIT_ONE,
            claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
            EMPTY_CLAIMS,
        ]
    )
    app, _ = _harness(
        generator=generator, index=index, chunks=(chunk,), conn=conn
    )
    with TestClient(app) as client:
        events, _ = _read_stream(
            client, _body(rung="V0", corpus_version="v1.0"), _auth(ADMIN_TOKEN)
        )
    meta = events[0]
    assert meta.rung == "V0"
    assert meta.corpus_version == "v1.0"
    assert meta.corpus_as_of == BUILT_AT.astimezone(ICT)
    assert conn.params == [("v1.0", "fixed", "word")]
    assert index.metadata_calls == ["v1.0__fixed__word"]
    assert events[-1].type == "final"


class _RecordingEmbedder(FakeEmbedder):
    def __init__(self) -> None:
        super().__init__(8)
        self.texts: list[str] = []

    def embed(self, texts):
        self.texts.extend(texts)
        return super().embed(texts)


def test_a_follow_up_history_prefixes_only_the_retrieval_query():
    chunk = make_chunk()
    embedder = _RecordingEmbedder()
    generator = ScriptedGenerator([SPLIT_ONE])
    app, _ = _harness(
        generator=generator,
        embedder=embedder,
        index=RecordingIndex([[make_hit(chunk)]]),
        chunks=(chunk,),
    )
    with TestClient(app) as client:
        events, _ = _read_stream(
            client,
            _body(
                rung="V0",
                stop_after="retrieve",
                history=[
                    {"role": "user", "content": "xyzhistoryfirst"},
                    {"role": "assistant", "content": "xyzassistantreply"},
                ],
            ),
            _eval_headers(),
        )
    prefix = load_rungs()["V0"].models.embedding_query_prefix
    assert embedder.texts == [prefix + "xyzhistoryfirst\n" + VI_QUESTION]
    assert all(
        "xyzhistoryfirst" not in "".join(message.content for message in request.messages)
        and "xyzassistantreply"
        not in "".join(message.content for message in request.messages)
        for request in generator.requests
    )
    final = events[-1]
    assert final.type == "final" and final.stopped_after == "retrieve"


def test_stage_cache_on_the_live_corpus_is_a_no_op_with_empty_cache_hits():
    chunk = make_chunk()

    def run(stage_cache: bool):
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
            return _read_stream(
                client,
                _body(rung="V0", stage_cache=stage_cache, question_id="q-001"),
                _eval_headers(),
            )

    off_events, _ = run(False)
    on_events, _ = run(True)
    # The cache is honoured only on a named frozen corpus; on live it never activates.
    assert off_events[-1].usage.cache_hits == {}
    assert on_events[-1].usage.cache_hits == {}

    def normalized(events):
        rows = []
        for event in events:
            data = event.model_dump(mode="json")
            data.pop("request_id")
            data.pop("conversation_id", None)  # server-generated per request
            if event.type == "final":
                # Timings are wall-clock reads; the cache count is checked above.
                data["usage"]["timings_ms"] = {}
                data["usage"]["cache_hits"] = {}
            rows.append(data)
        return rows

    assert normalized(off_events) == normalized(on_events)


def test_a_grounding_outage_streams_no_claim_and_an_error():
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
        checker=FakeChecker(fail=True),
    )
    with TestClient(app) as client:
        events, _ = _read_stream(
            client, _body(rung="V5b", debug=True), _eval_headers()
        )
    assert "claim" not in _types(events) and "gap" not in _types(events)
    assert events[-2].type == "debug"
    error = events[-1]
    assert error.type == "error"
    assert error.code == "grounding_unavailable" and error.retryable is True


def test_a_generation_outage_streams_no_claim_and_an_error():
    chunk = make_chunk()
    generator = ScriptedGenerator([SPLIT_ONE, RuntimeError("provider down")])
    app, _ = _harness(
        generator=generator,
        index=RecordingIndex([[make_hit(chunk)]]),
        chunks=(chunk,),
    )
    with TestClient(app) as client:
        events, _ = _read_stream(
            client, _body(rung="V0", debug=True), _eval_headers()
        )
    assert "claim" not in _types(events) and "gap" not in _types(events)
    assert events[-2].type == "debug"
    error = events[-1]
    assert error.type == "error"
    assert error.code == "generation_failed" and error.retryable is True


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


@pytest.mark.parametrize("rung", ["B0", "B_thr", "B_prompt"])
def test_admin_cannot_open_a_baseline_rung(rung):
    app, _ = _harness()
    with TestClient(app) as client:
        response = client.post(
            "/v1/ask", json=_body(rung=rung), headers=_auth(ADMIN_TOKEN)
        )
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
        {"question": VI_QUESTION, "rung": "V0", "question_date": "2025-02-30"},
        {"question": VI_QUESTION, "rung": "V0",
         "history": [{"role": "user", "content": "q", "extra": 1}]},
        {"question": VI_QUESTION, "rung": "V0",
         "history": [{"question": "q", "answer": "a"}]},
        {"question": VI_QUESTION, "rung": "V0",
         "history": [{"role": "user", "content": "q"}] * 4},
        {"question": VI_QUESTION, "rung": "V0", "unknown": 1},
        {"question": VI_QUESTION, "rung": "V0", "conversation_id": "not-a-uuid"},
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


def test_an_unprivileged_unconfigured_environment_is_500_internal():
    app, _ = _harness(settings=_settings(), install=False)
    with TestClient(app) as client:
        response = client.post("/v1/ask", json=_body(rung="V0"), headers=_auth())
    assert response.status_code == 500
    assert response.json() == MISCONFIGURED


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
    env = build_env(
        load_settings(environ), resolved, _services(conn=_CorpusConn()), today
    )
    assert env.index_version == expected_index_version
    assert env.git_commit.startswith("nogit:")
    assert len(env.git_commit) == len("nogit:") + 64
    assert env.today == today
    assert env.corpus_as_of == datetime(2026, 10, 1, tzinfo=ICT)
    assert env.config_hash == config_hash(resolved.config)
    assert env.corpus_fingerprint is None  # the live corpus is never cacheable


def test_build_env_sets_the_verified_fingerprint_for_a_named_corpus():
    resolved = resolve_ask(
        _body(rung="V0", corpus_version="corpus-v1"), Privilege.eval, load_rungs()
    )
    services = _services(
        index=_VersionIndex(), conn=_CorpusConn(version_row=(FINGERPRINT, BUILT_AT))
    )
    env = build_env(_settings(), resolved, services, date(2026, 11, 2))
    assert env.corpus_fingerprint == FINGERPRINT


def test_build_env_uses_the_git_commit_environment_value(monkeypatch):
    monkeypatch.setenv("GIT_COMMIT", "abc1234")
    resolved = resolve_ask(_body(rung="V0"), Privilege.eval, load_rungs())
    env = build_env(_settings(), resolved, _services(), date(2026, 11, 2))
    assert env.git_commit == "abc1234"


def test_build_env_maps_a_corpus_query_failure_to_internal(caplog):
    resolved = resolve_ask(_body(rung="V0"), Privilege.eval, load_rungs())
    services = _services(conn=_BrokenCorpusConn())
    with caplog.at_level(logging.ERROR):
        with pytest.raises(ApiErrorResponse) as caught:
            build_env(_settings(), resolved, services, date(2026, 11, 2))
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
    assert conn.autocommit is True
    assert services.ports.embedder == "adapter:embedding"
    assert services.ports.generator == "adapter:generator"
    assert services.ports.search_index == ("index", client)
    assert services.ports.counter is counter
    assert isinstance(services.ports.stage_store, PostgresStageStore)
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


@pytest.mark.parametrize("preset", ["V5b"])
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


# --------------------------------------------------- story 3.9b: pipeline_log

# The 31 INSERT columns, in ``app.ask_log._INSERT_SQL`` order (created_at is the
# table's server default and is not sent).
_PIPELINE_LOG_COLUMNS = [
    "request_id", "user_id", "conversation_id", "message_id", "question", "rung",
    "config_hash", "git_commit", "corpus_version", "corpus_as_of", "question_date",
    "question_date_source", "domain", "parts", "claims", "gaps", "answer_status",
    "degraded", "observe_only", "split_fallback", "retrieval", "usage",
    "error_code", "stopped_after", "schema_version", "ignored_fields",
    "support_out_of_context", "dropped_exceptions", "gate_outcome",
    "cited_effective_status", "shadow_verdicts",
]
_ROW = {name: index for index, name in enumerate(_PIPELINE_LOG_COLUMNS)}


def _json(value: Any) -> Any:
    """Unwrap a ``Jsonb`` param into the Python object it will serialise."""
    return value.obj if hasattr(value, "obj") else value


def _row(conn: _CorpusConn) -> dict[str, Any]:
    assert len(conn.writes) == 1
    assert len(conn.writes[0]) == len(_PIPELINE_LOG_COLUMNS)
    return dict(zip(_PIPELINE_LOG_COLUMNS, conn.writes[0]))


def _v0_results(chunk: HydratedChunk) -> list[object]:
    return [
        SPLIT_ONE,
        claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
        EMPTY_CLAIMS,
    ]


def _writer_run(
    *,
    generator: ScriptedGenerator | None = None,
    index: Any = None,
    chunks: tuple[HydratedChunk, ...] = (),
    checker: Any = None,
    conn: _CorpusConn | None = None,
) -> SimpleNamespace:
    """Resolve a V0 ask and build its run/log writer directly (no HTTP)."""
    resolved = resolve_ask(_body(rung="V0"), Privilege.eval, load_rungs())
    services = _services(
        generator=generator, index=index, chunks=chunks, checker=checker, conn=conn
    )
    env = PipelineEnv(
        config_hash="config-hash",
        git_commit="abc1234",
        today=date(2026, 11, 2),
        corpus_as_of=datetime(2026, 11, 1, tzinfo=timezone.utc),
    )
    return SimpleNamespace(
        ask=resolved,
        env=env,
        conn=services.conn,
        writer=AskLogWriter(services.conn, resolved, env, SUB),
        run=run_pipeline(resolved, services.ports, env),
    )


def _completed_case() -> SimpleNamespace:
    chunk = make_chunk()
    return _writer_run(
        generator=ScriptedGenerator(_v0_results(chunk)),
        index=RecordingIndex([[make_hit(chunk)]]),
        chunks=(chunk,),
    )


def test_user_uuid_returns_a_uuid_and_leaves_non_uuids_null():
    value = uuid4()
    assert _user_uuid(str(value)) == value
    assert _user_uuid("not-a-user-id") is None


def test_logged_frames_writes_the_row_before_the_terminal_and_the_claims():
    case = _completed_case()
    frames = []
    for event in logged_frames(case.run, case.writer, case.env):
        frames.append(event)
        if event.type in {"claim", "gap", "final"}:
            assert len(case.conn.writes) == 1, "the row must precede every claim and terminal"
    validate_stream(frames)
    writer = case.writer
    writer.finalize()
    assert writer._settled is True
    assert len(case.conn.writes) == 1
    row = _row(case.conn)
    assert _json(row["claims"]) == [
        event.model_dump(mode="json") for event in frames if event.type == "claim"
    ]
    assert _json(row["claims"]), "the V0 case must stream one claim"
    assert frames[-1].type == "final"
    assert row["answer_status"] == frames[-1].answer_status.value
    assert case.conn.closed is True


def test_a_completed_stream_writes_one_row_with_the_terminal_fields():
    case = _completed_case()
    frames = list(logged_frames(case.run, case.writer, case.env))
    validate_stream(frames)
    case.writer.finalize()
    row = _row(case.conn)
    result = case.run.result
    assert set(row) == set(_PIPELINE_LOG_COLUMNS)

    # Provenance (BH-13/VG-3/VG-5): ids and run values, not defaults.
    assert row["request_id"] == case.env.request_id
    assert row["user_id"] == UUID(SUB)
    assert row["conversation_id"] == case.ask.conversation_id
    assert row["message_id"] is None
    assert row["question"] == VI_QUESTION
    assert row["rung"] == "V0"
    assert row["config_hash"] == "config-hash"
    assert row["git_commit"] == "abc1234"
    assert row["corpus_version"] == "live"
    assert row["corpus_as_of"] == case.env.corpus_as_of
    assert row["question_date"] == case.ask.question_date
    assert row["question_date_source"] == "today"
    assert row["domain"] is None

    parts = next(event for event in frames if event.type == "parts")
    retrieved = next(event for event in frames if event.type == "retrieved")
    assert _json(row["parts"]) == parts.model_dump(mode="json")
    assert _json(row["retrieval"]) == retrieved.model_dump(mode="json")
    assert _json(row["claims"]) == [
        event.model_dump(mode="json") for event in frames if event.type == "claim"
    ]
    assert _json(row["gaps"]) == [
        event.model_dump(mode="json") for event in frames if event.type == "gap"
    ]

    final = frames[-1]
    assert final.type == "final"
    assert row["answer_status"] == final.answer_status.value == "fully"
    assert row["stopped_after"] is None
    assert row["degraded"] is False
    assert row["observe_only"] is False
    assert row["split_fallback"] == parts.split_fallback is False
    assert row["schema_version"] == SCHEMA_VERSION == 6
    assert row["ignored_fields"] == []
    assert row["support_out_of_context"] == result.support_out_of_context == 0
    assert row["dropped_exceptions"] == result.dropped_exceptions == 0
    assert row["gate_outcome"] is None

    # VG-2: the row usage is the PipelineResult's own usage, cache hits included.
    assert _json(row["usage"]) == {
        "timings_ms": result.timings.model_dump(mode="json"),
        "tokens": result.tokens,
        "parse_failures": result.parse_failures,
        "cache_hits": result.cache_hits,
    }
    assert _json(row["cited_effective_status"]) == {
        str(chunk_id): status.value
        for chunk_id, status in result.cited_effective_status.items()
    }
    assert _json(row["cited_effective_status"]) != {}


def test_a_failed_log_insert_ends_with_internal_and_never_a_claim():
    chunk = make_chunk()
    case = _writer_run(
        generator=ScriptedGenerator(_v0_results(chunk)),
        index=RecordingIndex([[make_hit(chunk)]]),
        chunks=(chunk,),
        conn=_CorpusConn(fail_insert=True),
    )
    frames = list(logged_frames(case.run, case.writer, case.env))
    validate_stream(frames)
    assert "claim" not in _types(frames) and "gap" not in _types(frames)
    error = frames[-1]
    assert error.type == "error"
    assert error.code == "internal" and error.retryable is True
    assert case.conn.writes == []
    case.writer.finalize()  # BH-4: a failed INSERT is not retried
    assert case.conn.writes == []
    assert case.conn.closed is True


def test_finalize_after_a_disconnect_logs_the_computed_claims():
    chunk = make_chunk()
    case = _writer_run(
        generator=ScriptedGenerator(_v0_results(chunk)),
        index=RecordingIndex([[make_hit(chunk)]]),
        chunks=(chunk,),
    )
    observed = []
    while True:
        event = next(case.run)
        if event.type in {"final", "clarify", "error"}:
            break
        case.writer.observe(event)
        observed.append(event)
    # The pipeline computed claims/gaps; the client vanished before the terminal.
    assert any(event.type == "claim" for event in observed)
    assert case.conn.writes == []
    case.writer.finalize()
    row = _row(case.conn)
    assert row["error_code"] == "client_disconnected"
    assert row["answer_status"] is None and row["stopped_after"] is None
    assert _json(row["claims"]) == [
        event.model_dump(mode="json") for event in observed if event.type == "claim"
    ]
    assert _json(row["gaps"]) == [
        event.model_dump(mode="json") for event in observed if event.type == "gap"
    ]
    case.writer.finalize()  # idempotent: no second row, still closed
    assert len(case.conn.writes) == 1
    assert case.conn.closed is True


def test_mark_internal_writes_an_internal_row():
    case = _completed_case()
    assert next(case.run).type == "meta"
    case.writer.mark_internal()
    case.writer.finalize()
    row = _row(case.conn)
    assert row["error_code"] == "internal"
    assert row["answer_status"] is None
    assert _json(row["claims"]) == [] and _json(row["gaps"]) == []
    case.writer.finalize()
    assert len(case.conn.writes) == 1


def test_logged_frames_marks_an_internal_row_when_the_event_iterator_raises():
    case = _completed_case()
    first, second = next(case.run), next(case.run)
    assert first.type == "meta"

    def raising_events():
        yield first
        yield second
        raise RuntimeError("iterator failed")

    frames = []
    with pytest.raises(RuntimeError, match="iterator failed"):
        for frame in logged_frames(raising_events(), case.writer, case.env):
            frames.append(frame)
    assert [frame.type for frame in frames] == [first.type, second.type]
    assert not any(frame.type in {"final", "clarify", "error"} for frame in frames)
    case.writer.finalize()
    row = _row(case.conn)
    assert row["error_code"] == "internal"
    assert row["answer_status"] is None
    assert _json(row["claims"]) == [] and _json(row["gaps"]) == []


def test_the_row_usage_carries_the_pipeline_cache_hits():
    chunk = make_chunk()
    resolved = resolve_ask(
        _body(rung="V0", stage_cache=True, question_id="q-001", corpus_version="v1"),
        Privilege.eval,
        load_rungs(),
    )
    services = _services(
        generator=ScriptedGenerator(_v0_results(chunk)),
        index=RecordingIndex([[make_hit(chunk)]]),
        chunks=(chunk,),
    )
    services = replace(
        services, ports=replace(services.ports, stage_store=InMemoryStageStore())
    )
    env = PipelineEnv(
        config_hash="config-hash",
        git_commit="abc1234",
        today=date(2026, 11, 2),
        corpus_as_of=datetime(2026, 11, 1, tzinfo=timezone.utc),
        corpus_fingerprint="fp-v1",
    )
    writer = AskLogWriter(services.conn, resolved, env, SUB)
    run = run_pipeline(resolved, services.ports, env)
    frames = list(logged_frames(run, writer, env))
    writer.finalize()
    usage = _json(_row(services.conn)["usage"])
    final = frames[-1]
    assert final.type == "final"
    # The row must carry the pipeline's recorded hits, not an empty default:
    # the event and the result are built from the same StageCache.
    assert usage["cache_hits"] == final.usage.cache_hits
    assert usage["cache_hits"]  # stage_cache=True records every stage that ran


# ------------------------------------------------- story 3.9b: route wiring


def _app_with_factory(factory: Any) -> FastAPI:
    """An app whose ask services factory is called once per request."""
    app = create_app(_settings())
    app.state.verifier = JwtVerifier(ISSUER, "authenticated", StubKeys())
    app.dependency_overrides[get_ask_services] = lambda: factory
    app.dependency_overrides[get_ownership_conn_factory] = lambda: (
        lambda: _OwnershipConn(_CorpusConn())
    )
    return app


class _PerRequestFactory:
    """Builds fresh services and connections per ask, sharing the conversation locks."""

    def __init__(
        self,
        chunk: HydratedChunk,
        *,
        locks: _ConversationLocks,
        fail_insert: bool = False,
        blocking: tuple[threading.Event, threading.Event] | None = None,
    ) -> None:
        self._chunk = chunk
        self._locks = locks
        self._fail_insert = fail_insert
        self._blocking = blocking
        self.conns: list[_CorpusConn] = []
        self.generators: list[Any] = []

    def __call__(self) -> AskServices:
        conn = _CorpusConn(locks=self._locks, fail_insert=self._fail_insert)
        self.conns.append(conn)
        if self._blocking is not None and not self.generators:
            entered, release = self._blocking
            generator: Any = _BlockingScriptedGenerator(
                _v0_results(self._chunk), entered=entered, release=release
            )
        else:
            generator = ScriptedGenerator(_v0_results(self._chunk))
        self.generators.append(generator)
        return AskServices(
            ports=PipelinePorts(
                embedder=FakeEmbedder(8),
                search_index=RecordingIndex([[make_hit(self._chunk)]]),
                generator=generator,
                chunks=InMemoryChunkStore((self._chunk,)),
                counter=ConstantCounter(1),
                terms=InMemoryTermLookup(),
                reranker=FakeReranker(),
                checker=FakeChecker(),
            ),
            conn=conn,
        )


class _BlockingScriptedGenerator(ScriptedGenerator):
    """Parks the first pipeline call so another ask can race the conversation lock."""

    def __init__(
        self,
        results: list[object],
        *,
        entered: threading.Event,
        release: threading.Event,
    ) -> None:
        super().__init__(results)
        self._entered = entered
        self._release = release
        self._parked = False

    def generate_stream(self, request: Any) -> Any:
        if not self._parked:
            self._parked = True
            self._entered.set()
            assert self._release.wait(timeout=10), "the test never released the generator"
        return super().generate_stream(request)


def _stream_in_thread(
    client: TestClient,
    body: dict[str, Any],
    headers: dict[str, str],
    out: dict[str, Any],
) -> None:
    try:
        out["events"], _ = _read_stream(client, body, headers)
    except BaseException as exc:  # noqa: BLE001 - surfaced by the test thread
        out["error"] = exc


def _start_threaded_stream(
    client: TestClient, body: dict[str, Any], headers: dict[str, str]
) -> tuple[threading.Thread, dict[str, Any]]:
    out: dict[str, Any] = {}
    worker = threading.Thread(
        target=_stream_in_thread, args=(client, body, headers, out), daemon=True
    )
    worker.start()
    return worker, out


def test_a_supplied_conversation_id_is_locked_row_logged_and_echoed():
    chunk = make_chunk()
    conversation_id = uuid4()
    locks = _ConversationLocks()
    app, conn = _harness(
        generator=ScriptedGenerator(_v0_results(chunk)),
        index=RecordingIndex([[make_hit(chunk)]]),
        chunks=(chunk,),
        conn=_CorpusConn(locks=locks),
    )
    with TestClient(app) as client:
        events, _ = _read_stream(
            client,
            _body(rung="V0", conversation_id=str(conversation_id)),
            _eval_headers(),
        )
    assert events[0].conversation_id == conversation_id
    assert conn.lock_keys == [conversation_id]
    assert locks.held() == set()
    row = _row(conn)
    assert row["conversation_id"] == conversation_id
    assert row["request_id"] == events[0].request_id
    assert row["user_id"] == UUID(SUB)


def test_an_absent_conversation_id_is_generated_logged_and_echoed():
    chunk = make_chunk()
    locks = _ConversationLocks()
    app, conn = _harness(
        generator=ScriptedGenerator(_v0_results(chunk)),
        index=RecordingIndex([[make_hit(chunk)]]),
        chunks=(chunk,),
        conn=_CorpusConn(locks=locks),
    )
    with TestClient(app) as client:
        events, _ = _read_stream(client, _body(rung="V0"), _eval_headers())
    generated = events[0].conversation_id
    assert isinstance(generated, UUID)
    assert conn.lock_keys == [generated]
    assert _row(conn)["conversation_id"] == generated


def test_a_failed_log_insert_streams_internal_error_after_no_claim():
    chunk = make_chunk()
    app, conn = _harness(
        generator=ScriptedGenerator(_v0_results(chunk)),
        index=RecordingIndex([[make_hit(chunk)]]),
        chunks=(chunk,),
        conn=_CorpusConn(fail_insert=True),
    )
    with TestClient(app) as client:
        events, _ = _read_stream(client, _body(rung="V0"), _eval_headers())
    assert "claim" not in _types(events) and "gap" not in _types(events)
    error = events[-1]
    assert error.type == "error"
    assert error.code == "internal" and error.retryable is True
    assert conn.writes == []
    assert conn.closed is True


def test_a_busy_conversation_is_409_and_the_first_stream_completes():
    chunk = make_chunk()
    conversation_id = uuid4()
    locks = _ConversationLocks()
    entered, release = threading.Event(), threading.Event()
    factory = _PerRequestFactory(chunk, locks=locks, blocking=(entered, release))
    app = _app_with_factory(factory)
    body = _body(rung="V0", conversation_id=str(conversation_id))
    with TestClient(app) as client:
        worker, out = _start_threaded_stream(client, body, _eval_headers())
        assert entered.wait(timeout=10), "the first ask never reached the generator"
        busy = client.post("/v1/ask", json=body, headers=_eval_headers())
        release.set()
        worker.join(timeout=20)
    assert not worker.is_alive()
    assert "error" not in out, out.get("error")
    validate_stream(out["events"])
    assert out["events"][-1].type == "final"
    assert busy.status_code == 409
    assert busy.json()["code"] == "conversation_busy"
    assert busy.json()["message_vi"] == "Đang xử lý câu trả lời trước"
    assert busy.json()["retryable"] is False
    logged = [conn for conn in factory.conns if conn.writes]
    assert len(logged) == 1 and len(logged[0].writes) == 1
    assert logged[0].writes[0][_ROW["conversation_id"]] == conversation_id
    assert logged[0].writes[0][_ROW["error_code"]] is None
    assert all(conn.closed for conn in factory.conns)
    assert locks.held() == set()


def test_two_conversations_stream_concurrently():
    chunk = make_chunk()
    first_id, second_id = uuid4(), uuid4()
    locks = _ConversationLocks()
    entered, release = threading.Event(), threading.Event()
    factory = _PerRequestFactory(chunk, locks=locks, blocking=(entered, release))
    app = _app_with_factory(factory)
    with TestClient(app) as client:
        worker, out = _start_threaded_stream(
            client, _body(rung="V0", conversation_id=str(first_id)), _eval_headers()
        )
        assert entered.wait(timeout=10), "the first ask never reached the generator"
        # A different conversation is not blocked by the first one.
        second, _ = _read_stream(
            client, _body(rung="V0", conversation_id=str(second_id)), _eval_headers()
        )
        assert second[-1].type == "final"
        assert second[0].conversation_id == second_id
        release.set()
        worker.join(timeout=20)
    assert not worker.is_alive()
    assert "error" not in out, out.get("error")
    validate_stream(out["events"])
    assert out["events"][0].conversation_id == first_id
    assert out["events"][-1].type == "final"
    logged = {conn.writes[0][_ROW["conversation_id"]] for conn in factory.conns if conn.writes}
    assert logged == {first_id, second_id}
    assert locks.held() == set()


class _DisconnectingReceive:
    """ASGI receive that serves the body once, then reports a disconnect."""

    def __init__(self, body: bytes) -> None:
        self._body = body
        self._calls = 0

    async def __call__(self) -> dict[str, Any]:
        self._calls += 1
        if self._calls == 1:
            return {"type": "http.request", "body": self._body, "more_body": False}
        return {"type": "http.disconnect"}


class _BlockingSend:
    """ASGI send that records the start and blocks on the first body frame."""

    def __init__(self) -> None:
        self.frames: list[dict[str, Any]] = []
        self.cancelled = False

    async def __call__(self, message: dict[str, Any]) -> None:
        if message["type"] == "http.response.start":
            self.frames.append(message)
            return
        if not any(frame["type"] == "http.response.body" for frame in self.frames):
            self.frames.append(message)
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                self.cancelled = True
                raise
        self.frames.append(message)


def _scope(body: dict[str, Any]) -> dict[str, Any]:
    payload = json.dumps(body).encode("utf-8")
    return {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/v1/ask",
        "raw_path": b"/v1/ask",
        "query_string": b"",
        "root_path": "",
        "headers": [
            (b"host", b"testserver"),
            (b"content-type", b"application/json"),
            (b"content-length", str(len(payload)).encode("ascii")),
            (b"authorization", f"Bearer {USER_TOKEN}".encode("ascii")),
        ],
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
    }


def test_a_client_disconnect_writes_one_client_disconnected_row_and_no_final():
    chunk = make_chunk()
    app, conn = _harness(
        generator=ScriptedGenerator(_v0_results(chunk)),
        index=RecordingIndex([[make_hit(chunk)]]),
        chunks=(chunk,),
    )
    send = _BlockingSend()
    body = _body(rung="V0")
    asyncio.run(
        app(_scope(body), _DisconnectingReceive(json.dumps(body).encode("utf-8")), send)
    )
    assert conn.closed is True
    delivered = [
        json.loads(frame["body"].decode("utf-8").split("data: ", 1)[1])
        for frame in send.frames
        if frame["type"] == "http.response.body"
    ]
    assert not any(event["type"] == "final" for event in delivered)
    row = _row(conn)
    assert row["error_code"] == "client_disconnected"
    assert row["answer_status"] is None
    assert _json(row["claims"]) == [] and _json(row["gaps"]) == []
    assert row["user_id"] == UUID(SUB)


def test_a_stopped_run_logs_null_answer_status_and_stopped_after():
    chunk = make_chunk()
    app, conn = _harness(
        generator=ScriptedGenerator([SPLIT_ONE]),
        index=RecordingIndex([[make_hit(chunk)]]),
        chunks=(chunk,),
    )
    with TestClient(app) as client:
        events, _ = _read_stream(
            client, _body(rung="V0", stop_after="retrieve", debug=True), _eval_headers()
        )
    assert events[-1].stopped_after == "retrieve"
    row = _row(conn)
    assert row["answer_status"] is None
    assert row["stopped_after"] == "retrieve"
    assert _json(row["claims"]) == [] and _json(row["gaps"]) == []
    assert row["error_code"] is None
    assert row["degraded"] is False


def test_an_error_run_logs_its_error_code_and_no_terminal_fields():
    chunk = make_chunk()
    app, conn = _harness(
        generator=ScriptedGenerator([SPLIT_ONE, RuntimeError("provider down")]),
        index=RecordingIndex([[make_hit(chunk)]]),
        chunks=(chunk,),
    )
    with TestClient(app) as client:
        events, _ = _read_stream(
            client, _body(rung="V0", debug=True), _eval_headers()
        )
    assert events[-1].type == "error"
    assert events[-1].code == "generation_failed"
    row = _row(conn)
    assert row["error_code"] == "generation_failed"
    assert row["answer_status"] is None and row["stopped_after"] is None
    assert _json(row["claims"]) == [] and _json(row["gaps"]) == []
    assert row["degraded"] is False


def test_an_unprivileged_row_logs_only_the_sorted_ignored_field_names():
    app, conn, _, _ = _prod_case()
    with TestClient(app) as client:
        events, _ = _read_stream(
            client,
            _body(rung="V0", question_date="2020-01-01", debug=True),
            _auth(),
        )
    assert events[0].rung == "prod"
    row = _row(conn)
    assert row["rung"] == "prod"
    assert row["ignored_fields"] == ["debug", "question_date", "rung"]
    assert row["question_date"] == today_ict()
    assert row["question_date_source"] == "today"
    assert "2020-01-01" not in json.dumps(_json(row["parts"]), ensure_ascii=False)


# ------------------------------------------------ story 3.13a: history append


def _append_statements(conn: _CorpusConn, prefix: str) -> list[tuple[str, tuple]]:
    return [(sql, params) for sql, params in conn.appends if sql.startswith(prefix)]


def _stream_with(conn: _CorpusConn, **body: Any) -> list[Any]:
    chunk = make_chunk()
    app, _ = _harness(
        generator=ScriptedGenerator(_v0_results(chunk)),
        index=RecordingIndex([[make_hit(chunk)]]),
        chunks=(chunk,),
        conn=conn,
    )
    with TestClient(app) as client:
        events, _ = _read_stream(client, _body(rung="V0", **body), _eval_headers())
    return events


def test_a_first_turn_creates_the_conversation_and_both_messages_and_backfills_the_log():
    conn = _CorpusConn()
    events = _stream_with(conn)
    assert events[-1].type == "final"
    created = _append_statements(conn, "INSERT INTO public.conversations")
    assert len(created) == 1
    conversation_id, user_id, title = created[0][1][:3]
    assert conversation_id == events[0].conversation_id
    assert user_id == UUID(SUB) and title == VI_QUESTION
    messages = _append_statements(conn, "INSERT INTO public.messages")
    assert [params[3] for _, params in messages] == ["user", "assistant"]
    assistant = messages[1][1]
    assert assistant[5] == "fully" and assistant[6] is None
    backfill = _append_statements(conn, "UPDATE public.pipeline_log SET message_id")
    assert backfill[0][1] == (assistant[0], events[0].request_id)
    assert conn.transactions >= 2, "insert + append share one transaction"


def test_a_follow_up_bumps_the_conversation_instead_of_creating_it():
    conn = _CorpusConn()
    conversation_id = uuid4()
    _stream_with(conn, conversation_id=str(conversation_id))
    assert _append_statements(conn, "INSERT INTO public.conversations") == []
    bump = _append_statements(conn, "UPDATE public.conversations")
    assert bump[0][1][1:] == (conversation_id, UUID(SUB))
    assert len(_append_statements(conn, "INSERT INTO public.messages")) == 2


def test_a_conversation_the_caller_does_not_own_is_404_with_no_stream_and_no_log_row():
    conn = _CorpusConn(owned=False)
    chunk = make_chunk()
    app, _ = _harness(
        generator=ScriptedGenerator(_v0_results(chunk)),
        index=RecordingIndex([[make_hit(chunk)]]),
        chunks=(chunk,),
        conn=conn,
    )
    with TestClient(app) as client:
        response = client.post(
            "/v1/ask",
            json=_body(rung="V0", conversation_id=str(uuid4())),
            headers=_eval_headers(),
        )
    assert response.status_code == 404
    assert response.json() == {
        "code": "conversation_not_found",
        "message_vi": "Không tìm thấy cuộc trò chuyện.",
        "retryable": False,
    }
    assert conn.writes == [] and conn.appends == []


def test_a_foreign_conversation_is_404_even_when_the_pipeline_is_not_configured():
    """Authorization runs before the pipeline is built, so a 500 cannot mask it."""
    conn = _CorpusConn(owned=False)
    app, _ = _harness(conn=conn, install=False)  # real get_ask_services; no QDRANT_URL
    app.dependency_overrides[get_ownership_conn_factory] = lambda: (
        lambda: _OwnershipConn(conn)
    )
    with TestClient(app) as client:
        response = client.post(
            "/v1/ask",
            json=_body(rung="V0", conversation_id=str(uuid4())),
            headers=_eval_headers(),
        )
    assert response.status_code == 404
    assert response.json()["code"] == "conversation_not_found"
    assert conn.writes == [] and conn.appends == []


def test_a_conversation_deleted_mid_ask_still_streams_the_terminal_and_writes_no_messages():
    conn = _CorpusConn(vanished=True)
    events = _stream_with(conn, conversation_id=str(uuid4()))
    assert events[-1].type == "final"
    assert _append_statements(conn, "INSERT INTO public.messages") == []
    assert _append_statements(conn, "UPDATE public.pipeline_log SET message_id") == []
    anonymize = _append_statements(conn, "UPDATE public.pipeline_log SET question = NULL")
    assert anonymize == [(
        "UPDATE public.pipeline_log SET question = NULL, user_id = NULL WHERE request_id = %s",
        (events[0].request_id,),
    )]
    assert len(conn.writes) == 1 and conn.writes[0][_ROW["message_id"]] is None


def test_a_failed_append_streams_internal_error_like_a_failed_log_write():
    conn = _CorpusConn(fail_append=True)
    events = _stream_with(conn)
    assert "claim" not in _types(events)
    assert events[-1].type == "error" and events[-1].code == "internal"


def test_an_unfinished_ask_is_never_appended():
    case = _completed_case()
    stream = logged_frames(case.run, case.writer, case.env)
    next(stream)
    stream.close()
    case.writer.finalize()
    assert case.conn.appends == []


def test_v6_shadow_row_logs_shadow_verdicts_and_prod_row_logs_null():
    app, conn, chunk, _ = _prod_case()
    with TestClient(app) as client:
        events, _ = _read_stream(client, _body(rung="V6_shadow"), _eval_headers())
    assert events[0].rung == "V6_shadow"
    assert [e.verdict for e in events if e.type == "claim"] == ["unchecked"]
    assert _json(_row(conn)["shadow_verdicts"]) == [
        {"claim_id": "c1", "verdict": "grounded", "support_ids": [str(chunk.chunk_id)]}
    ]
    app, conn, _, _ = _prod_case()
    with TestClient(app) as client:
        _read_stream(client, _body(), _auth())
    assert _row(conn)["shadow_verdicts"] is None


def test_an_unprivileged_caller_asking_for_v6_shadow_gets_prod():
    app, _, _, _ = _prod_case()
    with TestClient(app) as client:
        events, _ = _read_stream(client, _body(rung="V6_shadow"), _auth())
    assert events[0].rung == "prod"
