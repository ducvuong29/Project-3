"""The documents upload service (Story 2.6a): issue a signed URL, then create the document.

Pure functions over injected dependencies (``db`` connection, ``ObjectStore``,
``StorageQuota``, clock, best-effort trigger) so every branch is testable offline.
The validation order is pinned by the story:

1. metadata (first missing field, then the metadata rules),
2. the ``upload_urls`` row (missing/expired/consumed),
3. the storage-quota probe (507 with zero rows),
4. the stored object (missing → ``upload_missing``) and its byte size against
   ``MAX_FILE_BYTES`` / the pinned ``file_size``,
5. the recomputed SHA-256,
6. duplicate content,
7. the live ``law_id`` / replacement target,
8. the succession target (no claim, no document rows, no object delete on failure).
Each consuming outcome — hash mismatch, duplicate, the replacement/exists 409s and the
successful write — claims the single-use ``consumed_at`` first; a lost claim is
``upload_url_consumed`` and keeps the object the winner needs.
then one transaction: ``documents(status='processing')`` + ``ingest_jobs(state='queued')``;
the trigger runs afterwards and its failure is ignored.

Uploads only ever live at ``documents/{doc_id}.pdf`` in the configured bucket: the fetch
stage, 2.3b cleanup and the orphan purge know no other key.
"""

from __future__ import annotations

import hashlib
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb

from rag import messages_vi
from rag.contracts import (
    ApiErrorCode,
    DocType,
    DocumentCreateRequest,
    ExistingDocument,
    UploadUrlRequest,
)
from rag.ingest.parse import MAX_FILE_BYTES
from rag.ports import (
    ObjectStore,
    ObjectStoreUnavailable,
    StorageQuota,
    StorageQuotaUnavailable,
)

logger = logging.getLogger(__name__)

DOCUMENT_PREFIX = "documents"
UPLOAD_TTL = timedelta(hours=2)
_SHA256_HEX = re.compile(r"[0-9a-fA-F]{64}")
_REQUIRED_METADATA = (
    "doc_id",
    "law_id",
    "title_vi",
    "domain",
    "doc_type",
    "issued_date",
    "effective_date",
)
_REQUIRED_UPLOAD = ("file_name", "file_size", "content_hash")


class UploadError(Exception):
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


@dataclass
class UploadDeps:
    conn: Any  # psycopg.Connection (typed loosely so fakes can stand in)
    store: ObjectStore
    quota: StorageQuota
    clock: Callable[[], datetime]
    trigger: Callable[[], Any] | None = None


@dataclass(frozen=True)
class IssuedUpload:
    doc_id: UUID
    upload_url: str
    expires_at: datetime


@dataclass(frozen=True)
class QueuedDocument:
    job_id: UUID


@dataclass(frozen=True)
class DuplicateDocument:
    document: ExistingDocument


@dataclass(frozen=True)
class _Metadata:
    doc_id: UUID
    law_id: str
    title_vi: str
    domain: str
    doc_type: str
    issued_date: date
    effective_date: date
    expiry_date: date | None
    replaced_by: str | None
    succeeds_law_id: str | None
    succeeds_expiry_date: date | None
    replaces_doc_id: UUID | None
    test_questions: list[dict[str, str]] = field(default_factory=list)


def document_path(doc_id: UUID) -> str:
    return f"{DOCUMENT_PREFIX}/{doc_id}.pdf"


def _now(deps: UploadDeps) -> datetime:
    now = deps.clock()
    return now if now.tzinfo is not None else now.replace(tzinfo=timezone.utc)


def _required(model: Any, names: tuple[str, ...]) -> None:
    for name in names:
        value = getattr(model, name)
        if value is None or (isinstance(value, str) and not value.strip()):
            raise UploadError(
                422, ApiErrorCode.missing_field, field=name
            )


def _date(raw: str | None) -> date | None:
    if raw is None or not raw.strip():
        return None
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw.strip()):
        raise UploadError(422, ApiErrorCode.invalid_date)
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        raise UploadError(422, ApiErrorCode.invalid_date) from None


def _text(raw: str | None) -> str:
    return (raw or "").strip()


def _metadata(request: DocumentCreateRequest) -> _Metadata:
    _required(request, _REQUIRED_METADATA)
    if "effective_status" in request.model_fields_set:
        raise UploadError(422, ApiErrorCode.effective_status_not_allowed)
    doc_type = _text(request.doc_type)
    try:
        DocType(doc_type)
    except ValueError:
        raise UploadError(422, ApiErrorCode.invalid_doc_type) from None
    issued_date = _date(request.issued_date)
    effective_date = _date(request.effective_date)
    assert issued_date is not None and effective_date is not None  # required above
    expiry_date = _date(request.expiry_date)
    if expiry_date is not None and expiry_date <= effective_date:
        raise UploadError(422, ApiErrorCode.expiry_before_effective)
    replaced_by = _text(request.replaced_by) or None
    if replaced_by is not None and expiry_date is None:
        raise UploadError(422, ApiErrorCode.replaced_by_requires_expiry)
    succeeds_law_id = _text(request.succeeds_law_id) or None
    succeeds_expiry_date = _date(request.succeeds_expiry_date)
    if request.replaces_doc_id is not None and succeeds_law_id is not None:
        raise UploadError(422, ApiErrorCode.conflicting_intent)
    if succeeds_law_id is not None and succeeds_expiry_date is None:
        raise UploadError(422, ApiErrorCode.succeeds_law_requires_expiry)
    if succeeds_law_id is None and succeeds_expiry_date is not None:
        raise UploadError(422, ApiErrorCode.invalid_succeeds_pair)
    if succeeds_expiry_date is not None and succeeds_expiry_date < effective_date:
        raise UploadError(422, ApiErrorCode.expiry_before_effective)
    return _Metadata(
        doc_id=request.doc_id,
        law_id=_text(request.law_id),
        title_vi=_text(request.title_vi),
        domain=_text(request.domain),
        doc_type=doc_type,
        issued_date=issued_date,
        effective_date=effective_date,
        expiry_date=expiry_date,
        replaced_by=replaced_by,
        succeeds_law_id=succeeds_law_id,
        succeeds_expiry_date=succeeds_expiry_date,
        replaces_doc_id=request.replaces_doc_id,
        test_questions=[question.model_dump() for question in request.test_questions],
    )


def _ensure_quota(deps: UploadDeps) -> None:
    try:
        full = deps.quota.is_full()
    except StorageQuotaUnavailable as exc:
        logger.warning("storage quota probe unavailable; failing open: %s", exc)
        return
    if full:
        raise UploadError(507, ApiErrorCode.storage_full)


# --------------------------------------------------------------------------- issue URL


def issue_upload_url(
    deps: UploadDeps, request: UploadUrlRequest, *, created_by: str
) -> IssuedUpload:
    """Validate the declaration, probe quota, and record a 2-hour signed-URL row."""
    _required(request, _REQUIRED_UPLOAD)
    file_name = _text(request.file_name)
    if not file_name.lower().endswith(".pdf"):
        raise UploadError(422, ApiErrorCode.invalid_file_type)
    file_size = request.file_size
    if file_size is None or file_size < 1:
        raise UploadError(422, ApiErrorCode.invalid_file_size)
    if file_size > MAX_FILE_BYTES:
        raise UploadError(422, ApiErrorCode.file_too_large)
    content_hash = _text(request.content_hash)
    if not _SHA256_HEX.fullmatch(content_hash):
        raise UploadError(422, ApiErrorCode.invalid_content_hash)

    _ensure_quota(deps)

    doc_id = uuid4()
    now = _now(deps)
    expires_at = now + UPLOAD_TTL
    try:
        upload_url = deps.store.signed_upload_url(
            document_path(doc_id), expires_seconds=int(UPLOAD_TTL.total_seconds())
        )
    except ObjectStoreUnavailable as exc:
        raise UploadError(
            503, ApiErrorCode.internal, retryable=True
        ) from exc
    try:
        deps.conn.execute(
            "INSERT INTO public.upload_urls "
            "(doc_id, file_name, file_size, content_hash, expires_at, created_by) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (doc_id, file_name, file_size, content_hash.lower(), expires_at, created_by),
        )
        deps.conn.commit()
    except Exception:
        deps.conn.rollback()
        raise
    return IssuedUpload(doc_id=doc_id, upload_url=upload_url, expires_at=expires_at)


# --------------------------------------------------------------------- create document


def _upload_record(conn: Any, doc_id: UUID) -> tuple | None:
    return conn.execute(
        "SELECT file_name, file_size, content_hash, expires_at, consumed_at "
        "FROM public.upload_urls WHERE doc_id = %s",
        (doc_id,),
    ).fetchone()


def _claim(conn: Any, doc_id: UUID, now: datetime) -> bool:
    """Atomically consume the single-use URL; False means another POST won."""
    cursor = conn.execute(
        "UPDATE public.upload_urls SET consumed_at = %s "
        "WHERE doc_id = %s AND consumed_at IS NULL RETURNING doc_id",
        (now, doc_id),
    )
    if cursor.rowcount == 0:
        return False
    conn.commit()
    return True


def _consume(conn: Any, doc_id: UUID, now: datetime) -> None:
    """Claim the URL for a terminal outcome; a lost claim raises before any delete."""
    if not _claim(conn, doc_id, now):
        raise UploadError(422, ApiErrorCode.upload_url_consumed)


def _delete_object(deps: UploadDeps, doc_id: UUID) -> None:
    try:
        deps.store.remove([document_path(doc_id)])
    except ObjectStoreUnavailable as exc:
        logger.warning("could not delete upload object for %s: %s", doc_id, exc)


def _existing_document(conn: Any, law_id: str) -> ExistingDocument | None:
    row = conn.execute(
        "SELECT doc_id, title_vi, status FROM public.documents "
        "WHERE law_id = %s AND deleted_at IS NULL "
        "ORDER BY (status = 'ready') DESC, uploaded_at DESC NULLS LAST, doc_id LIMIT 1",
        (law_id,),
    ).fetchone()
    return None if row is None else ExistingDocument(doc_id=row[0], title_vi=row[1], status=row[2])


def check_law_id(deps: UploadDeps, law_id: str) -> ExistingDocument | None:
    """The live document that already owns ``law_id``, ready first (UI pre-check)."""
    if not law_id.strip():
        return None
    return _existing_document(deps.conn, law_id.strip())


def create_document(
    deps: UploadDeps, request: DocumentCreateRequest, *, uploaded_by: str
) -> QueuedDocument | DuplicateDocument:
    """Validate, deduplicate, and queue the ingest job; 202 semantics live in the route."""
    meta = _metadata(request)
    now = _now(deps)
    record = _upload_record(deps.conn, meta.doc_id)
    if record is None:
        raise UploadError(422, ApiErrorCode.upload_missing)
    file_name, file_size, content_hash, expires_at, consumed_at = record
    expires_at = expires_at if expires_at.tzinfo else expires_at.replace(tzinfo=timezone.utc)
    if now >= expires_at:
        raise UploadError(422, ApiErrorCode.upload_missing)
    if consumed_at is not None:
        raise UploadError(422, ApiErrorCode.upload_url_consumed)

    _ensure_quota(deps)

    path = document_path(meta.doc_id)
    try:
        data = deps.store.download(path)
    except ObjectStoreUnavailable:
        raise UploadError(422, ApiErrorCode.upload_missing) from None

    if len(data) > MAX_FILE_BYTES:
        _delete_object(deps, meta.doc_id)
        raise UploadError(422, ApiErrorCode.file_too_large)
    if len(data) != file_size:
        _delete_object(deps, meta.doc_id)
        raise UploadError(422, ApiErrorCode.file_size_mismatch)

    if hashlib.sha256(data).hexdigest() != str(content_hash).lower():
        _consume(deps.conn, meta.doc_id, now)
        _delete_object(deps, meta.doc_id)
        raise UploadError(422, ApiErrorCode.content_hash_mismatch)

    duplicate = _existing_document_by_hash(deps.conn, str(content_hash).lower())
    if duplicate is not None:
        _consume(deps.conn, meta.doc_id, now)
        _delete_object(deps, meta.doc_id)
        return DuplicateDocument(document=duplicate)

    existing = _existing_document(deps.conn, meta.law_id)
    if meta.replaces_doc_id is not None:
        target = deps.conn.execute(
            "SELECT law_id FROM public.documents WHERE doc_id = %s AND deleted_at IS NULL",
            (meta.replaces_doc_id,),
        ).fetchone()
        if target is None or target[0] != meta.law_id:
            _consume(deps.conn, meta.doc_id, now)
            _delete_object(deps, meta.doc_id)
            raise UploadError(409, ApiErrorCode.invalid_replacement)
    elif existing is not None:
        _consume(deps.conn, meta.doc_id, now)
        _delete_object(deps, meta.doc_id)
        raise UploadError(
            409,
            ApiErrorCode.document_exists,
            extra={"existing": existing.model_dump(mode="json")},
        )

    if meta.succeeds_law_id is not None:
        target = deps.conn.execute(
            "SELECT law_id FROM public.documents WHERE law_id = %s "
            "AND status = 'ready' AND deleted_at IS NULL LIMIT 1",
            (meta.succeeds_law_id,),
        ).fetchone()
        if target is None or target[0] == meta.law_id:
            raise UploadError(422, ApiErrorCode.succeeds_law_not_found)

    _consume(deps.conn, meta.doc_id, now)
    try:
        deps.conn.execute(
            "INSERT INTO public.documents "
            "(doc_id, law_id, source_file, title_vi, domain, doc_type, issued_date, "
            "effective_date, expiry_date, replaced_by, succeeds_law_id, content_hash, "
            "status, uploaded_by, uploaded_at, file_name, file_size) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'processing', %s, %s, %s, %s)",
            (
                meta.doc_id, meta.law_id, file_name, meta.title_vi, meta.domain,
                meta.doc_type, meta.issued_date, meta.effective_date, meta.expiry_date,
                meta.replaced_by, meta.succeeds_law_id, str(content_hash).lower(),
                uploaded_by, now, file_name, file_size,
            ),
        )
    except psycopg.errors.UniqueViolation:
        # A concurrent upload of the same bytes won the unique content-hash index.
        deps.conn.rollback()
        duplicate = _existing_document_by_hash(deps.conn, str(content_hash).lower())
        if duplicate is None:
            raise
        _delete_object(deps, meta.doc_id)
        return DuplicateDocument(document=duplicate)
    try:
        job_id = deps.conn.execute(
            "INSERT INTO public.ingest_jobs "
            "(doc_id, state, test_questions, replaces_doc_id, succeeds_law_id, succeeds_expiry_date) "
            "VALUES (%s, 'queued', %s, %s, %s, %s) RETURNING job_id",
            (
                meta.doc_id,
                Jsonb(meta.test_questions),
                meta.replaces_doc_id,
                meta.succeeds_law_id,
                meta.succeeds_expiry_date,
            ),
        ).fetchone()[0]
        deps.conn.commit()
    except Exception:
        deps.conn.rollback()
        raise

    if deps.trigger is not None:
        try:
            deps.trigger()
        except Exception as exc:  # best-effort by contract; the row stays queued
            logger.warning("ingest trigger failed: %s: %s", type(exc).__name__, exc)
    return QueuedDocument(job_id=job_id)


def _existing_document_by_hash(conn: Any, content_hash: str) -> ExistingDocument | None:
    row = conn.execute(
        "SELECT doc_id, title_vi, status FROM public.documents "
        "WHERE content_hash = %s AND deleted_at IS NULL LIMIT 1",
        (content_hash,),
    ).fetchone()
    return None if row is None else ExistingDocument(doc_id=row[0], title_vi=row[1], status=row[2])
