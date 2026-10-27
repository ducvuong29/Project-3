"""The upload service (Story 2.6a) over fakes: validation order, hashing, dedupe, rows."""

from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import psycopg
import pytest

from adapters.object_store.fake import FakeObjectStore
from adapters.storage_quota.fake import FakeStorageQuota
from rag import messages_vi, upload
from rag.contracts import ApiErrorCode, DocumentCreateRequest, UploadUrlRequest
from rag.ports import ObjectStoreUnavailable, StorageQuotaUnavailable

NOW = datetime(2026, 10, 27, 12, 0, tzinfo=timezone.utc)
DOC_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")
DATA = b"%PDF-1.7 uploaded bytes"
SIZE = len(DATA)
HASH = hashlib.sha256(DATA).hexdigest()
PATH = f"documents/{DOC_ID}.pdf"
JOB_ID = uuid.UUID("22222222-2222-2222-2222-222222222222")


class Result:
    def __init__(self, rows: list[tuple] | None = None) -> None:
        self._rows = list(rows or [])
        self.rowcount = len(self._rows)

    def fetchone(self) -> tuple | None:
        return self._rows[0] if self._rows else None

    def fetchall(self) -> list[tuple]:
        return list(self._rows)


class FakeConn:
    """Scripted psycopg connection: returns canned rows and records every statement."""

    def __init__(
        self,
        *,
        upload_row: tuple | None = None,
        duplicate: tuple | None = None,
        existing: tuple | None = None,
        replacement_law_id: str | None = None,
        succeeds: tuple | None = None,
        claim: bool = True,
        insert_conflict: bool = False,
        duplicate_after_conflict: tuple | None = None,
    ) -> None:
        self.upload_row = upload_row
        self.duplicate = duplicate
        self.duplicate_after_conflict = duplicate_after_conflict
        self.existing = existing
        self.replacement_law_id = replacement_law_id
        self.succeeds = succeeds
        self.claim = claim
        self.insert_conflict = insert_conflict
        self.hash_lookups = 0
        self.executed: list[tuple[str, tuple]] = []
        self.commits = 0
        self.rollbacks = 0

    def execute(self, sql: str, params: tuple = ()) -> Result:
        statement = " ".join(sql.split())
        self.executed.append((statement, params))
        if statement.startswith("UPDATE public.upload_urls SET consumed_at = %s"):
            return Result([(params[1],)] if self.claim else [])
        if statement.startswith("SELECT file_name, file_size, content_hash, expires_at, consumed_at"):
            return Result([self.upload_row] if self.upload_row is not None else [])
        if statement.startswith("SELECT doc_id, title_vi, status FROM public.documents WHERE content_hash"):
            self.hash_lookups += 1
            row = self.duplicate if self.hash_lookups == 1 else self.duplicate_after_conflict
            return Result([row] if row is not None else [])
        if statement.startswith("SELECT doc_id, title_vi, status FROM public.documents WHERE law_id"):
            return Result([self.existing] if self.existing is not None else [])
        if statement.startswith("SELECT law_id FROM public.documents WHERE doc_id"):
            return Result(
                [(self.replacement_law_id,)] if self.replacement_law_id is not None else []
            )
        if statement.startswith("SELECT law_id FROM public.documents WHERE law_id"):
            return Result([self.succeeds] if self.succeeds is not None else [])
        if statement.startswith("INSERT INTO public.documents") and self.insert_conflict:
            raise psycopg.errors.UniqueViolation(
                "duplicate key value violates unique constraint"
            )
        if statement.startswith("INSERT INTO public.ingest_jobs"):
            return Result([(JOB_ID,)])
        return Result()

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1

    def statements(self) -> list[str]:
        return [statement for statement, _ in self.executed]


def make_row(*, content_hash: str = HASH, file_size: int = SIZE,
             expires_at: datetime = NOW + timedelta(hours=2),
             consumed_at: datetime | None = None) -> tuple:
    return ("luat.pdf", file_size, content_hash, expires_at, consumed_at)


def make_deps(
    conn: FakeConn,
    *,
    data: bytes | None = DATA,
    quota: Any = None,
    trigger: Any = None,
) -> upload.UploadDeps:
    store = FakeObjectStore(contents={PATH: data} if data is not None else {})
    return upload.UploadDeps(
        conn=conn,
        store=store,
        quota=quota or FakeStorageQuota(),
        clock=lambda: NOW,
        trigger=trigger,
    )


def upload_body(**over: Any) -> UploadUrlRequest:
    body = {"file_name": "luat.pdf", "file_size": SIZE, "content_hash": HASH, **over}
    return UploadUrlRequest.model_validate(body)


def post_data(**over: Any) -> dict[str, Any]:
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


def post_body(**over: Any) -> DocumentCreateRequest:
    return DocumentCreateRequest.model_validate(post_data(**over))


def error_of(call) -> upload.UploadError:
    with pytest.raises(upload.UploadError) as info:
        call()
    return info.value


def inserts(conn: FakeConn) -> list[str]:
    return [s for s in conn.statements() if s.startswith("INSERT")]


# --------------------------------------------------------------------------- upload-url


def test_issue_upload_url_records_the_pinned_declaration():
    conn = FakeConn()
    deps = make_deps(conn)
    issued = upload.issue_upload_url(deps, upload_body(), created_by="admin@example.com")
    assert issued.doc_id != DOC_ID
    assert deps.store.signed_urls == [(f"documents/{issued.doc_id}.pdf", 7200)]
    assert issued.expires_at == NOW + timedelta(hours=2)
    (statement, params), = [(s, p) for s, p in conn.executed if s.startswith("INSERT")]
    assert statement.startswith("INSERT INTO public.upload_urls")
    assert params == (
        issued.doc_id, "luat.pdf", SIZE, HASH, NOW + timedelta(hours=2), "admin@example.com"
    )
    assert conn.commits == 1


def test_issue_upload_url_accepts_uppercase_pdf_and_stores_lowercase_hash():
    conn = FakeConn()
    deps = make_deps(conn)
    issued = upload.issue_upload_url(
        deps, upload_body(file_name="LUAT.PDF", content_hash=HASH.upper()), created_by="e"
    )
    params = [p for s, p in conn.executed if s.startswith("INSERT INTO public.upload_urls")][0]
    assert params[3] == HASH
    assert issued.doc_id


def test_the_exact_50_mib_limit_is_accepted_and_one_byte_more_is_refused():
    conn = FakeConn()
    upload.issue_upload_url(make_deps(conn), upload_body(file_size=52_428_800), created_by="e")
    assert inserts(conn)
    conn_after = FakeConn()
    deps_after = make_deps(conn_after)
    error = error_of(
        lambda: upload.issue_upload_url(
            deps_after, upload_body(file_size=52_428_801), created_by="e"
        )
    )
    assert (error.status_code, error.code) == (422, ApiErrorCode.file_too_large)
    assert "50 MB" in error.message_vi
    assert conn_after.executed == [] and deps_after.store.signed_urls == []


def test_upload_url_metadata_errors_do_not_touch_the_store_or_database():
    cases = [
        ({"file_name": "luat.docx"}, ApiErrorCode.invalid_file_type),
        ({"file_size": 0}, ApiErrorCode.invalid_file_size),
        ({"content_hash": "not-a-hash"}, ApiErrorCode.invalid_content_hash),
        ({"file_name": None}, ApiErrorCode.missing_field),
        ({"file_size": None}, ApiErrorCode.missing_field),
        ({"content_hash": None}, ApiErrorCode.missing_field),
    ]
    for overrides, code in cases:
        conn = FakeConn()
        deps = make_deps(conn)
        error = error_of(lambda: upload.issue_upload_url(deps, upload_body(**overrides), created_by="e"))
        assert error.code is code, overrides
        assert error.status_code == 422
        assert deps.store.signed_urls == [] and conn.executed == []
        if code is ApiErrorCode.missing_field:
            assert next(iter(overrides)) in error.message_vi


def test_upload_url_quota_full_writes_no_row_and_issues_no_url():
    conn = FakeConn()
    deps = make_deps(conn, quota=FakeStorageQuota(full=True))
    error = error_of(lambda: upload.issue_upload_url(deps, upload_body(), created_by="e"))
    assert (error.status_code, error.code) == (507, ApiErrorCode.storage_full)
    assert error.message_vi == "Kho văn bản đã đầy. Hãy xóa bớt văn bản trước khi tải lên."
    assert deps.store.signed_urls == [] and conn.executed == []


def test_upload_url_quota_probe_error_fails_open(caplog):
    conn = FakeConn()
    deps = make_deps(conn, quota=FakeStorageQuota(error=RuntimeError("down")))
    with caplog.at_level(logging.WARNING, logger=upload.logger.name):
        upload.issue_upload_url(deps, upload_body(), created_by="e")
    assert inserts(conn)
    assert "failing open" in caplog.text


def test_upload_url_store_error_is_a_retryable_503():
    class BrokenStore(FakeObjectStore):
        def signed_upload_url(self, path, *, expires_seconds):
            raise ObjectStoreUnavailable("down")

    conn = FakeConn()
    deps = upload.UploadDeps(
        conn=conn, store=BrokenStore(), quota=FakeStorageQuota(), clock=lambda: NOW
    )
    error = error_of(lambda: upload.issue_upload_url(deps, upload_body(), created_by="e"))
    assert (error.status_code, error.retryable, error.code) == (503, True, ApiErrorCode.internal)


# --------------------------------------------------------------- metadata validation


@pytest.mark.parametrize("field", ["doc_id", "law_id", "title_vi", "domain", "doc_type",
                                   "issued_date", "effective_date"])
def test_missing_metadata_names_the_first_missing_field(field):
    data = post_data()
    data.pop(field)
    body = DocumentCreateRequest.model_validate(data)
    conn = FakeConn(upload_row=make_row())
    deps = make_deps(conn)
    error = error_of(lambda: upload.create_document(deps, body, uploaded_by="e"))
    assert (error.status_code, error.code) == (422, ApiErrorCode.missing_field)
    assert field in error.message_vi
    assert deps.store.contents and not conn.executed


def test_the_first_missing_field_wins_in_the_pinned_order():
    body = DocumentCreateRequest.model_validate(
        {"doc_id": str(DOC_ID), "domain": "d", "doc_type": "luat",
         "issued_date": "2020-01-01", "effective_date": "2020-02-01"}
    )
    error = error_of(lambda: upload.create_document(make_deps(FakeConn()), body, uploaded_by="e"))
    assert "law_id" in error.message_vi


@pytest.mark.parametrize(
    "overrides,code",
    [
        ({"expiry_date": "2021-01-01"}, ApiErrorCode.expiry_before_effective),
        ({"expiry_date": "2020-12-31"}, ApiErrorCode.expiry_before_effective),
        ({"replaced_by": "46/2019/QH14"}, ApiErrorCode.replaced_by_requires_expiry),
        ({"succeeds_law_id": "44/2019/QH14"}, ApiErrorCode.succeeds_law_requires_expiry),
        ({"succeeds_expiry_date": "2020-12-31"}, ApiErrorCode.invalid_succeeds_pair),
        ({"succeeds_law_id": "44/2019/QH14", "succeeds_expiry_date": "2020-12-31"},
         ApiErrorCode.expiry_before_effective),
        ({"replaces_doc_id": str(uuid.uuid4()), "succeeds_law_id": "44/2019/QH14",
          "succeeds_expiry_date": "2021-06-01"}, ApiErrorCode.conflicting_intent),
        ({"effective_status": "con_hieu_luc"}, ApiErrorCode.effective_status_not_allowed),
        ({"doc_type": "quyet_dinh"}, ApiErrorCode.invalid_doc_type),
        ({"issued_date": "20/11/2019"}, ApiErrorCode.invalid_date),
    ],
)
def test_bad_metadata_combos_are_pinned_422s_with_no_writes(overrides, code):
    conn = FakeConn(upload_row=make_row())
    deps = make_deps(conn)
    error = error_of(lambda: upload.create_document(deps, post_body(**overrides), uploaded_by="e"))
    assert (error.status_code, error.code) == (422, code)
    assert conn.executed == [] and deps.store.contents


# ------------------------------------------------------------------- object presence


def test_unknown_doc_id_is_upload_missing():
    deps = make_deps(FakeConn())
    error = error_of(lambda: upload.create_document(deps, post_body(), uploaded_by="e"))
    assert (error.status_code, error.code) == (422, ApiErrorCode.upload_missing)


def test_an_expired_url_counts_as_missing():
    conn = FakeConn(upload_row=make_row(expires_at=NOW - timedelta(seconds=1)))
    error = error_of(lambda: upload.create_document(make_deps(conn), post_body(), uploaded_by="e"))
    assert error.code is ApiErrorCode.upload_missing


def test_a_consumed_url_is_refused():
    conn = FakeConn(upload_row=make_row(consumed_at=NOW - timedelta(minutes=1)))
    error = error_of(lambda: upload.create_document(make_deps(conn), post_body(), uploaded_by="e"))
    assert (error.status_code, error.code) == (422, ApiErrorCode.upload_url_consumed)


def test_a_lost_atomic_claim_is_upload_url_consumed_and_keeps_the_object():
    conn = FakeConn(upload_row=make_row(), claim=False)
    deps = make_deps(conn)
    error = error_of(lambda: upload.create_document(deps, post_body(), uploaded_by="e"))
    assert (error.status_code, error.code) == (422, ApiErrorCode.upload_url_consumed)
    assert deps.store.removed == [] and inserts(conn) == []


def test_a_missing_object_is_upload_missing():
    conn = FakeConn(upload_row=make_row())
    error = error_of(
        lambda: upload.create_document(make_deps(conn, data=None), post_body(), uploaded_by="e")
    )
    assert error.code is ApiErrorCode.upload_missing


def test_post_quota_full_returns_507_with_no_rows_and_no_download():
    class DownloadBomb(FakeObjectStore):
        def download(self, path):
            raise AssertionError("the quota probe must run before the download")

    conn = FakeConn(upload_row=make_row())
    deps = upload.UploadDeps(
        conn=conn, store=DownloadBomb(), quota=FakeStorageQuota(full=True), clock=lambda: NOW
    )
    error = error_of(lambda: upload.create_document(deps, post_body(), uploaded_by="e"))
    assert (error.status_code, error.code) == (507, ApiErrorCode.storage_full)
    assert inserts(conn) == [] and conn.commits == 0


def test_downloaded_bytes_over_max_are_refused_and_deleted(monkeypatch):
    monkeypatch.setattr(upload, "MAX_FILE_BYTES", 10)
    conn = FakeConn(upload_row=make_row(file_size=10))
    deps = make_deps(conn, data=b"x" * 11)
    error = error_of(lambda: upload.create_document(deps, post_body(), uploaded_by="e"))
    assert (error.status_code, error.code) == (422, ApiErrorCode.file_too_large)
    assert deps.store.removed == [PATH] and inserts(conn) == []


def test_downloaded_bytes_must_match_the_pinned_size(monkeypatch):
    monkeypatch.setattr(upload, "MAX_FILE_BYTES", SIZE)
    conn = FakeConn(upload_row=make_row(file_size=SIZE - 1))
    deps = make_deps(conn)
    error = error_of(lambda: upload.create_document(deps, post_body(), uploaded_by="e"))
    assert (error.status_code, error.code) == (422, ApiErrorCode.file_size_mismatch)
    assert deps.store.removed == [PATH] and inserts(conn) == []


def test_downloaded_bytes_at_max_and_the_pinned_size_are_accepted(monkeypatch):
    monkeypatch.setattr(upload, "MAX_FILE_BYTES", SIZE)
    conn = FakeConn(upload_row=make_row(file_size=SIZE))
    outcome = upload.create_document(make_deps(conn), post_body(), uploaded_by="e")
    assert isinstance(outcome, upload.QueuedDocument)


# ------------------------------------------------------------------------ hash/dedupe


def test_a_hash_mismatch_consumes_the_url_and_deletes_the_object():
    conn = FakeConn(upload_row=make_row(content_hash="0" * 64))
    deps = make_deps(conn)
    error = error_of(lambda: upload.create_document(deps, post_body(), uploaded_by="e"))
    assert (error.status_code, error.code) == (422, ApiErrorCode.content_hash_mismatch)
    assert deps.store.removed == [PATH]
    assert any(s.startswith("UPDATE public.upload_urls SET consumed_at") for s in conn.statements())
    assert inserts(conn) == []


def test_a_lost_claim_on_an_error_path_returns_upload_url_consumed_and_keeps_the_object():
    conn = FakeConn(upload_row=make_row(content_hash="0" * 64), claim=False)
    deps = make_deps(conn)
    error = error_of(lambda: upload.create_document(deps, post_body(), uploaded_by="e"))
    assert (error.status_code, error.code) == (422, ApiErrorCode.upload_url_consumed)
    assert deps.store.removed == [] and inserts(conn) == []


def test_duplicate_content_returns_the_existing_document_and_deletes_the_object():
    existing = (uuid.uuid4(), "Luật cũ", "ready")
    conn = FakeConn(upload_row=make_row(), duplicate=existing)
    deps = make_deps(conn)
    outcome = upload.create_document(deps, post_body(), uploaded_by="e")
    assert isinstance(outcome, upload.DuplicateDocument)
    assert outcome.document.doc_id == existing[0]
    assert outcome.document.status == "ready"
    assert deps.store.removed == [PATH] and inserts(conn) == []
    assert any(s.startswith("UPDATE public.upload_urls SET consumed_at") for s in conn.statements())


def test_a_content_hash_unique_violation_maps_to_the_duplicate_200():
    existing = (uuid.uuid4(), "Luật mới", "processing")
    conn = FakeConn(
        upload_row=make_row(), insert_conflict=True, duplicate_after_conflict=existing
    )
    deps = make_deps(conn)
    outcome = upload.create_document(deps, post_body(), uploaded_by="e")
    assert isinstance(outcome, upload.DuplicateDocument)
    assert outcome.document.doc_id == existing[0]
    assert conn.rollbacks == 1 and deps.store.removed == [PATH]
    assert len(inserts(conn)) == 1
    assert inserts(conn)[0].startswith("INSERT INTO public.documents")


def test_a_unique_violation_without_a_matching_duplicate_is_re_raised():
    conn = FakeConn(upload_row=make_row(), insert_conflict=True)
    deps = make_deps(conn)
    with pytest.raises(psycopg.errors.UniqueViolation):
        upload.create_document(deps, post_body(), uploaded_by="e")
    assert conn.rollbacks == 1 and deps.store.removed == []


# ------------------------------------------------------------------ law_id / replace


def test_existing_live_law_id_without_replacement_is_409_with_the_existing_document():
    existing = (uuid.uuid4(), "Luật cũ", "processing")
    conn = FakeConn(upload_row=make_row(), existing=existing)
    deps = make_deps(conn)
    error = error_of(lambda: upload.create_document(deps, post_body(), uploaded_by="e"))
    assert (error.status_code, error.code) == (409, ApiErrorCode.document_exists)
    assert error.extra["existing"] == {
        "doc_id": str(existing[0]), "title_vi": "Luật cũ", "status": "processing"
    }
    assert deps.store.removed == [PATH] and inserts(conn) == []
    assert any(s.startswith("UPDATE public.upload_urls SET consumed_at") for s in conn.statements())


@pytest.mark.parametrize("target", [None, "khac/2020/QH14"])
def test_a_replacement_must_be_live_and_share_the_law_id(target):
    conn = FakeConn(upload_row=make_row(), replacement_law_id=target)
    deps = make_deps(conn)
    error = error_of(
        lambda: upload.create_document(
            deps, post_body(replaces_doc_id=str(uuid.uuid4())), uploaded_by="e"
        )
    )
    assert (error.status_code, error.code) == (409, ApiErrorCode.invalid_replacement)
    assert deps.store.removed == [PATH] and inserts(conn) == []
    assert any(s.startswith("UPDATE public.upload_urls SET consumed_at") for s in conn.statements())


def test_a_valid_replacement_queues_the_job():
    target = uuid.uuid4()
    conn = FakeConn(upload_row=make_row(), replacement_law_id="45/2019/QH14")
    outcome = upload.create_document(
        make_deps(conn), post_body(replaces_doc_id=str(target)), uploaded_by="e"
    )
    assert isinstance(outcome, upload.QueuedDocument)
    job_params = [p for s, p in conn.executed if s.startswith("INSERT INTO public.ingest_jobs")][0]
    assert job_params[2] == target


@pytest.mark.parametrize("succeeds", [None, ("45/2019/QH14",)])
def test_an_invalid_succession_target_writes_no_rows_and_deletes_nothing(succeeds):
    conn = FakeConn(upload_row=make_row(), succeeds=succeeds)
    deps = make_deps(conn)
    error = error_of(
        lambda: upload.create_document(
            deps,
            post_body(succeeds_law_id="44/2019/QH14", succeeds_expiry_date="2021-06-01"),
            uploaded_by="e",
        )
    )
    assert (error.status_code, error.code) == (422, ApiErrorCode.succeeds_law_not_found)
    assert deps.store.removed == [] and inserts(conn) == []
    assert not any(
        s.startswith("UPDATE public.upload_urls SET consumed_at") for s in conn.statements()
    )
    assert conn.commits == 0


def test_a_valid_succession_target_queues_the_succession_metadata():
    conn = FakeConn(upload_row=make_row(), succeeds=("44/2019/QH14",))
    outcome = upload.create_document(
        make_deps(conn),
        post_body(succeeds_law_id="44/2019/QH14", succeeds_expiry_date="2021-06-01"),
        uploaded_by="e",
    )
    assert isinstance(outcome, upload.QueuedDocument)
    params = [p for s, p in conn.executed if s.startswith("INSERT INTO public.ingest_jobs")][0]
    assert params[3] == "44/2019/QH14" and params[4].isoformat() == "2021-06-01"


# ----------------------------------------------------------------------------- success


def test_success_writes_processing_and_queued_in_one_transaction_then_triggers():
    conn = FakeConn(upload_row=make_row())
    triggered = []
    outcome = upload.create_document(
        make_deps(conn, trigger=lambda: triggered.append(True)),
        post_body(test_questions=[{"question": "Điều 1?", "expected_article": "Điều 1"}]),
        uploaded_by="editor@example.com",
    )
    assert isinstance(outcome, upload.QueuedDocument) and outcome.job_id == JOB_ID
    doc_sql, doc_params = [e for e in conn.executed if e[0].startswith("INSERT INTO public.documents")][0]
    assert "'processing'" in doc_sql
    assert doc_params[0] == DOC_ID and doc_params[1] == "45/2019/QH14"
    assert doc_params[3] == "Bộ luật Lao động" and doc_params[8] is None
    assert doc_params[12] == "editor@example.com" and doc_params[13] == NOW
    assert doc_params[14] == "luat.pdf" and doc_params[15] == SIZE
    job_sql, job_params = [e for e in conn.executed if e[0].startswith("INSERT INTO public.ingest_jobs")][0]
    assert "'queued'" in job_sql
    assert job_params[1].obj == [{"question": "Điều 1?", "expected_article": "Điều 1"}]
    assert any(s.startswith("UPDATE public.upload_urls SET consumed_at") for s in conn.statements())
    assert conn.commits == 2 and triggered == [True]


def test_a_trigger_failure_still_returns_the_queued_job():
    conn = FakeConn(upload_row=make_row())

    def boom():
        raise RuntimeError("cloud run is down")

    outcome = upload.create_document(make_deps(conn, trigger=boom), post_body(), uploaded_by="e")
    assert isinstance(outcome, upload.QueuedDocument)
    assert conn.commits == 2


# ------------------------------------------------------------------------------- check


def test_check_returns_the_live_document_or_none():
    existing = (uuid.uuid4(), "Luật cũ", "ready")
    conn = FakeConn(existing=existing)
    deps = make_deps(conn)
    found = upload.check_law_id(deps, " 45/2019/QH14 ")
    assert found is not None and found.doc_id == existing[0]
    assert conn.executed[0][1] == ("45/2019/QH14",)

    blank_conn = FakeConn()
    assert upload.check_law_id(make_deps(blank_conn), "   ") is None
    assert blank_conn.executed == []


# --------------------------------------------------------------------- messages


def test_every_api_error_code_has_a_catalog_message():
    assert set(messages_vi.MESSAGES_VI) == set(ApiErrorCode)


def test_every_catalog_message_renders():
    for code in ApiErrorCode:
        assert messages_vi.message(code, field="x").strip()


def test_upload_error_fills_the_vietnamese_message():
    error = upload.UploadError(422, ApiErrorCode.missing_field, field="law_id")
    assert error.message_vi == "Thiếu trường bắt buộc: law_id."
    assert (error.status_code, error.retryable, error.extra) == (422, False, {})
