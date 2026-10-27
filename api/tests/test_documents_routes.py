"""The three documents admin routes: caller matrix, envelopes, and response shapes."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from adapters.object_store.fake import FakeObjectStore
from adapters.storage_quota.fake import FakeStorageQuota
from app.deps.auth import JwtVerifier
from app.deps.services import Services, get_services
from app.main import create_app
from config.settings import load_settings
from rag import upload
from rag.contracts import ApiErrorCode
from test_auth_guards import (
    FORBIDDEN,
    ISSUER,
    SUPABASE_URL,
    UNAUTHORIZED,
    StubKeys,
    mint,
    with_role,
)
from test_upload import DATA, DOC_ID, HASH, JOB_ID, NOW, PATH, SIZE, FakeConn, make_row

UPLOAD_URL = "/v1/documents/upload-url"
CREATE = "/v1/documents"
CHECK = "/v1/documents/check"
CALLS = [
    ("post", UPLOAD_URL, {"file_name": "luat.pdf", "file_size": SIZE, "content_hash": HASH}),
    ("post", CREATE, {}),
    ("get", CHECK, None),
]


def make_client(
    *,
    conn: FakeConn | None = None,
    data: bytes | None = DATA,
    quota: Any = None,
) -> tuple[TestClient, FakeConn]:
    conn = conn if conn is not None else FakeConn()
    deps = upload.UploadDeps(
        conn=conn,
        store=FakeObjectStore(contents={PATH: data} if data is not None else {}),
        quota=quota or FakeStorageQuota(),
        clock=lambda: NOW,
    )
    settings = load_settings({"APP_ENV": "test", "SUPABASE_URL": SUPABASE_URL})
    app = create_app(settings)
    app.state.verifier = JwtVerifier(ISSUER, "authenticated", StubKeys())
    app.dependency_overrides[get_services] = lambda: Services(deps=deps)
    return TestClient(app), conn


def call(client: TestClient, method: str, path: str, body: Any, token: str | None) -> Any:
    headers = {} if token is None else {"Authorization": f"Bearer {token}"}
    if method == "get":
        return client.get(path, params={"law_id": "45/2019/QH14"}, headers=headers)
    return client.post(path, json=body or {}, headers=headers)


def post_json(**over: Any) -> dict[str, Any]:
    return {
        "doc_id": str(DOC_ID),
        "law_id": "45/2019/QH14",
        "title_vi": "Bộ luật Lao động",
        "domain": "lao_dong",
        "doc_type": "luat",
        "issued_date": "2019-11-20",
        "effective_date": "2021-01-01",
        **over,
    }


@pytest.mark.parametrize("method,path,body", CALLS)
def test_anonymous_is_401_with_the_pinned_envelope(method, path, body):
    client, _ = make_client()
    response = call(client, method, path, body, None)
    assert response.status_code == 401
    assert response.json() == UNAUTHORIZED
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("method,path,body", CALLS)
def test_a_plain_user_is_403_with_the_pinned_envelope(method, path, body):
    client, _ = make_client()
    response = call(client, method, path, body, with_role("user"))
    assert response.status_code == 403
    assert response.json() == FORBIDDEN


@pytest.mark.parametrize("role", ["editor", "admin"])
def test_editor_and_admin_succeed_identically(role):
    token = with_role(role)
    client, conn = make_client(conn=FakeConn(upload_row=make_row()))

    issued = call(client, "post", UPLOAD_URL, CALLS[0][2], token)
    assert issued.status_code == 200
    assert set(issued.json()) == {"doc_id", "upload_url", "expires_at"}
    assert issued.json()["upload_url"].startswith("https://fake.storage/documents/")

    created = call(client, "post", CREATE, post_json(), token)
    assert created.status_code == 202
    assert created.json() == {"job_id": str(JOB_ID)}

    checked = call(client, "get", CHECK, None, token)
    assert checked.status_code == 200
    assert checked.json() == {"existing": None}


def test_upload_url_uses_the_50mb_limit_envelope():
    client, conn = make_client()
    response = call(
        client, "post", UPLOAD_URL,
        {"file_name": "luat.pdf", "file_size": 52_428_801, "content_hash": HASH}, with_role("admin"),
    )
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "file_too_large" and body["retryable"] is False
    assert "50 MB" in body["message_vi"]
    assert conn.executed == []


def test_upload_url_storage_full_is_507_with_the_pinned_message():
    client, conn = make_client(quota=FakeStorageQuota(full=True))
    response = call(client, "post", UPLOAD_URL, CALLS[0][2], with_role("editor"))
    assert response.status_code == 507
    assert response.json() == {
        "code": "storage_full",
        "message_vi": "Kho văn bản đã đầy. Hãy xóa bớt văn bản trước khi tải lên.",
        "retryable": False,
    }
    assert conn.executed == []


def test_post_upload_missing_is_the_envelope():
    client, _ = make_client(conn=FakeConn())
    response = call(client, "post", CREATE, post_json(), with_role("editor"))
    assert response.status_code == 422
    assert response.json()["code"] == "upload_missing"
    assert set(response.json()) == {"code", "message_vi", "retryable"}


def test_post_duplicate_returns_200_with_the_existing_document():
    existing = (DOC_ID, "Luật cũ", "ready")
    client, _ = make_client(conn=FakeConn(upload_row=make_row(), duplicate=existing))
    response = call(client, "post", CREATE, post_json(), with_role("editor"))
    assert response.status_code == 200
    assert response.json() == {
        "doc_id": str(DOC_ID), "title_vi": "Luật cũ", "status": "ready"
    }


def test_post_document_exists_carries_existing_in_the_envelope():
    existing = (DOC_ID, "Luật cũ", "ready")
    client, _ = make_client(conn=FakeConn(upload_row=make_row(), existing=existing))
    response = call(client, "post", CREATE, post_json(), with_role("editor"))
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "document_exists" and body["message_vi"]
    assert body["existing"] == {
        "doc_id": str(DOC_ID), "title_vi": "Luật cũ", "status": "ready"
    }


def test_check_returns_the_live_document():
    existing = (DOC_ID, "Luật cũ", "processing")
    client, _ = make_client(conn=FakeConn(existing=existing))
    response = call(client, "get", CHECK, None, with_role("editor"))
    assert response.status_code == 200
    assert response.json()["existing"] == {
        "doc_id": str(DOC_ID), "title_vi": "Luật cũ", "status": "processing"
    }


def test_uploaded_by_is_the_jwt_email():
    token = mint(app_metadata={"user_role": "editor"}, email="editor@example.com")
    client, conn = make_client(conn=FakeConn(upload_row=make_row()))
    response = call(client, "post", CREATE, post_json(), token)
    assert response.status_code == 202
    params = [p for s, p in conn.executed if s.startswith("INSERT INTO public.documents")][0]
    assert params[12] == "editor@example.com"


def test_a_token_without_email_falls_back_to_the_subject():
    token = mint(app_metadata={"user_role": "editor"})
    client, conn = make_client(conn=FakeConn(upload_row=make_row()))
    response = call(client, "post", CREATE, post_json(), token)
    assert response.status_code == 202
    params = [p for s, p in conn.executed if s.startswith("INSERT INTO public.documents")][0]
    assert params[12]


def test_metadata_failure_uses_the_codes_enum_in_the_body():
    client, _ = make_client(conn=FakeConn(upload_row=make_row()))
    response = call(
        client, "post", CREATE, post_json(effective_status="con_hieu_luc"), with_role("admin")
    )
    assert response.status_code == 422
    assert response.json()["code"] == ApiErrorCode.effective_status_not_allowed.value


def test_missing_service_configuration_is_the_internal_envelope():
    settings = load_settings({"APP_ENV": "test", "SUPABASE_URL": SUPABASE_URL})
    app = create_app(settings)
    app.state.verifier = JwtVerifier(ISSUER, "authenticated", StubKeys())
    response = TestClient(app).post(
        UPLOAD_URL,
        json=CALLS[0][2],
        headers={"Authorization": f"Bearer {with_role('admin')}"},
    )
    assert response.status_code == 500
    assert response.json() == {
        "code": "internal",
        "message_vi": "Hệ thống đang gặp sự cố. Thử lại sau.",
        "retryable": False,
    }
