import unicodedata

import pytest

from article_pages import index_lines, index_pdf, remove_headers_footers
from make_synthetic_pdfs import EXPECTED


@pytest.mark.parametrize("fname", sorted(EXPECTED))
def test_synthetic_pdf_page_ranges(pdf_dir, fname):
    idx = index_pdf(pdf_dir / fname)
    got = {a.article_id: (a.start_page, a.end_page) for a in idx.articles}
    assert got == EXPECTED[fname]


def test_chapters_titles_and_appendix(pdf_dir):
    idx = index_pdf(pdf_dir / "luat_99_2024.pdf")
    assert [(c.chapter_id, c.start_page) for c in idx.chapters] == [("I", 1), ("II", 3)]
    assert idx.get("5").title == "Quyền của tổ chức"           # split "Điều" / "5. ..."
    assert idx.get("6").title == "Nghĩa vụ của tổ chức"        # "Điều 6" / title on next line
    assert idx.get("Điều 7").title == "Trách nhiệm của cá nhân"  # "Điều 7 ." variant
    assert idx.get("8").chapter == "II"
    assert idx.appendices == [{"appendix_id": "I", "title": "MẪU BẢNG MỨC PHÍ THỬ NGHIỆM",
                               "start_page": 5, "end_page": 5}]


def test_quoted_amendment_headings_rejected(pdf_dir):
    idx = index_pdf(pdf_dir / "luat_100_2024_sua_doi.pdf")
    rejected = {c.number: c.reason for c in idx.candidates if c.kind == "article" and not c.accepted}
    assert rejected == {"3a": "inside quotes", "3b": "inside quotes"}
    # "“Điều 5." starts with a quote mark on the same line
    assert all(c.number != "5" for c in idx.candidates if c.accepted)


def test_header_footer_removed(pdf_dir):
    idx = index_pdf(pdf_dir / "luat_99_2024.pdf")
    texts = [l.text for l in idx.lines]
    assert not any(t.startswith("Trang ") for t in texts)
    assert not any("LUẬT THỬ NGHIỆM DỮ LIỆU PHÁP LÝ - SỐ" in t for t in texts)


def test_nfd_and_case_variants():
    pages = [[unicodedata.normalize("NFD", "Điều 1. Một"), "nội dung."],
             ["ĐIỀU 2. Hai", "nội dung."],
             ["Ðiều 3: Ba"]]  # U+00D0 look-alike instead of U+0110
    idx = index_lines(pages)
    assert [(a.article_id, a.start_page, a.end_page) for a in idx.articles] == [("1", 1, 1), ("2", 2, 2), ("3", 3, 3)]


def test_not_at_line_start_is_ignored():
    idx = index_lines([["Điều 1. Một", "Theo quy định tại Điều 5. Luật này thì..."], ["Điều 2. Hai"]])
    assert [a.article_id for a in idx.articles] == ["1", "2"]


def test_out_of_order_reference_rejected_by_increasing_constraint():
    pages = [["Điều 1. A", "x."], ["Điều 2. B", "Điều 40. Bộ luật dân sự trích dẫn", "y."], ["Điều 3. C"]]
    idx = index_lines(pages)
    assert [a.article_id for a in idx.articles] == ["1", "2", "3"]
    assert idx.get("2").end_page == 2


def test_wrapped_cross_reference_with_wrong_number_is_rejected():
    pages = [["Điều 1. A", "Áp dụng theo quy định tại", "Điều 7. Luật Đất đai.", "Điều 2. B"]]
    idx = index_lines(pages)
    assert [a.article_id for a in idx.articles] == ["1", "2"]


def test_article_spanning_pages_until_next_chapter():
    pages = [["Chương I", "CHUNG", "Điều 1. A", "x"], ["y"], ["z", "Chương II", "RIÊNG", "Điều 2. B"]]
    idx = index_lines(pages)
    assert (idx.get("1").start_page, idx.get("1").end_page) == (1, 3)
    assert idx.get("2").chapter == "II"


def test_body_mention_of_chapter_is_not_a_heading():
    idx = index_lines([["Chương I", "Điều 1. A", "Chương II của Luật này quy định"], ["Điều 2. B"]])
    assert [c.chapter_id for c in idx.chapters] == ["I"]


def test_remove_headers_footers_keeps_body():
    pages = [["CÔNG BÁO/Số 5", "Điều 1. A", "text", "- 1 -"],
             ["CÔNG BÁO/Số 6", "more text", "- 2 -"],
             ["CÔNG BÁO/Số 7", "Điều 2. B", "- 3 -"]]
    cleaned = remove_headers_footers(pages)
    assert cleaned == [["Điều 1. A", "text"], ["more text"], ["Điều 2. B"]]
