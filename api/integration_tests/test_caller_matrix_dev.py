"""Story 1.7a against dev: the anonymous/user/editor/admin matrix through the real JWKS."""

from __future__ import annotations

import uuid

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from conftest import DevEnv, FixtureUser, jwt_payload, login_session, seed_fixture_users
from config.settings import load_settings
from rag.domains import DOMAIN_LABELS
from testing.probe import build_probe_app


@pytest.fixture(scope="module")
def client(dev_env: DevEnv) -> TestClient:
    settings = load_settings({"APP_ENV": "test", "SUPABASE_URL": dev_env.url})
    return TestClient(build_probe_app(settings))


@pytest.fixture(scope="module")
def documents_client(dev_env: DevEnv) -> TestClient:
    """The real app against dev: the admin routes need the service-role key and DB URL.

    ``SUPABASE_ACCESS_TOKEN`` is intentionally absent, so the storage-quota probe fails
    open instead of depending on a third-party endpoint in CI.
    """
    settings = load_settings(
        {
            "APP_ENV": "test",
            "SUPABASE_URL": dev_env.url,
            "SUPABASE_SERVICE_ROLE_KEY": dev_env.service_key,
            "DATABASE_URL": dev_env.database_url,
        }
    )
    return TestClient(create_app(settings))


def _call(client: TestClient, path: str, token: str | None = None, **headers: str) -> int:
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    return client.get(path, headers=headers).status_code


def test_anonymous_and_anon_key_are_unauthorized(client: TestClient, dev_env: DevEnv) -> None:
    for path in ("/probe/user", "/probe/admin"):
        assert _call(client, path) == 401
        assert _call(client, path, apikey=dev_env.anon_key) == 401
        assert _call(client, path, dev_env.anon_key) == 401


@pytest.mark.parametrize(
    "name,admin_status",
    [("a", 403), ("b", 403), ("editor", 200), ("admin", 200)],
)
def test_signed_in_matrix(
    client: TestClient,
    fixture_users: dict[str, FixtureUser],
    name: str,
    admin_status: int,
) -> None:
    user = fixture_users[name]
    assert jwt_payload(user.token)["app_metadata"]["user_role"] == user.role
    response = client.get("/probe/user", headers={"Authorization": f"Bearer {user.token}"})
    assert response.status_code == 200
    assert response.json() == {"user_id": user.id, "role": user.role}
    assert _call(client, "/probe/admin", user.token) == admin_status


def test_seed_is_idempotent(dev_env: DevEnv, fixture_users: dict[str, FixtureUser]) -> None:
    again = seed_fixture_users(dev_env)
    assert {k: v.id for k, v in again.items()} == {k: v.id for k, v in fixture_users.items()}
    emails = sorted(u.email for u in fixture_users.values())
    with psycopg.connect(dev_env.database_url, autocommit=True) as conn:
        rows = conn.execute(
            "SELECT lower(email), count(*) FROM auth.users WHERE lower(email) = ANY(%s) GROUP BY 1",
            (emails,),
        ).fetchall()
    assert sorted(rows) == [(email, 1) for email in emails]


def test_role_change_applies_at_refresh(
    client: TestClient, dev_env: DevEnv, test_user: dict[str, str]
) -> None:
    session = login_session(dev_env, test_user["email"], test_user["password"])
    old_token = session["access_token"]
    assert _call(client, "/probe/admin", old_token) == 403

    with psycopg.connect(dev_env.database_url, autocommit=True) as conn:
        conn.execute("UPDATE public.profiles SET role = 'editor' WHERE id = %s", (test_user["id"],))

    response = httpx.post(
        f"{dev_env.url}/auth/v1/token",
        params={"grant_type": "refresh_token"},
        headers={"apikey": dev_env.anon_key},
        json={"refresh_token": session["refresh_token"]},
        timeout=30,
    )
    assert response.status_code == 200, response.text
    new_token = response.json()["access_token"]
    assert jwt_payload(new_token)["app_metadata"]["user_role"] == "editor"
    assert _call(client, "/probe/admin", new_token) == 200
    assert _call(client, "/probe/admin", old_token) == 403


UPLOAD_BODY = {"file_name": "it-matrix.pdf", "file_size": 1024, "content_hash": "0" * 64}
UNUSED_LAW_ID = {"law_id": "it/none/2020"}


def _headers(token: str | None) -> dict[str, str]:
    return {} if token is None else {"Authorization": f"Bearer {token}"}


def test_documents_admin_matrix(
    documents_client: TestClient,
    dev_env: DevEnv,
    fixture_users: dict[str, FixtureUser],
) -> None:
    """upload-url + check through the real JWKS; POST stays offline-only (it mutates dev)."""
    upload_url = "/v1/documents/upload-url"
    check = "/v1/documents/check"
    user = fixture_users["a"].token

    assert documents_client.post(upload_url, json=UPLOAD_BODY).status_code == 401
    assert documents_client.post(
        upload_url, json=UPLOAD_BODY, headers=_headers(user)
    ).status_code == 403
    assert documents_client.get(check, params=UNUSED_LAW_ID).status_code == 401
    assert documents_client.get(
        check, params=UNUSED_LAW_ID, headers=_headers(user)
    ).status_code == 403

    created: list[str] = []
    try:
        for name in ("editor", "admin"):
            token = fixture_users[name].token
            issued = documents_client.post(
                upload_url, json=UPLOAD_BODY, headers=_headers(token)
            )
            assert issued.status_code == 200, issued.text
            assert set(issued.json()) == {"doc_id", "upload_url", "expires_at"}
            assert f"documents/{issued.json()['doc_id']}.pdf" in issued.json()["upload_url"]
            created.append(issued.json()["doc_id"])

            checked = documents_client.get(check, params=UNUSED_LAW_ID, headers=_headers(token))
            assert checked.status_code == 200, checked.text
            assert checked.json() == {"existing": None}
    finally:
        if created:
            with psycopg.connect(dev_env.database_url, autocommit=True) as conn:
                conn.execute(
                    "DELETE FROM public.upload_urls WHERE doc_id::text = ANY(%s)", (created,)
                )


def test_documents_read_delete_and_domains_matrix(
    documents_client: TestClient,
    fixture_users: dict[str, FixtureUser],
) -> None:
    """Story 2.6b through the real JWKS: guards, 404 envelopes, and the public domains."""
    unknown = uuid.uuid4()
    list_path = "/v1/documents"
    detail_path = f"/v1/documents/{unknown}"
    job_path = f"/v1/jobs/{unknown}"
    user = fixture_users["a"].token

    for path in (list_path, detail_path, job_path):
        assert documents_client.get(path).status_code == 401
        assert documents_client.get(path, headers=_headers(user)).status_code == 403
    assert documents_client.delete(detail_path).status_code == 401
    assert documents_client.delete(detail_path, headers=_headers(user)).status_code == 403

    not_found_document = {
        "code": "document_not_found",
        "message_vi": "Không tìm thấy văn bản.",
        "retryable": False,
    }
    for name in ("editor", "admin"):
        token = fixture_users[name].token
        listed = documents_client.get(list_path, headers=_headers(token))
        assert listed.status_code == 200, listed.text
        assert set(listed.json()) == {"documents"}

        detail = documents_client.get(detail_path, headers=_headers(token))
        assert detail.status_code == 404, detail.text
        assert detail.json() == not_found_document

        job = documents_client.get(job_path, headers=_headers(token))
        assert job.status_code == 404, job.text
        assert job.json() == {
            "code": "job_not_found",
            "message_vi": "Không tìm thấy tác vụ xử lý.",
            "retryable": False,
        }

        deleted = documents_client.delete(detail_path, headers=_headers(token))
        assert deleted.status_code == 404, deleted.text
        assert deleted.json() == not_found_document

    domains_response = documents_client.get("/v1/domains")
    assert domains_response.status_code == 200, domains_response.text
    body = domains_response.json()
    assert body["domains"] == [
        {"value": value, "label": label} for value, label in DOMAIN_LABELS
    ]
    assert body["corpus_as_of"] is None or len(body["corpus_as_of"]) == 10
