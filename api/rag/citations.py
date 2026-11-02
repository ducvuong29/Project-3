"""Citation display strings (Story 3.8 refines this module)."""
from __future__ import annotations

from rag.text import nfc


def format_citation(article_id: str, title_vi: str, law_id: str) -> str:
    return nfc(f"Điều {article_id}, {title_vi} ({law_id})")
