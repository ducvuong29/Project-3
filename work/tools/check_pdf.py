"""Check PDFs for a usable text layer, scanned pages and tables.

Example:
    python check_pdf.py ../raw/pdfs --out ../reports/pdf_check.csv --pages-out ../reports/pdf_pages.csv
"""
from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

import pymupdf


@dataclass
class PageInfo:
    page: int            # 1-based page number
    chars: int           # number of non-whitespace-trimmed text characters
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


def check_page(page, min_chars: int = 200, detect_tables: bool = True) -> PageInfo:
    """Inspect one PyMuPDF page."""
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


def check_pdf(path: str | Path, min_chars: int = 200, scanned_file_ratio: float = 0.30,
              detect_tables: bool = True) -> PdfReport:
    """Return a PdfReport for one PDF file.

    A page is flagged as scanned if it has fewer than `min_chars` characters AND
    contains at least one image. The whole file is flagged as scanned if more than
    `scanned_file_ratio` of its pages are flagged.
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


def write_reports(reports: list[PdfReport], out: str | Path, pages_out: str | Path | None = None) -> None:
    summary_cols = [k for k in PdfReport.__dataclass_fields__ if k != "page_infos"]
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=summary_cols)
        w.writeheader()
        for r in reports:
            row = asdict(r)
            row.pop("page_infos")
            w.writerow(row)
    if pages_out:
        with open(pages_out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["file", "page", "chars", "n_images", "n_tables", "scanned"])
            for r in reports:
                for i in r.page_infos:
                    w.writerow([r.file, i.page, i.chars, i.n_images, i.n_tables, i.scanned])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Check PDFs: page count, text per page, scanned pages, table pages.")
    ap.add_argument("folder", help="Folder containing PDF files")
    ap.add_argument("--out", default="pdf_check.csv", help="Summary CSV (one row per file)")
    ap.add_argument("--pages-out", help="Optional per-page CSV")
    ap.add_argument("--min-chars", type=int, default=200, help="Pages with fewer chars + an image are 'scanned'")
    ap.add_argument("--scanned-ratio", type=float, default=0.30, help="File is scanned if ratio of scanned pages > this")
    ap.add_argument("--no-tables", action="store_true", help="Skip table detection (faster)")
    args = ap.parse_args(argv)

    reports = check_folder(args.folder, min_chars=args.min_chars, scanned_file_ratio=args.scanned_ratio,
                           detect_tables=not args.no_tables)
    if not reports:
        print(f"No PDF files found in {args.folder}", file=sys.stderr)
        return 1
    write_reports(reports, args.out, args.pages_out)
    for r in reports:
        flag = "SCANNED" if r.is_scanned else ("ERROR " + r.error if r.error else "ok")
        print(f"{r.file}: {r.pages} pages, {r.mean_chars_per_page} chars/page, "
              f"{r.n_table_pages} table pages, {flag}")
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
