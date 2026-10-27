"""Admin/editor document upload routes (Story 2.6a): upload-url, POST, check.

Every route is guarded by ``require_admin`` at the router level; editor and admin behave
identically. Business failures are raised by ``rag.upload`` as ``UploadError`` and
rendered here as the ``{code, message_vi, retryable}`` envelope.
"""

from __future__ import annotations

from typing import Any, NoReturn

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse

from app.deps.auth import Caller, require_admin
from app.deps.services import Services, get_services
from app.errors import ApiErrorResponse
from rag import upload
from rag.contracts import (
    DocumentCreateRequest,
    DocumentCreateResponse,
    ExistingDocument,
    LawCheckResponse,
    UploadUrlRequest,
    UploadUrlResponse,
)

router = APIRouter(prefix="/v1", tags=["documents"], dependencies=[Depends(require_admin)])


def _raise(error: upload.UploadError) -> NoReturn:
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
