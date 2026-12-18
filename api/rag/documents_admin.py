"""Document reads and DELETE for the admin API (Story 2.6b).

Pure functions over injected dependencies (``db`` connection, ``SearchIndex``,
``ObjectStore``, clock) so every branch is testable offline. The routes only translate
``DocumentError`` into the ``ApiError`` envelope.

DELETE follows AD-5's reverse write order — Qdrant points, then the Supabase rows in one
transaction (including exactly one ``doc_events(event_type='delete')``), then the stored
object. A frozen-version member is never hard-deleted (AD-10): its points become
``retired`` and its row gains ``deleted_at`` (a tombstone) while chunks and the file stay.
A queued/running job blocks the delete with 409; an unknown or already-tombstoned
Document is 404. Storage removal is best-effort after the commit: the row is already
gone, and ``sync_check --purge-orphans`` is the later safety net.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from rag import messages_vi
from rag.contracts import (
    ApiErrorCode,
    DocumentDetail,
    DocumentSummary,
    JobStatusResponse,
    SearchCheckSummary,
)
from rag.effective import effective_status_at, today_ict
from rag.ports import (
    PRODUCTION_COLLECTION,
    ObjectStore,
    SearchIndex,
    collection_name,
)
from rag.upload import document_path

logger = logging.getLogger(__name__)

_DOCUMENT_COLUMNS = (
    "d.doc_id, d.law_id, d.title_vi, d.domain, d.effective_date, d.expiry_date, "
    "d.status, d.uploaded_by, d.uploaded_at, d.pages_unindexed, "
    "d.pages_unindexed_pages, d.doc_type, d.issued_date, d.replaced_by, d.succeeds_law_id"
)
_LIST_SQL = (
    f"SELECT {_DOCUMENT_COLUMNS} FROM public.documents d "
    "WHERE d.deleted_at IS NULL ORDER BY d.uploaded_at DESC, d.doc_id"
)
_DETAIL_SQL = (
    f"SELECT {_DOCUMENT_COLUMNS} FROM public.documents d "
    "WHERE d.doc_id = %s AND d.deleted_at IS NULL"
)
_LATEST_JOBS_SQL = (
    "SELECT DISTINCT ON (doc_id) doc_id, job_id, state FROM public.ingest_jobs "
    "WHERE doc_id = ANY(%s) ORDER BY doc_id, created_at DESC, job_id DESC"
)
# One verify run shares a checked_at (one transaction); ``max`` picks the latest run and
# ``bool_or`` makes the row warn when any question of that run warned.
_LATEST_CHECKS_SQL = (
    "WITH latest AS ("
    " SELECT doc_id, max(checked_at) AS checked_at FROM public.doc_search_checks"
    " WHERE doc_id = ANY(%s) GROUP BY doc_id"
    ") SELECT c.doc_id, max(c.summary_hits), max(c.summary_total), c.checked_at,"
    " bool_or(c.status = 'warn') FROM public.doc_search_checks c"
    " JOIN latest l ON l.doc_id = c.doc_id AND l.checked_at = c.checked_at"
    " GROUP BY c.doc_id, c.checked_at"
)
_EXISTS_SQL = (
    "SELECT 1 FROM public.documents WHERE doc_id = %s AND deleted_at IS NULL"
)
_BUSY_JOB_SQL = (
    "SELECT 1 FROM public.ingest_jobs "
    "WHERE doc_id = %s AND state IN ('queued', 'running') LIMIT 1"
)
_FROZEN_SQL = "SELECT 1 FROM public.corpus_version_docs WHERE doc_id = %s LIMIT 1"
_JOB_SQL = (
    "SELECT job_id, doc_id, state, stage, progress, failure_code, detail "
    "FROM public.ingest_jobs WHERE job_id = %s"
)


class DocumentError(Exception):
    """A business failure rendered by the route as the ``ApiError`` envelope."""

    def __init__(
        self,
        status_code: int,
        code: ApiErrorCode,
        *,
        retryable: bool = False,
        extra: dict[str, Any] | None = None,
        **message_fields: str,
    ) -> None:
        super().__init__(f"{status_code} {code.value}")
        self.status_code = status_code
        self.code = code
        self.retryable = retryable
        self.extra = extra or {}
        self.message_vi = messages_vi.message(code, **message_fields)


@dataclass(frozen=True)
class AdminDeps:
    conn: Any  # psycopg.Connection (typed loosely so fakes can stand in)
    store: ObjectStore
    index: SearchIndex | None
    clock: Callable[[], datetime]
    app_env: str = "dev"


def _now(deps: AdminDeps) -> datetime:
    now = deps.clock()
    return now if now.tzinfo is not None else now.replace(tzinfo=timezone.utc)


def _latest_jobs(conn: Any, doc_ids: list[UUID]) -> dict[UUID, tuple[UUID, str]]:
    if not doc_ids:
        return {}
    rows = conn.execute(_LATEST_JOBS_SQL, (doc_ids,)).fetchall()
    return {row[0]: (row[1], row[2]) for row in rows}


def _latest_checks(conn: Any, doc_ids: list[UUID]) -> dict[UUID, SearchCheckSummary]:
    if not doc_ids:
        return {}
    rows = conn.execute(_LATEST_CHECKS_SQL, (doc_ids,)).fetchall()
    return {
        row[0]: SearchCheckSummary(
            summary_hits=row[1],
            summary_total=row[2],
            checked_at=row[3],
            status="warn" if row[4] else "stable",
        )
        for row in rows
    }


def _summary(
    row: tuple,
    today,
    latest_job: tuple[UUID, str] | None,
    search_check: SearchCheckSummary | None,
) -> DocumentSummary:
    (
        doc_id,
        law_id,
        title_vi,
        domain,
        effective_date,
        expiry_date,
        status,
        uploaded_by,
        uploaded_at,
        pages_unindexed,
        _pages_unindexed_pages,
        _doc_type,
        _issued_date,
        _replaced_by,
        _succeeds_law_id,
    ) = row
    latest_job_id, latest_job_status = latest_job or (None, None)
    return DocumentSummary(
        doc_id=doc_id,
        law_id=law_id,
        title_vi=title_vi,
        domain=domain,
        effective_date=effective_date,
        expiry_date=expiry_date,
        effective_status=effective_status_at(effective_date, expiry_date, today),
        status=status,
        uploaded_by=uploaded_by,
        uploaded_at=uploaded_at,
        pages_unindexed=pages_unindexed,
        latest_job_id=latest_job_id,
        latest_job_status=latest_job_status,
        search_check=search_check,
    )


def list_documents(deps: AdminDeps) -> list[DocumentSummary]:
    """Every live Document, newest upload first, with its latest job and verify run."""
    rows = deps.conn.execute(_LIST_SQL).fetchall()
    doc_ids = [row[0] for row in rows]
    jobs = _latest_jobs(deps.conn, doc_ids)
    checks = _latest_checks(deps.conn, doc_ids)
    today = today_ict(_now(deps))
    return [
        _summary(row, today, jobs.get(row[0]), checks.get(row[0])) for row in rows
    ]


def get_document(deps: AdminDeps, doc_id: UUID) -> DocumentDetail:
    """One live Document with the detail-only fields; unknown/tombstoned is 404."""
    row = deps.conn.execute(_DETAIL_SQL, (doc_id,)).fetchone()
    if row is None:
        raise DocumentError(404, ApiErrorCode.document_not_found)
    today = today_ict(_now(deps))
    summary = _summary(
        row,
        today,
        _latest_jobs(deps.conn, [doc_id]).get(doc_id),
        _latest_checks(deps.conn, [doc_id]).get(doc_id),
    )
    return DocumentDetail(
        **summary.model_dump(),
        pages_unindexed_pages=list(row[10]),
        doc_type=row[11],
        issued_date=row[12],
        replaced_by=row[13],
        succeeds_law_id=row[14],
    )


def get_job(deps: AdminDeps, job_id: UUID) -> JobStatusResponse:
    """One ingest job; its row outlives the Document, so this still resolves after DELETE."""
    row = deps.conn.execute(_JOB_SQL, (job_id,)).fetchone()
    if row is None:
        raise DocumentError(404, ApiErrorCode.job_not_found)
    return JobStatusResponse(
        job_id=row[0],
        doc_id=row[1],
        state=row[2],
        stage=row[3],
        progress=row[4],
        failure_code=row[5],
        detail=row[6],
    )


def _target_collection(app_env: str) -> str:
    """Mirror ``rag.ingest.worker._production_collection``: one production collection."""
    if app_env == "prod":
        return PRODUCTION_COLLECTION
    return collection_name(app_env, "article_bc", "word")


def _delete_points(deps: AdminDeps, doc_id: UUID, collection: str) -> None:
    try:
        assert deps.index is not None
        deps.index.delete(collection, doc_id=doc_id)
    except Exception as exc:
        logger.warning("could not delete Qdrant points for %s: %s", doc_id, exc)
        raise DocumentError(500, ApiErrorCode.internal) from exc


def _retire_points(deps: AdminDeps, doc_id: UUID, collection: str) -> None:
    try:
        assert deps.index is not None
        deps.index.set_lifecycle(collection, "retired", doc_id=doc_id)
    except Exception as exc:
        logger.warning("could not retire Qdrant points for %s: %s", doc_id, exc)
        raise DocumentError(500, ApiErrorCode.internal) from exc


def _insert_delete_event(conn: Any, doc_id: UUID, actor: str) -> None:
    conn.execute(
        "INSERT INTO public.doc_events (doc_id, event_type, actor) "
        "VALUES (%s, 'delete', %s)",
        (doc_id, actor),
    )


def _tombstone(deps: AdminDeps, doc_id: UUID, collection: str, actor: str) -> None:
    """A frozen-version member: retire its points, date its row, keep rows and file."""
    _retire_points(deps, doc_id, collection)
    try:
        cursor = deps.conn.execute(
            "UPDATE public.documents SET deleted_at = %s "
            "WHERE doc_id = %s AND deleted_at IS NULL",
            (_now(deps), doc_id),
        )
        if cursor.rowcount == 0:
            deps.conn.rollback()
            raise DocumentError(404, ApiErrorCode.document_not_found)
        _insert_delete_event(deps.conn, doc_id, actor)
        deps.conn.commit()
    except DocumentError:
        raise
    except Exception:
        deps.conn.rollback()
        raise


def _delete_rows(deps: AdminDeps, doc_id: UUID, actor: str) -> None:
    """The AD-13 delete order, one transaction, ending with the single audit event."""
    conn = deps.conn
    try:
        conn.execute("DELETE FROM public.doc_search_checks WHERE doc_id = %s", (doc_id,))
        conn.execute("DELETE FROM public.doc_events WHERE doc_id = %s", (doc_id,))
        conn.execute(
            "DELETE FROM public.chunk_terms WHERE chunk_id IN "
            "(SELECT chunk_id FROM public.chunks WHERE doc_id = %s)",
            (doc_id,),
        )
        conn.execute("DELETE FROM public.chunks WHERE doc_id = %s", (doc_id,))
        cursor = conn.execute("DELETE FROM public.documents WHERE doc_id = %s", (doc_id,))
        if cursor.rowcount == 0:
            conn.rollback()
            raise DocumentError(404, ApiErrorCode.document_not_found)
        _insert_delete_event(conn, doc_id, actor)
        conn.commit()
    except DocumentError:
        raise
    except Exception:
        conn.rollback()
        raise


def _remove_object(deps: AdminDeps, doc_id: UUID) -> None:
    try:
        deps.store.remove([document_path(doc_id)])
    except Exception as exc:
        logger.warning("could not remove stored object for %s: %s", doc_id, exc)


def delete_document(deps: AdminDeps, doc_id: UUID, *, actor: str) -> None:
    """Delete or tombstone a Document; the route answers 204 on return."""
    if deps.conn.execute(_EXISTS_SQL, (doc_id,)).fetchone() is None:
        raise DocumentError(404, ApiErrorCode.document_not_found)
    if deps.conn.execute(_BUSY_JOB_SQL, (doc_id,)).fetchone() is not None:
        raise DocumentError(409, ApiErrorCode.job_running)
    if deps.index is None:
        raise DocumentError(500, ApiErrorCode.internal)
    collection = _target_collection(deps.app_env)
    frozen = deps.conn.execute(_FROZEN_SQL, (doc_id,)).fetchone() is not None
    if frozen:
        _tombstone(deps, doc_id, collection, actor)
        return
    _delete_points(deps, doc_id, collection)
    _delete_rows(deps, doc_id, actor)
    _remove_object(deps, doc_id)
