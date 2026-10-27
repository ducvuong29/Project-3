"""Admin/editor document routes: upload (2.6a), list/detail/jobs/delete (2.6b).

Every route is guarded by ``require_admin`` at the router level; editor and admin behave
identically. Business failures are raised by ``rag.upload``/``rag.documents_admin`` and
rendered here as the ``{code, message_vi, retryable}`` envelope.
"""

from __future__ import annotations

from typing import Any, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import JSONResponse

from app.deps.auth import Caller, require_admin
from app.deps.services import Services, get_services
from app.errors import ApiErrorResponse
from rag import documents_admin, upload
from rag.contracts import (
    DocumentCreateRequest,
    DocumentCreateResponse,
    DocumentDetail,
    DocumentListResponse,
    ExistingDocument,
    JobStatusResponse,
    LawCheckResponse,
    UploadUrlRequest,
    UploadUrlResponse,
)

router = APIRouter(prefix="/v1", tags=["documents"], dependencies=[Depends(require_admin)])


def _raise(error: upload.UploadError | documents_admin.DocumentError) -> NoReturn:
    raise ApiErrorResponse(
        error.status_code,
        error.code,
        retryable=error.retryable,
        message_vi=error.message_vi,
        extra=error.extra,
    )


@router.post("/documents/upload-url", response_model=UploadUrlResponse)
def issue_upload_url(
    body: UploadUrlRequest,
    caller: Caller = Depends(require_admin),
    services: Services = Depends(get_services),
) -> UploadUrlResponse:
    """Issue a 2-hour signed URL for ``documents/{doc_id}.pdf`` and record it."""
    try:
        issued = upload.issue_upload_url(
            services.deps, body, created_by=caller.email or caller.user_id
        )
    except upload.UploadError as exc:
        _raise(exc)
    return UploadUrlResponse(
        doc_id=issued.doc_id, upload_url=issued.upload_url, expires_at=issued.expires_at
    )


@router.post(
    "/documents",
    status_code=202,
    response_model=DocumentCreateResponse,
    responses={
        200: {
            "model": ExistingDocument,
            "description": "The same bytes are already a live document (object deleted, nothing queued).",
        }
    },
)
def create_document(
    body: DocumentCreateRequest,
    caller: Caller = Depends(require_admin),
    services: Services = Depends(get_services),
) -> Any:
    """Validate the uploaded object and queue the ingest job (202), or deduplicate (200)."""
    try:
        outcome = upload.create_document(
            services.deps, body, uploaded_by=caller.email or caller.user_id
        )
    except upload.UploadError as exc:
        _raise(exc)
    if isinstance(outcome, upload.DuplicateDocument):
        return JSONResponse(
            status_code=200, content=outcome.document.model_dump(mode="json")
        )
    return DocumentCreateResponse(job_id=outcome.job_id)


@router.get("/documents/check", response_model=LawCheckResponse)
def check_document(
    law_id: str = Query(description="The law number to look up"),
    services: Services = Depends(get_services),
) -> LawCheckResponse:
    """The live document that already owns ``law_id``, if any (UI pre-check)."""
    return LawCheckResponse(existing=upload.check_law_id(services.deps, law_id))


@router.get("/documents", response_model=DocumentListResponse)
def list_documents(
    services: Services = Depends(get_services),
) -> DocumentListResponse:
    """Every live Document, newest upload first (deleted Documents never appear)."""
    return DocumentListResponse(documents=documents_admin.list_documents(services.admin))


@router.get("/documents/{doc_id}", response_model=DocumentDetail)
def get_document(
    doc_id: UUID,
    services: Services = Depends(get_services),
) -> DocumentDetail:
    """One live Document; unknown or tombstoned is 404 ``document_not_found``."""
    try:
        return documents_admin.get_document(services.admin, doc_id)
    except documents_admin.DocumentError as exc:
        _raise(exc)


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
def get_job(
    job_id: UUID,
    services: Services = Depends(get_services),
) -> JobStatusResponse:
    """One ingest job; its row outlives the Document it created."""
    try:
        return documents_admin.get_job(services.admin, job_id)
    except documents_admin.DocumentError as exc:
        _raise(exc)


@router.delete("/documents/{doc_id}", status_code=204, response_class=Response)
def delete_document(
    doc_id: UUID,
    caller: Caller = Depends(require_admin),
    services: Services = Depends(get_services),
) -> Response:
    """Delete or tombstone a Document (Qdrant -> Supabase -> Storage, one audit event)."""
    try:
        documents_admin.delete_document(
            services.admin, doc_id, actor=caller.email or caller.user_id
        )
    except documents_admin.DocumentError as exc:
        _raise(exc)
    return Response(status_code=204)
