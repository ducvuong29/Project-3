"""Admin review queue for crawled portal documents (B4).

Guarded by ``require_admin`` at the router level (editor and admin behave identically).
Bulk approve/reject answer 200 with one result per candidate; a business failure of one
item never fails the batch. ``/facets`` and the POST verbs are declared before
``/{candidate_id}`` so they are never captured as an id.
"""

from __future__ import annotations

from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.deps.auth import Caller, require_admin
from app.deps.services import Services, get_services
from app.errors import ApiErrorResponse
from rag import crawl_review
from rag.contracts import (
    ApiErrorCode,
    CandidateApproveRequest,
    CandidateBatchResponse,
    CandidateRejectRequest,
    CrawlCandidateDetail,
    CrawlCandidateFacets,
    CrawlCandidateListResponse,
)

router = APIRouter(
    prefix="/v1/admin/crawl-candidates",
    tags=["crawl-candidates"],
    dependencies=[Depends(require_admin)],
)


@router.get("", response_model=CrawlCandidateListResponse)
def list_candidates(
    q: str | None = Query(default=None, max_length=200, description="Search law_id / title"),
    status: Literal["pending", "approved", "rejected", "ingested", "failed", "all"] = "pending",
    domain: str | None = None,
    doc_type: str | None = None,
    agency: str | None = None,
    issued_from: date | None = None,
    issued_to: date | None = None,
    already_in_corpus: bool | None = None,
    sort: crawl_review.Sort = "issue_date_desc",
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    services: Services = Depends(get_services),
) -> CrawlCandidateListResponse:
    """Candidates (metadata only, no full text) matching the filters, plus the total."""
    return crawl_review.list_candidates(
        services.deps.conn,
        crawl_review.ListQuery(
            q=q, status=status, domain=domain, doc_type=doc_type, agency=agency,
            issued_from=issued_from, issued_to=issued_to,
            already_in_corpus=already_in_corpus, sort=sort, limit=limit, offset=offset,
        ),
    )


@router.get("/facets", response_model=CrawlCandidateFacets)
def candidate_facets(services: Services = Depends(get_services)) -> CrawlCandidateFacets:
    """Distinct values with counts for the filter dropdowns."""
    return crawl_review.get_facets(services.deps.conn)


@router.post("/approve", response_model=CandidateBatchResponse)
def approve_candidates(
    body: CandidateApproveRequest,
    caller: Caller = Depends(require_admin),
    services: Services = Depends(get_services),
) -> CandidateBatchResponse:
    """Approve pending candidates: document + ingest job each, then trigger the worker."""
    if body.domain is not None and body.domain not in crawl_review.DOMAINS:
        raise ApiErrorResponse(422, ApiErrorCode.invalid_domain)
    return CandidateBatchResponse(
        results=crawl_review.approve_candidates(
            services.deps,
            body.candidate_ids,
            body.domain,
            actor=caller.email or caller.user_id,
            replace=body.replace,
        )
    )


@router.post("/reject", response_model=CandidateBatchResponse)
def reject_candidates(
    body: CandidateRejectRequest,
    caller: Caller = Depends(require_admin),
    services: Services = Depends(get_services),
) -> CandidateBatchResponse:
    """Reject pending candidates (they are not re-queued unless the portal updates them)."""
    return CandidateBatchResponse(
        results=crawl_review.reject_candidates(
            services.deps.conn,
            body.candidate_ids,
            reason=body.reason,
            actor=caller.email or caller.user_id,
            now=services.deps.clock(),
        )
    )


@router.get("/{candidate_id}", response_model=CrawlCandidateDetail)
def get_candidate(
    candidate_id: UUID, services: Services = Depends(get_services)
) -> CrawlCandidateDetail:
    """One candidate with a relations summary and a plain-text preview (never HTML)."""
    try:
        return crawl_review.get_candidate(services.deps.conn, services.deps.store, candidate_id)
    except crawl_review.CandidateNotFound:
        raise ApiErrorResponse(404, ApiErrorCode.candidate_not_found) from None
