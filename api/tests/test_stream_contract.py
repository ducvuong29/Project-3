"""Schema-level checks for the ``/v1/ask`` contract (request, events, export)."""

from __future__ import annotations

import importlib.util
import json
import unicodedata
from datetime import date, datetime
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import create_app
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


def test_served_app_does_not_mount_v1_ask():
    app = create_app()
    assert "/v1/ask" not in app.openapi()["paths"]
    assert TestClient(app).post("/v1/ask", json={"question": "x"}).status_code == 404


def test_export_is_deterministic_and_matches_the_committed_file():
    first = export_openapi.render(export_openapi.build_openapi())
    second = export_openapi.render(export_openapi.build_openapi())
    assert first == second
    assert first.endswith("}\n") and "\r" not in first
    assert json.loads(first) == json.loads((ROOT / "api" / "openapi.json").read_text(encoding="utf-8"))
    assert (ROOT / "api" / "openapi.json").read_bytes() == first.encode("utf-8")
