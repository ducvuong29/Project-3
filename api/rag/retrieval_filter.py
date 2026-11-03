"""Config-driven retrieval constraints, independent of the search adapter."""
from datetime import date

from rag.config import RungConfig
from rag.ports import SearchFilter


def build_filter(config: RungConfig, question_date: date, domain: str | None) -> SearchFilter:
    return SearchFilter(
        window_date=question_date if config.features.version_select else None,
        domain=domain,
    )
