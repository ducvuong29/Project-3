"""Story 2.6b: document reads and DELETE, offline and against a real Postgres.

The offline tests pin the response shapes, computed status, envelope codes and the
Qdrant -> Supabase -> Storage order. The database tests (``DATABASE_URL``; CI always sets
it) prove LIST_MIXED, CHECKS_TWO_RUNS, the tombstone branch and the audit event against
the migrated schema.
"""

from __future__ import annotations

import logging
import os
import uuid
from collections.abc import Iterator
from datetime import date, datetime, timedelta, timezone
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from adapters.object_store.fake import FakeObjectStore
from adapters.search_index.fake import FakeSearchIndex
from config.models import load_models_config
from rag import documents_admin, freeze, index_sync, messages_vi
from rag.contracts import ApiErrorCode
from rag.ingest.chunk import load_chunk_config
from rag.ports import (
    PRODUCTION_COLLECTION,
    CollectionSpec,
    IndexPoint,
    ObjectStoreUnavailable,
    PointPayload,
    SearchQuery,
)
from rag.upload import document_path

from test_migrations import MIGRATIONS_DIR, _STUB_SQL, _run_migrate
from test_worker_smoke import DATABASE_URL

NOW = datetime(2025, 6, 1, 12, 0, tzinfo=timezone.utc)  # 2025-06-01 19:00 in ICT
DOC_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")
OTHER_ID = uuid.UUID("33333333-3333-3333-3333-333333333333")
JOB_ID = uuid.UUID("22222222-2222-2222-2222-222222222222")

EXPECTED_SUMMARY_FIELDS = {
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
EXPECTED_DETAIL_FIELDS = EXPECTED_SUMMARY_FIELDS | {
    "pages_unindexed_pages",
    "doc_type",
    "issued_date",
    "replaced_by",
    "succeeds_law_id",
}


class Result:
    def __init__(self, rows: list[tuple] | None = None) -> None:
        self._rows = list(rows or [])
        self.rowcount = len(self._rows)

    def fetchone(self) -> tuple | None:
        return self._rows[0] if self._rows else None

    def fetchall(self) -> list[tuple]:
        return list(self._rows)


def doc_row(
    *,
    doc_id: uuid.UUID = DOC_ID,
    law_id: str = "45/2019/QH14",
    title_vi: str = "Bộ luật Lao động",
    domain: str = "lao_dong",
    effective_date: date = date(2021, 1, 1),
    expiry_date: date | None = None,
    status: str = "ready",
    uploaded_by: str | None = "editor@example.com",
    uploaded_at: datetime = NOW - timedelta(days=2),
    pages_unindexed: int = 0,
    pages_unindexed_pages: tuple[int, ...] = (),
    doc_type: str = "luat",
    issued_date: date = date(2019, 11, 20),
    replaced_by: str | None = None,
    succeeds_law_id: str | None = None,
) -> tuple:
    return (
        doc_id, law_id, title_vi, domain, effective_date, expiry_date, status,
        uploaded_by, uploaded_at, pages_unindexed, list(pages_unindexed_pages),
        doc_type, issued_date, replaced_by, succeeds_law_id,
    )


class FakeAdminConn:
    """Scripted psycopg connection for the read/delete SQL; records the write journal."""

    def __init__(
        self,
        *,
        documents: list[tuple] | None = None,
        latest_jobs: list[tuple] | None = None,
        checks: list[tuple] | None = None,
        job: tuple | None = None,
        exists: bool = True,
        busy: bool = False,
        frozen: bool = False,
        tombstone_ok: bool = True,
        delete_ok: bool = True,
        journal: list[tuple[str, Any]] | None = None,
    ) -> None:
        self.documents = list(documents or [])
        self.latest_jobs = list(latest_jobs or [])
        self.checks = list(checks or [])
        self.job = job
        self.exists = exists
        self.busy = busy
        self.frozen = frozen
        self.tombstone_ok = tombstone_ok
        self.delete_ok = delete_ok
        self.journal = journal if journal is not None else []
        self.executed: list[tuple[str, tuple]] = []
        self.events: list[tuple] = []
        self.commits = 0
        self.rollbacks = 0

    def execute(self, sql: str, params: tuple = ()) -> Result:
        statement = " ".join(sql.split())
        self.executed.append((statement, params))
        self.journal.append(("db", statement))
        if statement.startswith(
            "SELECT 1 FROM public.documents WHERE doc_id = %s AND deleted_at IS NULL"
        ):
            return Result([(1,)] if self.exists else [])
        if statement.startswith("SELECT 1 FROM public.ingest_jobs"):
            return Result([(1,)] if self.busy else [])
        if statement.startswith("SELECT 1 FROM public.corpus_version_docs"):
            return Result([(1,)] if self.frozen else [])
        if statement.startswith("SELECT DISTINCT ON (doc_id) doc_id, job_id"):
            return Result(self.latest_jobs)
        if statement.startswith("WITH latest AS"):
            return Result(self.checks)
        if statement.startswith("SELECT d.doc_id"):
            if params:
                return Result([row for row in self.documents if row[0] == params[0]])
            return Result(self.documents)
        if statement.startswith("SELECT job_id, doc_id, state"):
            return Result([self.job] if self.job is not None else [])
        if statement.startswith("UPDATE public.documents SET deleted_at"):
            return Result([(params[1],)] if self.tombstone_ok else [])
        if statement.startswith("DELETE FROM public.documents WHERE doc_id"):
            return Result([(params[0],)] if self.delete_ok else [])
        if statement.startswith("INSERT INTO public.doc_events"):
            self.events.append(params)
        return Result()

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1

    def statements(self) -> list[str]:
        return [statement for statement, _ in self.executed]


class FakeIndex:
    def __init__(
        self, *, error: Exception | None = None,
        journal: list[tuple[str, Any]] | None = None,
    ) -> None:
        self.error = error
        self.journal = journal if journal is not None else []
        self.deleted: list[tuple[str, uuid.UUID]] = []
        self.lifecycles: list[tuple[str, str, uuid.UUID]] = []

    def delete(self, collection: str, *, ids=None, doc_id=None) -> None:
        if self.error is not None:
            raise self.error
        self.deleted.append((collection, doc_id))
        self.journal.append(("index", ("delete", collection, doc_id)))

    def set_lifecycle(self, collection: str, lifecycle: str, *, doc_id=None, ids=None) -> None:
        if self.error is not None:
            raise self.error
        self.lifecycles.append((collection, lifecycle, doc_id))
        self.journal.append(("index", ("set_lifecycle", collection, lifecycle, doc_id)))


class FailingStore(FakeObjectStore):
    def remove(self, paths) -> None:
        raise ObjectStoreUnavailable("storage is down")


def make_deps(
    conn: FakeAdminConn,
    *,
    index: FakeIndex | None = None,
    store: FakeObjectStore | None = None,
    app_env: str = "test",
) -> documents_admin.AdminDeps:
    return documents_admin.AdminDeps(
        conn=conn,
        store=store if store is not None else FakeObjectStore(),
        index=index,
        clock=lambda: NOW,
        app_env=app_env,
    )


def error_of(call) -> documents_admin.DocumentError:
    with pytest.raises(documents_admin.DocumentError) as info:
        call()
    return info.value


def writes(journal: list[tuple[str, Any]]) -> list[tuple[str, Any]]:
    out: list[tuple[str, Any]] = []
    for kind, value in journal:
        if kind == "index":
            out.append((kind, value))
        elif value.split(" ", 1)[0] in {"DELETE", "INSERT", "UPDATE"}:
            out.append((kind, value))
    return out


# --------------------------------------------------------------------------- reads


def test_list_documents_returns_the_pinned_fields():
    conn = FakeAdminConn(documents=[doc_row()])
    (summary,) = documents_admin.list_documents(make_deps(conn))
    assert set(summary.model_dump()) == EXPECTED_SUMMARY_FIELDS
    assert summary.doc_id == DOC_ID
    assert summary.latest_job_id is None and summary.search_check is None


def test_list_documents_hides_deleted_rows_and_orders_newest_first():
    older = doc_row(doc_id=DOC_ID, uploaded_at=NOW - timedelta(days=3))
    newer = doc_row(doc_id=OTHER_ID, uploaded_at=NOW - timedelta(days=1))
    conn = FakeAdminConn(documents=[newer, older])
    result = documents_admin.list_documents(make_deps(conn))
    assert [row.doc_id for row in result] == [OTHER_ID, DOC_ID]
    list_sql = conn.statements()[0]
    assert "d.deleted_at IS NULL" in list_sql
    assert "ORDER BY d.uploaded_at DESC" in list_sql


def test_effective_status_is_computed_at_today_ict_with_inclusive_expiry():
    conn = FakeAdminConn(
        documents=[
            doc_row(
                doc_id=DOC_ID,
                effective_date=date(2021, 1, 1),
                expiry_date=date(2025, 6, 1),
            ),
            doc_row(
                doc_id=OTHER_ID,
                effective_date=date(2025, 6, 2),
                uploaded_at=NOW - timedelta(days=1),
            ),
        ]
    )
    by_id = {row.doc_id: row for row in documents_admin.list_documents(make_deps(conn))}
    assert by_id[DOC_ID].effective_status == "in_force"  # expiry_date is inclusive
    assert by_id[OTHER_ID].effective_status == "not_yet_in_force"


def test_search_check_and_latest_job_are_attached_per_document():
    checked_at = NOW - timedelta(hours=1)
    conn = FakeAdminConn(
        documents=[doc_row()],
        latest_jobs=[(DOC_ID, JOB_ID, "running")],
        checks=[(DOC_ID, 2, 2, checked_at, True)],
    )
    (summary,) = documents_admin.list_documents(make_deps(conn))
    assert summary.latest_job_id == JOB_ID
    assert summary.latest_job_status == "running"
    assert summary.search_check is not None
    assert summary.search_check.status == "warn"
    assert (summary.search_check.summary_hits, summary.search_check.summary_total) == (2, 2)
    assert summary.search_check.checked_at == checked_at


@pytest.mark.parametrize("state", ["queued", "failed"])
def test_latest_job_status_passes_the_latest_job_state_through(state):
    conn = FakeAdminConn(
        documents=[doc_row(status="processing")],
        latest_jobs=[(DOC_ID, JOB_ID, state)],
    )
    (summary,) = documents_admin.list_documents(make_deps(conn))
    assert summary.latest_job_id == JOB_ID
    assert summary.latest_job_status == state


def test_detail_has_the_detail_only_fields():
    conn = FakeAdminConn(
        documents=[
            doc_row(
                pages_unindexed=1,
                pages_unindexed_pages=(7,),
                replaced_by="45/2019/QH14",
                succeeds_law_id="10/2012/QH13",
                expiry_date=date(2025, 6, 1),
            )
        ]
    )
    detail = documents_admin.get_document(make_deps(conn), DOC_ID)
    assert set(detail.model_dump()) == EXPECTED_DETAIL_FIELDS
    assert detail.pages_unindexed_pages == [7]
    assert detail.doc_type == "luat"
    assert detail.issued_date == date(2019, 11, 20)
    assert detail.replaced_by == "45/2019/QH14"
    assert detail.succeeds_law_id == "10/2012/QH13"


@pytest.mark.parametrize("doc_id", [DOC_ID, OTHER_ID])
def test_detail_missing_is_404_document_not_found(doc_id):
    error = error_of(
        lambda: documents_admin.get_document(make_deps(FakeAdminConn(documents=[])), doc_id)
    )
    assert (error.status_code, error.code) == (404, ApiErrorCode.document_not_found)
    assert error.message_vi == "Không tìm thấy văn bản."


def test_job_returns_the_pinned_shape():
    row = (JOB_ID, DOC_ID, "failed", "verify", 40, "verify_failed", {"reason": "x"})
    job = documents_admin.get_job(make_deps(FakeAdminConn(job=row)), JOB_ID)
    assert job.model_dump() == {
        "job_id": JOB_ID,
        "doc_id": DOC_ID,
        "state": "failed",
        "stage": "verify",
        "progress": 40,
        "failure_code": "verify_failed",
        "detail": {"reason": "x"},
    }


def test_job_missing_is_404_job_not_found():
    error = error_of(lambda: documents_admin.get_job(make_deps(FakeAdminConn()), JOB_ID))
    assert (error.status_code, error.code) == (404, ApiErrorCode.job_not_found)
    assert error.message_vi == "Không tìm thấy tác vụ xử lý."


# --------------------------------------------------------------------------- delete


def test_delete_plain_orders_qdrant_then_rows_then_storage():
    journal: list[tuple[str, Any]] = []
    conn = FakeAdminConn(journal=journal)
    index = FakeIndex(journal=journal)
    store = FakeObjectStore()
    documents_admin.delete_document(make_deps(conn, index=index, store=store), DOC_ID, actor="editor@example.com")

    ordered = writes(journal)
    assert ordered[0] == ("index", ("delete", "test__article_bc__word", DOC_ID))
    assert [kind for kind, _ in ordered[1:]] == ["db"] * 6
    assert ordered[1][1].startswith("DELETE FROM public.doc_search_checks")
    assert ordered[2][1].startswith("DELETE FROM public.doc_events")
    assert ordered[3][1].startswith("DELETE FROM public.chunk_terms")
    assert ordered[4][1].startswith("DELETE FROM public.chunks")
    assert ordered[5][1].startswith("DELETE FROM public.documents")
    assert ordered[6][1].startswith("INSERT INTO public.doc_events")

    assert conn.events == [(DOC_ID, "editor@example.com")]
    assert (
        "INSERT INTO public.doc_events (doc_id, event_type, actor) "
        "VALUES (%s, 'delete', %s)" in conn.statements()
    )
    assert store.removed == [document_path(DOC_ID)]
    assert conn.commits == 1


def test_delete_uses_the_production_collection_in_prod():
    index = FakeIndex()
    documents_admin.delete_document(
        make_deps(FakeAdminConn(), index=index, app_env="prod"), DOC_ID, actor="a"
    )
    assert index.deleted == [(PRODUCTION_COLLECTION, DOC_ID)]


def test_delete_frozen_tombstones_keeps_rows_and_file():
    journal: list[tuple[str, Any]] = []
    conn = FakeAdminConn(frozen=True, journal=journal)
    index = FakeIndex(journal=journal)
    store = FakeObjectStore()
    documents_admin.delete_document(make_deps(conn, index=index, store=store), DOC_ID, actor="admin@example.com")

    assert index.lifecycles == [("test__article_bc__word", "retired", DOC_ID)]
    assert index.deleted == []
    assert [kind for kind, _ in writes(journal)] == ["index", "db", "db"]
    assert writes(journal)[1][1].startswith("UPDATE public.documents SET deleted_at")
    assert not any(
        statement.startswith("DELETE FROM") for statement in conn.statements()
    )
    assert store.removed == []
    assert conn.events == [(DOC_ID, "admin@example.com")]
    assert conn.commits == 1


def test_delete_busy_is_409_with_nothing_changed():
    journal: list[tuple[str, Any]] = []
    conn = FakeAdminConn(busy=True, journal=journal)
    index = FakeIndex(journal=journal)
    error = error_of(
        lambda: documents_admin.delete_document(make_deps(conn, index=index), DOC_ID, actor="a")
    )
    assert (error.status_code, error.code) == (409, ApiErrorCode.job_running)
    assert error.message_vi == "Văn bản đang được xử lý, chưa thể xóa."
    assert writes(journal) == []
    assert conn.events == [] and index.deleted == [] and index.lifecycles == []


def test_delete_unknown_and_tombstoned_are_404_with_nothing_changed():
    journal: list[tuple[str, Any]] = []
    conn = FakeAdminConn(exists=False, journal=journal)
    index = FakeIndex(journal=journal)
    error = error_of(
        lambda: documents_admin.delete_document(make_deps(conn, index=index), DOC_ID, actor="a")
    )
    assert (error.status_code, error.code) == (404, ApiErrorCode.document_not_found)
    assert error.message_vi == messages_vi.MESSAGES_VI[ApiErrorCode.document_not_found]
    assert writes(journal) == [] and conn.events == []


def test_delete_again_is_404_after_the_row_is_gone():
    conn = FakeAdminConn(delete_ok=False)
    error = error_of(
        lambda: documents_admin.delete_document(make_deps(conn, index=FakeIndex()), DOC_ID, actor="a")
    )
    assert (error.status_code, error.code) == (404, ApiErrorCode.document_not_found)
    assert all(not statement.startswith("INSERT") for statement in conn.statements())


def test_delete_without_qdrant_config_is_500_internal_and_changes_nothing():
    conn = FakeAdminConn()
    error = error_of(
        lambda: documents_admin.delete_document(make_deps(conn, index=None), DOC_ID, actor="a")
    )
    assert (error.status_code, error.code) == (500, ApiErrorCode.internal)
    assert all(
        not statement.startswith(("DELETE", "INSERT", "UPDATE"))
        for statement in conn.statements()
    )


def test_delete_qdrant_down_leaves_supabase_untouched_and_is_retry_safe(caplog):
    conn = FakeAdminConn()
    broken = FakeIndex(error=RuntimeError("connection refused"))
    deps = make_deps(conn, index=broken)
    with caplog.at_level(logging.WARNING, logger=documents_admin.logger.name):
        error = error_of(lambda: documents_admin.delete_document(deps, DOC_ID, actor="a"))
    assert (error.status_code, error.code) == (500, ApiErrorCode.internal)
    assert all(
        not statement.startswith(("DELETE", "INSERT", "UPDATE"))
        for statement in conn.statements()
    )
    assert conn.events == []

    retry = make_deps(conn, index=FakeIndex())
    documents_admin.delete_document(retry, DOC_ID, actor="a")
    assert conn.events == [(DOC_ID, "a")]


def test_delete_storage_failure_still_succeeds_after_the_commit(caplog):
    conn = FakeAdminConn()
    deps = make_deps(conn, index=FakeIndex(), store=FailingStore())
    with caplog.at_level(logging.WARNING, logger=documents_admin.logger.name):
        documents_admin.delete_document(deps, DOC_ID, actor="a")
    assert conn.events == [(DOC_ID, "a")]
    assert "could not remove stored object" in caplog.text


# --------------------------------------------------------------------------- real schema


_CI_IS_TRUE = os.environ.get("CI", "").strip().lower() not in ("", "0", "false")
_LEDGER_SCHEMA = f"documents_admin_test_{uuid.uuid4().hex[:10]}"


@pytest.fixture(scope="session")
def _public_schema() -> Iterator[None]:
    """Apply the migrations once to the shared public schema for this module's DB tests."""
    if not DATABASE_URL:
        if _CI_IS_TRUE:
            pytest.fail("DATABASE_URL is not set in CI; the documents admin DB tests must not skip")
        pytest.skip("DATABASE_URL is not set; skipping the documents admin DB tests")
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        connection.execute(_STUB_SQL)
        connection.execute(f'CREATE SCHEMA IF NOT EXISTS "{_LEDGER_SCHEMA}"')
    result = _run_migrate(MIGRATIONS_DIR, _LEDGER_SCHEMA)
    assert result.returncode == 0, result.stderr
    yield
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        connection.execute(f'DROP SCHEMA IF EXISTS "{_LEDGER_SCHEMA}" CASCADE')


@pytest.fixture()
def conn(_public_schema) -> Iterator[psycopg.Connection]:
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        yield connection


@pytest.fixture(scope="session")
def dimension() -> int:
    return load_models_config().dimension


def _insert_document(
    conn: psycopg.Connection,
    *,
    doc_id: uuid.UUID | None = None,
    status: str = "ready",
    uploaded_at: datetime | None = None,
    effective_date: date = date(2021, 1, 1),
    expiry_date: date | None = None,
    deleted_at: datetime | None = None,
) -> uuid.UUID:
    doc_id = doc_id or uuid.uuid4()
    conn.execute(
        "INSERT INTO public.documents "
        "(doc_id, law_id, title_vi, domain, doc_type, issued_date, effective_date, "
        "expiry_date, content_hash, status, uploaded_by, uploaded_at, deleted_at, "
        "pages_unindexed, pages_unindexed_pages) "
        "VALUES (%s, %s, %s, 'lao_dong', 'luat', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (
            doc_id,
            f"it-doc/{doc_id.hex[:8]}",
            "Văn bản thử nghiệm",
            date(2019, 11, 20),
            effective_date,
            expiry_date,
            uuid.uuid4().hex,
            status,
            "editor@example.com",
            uploaded_at or datetime.now(timezone.utc),
            deleted_at,
            1 if deleted_at is None else 0,
            [3] if deleted_at is None else [],
        ),
    )
    return doc_id


def _insert_chunk(conn: psycopg.Connection, doc_id: uuid.UUID, dimension: int) -> uuid.UUID:
    chunk_id = uuid.uuid4()
    vector = "[" + ",".join(["1"] + ["0"] * (dimension - 1)) + "]"
    conn.execute(
        "INSERT INTO public.chunks (chunk_id, doc_id, layout, ordinal, article_ids, "
        "text, start_page, end_page, dense) "
        "VALUES (%s, %s, 'article_bc', 0, %s, 'x', 1, 1, %s::extensions.halfvec)",
        (chunk_id, doc_id, ["5"], vector),
    )
    conn.execute(
        "INSERT INTO public.chunk_terms (chunk_id, tokenizer, dl, counts) "
        "VALUES (%s, 'word', 1, %s)",
        (chunk_id, Jsonb({})),
    )
    return chunk_id


def _cleanup(conn: psycopg.Connection, doc_ids: list[uuid.UUID], version_names: list[str] = ()) -> None:
    ids = [str(doc_id) for doc_id in doc_ids]
    conn.execute("DELETE FROM public.corpus_version_docs WHERE doc_id::text = ANY(%s)", (ids,))
    conn.execute("DELETE FROM public.doc_search_checks WHERE doc_id::text = ANY(%s)", (ids,))
    conn.execute("DELETE FROM public.doc_events WHERE doc_id::text = ANY(%s)", (ids,))
    conn.execute(
        "DELETE FROM public.chunk_terms WHERE chunk_id IN "
        "(SELECT chunk_id FROM public.chunks WHERE doc_id::text = ANY(%s))",
        (ids,),
    )
    conn.execute("DELETE FROM public.chunks WHERE doc_id::text = ANY(%s)", (ids,))
    conn.execute("DELETE FROM public.ingest_jobs WHERE doc_id::text = ANY(%s)", (ids,))
    conn.execute("DELETE FROM public.documents WHERE doc_id::text = ANY(%s)", (ids,))
    if version_names:
        conn.execute("DELETE FROM public.corpus_versions WHERE name = ANY(%s)", (list(version_names),))


def test_db_list_mixed_hides_deleted_and_orders_newest_first(conn):
    replacement = _insert_document(conn, status="replaced", uploaded_at=NOW - timedelta(days=1))
    ready = _insert_document(conn, status="ready", uploaded_at=NOW - timedelta(days=2))
    processing = _insert_document(conn, status="processing", uploaded_at=NOW - timedelta(days=3))
    deleted = _insert_document(
        conn, status="ready", uploaded_at=NOW, deleted_at=NOW - timedelta(minutes=1)
    )
    deps = documents_admin.AdminDeps(
        conn=conn, store=FakeObjectStore(), index=None, clock=lambda: NOW, app_env="test"
    )
    try:
        listed = documents_admin.list_documents(deps)
        ours = [
            row.doc_id
            for row in listed
            if row.doc_id in {replacement, ready, processing, deleted}
        ]
        assert ours == [replacement, ready, processing]
        by_id = {row.doc_id: row for row in listed}
        assert by_id[ready].effective_status == "in_force"
    finally:
        _cleanup(conn, [replacement, ready, processing, deleted])


def test_db_latest_verify_run_is_the_only_search_check(conn):
    doc_id = _insert_document(conn)
    older = NOW - timedelta(days=1)
    latest = NOW - timedelta(hours=1)
    try:
        conn.execute(
            "INSERT INTO public.doc_search_checks (doc_id, question, expected_article, "
            "hit_before, hit_after, status, summary_hits, summary_total, checked_at) "
            "VALUES (%s, 'q1', 'Điều 1', true, true, 'stable', 1, 2, %s), "
            "(%s, 'q2', 'Điều 2', false, true, 'warn', 2, 2, %s)",
            (doc_id, latest, doc_id, latest),
        )
        conn.execute(
            "INSERT INTO public.doc_search_checks (doc_id, question, expected_article, "
            "hit_before, hit_after, status, summary_hits, summary_total, checked_at) "
            "VALUES (%s, 'old', 'Điều 3', false, false, 'warn', 0, 1, %s)",
            (doc_id, older),
        )
        deps = documents_admin.AdminDeps(
            conn=conn, store=FakeObjectStore(), index=None, clock=lambda: NOW, app_env="test"
        )
        (summary,) = [
            row for row in documents_admin.list_documents(deps) if row.doc_id == doc_id
        ]
        assert summary.search_check is not None
        assert (summary.search_check.summary_hits, summary.search_check.summary_total) == (2, 2)
        assert summary.search_check.status == "warn"
        assert summary.search_check.checked_at == latest
    finally:
        _cleanup(conn, [doc_id])


def test_db_delete_plain_removes_every_row_keeps_the_job_and_writes_one_event(conn, dimension):
    doc_id = _insert_document(conn)
    chunk_id = _insert_chunk(conn, doc_id, dimension)
    job_id = conn.execute(
        "INSERT INTO public.ingest_jobs (doc_id, state, stage, progress) "
        "VALUES (%s, 'done', 'ready', 100) RETURNING job_id",
        (doc_id,),
    ).fetchone()[0]
    conn.execute(
        "INSERT INTO public.doc_search_checks (doc_id, question, expected_article, "
        "hit_before, hit_after, status, summary_hits, summary_total) "
        "VALUES (%s, 'q', 'Điều 1', true, true, 'stable', 1, 1)",
        (doc_id,),
    )
    conn.execute(
        "INSERT INTO public.doc_events (doc_id, event_type, actor) "
        "VALUES (%s, 'article_count_check', 'system')",
        (doc_id,),
    )
    index = FakeIndex()
    store = FakeObjectStore()
    try:
        with psycopg.connect(DATABASE_URL) as db:  # production: one explicit transaction
            deps = documents_admin.AdminDeps(
                conn=db, store=store, index=index, clock=lambda: NOW, app_env="test"
            )
            documents_admin.delete_document(deps, doc_id, actor="editor@example.com")
            error = error_of(lambda: documents_admin.delete_document(deps, doc_id, actor="e"))
        assert (error.status_code, error.code) == (404, ApiErrorCode.document_not_found)
        counts = conn.execute(
            "SELECT (SELECT count(*) FROM public.documents WHERE doc_id = %s), "
            "(SELECT count(*) FROM public.chunks WHERE doc_id = %s), "
            "(SELECT count(*) FROM public.chunk_terms WHERE chunk_id = %s), "
            "(SELECT count(*) FROM public.doc_search_checks WHERE doc_id = %s), "
            "(SELECT count(*) FROM public.ingest_jobs WHERE doc_id = %s), "
            "(SELECT count(*) FROM public.doc_events WHERE doc_id = %s)",
            (doc_id, doc_id, chunk_id, doc_id, doc_id, doc_id),
        ).fetchone()
        assert counts == (0, 0, 0, 0, 1, 1)
        assert conn.execute(
            "SELECT event_type, actor FROM public.doc_events WHERE doc_id = %s", (doc_id,)
        ).fetchall() == [("delete", "editor@example.com")]
        assert index.deleted == [("test__article_bc__word", doc_id)]
        assert store.removed == [document_path(doc_id)]
    finally:
        _cleanup(conn, [doc_id])


def test_db_delete_frozen_tombstones_and_hides_without_purging(conn, dimension):
    doc_id = _insert_document(conn)
    _insert_chunk(conn, doc_id, dimension)
    version = f"it-frozen-{uuid.uuid4().hex[:8]}"
    conn.execute(
        "INSERT INTO public.corpus_versions (name, layout, tokenizer, built_at) "
        "VALUES (%s, 'article_bc', 'word', %s)",
        (version, NOW),
    )
    conn.execute(
        "INSERT INTO public.corpus_version_docs (name, doc_id) VALUES (%s, %s)",
        (version, doc_id),
    )
    index = FakeIndex()
    store = FakeObjectStore()
    try:
        with psycopg.connect(DATABASE_URL) as db:
            deps = documents_admin.AdminDeps(
                conn=db, store=store, index=index, clock=lambda: NOW, app_env="test"
            )
            documents_admin.delete_document(deps, doc_id, actor="admin@example.com")
            assert doc_id not in [row.doc_id for row in documents_admin.list_documents(deps)]
            error = error_of(lambda: documents_admin.get_document(deps, doc_id))
        deleted_at, chunks = conn.execute(
            "SELECT deleted_at, (SELECT count(*) FROM public.chunks WHERE doc_id = %s) "
            "FROM public.documents WHERE doc_id = %s",
            (doc_id, doc_id),
        ).fetchone()
        assert deleted_at is not None and chunks == 1
        assert index.lifecycles == [("test__article_bc__word", "retired", doc_id)]
        assert index.deleted == [] and store.removed == []
        assert conn.execute(
            "SELECT event_type, actor FROM public.doc_events WHERE doc_id = %s", (doc_id,)
        ).fetchall() == [("delete", "admin@example.com")]
        assert error.code is ApiErrorCode.document_not_found
    finally:
        _cleanup(conn, [doc_id], [version])


def test_db_tombstoned_member_is_search_invisible_and_rebuilt_ready(conn, dimension):
    doc_id = _insert_document(conn)
    chunk_id = _insert_chunk(conn, doc_id, dimension)
    law_id = conn.execute(
        "SELECT law_id FROM public.documents WHERE doc_id = %s", (doc_id,)
    ).fetchone()[0]
    version = f"it-frozen-{uuid.uuid4().hex[:8]}"
    conn.execute(
        "INSERT INTO public.corpus_versions (name, layout, tokenizer, avgdl, frozen_at) "
        "VALUES (%s, 'article_bc', 'word', 1.0, %s)",
        (version, NOW),
    )
    conn.execute(
        "INSERT INTO public.corpus_version_docs (name, doc_id) VALUES (%s, %s)", (version, doc_id)
    )
    fingerprint = freeze.compute_fingerprint(
        freeze.version_members(conn, version), load_chunk_config()
    )
    conn.execute(
        "UPDATE public.corpus_versions SET fingerprint = %s WHERE name = %s", (fingerprint, version)
    )

    live, frozen = "test__article_bc__word", f"{version}__article_bc__word"
    dense = [1.0] + [0.0] * (dimension - 1)
    index = FakeSearchIndex()
    index.ensure_collection(CollectionSpec(live, dimension))
    index.upsert(
        live,
        [
            IndexPoint(
                chunk_id,
                tuple(dense),
                None,
                PointPayload(
                    doc_id=doc_id,
                    law_id=law_id,
                    article_ids=("5",),
                    domain="lao_dong",
                    lifecycle="ready",
                    effective_date=date(2021, 1, 1),
                    expiry_date=None,
                ),
            )
        ],
    )

    def hits(collection):
        return [hit.chunk_id for hit in index.search(SearchQuery(collection, dense_vec=dense, fusion="none"))]

    try:
        assert hits(live) == [chunk_id]
        with psycopg.connect(DATABASE_URL) as db:
            deps = documents_admin.AdminDeps(
                conn=db, store=FakeObjectStore(), index=index, clock=lambda: NOW, app_env="test"
            )
            documents_admin.delete_document(deps, doc_id, actor="admin@example.com")
        assert hits(live) == []  # retired points are invisible to search

        with psycopg.connect(DATABASE_URL) as db:
            result = index_sync.rebuild(
                db, index, index_sync.Target(version, "article_bc", "word", frozen), dimension
            )
        assert result == index_sync.RebuildResult(upserted=1, deleted=0)
        assert index.scan_payloads(frozen)[chunk_id]["lifecycle"] == "ready"
        assert hits(frozen) == [chunk_id]
        deleted_at, chunks = conn.execute(
            "SELECT deleted_at, (SELECT count(*) FROM public.chunks WHERE doc_id = %s) "
            "FROM public.documents WHERE doc_id = %s",
            (doc_id, doc_id),
        ).fetchone()
        assert deleted_at is not None and chunks == 1
    finally:
        _cleanup(conn, [doc_id], [version])


def test_db_delete_busy_job_is_409_and_changes_nothing(conn):
    doc_id = _insert_document(conn)
    conn.execute(
        "INSERT INTO public.ingest_jobs (doc_id, state) VALUES (%s, 'queued')", (doc_id,)
    )
    index = FakeIndex()
    try:
        with psycopg.connect(DATABASE_URL) as db:
            deps = documents_admin.AdminDeps(
                conn=db, store=FakeObjectStore(), index=index, clock=lambda: NOW, app_env="test"
            )
            error = error_of(lambda: documents_admin.delete_document(deps, doc_id, actor="a"))
        assert (error.status_code, error.code) == (409, ApiErrorCode.job_running)
        row = conn.execute(
            "SELECT deleted_at FROM public.documents WHERE doc_id = %s", (doc_id,)
        ).fetchone()
        assert row == (None,)
        assert index.deleted == [] and index.lifecycles == []
        assert conn.execute(
            "SELECT count(*) FROM public.doc_events WHERE doc_id = %s", (doc_id,)
        ).fetchone() == (0,)
    finally:
        _cleanup(conn, [doc_id])
