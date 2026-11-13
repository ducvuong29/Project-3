"""Story 3.13a against dev: A/B isolation through the API and through PostgREST (RLS)."""

from __future__ import annotations

import sys
import uuid
from pathlib import Path
from collections.abc import Iterator
from datetime import datetime, timezone

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from conftest import DevEnv, FixtureUser
from config.settings import load_settings

QUESTION = "Thời hiệu khởi kiện là bao lâu?"


@pytest.fixture(scope="module")
def client(dev_env: DevEnv) -> TestClient:
    settings = load_settings(
        {"APP_ENV": "test", "SUPABASE_URL": dev_env.url, "DATABASE_URL": dev_env.database_url}
    )
    return TestClient(create_app(settings))


@pytest.fixture()
def conn(dev_env: DevEnv) -> Iterator[psycopg.Connection]:
    with psycopg.connect(dev_env.database_url, autocommit=True) as c:
        yield c


@pytest.fixture()
def history(
    conn: psycopg.Connection, fixture_users: dict[str, FixtureUser]
) -> Iterator[dict[str, uuid.UUID]]:
    """One conversation (two messages, one log row) for A and for B; removed afterwards."""
    ids: dict[str, uuid.UUID] = {}
    requests: list[uuid.UUID] = []
    for name in ("a", "b"):
        user_id = fixture_users[name].id
        conversation_id = uuid.uuid4()
        request_id = uuid.uuid4()
        ids[name], ids[f"{name}_request"] = conversation_id, request_id
        requests.append(request_id)
        conn.execute(
            "INSERT INTO public.conversations (conversation_id, user_id, title) VALUES (%s, %s, %s)",
            (conversation_id, user_id, f"{name}: {QUESTION}"),
        )
        for index, role in enumerate(("user", "assistant")):
            conn.execute(
                "INSERT INTO public.messages (message_id, conversation_id, user_id, role, content, "
                "created_at) VALUES (%s, %s, %s, %s, %s, now() + %s * interval '1 second')",
                (uuid.uuid4(), conversation_id, user_id, role, f"{name}-{role}", index),
            )
        conn.execute(
            "INSERT INTO public.pipeline_log (request_id, user_id, conversation_id, question, rung, "
            "config_hash, git_commit, corpus_version, corpus_as_of, question_date, "
            "question_date_source, degraded, observe_only, split_fallback, schema_version) "
            "VALUES (%s, %s, %s, %s, 'prod', 'h', 'g', 'live', %s, '2025-06-01', 'today', "
            "false, false, false, 4)",
            (request_id, user_id, conversation_id, QUESTION, datetime.now(timezone.utc)),
        )
    try:
        yield ids
    finally:
        conn.execute(
            "DELETE FROM public.conversations WHERE conversation_id = ANY(%s)",
            ([ids["a"], ids["b"]],),
        )
        conn.execute("DELETE FROM public.pipeline_log WHERE request_id = ANY(%s)", (requests,))


def _auth(user: FixtureUser) -> dict[str, str]:
    return {"Authorization": f"Bearer {user.token}"}


def test_user_lists_and_reads_only_their_own_conversations(
    client: TestClient, fixture_users: dict[str, FixtureUser], history: dict[str, uuid.UUID]
) -> None:
    listed = client.get("/v1/conversations", headers=_auth(fixture_users["b"])).json()["items"]
    assert str(history["b"]) in {item["conversation_id"] for item in listed}
    assert str(history["a"]) not in {item["conversation_id"] for item in listed}
    own = client.get(f"/v1/conversations/{history['b']}/messages", headers=_auth(fixture_users["b"]))
    assert [m["role"] for m in own.json()["items"]] == ["user", "assistant"]


@pytest.mark.parametrize("path", ["", "/messages"])
def test_b_cannot_read_a_conversation_and_gets_the_same_404_as_a_missing_one(
    client: TestClient, fixture_users: dict[str, FixtureUser], history: dict[str, uuid.UUID], path: str
) -> None:
    foreign = client.get(f"/v1/conversations/{history['a']}{path}", headers=_auth(fixture_users["b"]))
    missing = client.get(f"/v1/conversations/{uuid.uuid4()}{path}", headers=_auth(fixture_users["b"]))
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json() == missing.json()
    assert foreign.json()["code"] == "conversation_not_found"


def test_b_cannot_delete_or_ask_into_a_conversation_and_a_keeps_their_data(
    client: TestClient,
    conn: psycopg.Connection,
    fixture_users: dict[str, FixtureUser],
    history: dict[str, uuid.UUID],
) -> None:
    deleted = client.delete(f"/v1/conversations/{history['a']}", headers=_auth(fixture_users["b"]))
    assert deleted.status_code == 404
    asked = client.post(
        "/v1/ask",
        json={"question": QUESTION, "conversation_id": str(history["a"])},
        headers=_auth(fixture_users["b"]),
    )
    assert asked.status_code == 404 and asked.json()["code"] == "conversation_not_found"
    survivors = conn.execute(
        "SELECT (SELECT count(*) FROM public.conversations WHERE conversation_id = %s), "
        "(SELECT count(*) FROM public.messages WHERE conversation_id = %s)",
        (history["a"], history["a"]),
    ).fetchone()
    assert survivors == (1, 2)


def test_delete_all_removes_only_the_callers_history_and_anonymizes_their_log_rows(
    client: TestClient,
    conn: psycopg.Connection,
    fixture_users: dict[str, FixtureUser],
    history: dict[str, uuid.UUID],
) -> None:
    assert client.delete("/v1/conversations", headers=_auth(fixture_users["a"])).status_code == 204
    assert conn.execute(
        "SELECT count(*) FROM public.conversations WHERE conversation_id = %s", (history["a"],)
    ).fetchone() == (0,)
    assert conn.execute(
        "SELECT count(*) FROM public.messages WHERE conversation_id = %s", (history["a"],)
    ).fetchone() == (0,)
    assert conn.execute(
        "SELECT question, user_id FROM public.pipeline_log WHERE request_id = %s",
        (history["a_request"],),
    ).fetchone() == (None, None)
    # B is untouched.
    assert conn.execute(
        "SELECT count(*) FROM public.messages WHERE conversation_id = %s", (history["b"],)
    ).fetchone() == (2,)
    assert conn.execute(
        "SELECT question FROM public.pipeline_log WHERE request_id = %s", (history["b_request"],)
    ).fetchone() == (QUESTION,)


def test_delete_one_removes_it_and_anonymizes_its_log_row(
    client: TestClient,
    conn: psycopg.Connection,
    fixture_users: dict[str, FixtureUser],
    history: dict[str, uuid.UUID],
) -> None:
    response = client.delete(f"/v1/conversations/{history['b']}", headers=_auth(fixture_users["b"]))
    assert response.status_code == 204
    assert conn.execute(
        "SELECT question, user_id FROM public.pipeline_log WHERE request_id = %s",
        (history["b_request"],),
    ).fetchone() == (None, None)
    assert conn.execute(
        "SELECT count(*) FROM public.conversations WHERE conversation_id = %s", (history["a"],)
    ).fetchone() == (1,)


def test_postgrest_rls_shows_a_user_only_their_own_rows_and_hides_all_from_anon(
    dev_env: DevEnv, fixture_users: dict[str, FixtureUser], history: dict[str, uuid.UUID]
) -> None:
    url = f"{dev_env.url}/rest/v1/conversations"
    as_b = httpx.get(
        url, headers={"apikey": dev_env.anon_key, **_auth(fixture_users["b"])}, timeout=30
    )
    assert as_b.status_code == 200
    seen = {row["conversation_id"] for row in as_b.json()}
    assert str(history["b"]) in seen and str(history["a"]) not in seen
    anon = httpx.get(
        url,
        headers={"apikey": dev_env.anon_key, "Authorization": f"Bearer {dev_env.anon_key}"},
        timeout=30,
    )
    assert anon.status_code in (401, 403)


def test_store_functions_run_against_real_postgres(
    conn: psycopg.Connection, fixture_users: dict[str, FixtureUser]
) -> None:
    from datetime import timedelta
    from uuid import UUID

    from app import conversations as store
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
    from test_conversations import FINAL, _citation, _claim

    user_id = UUID(fixture_users["a"].id)
    conversation_id = uuid.uuid4()
    requests = [uuid.uuid4(), uuid.uuid4()]
    now = datetime.now(timezone.utc)
    turn = store.build_assistant_turn(FINAL, [_claim("c1", "Ý.", [_citation()])], [])
    try:
        for request_id in requests:
            conn.execute(
                "INSERT INTO public.pipeline_log (request_id, user_id, conversation_id, question, "
                "rung, config_hash, git_commit, corpus_version, corpus_as_of, question_date, "
                "question_date_source, degraded, observe_only, split_fallback, schema_version) "
                "VALUES (%s, %s, %s, %s, 'prod', 'h', 'g', 'live', %s, '2025-06-01', 'today', "
                "false, false, false, 4)",
                (request_id, user_id, conversation_id, QUESTION, now),
            )
        for index, request_id in enumerate(requests):
            assert store.append_turn(
                conn, user_id=user_id, conversation_id=conversation_id, is_new=index == 0,
                title=QUESTION, request_id=request_id, question=f"{QUESTION} {index}",
                assistant=turn, now=now + timedelta(minutes=index),
            )
        summary = store.get_conversation(conn, user_id, conversation_id)
        assert summary is not None and summary.title == QUESTION
        assert summary.updated_at > summary.created_at and summary.last_answer_status == "fully"
        assert conn.execute(
            "SELECT count(*) FROM public.messages WHERE conversation_id = %s", (conversation_id,)
        ).fetchone() == (4,)
        for request_id in requests:
            assert conn.execute(
                "SELECT message_id IS NOT NULL FROM public.pipeline_log WHERE request_id = %s",
                (request_id,),
            ).fetchone() == (True,)

        # Two messages share one created_at: the (created_at, message_id) cursor must not
        # skip or repeat either of them.
        tied = conn.execute(
            "SELECT message_id FROM public.messages WHERE conversation_id = %s "
            "ORDER BY created_at, message_id LIMIT 2",
            (conversation_id,),
        ).fetchall()
        conn.execute(
            "UPDATE public.messages SET created_at = (SELECT created_at FROM public.messages "
            "WHERE message_id = %s) WHERE message_id = %s",
            (tied[0][0], tied[1][0]),
        )
        expected = conn.execute(
            "SELECT message_id FROM public.messages WHERE conversation_id = %s "
            "ORDER BY created_at, message_id",
            (conversation_id,),
        ).fetchall()
        seen, after = [], None
        for _ in range(10):
            page = store.list_messages(conn, user_id, conversation_id, after=after, limit=1)
            assert page is not None
            seen += [item.message_id for item in page.items]
            if not page.has_more:
                break
            after = store.decode_cursor(page.next_cursor)
        assert seen == [row[0] for row in expected]

        assert store.delete_conversation(conn, user_id, conversation_id) is True
        for request_id in requests:
            assert conn.execute(
                "SELECT question, user_id, request_id FROM public.pipeline_log "
                "WHERE request_id = %s",
                (request_id,),
            ).fetchone() == (None, None, request_id)
        assert conn.execute(
            "SELECT count(*) FROM public.messages WHERE conversation_id = %s", (conversation_id,)
        ).fetchone() == (0,)
    finally:
        conn.execute("DELETE FROM public.conversations WHERE conversation_id = %s", (conversation_id,))
        conn.execute("DELETE FROM public.pipeline_log WHERE request_id = ANY(%s)", (requests,))
