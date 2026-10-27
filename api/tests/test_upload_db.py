"""Real-schema tests for the upload path, the law check, and the drain query.

Database tests use a real Postgres via ``DATABASE_URL`` and the migration helpers shared
with ``test_migrations``/``test_worker_smoke``; without a database they skip outside CI.
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

import psycopg
import pytest

from adapters.object_store.fake import FakeObjectStore
from adapters.storage_quota.fake import FakeStorageQuota
from rag import upload
from rag.contracts import DocumentCreateRequest

from test_migrations import MIGRATIONS_DIR, _STUB_SQL, _run_migrate
from test_worker_smoke import DATABASE_URL

ROOT = Path(__file__).resolve().parents[2]
DRAIN_SCRIPT = ROOT / "scripts" / "run_pending_ingest.py"

_CI_IS_TRUE = os.environ.get("CI", "").strip().lower() not in ("", "0", "false")
_LEDGER_SCHEMA = f"upload_test_{uuid.uuid4().hex[:10]}"


@pytest.fixture(scope="session")
def _public_schema() -> Iterator[None]:
    """Apply the migrations once (throwaway ledger schema) for this module's DB tests."""
    if not DATABASE_URL:
        if _CI_IS_TRUE:
            pytest.fail("DATABASE_URL is not set in CI; the upload DB tests must not skip")
        pytest.skip("DATABASE_URL is not set; skipping the upload DB tests")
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


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _insert_upload(conn: psycopg.Connection, doc_id: uuid.UUID, data: bytes) -> None:
    conn.execute(
        "INSERT INTO public.upload_urls "
        "(doc_id, file_name, file_size, content_hash, expires_at, created_by) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (
            doc_id,
            "luat.pdf",
            len(data),
            hashlib.sha256(data).hexdigest(),
            datetime.now(timezone.utc) + timedelta(hours=2),
            "admin@example.com",
        ),
    )


def _insert_document(
    conn: psycopg.Connection,
    doc_id: uuid.UUID,
    law_id: str,
    status: str,
    title_vi: str,
    uploaded_at: datetime,
) -> None:
    conn.execute(
        "INSERT INTO public.documents "
        "(doc_id, law_id, title_vi, domain, doc_type, issued_date, effective_date, "
        "content_hash, status, uploaded_at) "
        "VALUES (%s, %s, %s, %s, 'luat', %s, %s, %s, %s, %s)",
        (
            doc_id,
            law_id,
            title_vi,
            "lao_dong",
            date(2019, 11, 20),
            date(2021, 1, 1),
            _sha(str(doc_id)),
            status,
            uploaded_at,
        ),
    )


def _load_drain():
    spec = importlib.util.spec_from_file_location("run_pending_ingest_db", DRAIN_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_create_document_writes_the_row_job_and_consumed_url(conn):
    doc_id = uuid.uuid4()
    law_id = f"db-test/{uuid.uuid4().hex[:8]}"
    data = b"%PDF-1.7 real-schema upload"
    try:
        _insert_upload(conn, doc_id, data)
        store = FakeObjectStore(contents={upload.document_path(doc_id): data})
        request = DocumentCreateRequest.model_validate(
            {
                "doc_id": doc_id,
                "law_id": law_id,
                "title_vi": "Luật thử nghiệm tải lên",
                "domain": "lao_dong",
                "doc_type": "luat",
                "issued_date": "2019-11-20",
                "effective_date": "2021-01-01",
                "test_questions": [
                    {"question": "Điều 1?", "expected_article": "Điều 1"}
                ],
            }
        )
        with psycopg.connect(DATABASE_URL) as db:
            deps = upload.UploadDeps(
                conn=db,
                store=store,
                quota=FakeStorageQuota(),
                clock=lambda: datetime.now(timezone.utc),
                trigger=None,
            )
            outcome = upload.create_document(deps, request, uploaded_by="admin@example.com")
        assert isinstance(outcome, upload.QueuedDocument)

        document = conn.execute(
            "SELECT law_id, title_vi, status, uploaded_by, file_name, file_size, content_hash "
            "FROM public.documents WHERE doc_id = %s",
            (doc_id,),
        ).fetchone()
        assert document == (
            law_id,
            "Luật thử nghiệm tải lên",
            "processing",
            "admin@example.com",
            "luat.pdf",
            len(data),
            hashlib.sha256(data).hexdigest(),
        )
        job = conn.execute(
            "SELECT doc_id, state, test_questions FROM public.ingest_jobs WHERE job_id = %s",
            (outcome.job_id,),
        ).fetchone()
        assert job == (
            doc_id,
            "queued",
            [{"question": "Điều 1?", "expected_article": "Điều 1"}],
        )
        consumed_at = conn.execute(
            "SELECT consumed_at FROM public.upload_urls WHERE doc_id = %s", (doc_id,)
        ).fetchone()[0]
        assert consumed_at is not None
    finally:
        conn.execute("DELETE FROM public.doc_events WHERE doc_id = %s", (doc_id,))
        conn.execute("DELETE FROM public.ingest_jobs WHERE doc_id = %s", (doc_id,))
        conn.execute("DELETE FROM public.documents WHERE doc_id = %s", (doc_id,))
        conn.execute("DELETE FROM public.upload_urls WHERE doc_id = %s", (doc_id,))


def test_check_law_id_prefers_ready_over_a_newer_processing_row(conn):
    law_id = f"db-test/{uuid.uuid4().hex[:8]}"
    ready_id, processing_id = uuid.uuid4(), uuid.uuid4()
    now = datetime.now(timezone.utc)
    try:
        _insert_document(conn, processing_id, law_id, "processing", "Bản đang xử lý", now)
        _insert_document(
            conn, ready_id, law_id, "ready", "Bản đã sẵn sàng", now - timedelta(hours=1)
        )
        deps = upload.UploadDeps(
            conn=conn,
            store=FakeObjectStore(),
            quota=FakeStorageQuota(),
            clock=lambda: now,
        )
        found = upload.check_law_id(deps, f"  {law_id} ")
        assert found is not None
        assert (found.doc_id, found.title_vi, found.status) == (
            ready_id,
            "Bản đã sẵn sàng",
            "ready",
        )
    finally:
        conn.execute(
            "DELETE FROM public.documents WHERE doc_id = ANY(%s)",
            ([ready_id, processing_id],),
        )


def test_the_drain_query_returns_a_real_queued_job_and_skips_finished_ones(conn):
    doc_id = uuid.uuid4()
    queued_id = conn.execute(
        "INSERT INTO public.ingest_jobs (doc_id, state) VALUES (%s, 'queued') RETURNING job_id",
        (doc_id,),
    ).fetchone()[0]
    finished_id = conn.execute(
        "INSERT INTO public.ingest_jobs (doc_id, state) VALUES (%s, 'done') RETURNING job_id",
        (doc_id,),
    ).fetchone()[0]
    try:
        pending = _load_drain()._queued(conn)
        assert queued_id in pending
        assert finished_id not in pending
    finally:
        conn.execute("DELETE FROM public.ingest_jobs WHERE doc_id = %s", (doc_id,))
