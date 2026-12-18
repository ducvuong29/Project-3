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
from test_documents_admin import FakeAdminConn, FakeIndex, doc_row
from test_upload import DATA, DOC_ID, HASH, JOB_ID, NOW, PATH, SIZE, FakeConn, make_row

UPLOAD_URL = "/v1/documents/upload-url"
CREATE = "/v1/documents"
CHECK = "/v1/documents/check"
LIST = "/v1/documents"
DETAIL = f"/v1/documents/{DOC_ID}"
JOB = f"/v1/jobs/{JOB_ID}"
CALLS = [
    ("post", UPLOAD_URL, {"file_name": "luat.pdf", "file_size": SIZE, "content_hash": HASH}),
    ("post", CREATE, {}),
    ("get", CHECK, None),
    ("get", LIST, None),
    ("get", DETAIL, None),
    ("get", JOB, None),
    ("delete", DETAIL, None),
]


def make_client(
    *,
    conn: Any = None,
    data: bytes | None = DATA,
    quota: Any = None,
    index: FakeIndex | None = None,
    store: FakeObjectStore | None = None,
) -> tuple[TestClient, Any]:
    conn = conn if conn is not None else FakeConn()
    store = store if store is not None else FakeObjectStore(
        contents={PATH: data} if data is not None else {}
    )
    deps = upload.UploadDeps(
        conn=conn,
        store=store,
        quota=quota or FakeStorageQuota(),
        clock=lambda: NOW,
    )
    settings = load_settings({"APP_ENV": "test", "SUPABASE_URL": SUPABASE_URL})
    app = create_app(settings)
    app.state.verifier = JwtVerifier(ISSUER, "authenticated", StubKeys())
    app.dependency_overrides[get_services] = lambda: Services(
        deps=deps, index=index, app_env="test"
    )
    return TestClient(app), conn


def call(client: TestClient, method: str, path: str, body: Any, token: str | None) -> Any:
    headers = {} if token is None else {"Authorization": f"Bearer {token}"}
    if method == "get":
        params = {"law_id": "45/2019/QH14"} if path == CHECK else None
        return client.get(path, params=params, headers=headers)
    if method == "delete":
        return client.delete(path, headers=headers)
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


def test_list_returns_the_documents_envelope():
    client, _ = make_client(conn=FakeAdminConn(documents=[doc_row()]))
    response = call(client, "get", LIST, None, with_role("editor"))
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"documents"}
    assert set(body["documents"][0]) == {
        "doc_id",
        "law_id",
        "title_vi",
        "domain",
        "effective_date",
        "expiry_date",
        "effective_status",
        "status",
        "uploaded_by",
        "uploaded_at",
        "pages_unindexed",
        "latest_job_id",
        "latest_job_status",
        "search_check",
    }
    assert body["documents"][0]["doc_id"] == str(DOC_ID)
    assert body["documents"][0]["effective_status"] == "in_force"
    assert body["documents"][0]["latest_job_id"] is None
    assert body["documents"][0]["latest_job_status"] is None
    assert body["documents"][0]["search_check"] is None


def test_detail_returns_the_detail_only_fields():
    client, _ = make_client(
        conn=FakeAdminConn(
            documents=[doc_row(pages_unindexed=1, pages_unindexed_pages=(4,))]
        )
    )
    response = call(client, "get", DETAIL, None, with_role("admin"))
    assert response.status_code == 200
    body = response.json()
    assert body["pages_unindexed_pages"] == [4]
    assert body["doc_type"] == "luat"
    assert body["issued_date"] == "2019-11-20"
    assert body["replaced_by"] is None
    assert body["succeeds_law_id"] is None


def test_detail_unknown_is_the_404_document_not_found_envelope():
    client, _ = make_client(conn=FakeAdminConn(documents=[]))
    response = call(client, "get", DETAIL, None, with_role("editor"))
    assert response.status_code == 404
    assert response.json() == {
        "code": "document_not_found",
        "message_vi": "Không tìm thấy văn bản.",
        "retryable": False,
    }


def test_job_returns_the_pinned_shape():
    conn = FakeAdminConn(job=(JOB_ID, DOC_ID, "running", "embed", 30, None, None))
    client, _ = make_client(conn=conn)
    response = call(client, "get", JOB, None, with_role("editor"))
    assert response.status_code == 200
    assert response.json() == {
        "job_id": str(JOB_ID),
        "doc_id": str(DOC_ID),
        "state": "running",
        "stage": "embed",
        "progress": 30,
        "failure_code": None,
        "detail": None,
    }


def test_job_unknown_is_the_404_job_not_found_envelope():
    client, _ = make_client(conn=FakeAdminConn())
    response = call(client, "get", JOB, None, with_role("admin"))
    assert response.status_code == 404
    assert response.json() == {
        "code": "job_not_found",
        "message_vi": "Không tìm thấy tác vụ xử lý.",
        "retryable": False,
    }


def test_editor_can_delete_a_document():
    token = mint(app_metadata={"user_role": "editor"}, email="editor@example.com")
    conn = FakeAdminConn()
    index = FakeIndex()
    store = FakeObjectStore()
    client, _ = make_client(conn=conn, index=index, store=store)
    response = call(client, "delete", DETAIL, None, token)
    assert response.status_code == 204
    assert response.content == b""
    assert conn.events == [(DOC_ID, "editor@example.com")]
    assert index.deleted == [("test__article_bc__word", DOC_ID)]
    assert store.removed == [PATH]


def test_delete_busy_is_the_409_envelope():
    client, _ = make_client(conn=FakeAdminConn(busy=True), index=FakeIndex())
    response = call(client, "delete", DETAIL, None, with_role("admin"))
    assert response.status_code == 409
    assert response.json() == {
        "code": "job_running",
        "message_vi": "Văn bản đang được xử lý, chưa thể xóa.",
        "retryable": False,
    }


def test_delete_unknown_is_the_404_document_not_found_envelope():
    client, _ = make_client(conn=FakeAdminConn(exists=False), index=FakeIndex())
    response = call(client, "delete", DETAIL, None, with_role("editor"))
    assert response.status_code == 404
    assert response.json()["code"] == "document_not_found"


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
