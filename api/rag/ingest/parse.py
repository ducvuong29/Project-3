"""The single ingest parse entry point: gate, extract, clean, index.

Order matters and is deliberate:

1. File size in bytes, checked on the same opened handle that is parsed (no
   ``stat``/open race).
2. Open the PDF, reject encrypted files, and read the page count (zero pages -> a
   ``no_articles_found`` job failure).
3. One sorted text extraction per page. The text-layer gate classifies those same
   extracted lines (no second extraction): a truly blank page has no
   non-whitespace text and no images; a page has a text layer with at least
   :data:`~rag.ingest.check_pdf.MIN_TEXT_LAYER_CHARS` non-whitespace characters.
   Accept iff at least 90% of non-blank pages have a text layer.
4. Only after the gate decision: remove ``=====PAGE n=====`` markers, footnote
   blocks (before header/footer removal, so a repeated separator is not consumed
   as a footer first), then repeated headers/footers.
5. Build the :class:`ArticleIndex`; zero articles is a ``no_articles_found``
   failure.

Every failure is an :class:`IngestFailure` carrying a job failure code (never an
HTTP code); no raw exception escapes :func:`parse_pdf`.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from rag.text import nfc

from .article_index import (
    RE_APPENDIX,
    RE_ARTICLE,
    RE_ARTICLE_BARE,
    RE_CHAPTER,
    RE_DIEU_ALONE,
    RE_PART,
    RE_SECTION,
    RE_SUBSECTION,
    ArticleIndex,
    index_lines,
    remove_headers_footers,
)
from .check_pdf import MIN_TEXT_LAYER_CHARS

# 50 MiB, pinned by the API contract.
MAX_FILE_BYTES = 52_428_800
# A PDF is accepted when at least this percentage of its non-blank pages has a text layer.
MIN_TEXT_PAGE_PERCENT = 90

# Job failure codes persisted in ``ingest_jobs.failure_code`` (never HTTP codes).
FILE_TOO_LARGE = "file_too_large"
NO_TEXT_LAYER = "no_text_layer"
NO_ARTICLES_FOUND = "no_articles_found"

FILE_TOO_LARGE_REASON = "tệp PDF vượt quá 50 MiB (52.428.800 byte)"
NO_TEXT_LAYER_REASON = f"không đủ {MIN_TEXT_PAGE_PERCENT}% trang không trắng có lớp chữ"
UNREADABLE_REASON = "không đọc được tệp PDF"
ENCRYPTED_REASON = "tệp PDF được mã hóa"
ZERO_PAGES_REASON = "tệp PDF không có trang nào"
NO_HEADINGS_REASON = "không tìm thấy điều nào trong văn bản"
INTERNAL_REASON = "lỗi nội bộ khi xử lý PDF"

_PAGE_MARKER = re.compile(r"^=====PAGE \d+=====$")
# A footnote separator row: three or more underscores/hyphens, optionally spaced.
_FOOTNOTE_SEPARATOR = re.compile(r"^\s*(?:[_-]\s*){3,}$")
# A footnote-shaped line starts with a footnote marker: "1." / "2)" / "*" / "†".
_FOOTNOTE_MARKER = re.compile(r"^\s*(?:\d+\s*[.)]|[*†])")
_STRUCTURAL_HEADINGS = (
    RE_ARTICLE, RE_ARTICLE_BARE, RE_DIEU_ALONE, RE_CHAPTER, RE_SECTION, RE_APPENDIX,
    RE_PART, RE_SUBSECTION,
)


class IngestFailure(Exception):
    """A job-level ingest failure; 2.3a persists the payload into ``ingest_jobs``."""

    def __init__(self, failure_code: str, reason: str, detail: dict | None = None):
        super().__init__(reason)
        self.failure_code = failure_code
        self.reason = reason
        self.detail = dict(detail or {})


@dataclass
class ParseResult:
    index: ArticleIndex
    cleaned_lines: list[str]
    pages_without_text: list[int]
    detail: dict = field(default_factory=dict)


# --------------------------------------------------------------------------- #
# Cleaning (after the gate decision)
# --------------------------------------------------------------------------- #
def remove_page_markers(pages: list[list[str]]) -> list[list[str]]:
    """Drop ``=====PAGE n=====`` marker lines extracted from the PDF."""
    return [[line for line in lines if not _PAGE_MARKER.match(line)] for lines in pages]


def _is_structural_heading(text: str) -> bool:
    return any(pattern.match(text) for pattern in _STRUCTURAL_HEADINGS)


def _footnote_cut_index(lines: list[str]) -> int | None:
    """Index of the separator that starts a footnote block, or None.

    A separator in the bottom half cuts when at least one line below is
    footnote-shaped, no structural heading appears below, and no line below
    contains ``:`` (a colon means fill-in form rows, not a footnote). A separator
    that is the page's last line always cuts, even when it is the only line.
    Footnote blocks without a separator are out of scope (frozen tooling parity).
    """
    last = len(lines) - 1
    for idx, line in enumerate(lines):
        if not _FOOTNOTE_SEPARATOR.match(line):
            continue
        if idx == last:
            return idx
        if idx * 2 < len(lines):  # top half: never a footnote block
            continue
        below = lines[idx + 1:]
        if not any(_FOOTNOTE_MARKER.match(candidate) for candidate in below):
            continue
        if any(_is_structural_heading(candidate) for candidate in below):
            continue
        if any(":" in candidate for candidate in below):
            continue
        return idx
    return None


def remove_footnote_blocks(pages: list[list[str]]) -> tuple[list[list[str]], int]:
    """Remove bottom-footnote blocks and return ``(pages, removed_line_count)``.

    The removed text stays in the original PDF; only the cleaned stream loses it.
    """
    cleaned: list[list[str]] = []
    removed = 0
    for lines in pages:
        cut = _footnote_cut_index(lines)
        if cut is None:
            cleaned.append(lines)
        else:
            cleaned.append(lines[:cut])
            removed += len(lines) - cut
    return cleaned, removed


# --------------------------------------------------------------------------- #
# Gate helpers
# --------------------------------------------------------------------------- #
def _non_whitespace_chars(lines: list[str]) -> int:
    """Count non-whitespace characters, ignoring page-marker lines (furniture)."""
    return sum(
        1
        for line in lines
        if not _PAGE_MARKER.match(line)
        for char in line
        if not char.isspace()
    )


def _unreadable(exc: Exception) -> IngestFailure:
    return IngestFailure(
        NO_ARTICLES_FOUND,
        UNREADABLE_REASON,
        {"cause": "unreadable", "exception": type(exc).__name__},
    )


def _read_page_count(doc) -> int:
    return doc.page_count


def _page_count(doc) -> int:
    """Page count, normalizing PDF read failures into an IngestFailure."""
    try:
        return _read_page_count(doc)
    except (pymupdf.FileDataError, OSError) as exc:
        raise _unreadable(exc) from exc


def _read_pages(doc) -> tuple[list[list[str]], list[int]]:
    """One sorted extraction per page; return cleaned lines and image counts."""
    pages: list[list[str]] = []
    image_counts: list[int] = []
    for page in doc:
        text = nfc(page.get_text("text", sort=True))
        pages.append([line.strip() for line in text.splitlines() if line.strip()])
        image_counts.append(len(page.get_images(full=False)))
    return pages, image_counts


def _extract_pages(doc) -> tuple[list[list[str]], list[int]]:
    """Extract once per page, normalizing PDF read failures.

    ``FzErrorBase`` covers MuPDF's own page-content errors; any other exception is
    an internal defect and is left for :func:`parse_pdf` to label as such.
    """
    try:
        return _read_pages(doc)
    except (pymupdf.FileDataError, OSError, pymupdf.mupdf.FzErrorBase) as exc:
        raise _unreadable(exc) from exc


def _apply_gate(pages: list[list[str]], image_counts: list[int]) -> tuple[int, int, list[int]]:
    """Return ``(text_pages, non_blank_pages, pages_without_text)`` or raise no_text_layer.

    Classification uses the same extracted lines that are later indexed. Purely
    ratio-based: image-only pages are non-blank pages without a text layer.
    """
    text_pages = 0
    non_blank_pages = 0
    pages_without_text: list[int] = []
    for page_number, (lines, image_count) in enumerate(zip(pages, image_counts, strict=True), start=1):
        chars = _non_whitespace_chars(lines)
        if chars == 0 and image_count == 0:
            continue  # truly blank: excluded from the denominator
        non_blank_pages += 1
        if chars >= MIN_TEXT_LAYER_CHARS:
            text_pages += 1
        else:
            pages_without_text.append(page_number)
    if non_blank_pages == 0 or text_pages * 100 < non_blank_pages * MIN_TEXT_PAGE_PERCENT:
        raise IngestFailure(
            NO_TEXT_LAYER,
            NO_TEXT_LAYER_REASON,
            {
                "text_pages": text_pages,
                "non_blank_pages": non_blank_pages,
                "pages_without_text": pages_without_text,
            },
        )
    return text_pages, non_blank_pages, pages_without_text


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #
def _parse_document(doc, file_name: str) -> ParseResult:
    if doc.needs_pass:
        raise IngestFailure(NO_ARTICLES_FOUND, ENCRYPTED_REASON, {"cause": "encrypted"})
    if _page_count(doc) == 0:
        raise IngestFailure(NO_ARTICLES_FOUND, ZERO_PAGES_REASON, {"cause": "zero_pages"})

    raw_pages, image_counts = _extract_pages(doc)
    text_pages, non_blank_pages, pages_without_text = _apply_gate(raw_pages, image_counts)

    pages = remove_page_markers(raw_pages)
    pages, footnote_lines_removed = remove_footnote_blocks(pages)
    before_headers = sum(len(page_lines) for page_lines in pages)
    pages = remove_headers_footers(pages)
    header_footer_lines_removed = before_headers - sum(len(page_lines) for page_lines in pages)

    index = index_lines(pages, file=file_name)
    if not index.articles:
        raise IngestFailure(NO_ARTICLES_FOUND, NO_HEADINGS_REASON, {"cause": "no_headings"})

    return ParseResult(
        index=index,
        cleaned_lines=[line.text for line in index.lines],
        pages_without_text=pages_without_text,
        detail={
            "footnote_lines_removed": footnote_lines_removed,
            "header_footer_lines_removed": header_footer_lines_removed,
            "text_pages": text_pages,
            "non_blank_pages": non_blank_pages,
        },
    )


def _parse_pdf(pdf_path: str | Path) -> ParseResult:
    with open(pdf_path, "rb") as handle:
        size = os.fstat(handle.fileno()).st_size
        if size > MAX_FILE_BYTES:
            raise IngestFailure(
                FILE_TOO_LARGE,
                FILE_TOO_LARGE_REASON,
                {"size_bytes": size, "limit_bytes": MAX_FILE_BYTES},
            )
        doc = pymupdf.open(handle)
        try:
            return _parse_document(doc, Path(pdf_path).name)
        finally:
            doc.close()


def parse_pdf(pdf_path: str | Path) -> ParseResult:
    """Parse one PDF for ingest; raise :class:`IngestFailure` for every failure.

    Missing, unreadable, truncated, encrypted and PDF page-read failures all
    become ``no_articles_found`` job failures carrying a stable ``detail.cause``
    (``unreadable`` details also record the exception type). Defects outside the
    PDF-reading paths are labelled ``cause="internal"``.
    """
    try:
        return _parse_pdf(pdf_path)
    except IngestFailure:
        raise
    except (pymupdf.FileDataError, OSError) as exc:
        raise _unreadable(exc) from exc
    except Exception as exc:
        raise IngestFailure(NO_ARTICLES_FOUND, INTERNAL_REASON, {"cause": "internal"}) from exc
