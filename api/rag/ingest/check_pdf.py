"""Page-level PDF diagnostics: text, images, tables and the frozen scanned-page ratio.

This is the library-only promotion of ``work/tools/check_pdf.py`` (the CLI stays
in ``work/``) and keeps its frozen diagnostics semantics: a page is "scanned" when
it has fewer than ``min_chars`` characters AND at least one image, and a file is
scanned when more than 30% of its pages are. The frozen diagnostics count every
character, spaces included (after an outer ``str.strip()``); they are for
verify/seed inspection only.

The ingest text-layer gate is **not** here: it lives in
:func:`rag.ingest.parse.parse_pdf` and classifies pages from one sorted extraction
using :data:`MIN_TEXT_LAYER_CHARS` non-whitespace characters. Because this module
counts spaces and page furniture, ``has_text_layer`` here can disagree with the
gate on stamped PDFs (e.g. an image-only document with page-number stamps).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

# Frozen diagnostics threshold: characters (spaces included, after str.strip())
# a page needs to avoid being flagged scanned. The ingest gate reuses the same
# number as a *non-whitespace*-character threshold (see parse.py).
MIN_TEXT_LAYER_CHARS = 200


@dataclass
class PageInfo:
    page: int            # 1-based page number
    chars: int           # text length after str.strip(); internal spaces count
    n_images: int
    n_tables: int
    scanned: bool        # little text but has an image -> probably a scanned page


@dataclass
class PdfReport:
    file: str
    pages: int
    total_chars: int
    mean_chars_per_page: float
    n_scanned_pages: int
    scanned_ratio: float
    is_scanned: bool
    has_text_layer: bool
    n_table_pages: int
    table_pages: str     # e.g. "12;13"
    scanned_pages: str
    error: str = ""
    page_infos: list[PageInfo] = field(default_factory=list, repr=False)


def check_page(page, min_chars: int = MIN_TEXT_LAYER_CHARS, detect_tables: bool = True) -> PageInfo:
    """Inspect one PyMuPDF page (frozen diagnostics; counts spaces; see module docstring)."""
    chars = len(page.get_text("text").strip())
    n_images = len(page.get_images(full=False))
    n_tables = 0
    if detect_tables:
        try:
            n_tables = len(page.find_tables().tables)
        except Exception:  # table detection is best-effort
            n_tables = 0
    scanned = chars < min_chars and n_images > 0
    return PageInfo(page.number + 1, chars, n_images, n_tables, scanned)


def check_pdf(path: str | Path, min_chars: int = MIN_TEXT_LAYER_CHARS, scanned_file_ratio: float = 0.30,
              detect_tables: bool = True) -> PdfReport:
    """Return a PdfReport for one PDF file.

    A page is flagged as scanned if it has fewer than `min_chars` characters
    (spaces included) AND contains at least one image. The whole file is flagged
    as scanned if more than `scanned_file_ratio` of its pages are flagged.
    """
    path = Path(path)
    try:
        doc = pymupdf.open(path)
    except Exception as e:
        return PdfReport(path.name, 0, 0, 0.0, 0, 0.0, False, False, 0, "", "", error=str(e))
    with doc:
        infos = [check_page(p, min_chars, detect_tables) for p in doc]
    n = len(infos)
    total = sum(i.chars for i in infos)
    scanned = [i.page for i in infos if i.scanned]
    tables = [i.page for i in infos if i.n_tables > 0]
    ratio = len(scanned) / n if n else 0.0
    return PdfReport(
        file=path.name,
        pages=n,
        total_chars=total,
        mean_chars_per_page=round(total / n, 1) if n else 0.0,
        n_scanned_pages=len(scanned),
        scanned_ratio=round(ratio, 3),
        is_scanned=ratio > scanned_file_ratio,
        has_text_layer=total > 0 and ratio <= scanned_file_ratio,
        n_table_pages=len(tables),
        table_pages=";".join(map(str, tables)),
        scanned_pages=";".join(map(str, scanned)),
        page_infos=infos,
    )


def check_folder(folder: str | Path, **kwargs) -> list[PdfReport]:
    """Check every *.pdf in a folder (sorted by name)."""
    return [check_pdf(p, **kwargs) for p in sorted(Path(folder).glob("*.pdf"))]
