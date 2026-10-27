"""The public domain catalogue route (Story 2.6b); no guard, no auth."""

from fastapi import APIRouter, Depends

from app.deps.services import Services, get_services
from rag import domains
from rag.contracts import DomainsResponse

router = APIRouter(prefix="/v1", tags=["domains"])


@router.get("/domains", response_model=DomainsResponse)
def get_domains(services: Services = Depends(get_services)) -> DomainsResponse:
    """The 13 seeded values with their labels and the live corpus build date."""
    return DomainsResponse(
        domains=domains.list_domains(),
        corpus_as_of=domains.corpus_as_of(services.deps.conn),
    )
