"""The public article route (Story 3.12a); no guard, no auth."""

import logging
from uuid import UUID

from fastapi import APIRouter, Depends

from app.deps.services import Services, get_services
from app.errors import ApiErrorResponse, unavailable
from rag import articles
from rag.contracts import ApiErrorCode, ArticleResponse
from rag.effective import today_ict
from rag.ports import ObjectStoreUnavailable

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["articles"])


@router.get("/articles/{chunk_id}", response_model=ArticleResponse)
def get_article(
    chunk_id: UUID,
    clause: str | None = None,
    services: Services = Depends(get_services),
) -> ArticleResponse:
    """A cited Article with its status today, the highlighted Khoan span and a signed PDF URL."""
    try:
        article = articles.load_article(
            services.deps.conn,
            services.deps.store,
            chunk_id,
            clause,
            today_ict(services.deps.clock()),
        )
    except ObjectStoreUnavailable as exc:
        # Type only: the message may carry a URL or token.
        logger.warning("article.pdf_sign_failed chunk_id=%s error=%s", chunk_id, type(exc).__name__)
        raise unavailable() from exc
    if article is None:
        raise ApiErrorResponse(404, ApiErrorCode.article_not_found)
    return article
