"""The article read model behind ``GET /v1/articles/{chunk_id}`` (Story 3.12a).

``chunks.text`` is stored as one line (the chunker joins lines with spaces), so a Khoan start
can only be recognised as a token boundary. ``locate_clause`` never guesses: any ambiguity
yields ``None`` and the viewer simply shows no highlight.
"""
from __future__ import annotations

import logging
import re
from datetime import date
from typing import Any
from uuid import UUID

from rag.citations import normalize_clause
from rag.contracts import ArticleResponse, ClauseSpan
from rag.effective import effective_status_at
from rag.ports import ObjectStore
from rag.source_kind import SOURCE_KIND_HTML
from rag.text import nfc
from rag.upload import document_path

logger = logging.getLogger(__name__)

PDF_URL_TTL_SECONDS = 300

# ``N.`` (1-3 digits, as the chunker's _RE_KHOAN) followed by whitespace and a non-space.
_KHOAN_TOKEN = re.compile(r"(?<!\w)(\d{1,3})\.(?=\s+\S)")
_PUNCT_BEFORE = re.compile(r"[:.;]\s+\Z")

_SQL = """
SELECT c.chunk_id, c.doc_id, c.article_ids, c.article_title, c.text, c.start_page,
       d.law_id, d.title_vi, d.effective_date, d.expiry_date, d.source_kind, d.source_url
FROM public.chunks AS c
JOIN public.documents AS d ON d.doc_id = c.doc_id
WHERE c.chunk_id = %s AND d.deleted_at IS NULL AND d.status <> 'processing'
"""


def _heading_end(text: str, article_id: str, article_title: str | None) -> int | None:
    """End offset of ``Điều {id}. {title}``, or ``None`` when the text does not start with it."""
    prefix = f"Điều {article_id}"
    if not text.startswith(prefix):
        return None
    rest = text[len(prefix) : len(prefix) + 1]
    if rest and (rest.isalnum() or rest == "_"):
        return None  # "Điều 8" must not match "Điều 81"
    if article_title:
        heading = f"{prefix}. {article_title}"
        if text.startswith(heading):
            return len(heading)
    return len(prefix)


def locate_clause(
    text: str,
    clause: str | None,
    article_ids: list[str] | tuple[str, ...],
    article_title: str | None = None,
) -> ClauseSpan | None:
    """The span of Khoan ``clause`` in ``text``, or ``None`` when it cannot be located safely."""
    clause_id = normalize_clause(nfc(clause) if clause else clause)
    if clause_id is None or len(article_ids) != 1:
        return None
    heading_end = _heading_end(text, article_ids[0], article_title)
    if heading_end is None:
        return None
    number = int(clause_id[1:])
    starts: dict[int, list[int]] = {}
    for match in _KHOAN_TOKEN.finditer(text, heading_end):
        start = match.start()
        before = text[max(0, start - 32) : start]  # bounded tail: no quadratic prefix copies
        at_heading_end = start - heading_end <= 32 and not text[heading_end:start].strip()
        if at_heading_end or _PUNCT_BEFORE.search(before):
            starts.setdefault(int(match[1]), []).append(start)
    own = starts.get(number, [])
    if len(own) != 1:
        return None
    begin = own[0]
    following = [s for s in starts.get(number + 1, []) if s > begin]
    if len(following) > 1:
        return None
    end = following[0] if following else len(text)
    return ClauseSpan(clause_id=clause_id, start_char=begin, end_char=end)


def load_article(
    conn: Any, store: ObjectStore, chunk_id: UUID, clause: str | None, today: date
) -> ArticleResponse | None:
    """The article for ``chunk_id``, or ``None`` when it is missing, deleted or still processing.

    Raises :class:`rag.ports.ObjectStoreUnavailable` when a PDF URL cannot be signed (PDF documents only)."""
    row = conn.execute(_SQL, (chunk_id,)).fetchone()
    if row is None:
        return None
    (chunk, doc_id, article_ids, title, text, start_page,
     law_id, title_vi, effective_date, expiry_date, source_kind, source_url) = row
    article_ids = list(article_ids)
    # HTML-sourced documents have no stored PDF: the citation opens the official page instead.
    pdf_url = (
        None
        if source_kind == SOURCE_KIND_HTML
        else f"{store.signed_download_url(document_path(doc_id), expires_seconds=PDF_URL_TTL_SECONDS)}#page={start_page}"
    )
    response = ArticleResponse(
        chunk_id=chunk,
        doc_id=doc_id,
        law_id=law_id,
        article_ids=article_ids,
        article_title=title,
        doc_number=law_id,
        title_vi=title_vi,
        effective_date=effective_date,
        expiry_date=expiry_date,
        effective_status=effective_status_at(effective_date, expiry_date, today),
        text=text,
        source_kind=source_kind,
        source_url=source_url,
        pdf_url=pdf_url,
    )
    span = locate_clause(response.text, clause, article_ids, response.article_title)
    if span is not None and span.end_char > len(response.text):
        logger.warning(
            "article.clause_span_invalid chunk_id=%s clause=%s start=%s end=%s text_len=%s",
            chunk_id, clause, span.start_char, span.end_char, len(response.text),
        )
        span = None
    return response.model_copy(update={"clause_span": span})
