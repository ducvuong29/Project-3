"""A missing reranker configuration degrades retrieval instead of failing asks."""
from rag.model_ports import RerankUnavailable


class UnavailableReranker:
    def __init__(self, reason: str) -> None:
        self.reason = reason

    def rerank(self, request):
        raise RerankUnavailable(self.reason)
