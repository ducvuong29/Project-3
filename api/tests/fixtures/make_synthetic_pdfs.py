"""Generate small synthetic Vietnamese law-like PDFs for the tests.

    python fixtures/make_synthetic_pdfs.py OUT_DIR

Expected article pages are documented in EXPECTED (used by the tests).
The vendored DejaVu Sans font is prepended to FONT_CANDIDATES so the synthetic
PDFs are byte-reproducible across CI runners.
"""
from __future__ import annotations

import sys
import unicodedata
from pathlib import Path

import pymupdf

VENDORED_FONT = Path(__file__).resolve().parent / "fonts" / "DejaVuSans.ttf"

FONT_CANDIDATES = [
    str(VENDORED_FONT),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
    "C:/Windows/Fonts/arial.ttf",
]


def find_font() -> str:
    for p in FONT_CANDIDATES:
        if Path(p).is_file():
            return p
    raise FileNotFoundError("No font with Vietnamese glyphs found (install fonts-dejavu-core)")


def write_doc(path: Path, pages: list[list[str]], header: str | None = None, footer: bool = True,
              table_on_last_page: list[list[str]] | None = None) -> None:
    """Write one PDF: each page is a list of text lines (one text line per PDF line)."""
    font = find_font()
    doc = pymupdf.open()
    for n, lines in enumerate(pages, start=1):
        page = doc.new_page(width=595, height=842)  # A4
        page.insert_font(fontname="vn", fontfile=font)
        if header:
            page.insert_text((60, 40), header, fontname="vn", fontsize=8)
        y = 80
        for line in lines:
            page.insert_text((60, y), line, fontname="vn", fontsize=11)
            y += 16
        if table_on_last_page and n == len(pages):
            _draw_table(page, table_on_last_page, top=y + 10)
        if footer:
            page.insert_text((280, 815), f"Trang {n}", fontname="vn", fontsize=8)
    doc.save(path)
    doc.close()


def _draw_table(page, rows: list[list[str]], top: float, left: float = 60, col_w: float = 150, row_h: float = 22):
    for r, row in enumerate(rows):
        for c, cell in enumerate(row):
            rect = pymupdf.Rect(left + c * col_w, top + r * row_h, left + (c + 1) * col_w, top + (r + 1) * row_h)
            page.draw_rect(rect, color=(0, 0, 0), width=0.8)
            page.insert_text((rect.x0 + 4, rect.y1 - 7), cell, fontname="vn", fontsize=10)


def body(n: int, prefix: str) -> list[str]:
    return [f"{i}. {prefix} nội dung quy định chi tiết số {i} của điều này." for i in range(1, n + 1)]


# --------------------------------------------------------------------------- #
# Document 1: a "Luật" with chapters, multi-page articles, heading variants,
# a cross-reference that wraps to the start of a line, an appendix with a table.
# --------------------------------------------------------------------------- #
LAW_PAGES = [
    # page 1
    ["QUỐC HỘI", "Luật số: 99/2024/QH15", "LUẬT", "THỬ NGHIỆM DỮ LIỆU PHÁP LÝ",
     "Chương I", "NHỮNG QUY ĐỊNH CHUNG",
     "Điều 1. Phạm vi điều chỉnh", "Luật này quy định về việc thử nghiệm dữ liệu.",
     "Điều 2. Đối tượng áp dụng", "Luật này áp dụng đối với cơ quan, tổ chức, cá nhân.",
     "Điều 3. Giải thích từ ngữ", "Trong Luật này, các từ ngữ dưới đây được hiểu như sau:"]
    + body(20, "Từ ngữ"),
    # page 2: article 3 continues, article 4 starts with colon variant
    body(10, "Tiếp theo giải thích từ ngữ")
    + ["Điều 4: Nguyên tắc thử nghiệm", "1. Việc thử nghiệm thực hiện theo nguyên tắc được hướng dẫn tại",
       "Điều 2. Luật này và các văn bản khác.",  # wrapped cross-reference, NOT a heading
       "2. Bảo đảm công khai, minh bạch."] + body(18, "Nguyên tắc"),
    # page 3: chapter II, split heading "Điều" / "5. ...", "Điều 6" / title, "Điều 7 ." variant
    ["Chương II", "QUYỀN VÀ NGHĨA VỤ",
     "Điều", "5. Quyền của tổ chức", "1. Được cung cấp thông tin.",
     "Điều 6", "Nghĩa vụ của tổ chức", "1. Tuân thủ quy định của pháp luật.",
     "Điều 7 . Trách nhiệm của cá nhân"] + body(25, "Trách nhiệm"),
    # page 4: article 7 continues; NFD-encoded heading for article 8; signature block
    body(8, "Tiếp theo trách nhiệm")
    + [unicodedata.normalize("NFD", "Điều 8. Hiệu lực thi hành"),
       "Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025.",
       "Luật này được Quốc hội khóa XV thông qua ngày 20 tháng 6 năm 2024.",
       "CHỦ TỊCH QUỐC HỘI"],
    # page 5: appendix with a table (and a line that mentions Điều 3 inside a table-ish context)
    ["PHỤ LỤC I", "MẪU BẢNG MỨC PHÍ THỬ NGHIỆM",
     "(Kèm theo Luật số 99/2024/QH15)"],
]
LAW_TABLE = [["STT", "Loại thử nghiệm", "Mức phí (đồng)"],
             ["1", "Thử nghiệm cơ bản", "100.000"],
             ["2", "Thử nghiệm nâng cao", "250.000"],
             ["3", "Thử nghiệm đặc biệt", "500.000"]]

# --------------------------------------------------------------------------- #
# Document 2: an amendment law quoting "Điều 5. ..." and "Điều 3. ..." inside quotes.
# --------------------------------------------------------------------------- #
AMEND_PAGES = [
    ["QUỐC HỘI", "Luật số: 100/2024/QH15",
     "LUẬT SỬA ĐỔI, BỔ SUNG MỘT SỐ ĐIỀU CỦA LUẬT THỬ NGHIỆM",
     "Điều 1. Sửa đổi, bổ sung một số điều của Luật Thử nghiệm",
     "1. Điều 5 được sửa đổi, bổ sung như sau:",
     "“Điều 5. Quyền của tổ chức",
     "1. Được cung cấp thông tin đầy đủ.",
     "2. Được khiếu nại theo quy định.”",
     "2. Bổ sung Điều 3a vào sau Điều 3 như sau:",
     "“",
     "Điều 3a. Chính sách của Nhà nước",
     "Nhà nước khuyến khích thử nghiệm dữ liệu.",
     "Điều 3b. Hợp tác quốc tế",
     "Mở rộng hợp tác quốc tế.”"] + body(15, "Sửa đổi"),
    body(12, "Tiếp theo sửa đổi")
    + ["Điều 2. Hiệu lực thi hành",
       "Luật này có hiệu lực từ ngày 01 tháng 7 năm 2025.",
       "Nơi nhận:", "- Như Điều 2;", "- Lưu: VT."],
]

# Expected index: article_id -> (start_page, end_page)
EXPECTED = {
    "luat_99_2024.pdf": {"1": (1, 1), "2": (1, 1), "3": (1, 2), "4": (2, 2), "5": (3, 3),
                         "6": (3, 3), "7": (3, 4), "8": (4, 4)},
    "luat_100_2024_sua_doi.pdf": {"1": (1, 2), "2": (2, 2)},
}


def make_scanned_pdf(path: Path, n_pages: int = 3, stamp: str | None = None) -> None:
    """A PDF whose pages contain only an image (simulates a scan without OCR).

    ``stamp`` (optional) puts a page-number stamp such as ``"Trang {n}"`` on each
    page; stamps are page furniture and must not create a text layer.
    """
    doc = pymupdf.open()
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 200, 200), False)
    pix.set_rect(pix.irect, (200, 200, 200))
    font = find_font() if stamp else None
    for n in range(1, n_pages + 1):
        page = doc.new_page(width=595, height=842)
        page.insert_image(pymupdf.Rect(50, 50, 545, 792), pixmap=pix)
        if stamp:
            page.insert_font(fontname="vn", fontfile=font)
            page.insert_text((60, 40), stamp.format(n=n), fontname="vn", fontsize=8)
    doc.save(path)
    doc.close()


def make_out_of_order_pdf(path: Path) -> None:
    """One article page whose lines are inserted bottom-to-top.

    Sorted extraction must restore the visual (top-to-bottom) reading order.
    """
    lines = ["Điều 1. Thứ tự đọc", "Dòng thứ hai.", "Dòng thứ ba."] + ["x" * 40] * 6
    font = find_font()
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_font(fontname="vn", fontfile=font)
    for index in range(len(lines) - 1, -1, -1):
        page.insert_text((60, 80 + index * 16), lines[index], fontname="vn", fontsize=11)
    doc.save(path)
    doc.close()


def make_all(out_dir: str | Path) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    write_doc(out / "luat_99_2024.pdf", LAW_PAGES, header="LUẬT THỬ NGHIỆM DỮ LIỆU PHÁP LÝ - SỐ 99/2024/QH15",
              table_on_last_page=LAW_TABLE)
    write_doc(out / "luat_100_2024_sua_doi.pdf", AMEND_PAGES, header="LUẬT SỬA ĐỔI SỐ 100/2024/QH15")
    make_scanned_pdf(out / "scanned_nghi_dinh.pdf")
    make_out_of_order_pdf(out / "out_of_order.pdf")
    return out


if __name__ == "__main__":
    print(make_all(sys.argv[1] if len(sys.argv) > 1 else "synthetic_pdfs"))
