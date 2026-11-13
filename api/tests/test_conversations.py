"""Story 3.13a: conversation store (cursor codec, assistant row, SQL) and routes."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app import conversations as store
from app.deps.conversations import get_conversations_conn
from app.main import create_app
from config.settings import load_settings
from rag.messages_vi import FR15_REMINDERS
from test_auth_guards import ISSUER, SUB, SUPABASE_URL, StubKeys, with_role
from app.deps.auth import JwtVerifier

USER = UUID(SUB)
NOW = datetime(2026, 11, 13, 5, 0, tzinfo=timezone.utc)
CHUNK = "33333333-3333-3333-3333-333333333333"


class _Conn:
    """Records statements; returns scripted rows by statement prefix."""

    def __init__(self, rows: dict[str, list[tuple]] | None = None) -> None:
        self.rows = rows or {}
        self.executed: list[tuple[str, tuple]] = []
        self.transactions = 0

    def execute(self, sql: str, params: tuple = ()) -> Any:
        statement = " ".join(sql.split())
        self.executed.append((statement, params))
        rows = next((r for p, r in self.rows.items() if statement.startswith(p)), [])
        return SimpleNamespace(
            fetchone=lambda: rows[0] if rows else None, fetchall=lambda: list(rows)
        )

    @contextmanager
    def transaction(self) -> Iterator[None]:
        self.transactions += 1
        yield

    def sql(self) -> list[str]:
        return [statement for statement, _ in self.executed]


def _citation(clause: str | None = "2", chunk: str = CHUNK) -> dict[str, Any]:
    return {
        "chunk_id": chunk, "doc_id": str(uuid4()), "law_id": "52/2014/QH13",
        "article_id": "81", "clause": clause, "doc_number": "52/2014/QH13",
        "effective_date": "2015-01-01", "expiry_date": None, "display": "Điều 81 k2",
        "display_accessible": None, "version_note": None, "source": "checker",
    }


def _claim(claim_id: str, text: str, citations: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "type": "claim", "schema_version": 4, "request_id": str(uuid4()), "seq": 5,
        "claim_id": claim_id, "part_id": "p1", "text": text, "verdict": "grounded",
        "kind": "answer", "citations": citations,
    }


FINAL = {
    "type": "final", "answer_status": "fully",
    "trust_summary": {"emoji": "✅", "label": "Đủ căn cứ", "text": "Mọi ý dưới đây đều có."},
    "suggestions": [], "message_vi": None,
    "status_counts": {
        "articles_checked": 1, "claims_checked": 2, "segments_retrieved": 3, "docs_retrieved": 1
    },
    "interpretation": None, "corpus_as_of": "2026-11-01T18:00:00Z",
}


# ------------------------------------------------------------------ cursor codec


def test_cursor_round_trips_and_is_url_safe():
    message_id = uuid4()
    cursor = store.encode_cursor(NOW, message_id)
    assert "=" not in cursor and "+" not in cursor and "/" not in cursor
    assert store.decode_cursor(cursor) == (NOW, message_id)


@pytest.mark.parametrize(
    "cursor",
    ["garbage", "", "!!!!", "e30", "bm90LWpzb24", "eyJjcmVhdGVkX2F0IjogIjIwMjYtMTEtMTNUMDA6MDA6MDArMDA6MDAiLCAibWVzc2FnZV9pZCI6IDEyM30", "eyJjcmVhdGVkX2F0IjoiMjAyNi0xMS0xMyIsIm1lc3NhZ2VfaWQiOiJ4In0"],
)
def test_a_malformed_cursor_is_rejected(cursor: str):
    with pytest.raises(store.InvalidCursor):
        store.decode_cursor(cursor)


def test_a_cursor_without_a_zone_is_rejected():
    naive = store.encode_cursor(datetime(2026, 11, 13), uuid4())
    with pytest.raises(store.InvalidCursor):
        store.decode_cursor(naive)


# ------------------------------------------------------------ assistant row builder


def test_a_final_stores_status_citations_corpus_date_and_payload():
    shared = _citation("2")
    claims = [
        _claim("c1", "Ý một.", [shared, _citation("3")]),
        _claim("c2", "Ý hai.", [shared, _citation(None, chunk=str(uuid4()))]),
    ]
    gaps = [{"type": "gap", "part_id": "p2", "kind": "part_not_found", "text": "Chưa tìm thấy."}]
    turn = store.build_assistant_turn(FINAL, claims, gaps)
    assert turn.content == "Ý một.\nÝ hai."
    assert turn.answer_status == "fully" and turn.error_code is None
    assert [c["clause"] for c in turn.citations] == ["2", "3", None]  # union, order kept
    assert turn.corpus_as_of == date(2026, 11, 2)  # 18:00Z is already 02 Nov in ICT
    payload = turn.answer_payload
    assert payload["payload_version"] == 1
    assert [c["claim_id"] for c in payload["claims"]] == ["c1", "c2"]
    assert set(payload["claims"][0]) == {
        "claim_id", "part_id", "text", "verdict", "kind", "citations"
    }
    assert payload["gaps"] == [{"part_id": "p2", "kind": "part_not_found", "text": "Chưa tìm thấy."}]
    assert payload["reminders"] == list(FR15_REMINDERS) and len(payload["reminders"]) == 3
    assert payload["trust_summary"]["label"] == "Đủ căn cứ"


def test_a_refused_final_without_claims_shows_the_trust_text():
    final = {**FINAL, "answer_status": "refused", "trust_summary": {
        "emoji": "❌", "label": "Không đủ căn cứ",
        "text": "Không tìm thấy quy định trong các văn bản đã tra cứu"}}
    turn = store.build_assistant_turn(final, [], [])
    assert turn.content == "Không tìm thấy quy định trong các văn bản đã tra cứu"
    assert turn.answer_status == "refused" and turn.citations == []


def test_error_clarify_and_non_vietnamese_finals_store_the_shown_text_with_null_status():
    error = {"type": "error", "code": "grounding_unavailable",
             "message_vi": "Chưa trả lời được, thử lại", "retryable": True}
    turn = store.build_assistant_turn(error, [], [])
    assert (turn.content, turn.answer_status, turn.error_code) == (
        "Chưa trả lời được, thử lại", None, "grounding_unavailable")
    assert turn.answer_payload is None and turn.corpus_as_of is None

    clarify = store.build_assistant_turn({"type": "clarify", "question_vi": "Ý bạn là gì?"}, [], [])
    assert (clarify.content, clarify.answer_status) == ("Ý bạn là gì?", None)

    foreign = {**FINAL, "answer_status": None,
               "message_vi": "Hệ thống hiện chỉ trả lời câu hỏi bằng tiếng Việt."}
    turn = store.build_assistant_turn(foreign, [], [])
    assert turn.content == "Hệ thống hiện chỉ trả lời câu hỏi bằng tiếng Việt."
    assert turn.answer_status is None and turn.answer_payload is None


# ------------------------------------------------------------------------- writes


def _turn() -> store.AssistantTurn:
    return store.build_assistant_turn(FINAL, [_claim("c1", "Ý.", [_citation()])], [])


def _append(conn: _Conn, *, is_new: bool) -> bool:
    return store.append_turn(
        conn, user_id=USER, conversation_id=uuid4(), is_new=is_new, title="Câu hỏi đầy đủ",
        request_id=uuid4(), question="Câu hỏi đầy đủ", assistant=_turn(), now=NOW,
    )


def test_append_creates_a_new_conversation_then_both_messages_in_order_then_backfills():
    conn = _Conn({"INSERT INTO public.conversations": [(1,)]})
    assert _append(conn, is_new=True) is True
    assert conn.transactions == 1
    assert conn.sql()[0].startswith("INSERT INTO public.conversations")
    messages = [params for sql, params in conn.executed if sql.startswith("INSERT INTO public.messages")]
    assert [m[3] for m in messages] == ["user", "assistant"]
    assert messages[0][10] < messages[1][10], "the user turn sorts before the answer"
    assert conn.sql()[-1].startswith("UPDATE public.pipeline_log SET message_id")
    assert conn.executed[-1][1][0] == messages[1][0]


def test_append_to_an_existing_conversation_bumps_updated_at_scoped_by_user():
    conn = _Conn({"UPDATE public.conversations": [(1,)]})
    assert _append(conn, is_new=False) is True
    sql, params = conn.executed[0]
    assert sql.startswith("UPDATE public.conversations SET updated_at")
    assert "user_id = %s" in sql and params[2] == USER


@pytest.mark.parametrize("is_new", [True, False])
def test_append_skips_everything_when_the_conversation_is_gone(is_new: bool):
    conn = _Conn()
    assert _append(conn, is_new=is_new) is False
    assert len(conn.executed) == 1


def test_delete_one_removes_the_conversation_then_anonymizes_only_its_log_rows():
    conversation_id = uuid4()
    conn = _Conn({"DELETE FROM public.conversations": [(conversation_id,)]})
    assert store.delete_conversation(conn, USER, conversation_id) is True
    delete, anonymize = conn.executed
    assert "user_id = %s" in delete[0] and delete[1] == (conversation_id, USER)
    assert anonymize[0] == (
        "UPDATE public.pipeline_log SET question = NULL, user_id = NULL "
        "WHERE conversation_id = %s AND user_id = %s"
    )
    assert "request_id" not in anonymize[0]
    assert anonymize[1] == (conversation_id, USER)


def test_delete_one_that_is_not_the_callers_changes_nothing():
    conn = _Conn()
    assert store.delete_conversation(conn, USER, uuid4()) is False
    assert len(conn.executed) == 1


def test_delete_all_is_scoped_to_the_caller():
    conn = _Conn()
    store.delete_all_conversations(conn, USER)
    assert [params for _, params in conn.executed] == [(USER,), (USER,)]
    assert conn.sql()[0] == "DELETE FROM public.conversations WHERE user_id = %s"
    assert conn.sql()[1].startswith("UPDATE public.pipeline_log SET question = NULL")
    assert conn.transactions == 1


def test_no_pipeline_module_reads_the_messages_table():
    """Stored replies are display-only (FR-19): only the history store touches the tables."""
    api = Path(__file__).resolve().parents[1]
    offenders = [
        str(path.relative_to(api))
        for folder in ("rag", "adapters")
        for path in (api / folder).rglob("*.py")
        if "public.messages" in path.read_text(encoding="utf-8")
        or "public.conversations" in path.read_text(encoding="utf-8")
    ]
    assert offenders == []


# ------------------------------------------------------------------------- routes


def _app(conn: _Conn) -> TestClient:
    app = create_app(load_settings({"APP_ENV": "test", "SUPABASE_URL": SUPABASE_URL}))
    app.state.verifier = JwtVerifier(ISSUER, "authenticated", StubKeys())
    app.dependency_overrides[get_conversations_conn] = lambda: conn
    return TestClient(app)


def _auth() -> dict[str, str]:
    return {"Authorization": f"Bearer {with_role('user')}"}


def _message_row(index: int, created_at: datetime) -> tuple:
    return (uuid4(), "assistant", f"m{index}", None, None, [], None, None, created_at)


def test_routes_require_a_signed_in_caller():
    client = _app(_Conn())
    assert client.get("/v1/conversations").status_code == 401
    assert client.delete("/v1/conversations").status_code == 401


def test_list_returns_summaries_with_the_last_answer_status():
    conversation_id = uuid4()
    conn = _Conn({"SELECT c.conversation_id": [(conversation_id, "Tiêu đề", NOW, NOW, "partial")]})
    body = _app(conn).get("/v1/conversations", headers=_auth()).json()
    assert body["items"][0]["conversation_id"] == str(conversation_id)
    assert body["items"][0]["last_answer_status"] == "partial"
    assert conn.executed[0][1] == (USER,)


def test_get_and_messages_of_a_missing_or_foreign_conversation_are_404():
    client = _app(_Conn())
    for path in ("", "/messages"):
        response = client.get(f"/v1/conversations/{uuid4()}{path}", headers=_auth())
        assert response.status_code == 404
        assert response.json()["code"] == "conversation_not_found"
        assert response.json()["message_vi"] == "Không tìm thấy cuộc trò chuyện."


def test_messages_page_is_oldest_first_with_an_opaque_cursor_and_has_more():
    rows = [_message_row(i, NOW + timedelta(seconds=i)) for i in range(3)]
    conn = _Conn({"SELECT 1 FROM public.conversations": [(1,)], "SELECT message_id": rows})
    client = _app(conn)
    conversation_id = uuid4()
    first = client.get(
        f"/v1/conversations/{conversation_id}/messages", params={"limit": 2}, headers=_auth()
    ).json()
    assert [m["content"] for m in first["items"]] == ["m0", "m1"]
    assert first["has_more"] is True
    assert store.decode_cursor(first["next_cursor"]) == (rows[1][8], rows[1][0])
    assert conn.executed[-1][1][-1] == 3, "one extra row is fetched to detect has_more"

    client.get(
        f"/v1/conversations/{conversation_id}/messages",
        params={"cursor": first["next_cursor"], "limit": 2},
        headers=_auth(),
    )
    sql, params = conn.executed[-1]
    assert "(created_at, message_id) > (%s, %s)" in sql
    assert params[2:4] == (rows[1][8], rows[1][0])


def test_the_last_page_has_no_cursor():
    conn = _Conn({"SELECT 1 FROM public.conversations": [(1,)],
                  "SELECT message_id": [_message_row(0, NOW)]})
    page = _app(conn).get(f"/v1/conversations/{uuid4()}/messages", headers=_auth()).json()
    assert page["has_more"] is False and page["next_cursor"] is None


@pytest.mark.parametrize("params", [{"cursor": "garbage"}, {"limit": 0}, {"limit": 101}])
def test_bad_cursor_or_limit_is_a_validation_422(params: dict[str, Any]):
    conn = _Conn({"SELECT 1 FROM public.conversations": [(1,)]})
    response = _app(conn).get(
        f"/v1/conversations/{uuid4()}/messages", params=params, headers=_auth()
    )
    assert response.status_code == 422
    assert conn.executed == []


def test_delete_one_is_204_and_a_missing_one_is_404():
    conversation_id = uuid4()
    deleted = _Conn({"DELETE FROM public.conversations": [(conversation_id,)]})
    assert _app(deleted).delete(f"/v1/conversations/{conversation_id}", headers=_auth()).status_code == 204
    missing = _app(_Conn()).delete(f"/v1/conversations/{conversation_id}", headers=_auth())
    assert missing.status_code == 404


def test_delete_all_is_204():
    conn = _Conn()
    response = _app(conn).delete("/v1/conversations", headers=_auth())
    assert response.status_code == 204 and response.content == b""
    assert all(params == (USER,) for _, params in conn.executed)
