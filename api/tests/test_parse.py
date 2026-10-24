"""Tests for the single ingest parse entry point: gate, cleaning, index, failures."""

from __future__ import annotations

import pymupdf
import pytest

from fixtures.make_synthetic_pdfs import find_font, make_scanned_pdf
from rag.ingest import parse
from rag.ingest.check_pdf import MIN_TEXT_LAYER_CHARS
from rag.ingest.parse import (
    ENCRYPTED_REASON,
    FILE_TOO_LARGE,
    FILE_TOO_LARGE_REASON,
    INTERNAL_REASON,
    MAX_FILE_BYTES,
    MIN_TEXT_PAGE_PERCENT,
    NO_ARTICLES_FOUND,
    NO_HEADINGS_REASON,
    NO_TEXT_LAYER,
    NO_TEXT_LAYER_REASON,
    UNREADABLE_REASON,
    ZERO_PAGES_REASON,
    IngestFailure,
    ParseResult,
    parse_pdf,
    remove_footnote_blocks,
    remove_page_markers,
)

HEADING = "Điều 1. Phạm vi điều chỉnh"


# ------------------------------------------------------------------ fixtures


def _non_ws(text: str) -> int:
    return sum(1 for char in text if not char.isspace())


def _filler(non_ws_chars: int) -> list[str]:
    """Short lines ("x" repeated) whose non-whitespace characters sum to the target."""
    lines: list[str] = []
    left = non_ws_chars
    while left:
        take = min(20, left)
        lines.append("x" * take)
        left -= take
    return lines


def _article_page(total: int = MIN_TEXT_LAYER_CHARS) -> list[str]:
    return [HEADING] + _filler(total - _non_ws(HEADING))


def _body_page(total: int = MIN_TEXT_LAYER_CHARS) -> list[str]:
    return _filler(total)


def _write_pdf(path, pages, *, footer: bool = False):
    """pages: list of list[str], or the strings "blank" / "image"."""
    doc = pymupdf.open()
    font = find_font()
    for spec in pages:
        page = doc.new_page(width=595, height=842)
        if spec == "blank":
            continue
        if spec == "image":
            pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 100, 100), False)
            pix.set_rect(pix.irect, (200, 200, 200))
            page.insert_image(pymupdf.Rect(50, 50, 545, 792), pixmap=pix)
            continue
        page.insert_font(fontname="vn", fontfile=font)
        y = 60
        for line in spec:
            page.insert_text((50, y), line, fontname="vn", fontsize=11)
            y += 16
        if footer:
            page.insert_text((280, 815), f"Trang {len(doc)}", fontname="vn", fontsize=8)
    doc.save(path)
    doc.close()
    return path


def _zero_page_pdf() -> bytes:
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [] /Count 0 >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_at = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_at}\n%%EOF\n"
    ).encode()
    return bytes(out)


def _write_encrypted(path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_font(fontname="vn", fontfile=find_font())
    page.insert_text((50, 60), HEADING, fontname="vn", fontsize=11)
    doc.save(path, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="secret", owner_pw="owner")
    doc.close()
    return path


def _assert_failure(exc_info, code: str, reason: str, detail: dict) -> None:
    failure = exc_info.value
    assert isinstance(failure, IngestFailure)
    assert failure.failure_code == code
    assert failure.reason == reason
    assert failure.detail == detail
    assert str(failure) == reason


# ------------------------------------------------------------- I/O matrix


def test_happy_path_accepts_nine_text_pages_of_ten(tmp_path):
    pages = [_article_page()] + [_body_page() for _ in range(8)] + ["image"]
    result = parse_pdf(_write_pdf(tmp_path / "happy.pdf", pages))
    assert isinstance(result, ParseResult)
    assert result.detail["text_pages"] == 9
    assert result.detail["non_blank_pages"] == 10
    assert result.pages_without_text == [10]
    assert [a.article_id for a in result.index.articles] == ["1"]


def test_below_ratio_is_rejected(tmp_path):
    pages = [_article_page()] + [_body_page() for _ in range(7)] + [["Trang 9"], ["Trang 10"]]
    with pytest.raises(IngestFailure) as exc:
        parse_pdf(_write_pdf(tmp_path / "below.pdf", pages))
    _assert_failure(exc, NO_TEXT_LAYER, NO_TEXT_LAYER_REASON,
                    {"text_pages": 8, "non_blank_pages": 10, "pages_without_text": [9, 10]})


def test_blank_pages_are_excluded_from_the_denominator(tmp_path):
    pages = [_article_page()] + [_body_page() for _ in range(7)] + ["blank", "blank"]
    result = parse_pdf(_write_pdf(tmp_path / "blanks.pdf", pages))
    assert result.detail["text_pages"] == 8
    assert result.detail["non_blank_pages"] == 8
    assert result.pages_without_text == []


def test_image_only_pages_count_as_non_blank(tmp_path):
    pages = [_article_page()] + [_body_page() for _ in range(7)] + ["image", "image"]
    with pytest.raises(IngestFailure) as exc:
        parse_pdf(_write_pdf(tmp_path / "images.pdf", pages))
    _assert_failure(exc, NO_TEXT_LAYER, NO_TEXT_LAYER_REASON,
                    {"text_pages": 8, "non_blank_pages": 10, "pages_without_text": [9, 10]})


def test_all_blank_pdf_is_rejected(tmp_path):
    with pytest.raises(IngestFailure) as exc:
        parse_pdf(_write_pdf(tmp_path / "all-blank.pdf", ["blank", "blank", "blank"]))
    _assert_failure(exc, NO_TEXT_LAYER, NO_TEXT_LAYER_REASON,
                    {"text_pages": 0, "non_blank_pages": 0, "pages_without_text": []})


def test_zero_page_pdf_is_rejected(tmp_path):
    path = tmp_path / "zero.pdf"
    path.write_bytes(_zero_page_pdf())
    with pytest.raises(IngestFailure) as exc:
        parse_pdf(path)
    _assert_failure(exc, NO_ARTICLES_FOUND, ZERO_PAGES_REASON, {"cause": "zero_pages"})


def test_size_edge_exactly_the_limit_is_accepted(tmp_path):
    path = _write_pdf(tmp_path / "edge.pdf", [_article_page()])
    data = path.read_bytes()
    assert len(data) < MAX_FILE_BYTES
    path.write_bytes(data + b"\n" * (MAX_FILE_BYTES - len(data)))
    assert path.stat().st_size == MAX_FILE_BYTES
    result = parse_pdf(path)
    assert [a.article_id for a in result.index.articles] == ["1"]


def test_size_over_the_limit_is_rejected_before_parse(tmp_path):
    path = tmp_path / "over.pdf"
    path.write_bytes(b"x" * (MAX_FILE_BYTES + 1))
    with pytest.raises(IngestFailure) as exc:
        parse_pdf(path)
    _assert_failure(exc, FILE_TOO_LARGE, FILE_TOO_LARGE_REASON,
                    {"size_bytes": MAX_FILE_BYTES + 1, "limit_bytes": MAX_FILE_BYTES})


def test_size_guard_checks_the_handle_that_is_parsed(tmp_path, monkeypatch):
    path = _write_pdf(tmp_path / "ok.pdf", [_article_page()])
    seen = {}
    real_fstat, real_open = parse.os.fstat, parse.pymupdf.open

    def fstat(fd):
        seen["fstat_fd"] = fd
        return real_fstat(fd)

    def open_pdf(handle):
        seen["handle"] = handle
        seen["open_fd"] = handle.fileno()
        return real_open(handle)

    monkeypatch.setattr(parse.os, "fstat", fstat)
    monkeypatch.setattr(parse.pymupdf, "open", open_pdf)
    assert parse_pdf(path).index.articles

    # The size check and the PDF open saw the same descriptor of the same handle.
    assert seen["fstat_fd"] == seen["open_fd"]
    assert seen["handle"].closed  # closed by _parse_pdf's finally block


# ------------------------------------------------------------- threshold


def test_text_layer_threshold_accepts_exactly_200_non_whitespace_chars(tmp_path):
    page = _article_page(MIN_TEXT_LAYER_CHARS)
    assert sum(_non_ws(line) for line in page) == MIN_TEXT_LAYER_CHARS
    result = parse_pdf(_write_pdf(tmp_path / "exact200.pdf", [page]))
    assert result.detail["text_pages"] == 1
    assert result.detail["non_blank_pages"] == 1
    assert [a.article_id for a in result.index.articles] == ["1"]


def test_text_layer_threshold_rejects_199_non_whitespace_chars(tmp_path):
    page = _article_page(MIN_TEXT_LAYER_CHARS - 1)
    assert sum(_non_ws(line) for line in page) == MIN_TEXT_LAYER_CHARS - 1
    with pytest.raises(IngestFailure) as exc:
        parse_pdf(_write_pdf(tmp_path / "exact199.pdf", [page]))
    _assert_failure(exc, NO_TEXT_LAYER, NO_TEXT_LAYER_REASON,
                    {"text_pages": 0, "non_blank_pages": 1, "pages_without_text": [1]})


# --------------------------------------------------------------- failures


def test_missing_path_is_an_ingest_failure(tmp_path):
    with pytest.raises(IngestFailure) as exc:
        parse_pdf(tmp_path / "missing.pdf")
    _assert_failure(exc, NO_ARTICLES_FOUND, UNREADABLE_REASON,
                    {"cause": "unreadable", "exception": "FileNotFoundError"})


def test_corrupt_pdf_is_an_ingest_failure(tmp_path):
    path = tmp_path / "corrupt.pdf"
    path.write_bytes(b"this is not a PDF at all")
    with pytest.raises(IngestFailure) as exc:
        parse_pdf(path)
    _assert_failure(exc, NO_ARTICLES_FOUND, UNREADABLE_REASON,
                    {"cause": "unreadable", "exception": "FileDataError"})


def test_truncated_pdf_is_an_ingest_failure(tmp_path):
    good = _write_pdf(tmp_path / "good.pdf", [_article_page()])
    path = tmp_path / "truncated.pdf"
    path.write_bytes(good.read_bytes()[:500])
    with pytest.raises(IngestFailure) as exc:
        parse_pdf(path)
    _assert_failure(exc, NO_ARTICLES_FOUND, UNREADABLE_REASON,
                    {"cause": "unreadable", "exception": "FileDataError"})


def test_encrypted_pdf_is_an_ingest_failure(tmp_path):
    path = _write_encrypted(tmp_path / "encrypted.pdf")
    with pytest.raises(IngestFailure) as exc:
        parse_pdf(path)
    _assert_failure(exc, NO_ARTICLES_FOUND, ENCRYPTED_REASON, {"cause": "encrypted"})


def test_pdf_without_articles_is_a_no_headings_failure(tmp_path):
    path = _write_pdf(tmp_path / "no-headings.pdf", [_body_page()])
    with pytest.raises(IngestFailure) as exc:
        parse_pdf(path)
    _assert_failure(exc, NO_ARTICLES_FOUND, NO_HEADINGS_REASON, {"cause": "no_headings"})


def test_page_count_pdf_error_is_mapped_to_unreadable(tmp_path, monkeypatch):
    path = _write_pdf(tmp_path / "ok.pdf", [_article_page()])

    def boom(doc):
        raise pymupdf.FileDataError("page count failed")

    monkeypatch.setattr(parse, "_read_page_count", boom)
    with pytest.raises(IngestFailure) as exc:
        parse_pdf(path)
    _assert_failure(exc, NO_ARTICLES_FOUND, UNREADABLE_REASON,
                    {"cause": "unreadable", "exception": "FileDataError"})


def test_page_iteration_pdf_error_is_mapped_to_unreadable(tmp_path, monkeypatch):
    path = _write_pdf(tmp_path / "ok.pdf", [_article_page()])

    def boom(doc):
        raise pymupdf.FileDataError("page iteration failed")

    monkeypatch.setattr(parse, "_read_pages", boom)
    with pytest.raises(IngestFailure) as exc:
        parse_pdf(path)
    _assert_failure(exc, NO_ARTICLES_FOUND, UNREADABLE_REASON,
                    {"cause": "unreadable", "exception": "FileDataError"})


def test_defect_inside_page_extraction_is_labelled_internal(tmp_path, monkeypatch):
    path = _write_pdf(tmp_path / "ok.pdf", [_article_page()])

    def boom(doc):
        raise ValueError("a defect in our own extraction code")

    monkeypatch.setattr(parse, "_read_pages", boom)
    with pytest.raises(IngestFailure) as exc:
        parse_pdf(path)
    _assert_failure(exc, NO_ARTICLES_FOUND, INTERNAL_REASON, {"cause": "internal"})


def test_unexpected_defect_is_labelled_internal(tmp_path, monkeypatch):
    path = _write_pdf(tmp_path / "ok.pdf", [_article_page()])

    def boom(doc, file_name):
        raise RuntimeError("a defect in our own code")

    monkeypatch.setattr(parse, "_parse_document", boom)
    with pytest.raises(IngestFailure) as exc:
        parse_pdf(path)
    _assert_failure(exc, NO_ARTICLES_FOUND, INTERNAL_REASON, {"cause": "internal"})


# --------------------------------------------------------------- cleaning


def test_remove_page_markers_unit():
    pages = [["=====PAGE 1=====", "Điều 1. A"], ["text", "=====PAGE 2====="]]
    assert remove_page_markers(pages) == [["Điều 1. A"], ["text"]]


def test_parse_removes_a_marker_on_a_single_page(tmp_path):
    page = ["=====PAGE 1====="] + _article_page()
    result = parse_pdf(_write_pdf(tmp_path / "marker.pdf", [page]))
    assert "=====PAGE 1=====" not in result.cleaned_lines
    assert result.detail["non_blank_pages"] == 1
    assert [a.article_id for a in result.index.articles] == ["1"]


def test_marker_only_page_is_excluded_from_the_gate(tmp_path):
    pages = [_article_page(), ["=====PAGE 2====="]]
    result = parse_pdf(_write_pdf(tmp_path / "marker-page.pdf", pages))
    assert result.detail == {
        "footnote_lines_removed": 0,
        "header_footer_lines_removed": 0,
        "text_pages": 1,
        "non_blank_pages": 1,
    }
    assert "=====PAGE 2=====" not in result.cleaned_lines


def test_repeated_headers_and_footers_are_removed(pdf_dir):
    result = parse_pdf(pdf_dir / "luat_99_2024.pdf")
    assert result.detail["header_footer_lines_removed"] == 10
    assert not any("LUẬT THỬ NGHIỆM DỮ LIỆU PHÁP LÝ" in line for line in result.cleaned_lines)
    assert not any(line.startswith("Trang ") for line in result.cleaned_lines)


def test_repeated_footnote_separator_is_cut_before_header_removal(tmp_path):
    page1 = _article_page() + ["_____", "1. Ghi chú chân trang một"]
    page2 = _body_page() + ["-----", "2. Ghi chú chân trang hai"]
    result = parse_pdf(_write_pdf(tmp_path / "footnotes.pdf", [page1, page2]))
    assert result.detail["footnote_lines_removed"] == 4
    assert not any("Ghi chú chân trang" in line for line in result.cleaned_lines)
    assert not any(line in {"_____", "-----"} for line in result.cleaned_lines)
    assert all("Ghi chú chân trang" not in art.text for art in result.index.articles)


def test_footnote_trailing_separator_is_removed():
    pages, removed = remove_footnote_blocks([["nội dung", "dòng hai", "_____"]])
    assert pages == [["nội dung", "dòng hai"]]
    assert removed == 1


def test_footnote_hyphen_separator_is_removed():
    pages, removed = remove_footnote_blocks([["a", "b", "c", "-----", "1. chú thích"]])
    assert pages == [["a", "b", "c"]]
    assert removed == 2


def test_footnote_separator_in_the_top_half_never_cuts():
    page = ["-----", "1. chú thích", "nội dung", "nội dung 2"]
    pages, removed = remove_footnote_blocks([page])
    assert pages == [page]
    assert removed == 0


def test_footnote_separator_as_the_only_line_is_removed():
    pages, removed = remove_footnote_blocks([["-----"]])
    assert pages == [[]]
    assert removed == 1


def test_footnote_cut_refused_for_numbered_form_rows():
    page = ["a", "b", "c", "_____",
            "1. Họ và tên: Nguyễn Văn A", "2. Ngày sinh: 01/01/1990"]
    pages, removed = remove_footnote_blocks([page])
    assert pages == [page]
    assert removed == 0


def test_footnote_cut_requires_a_footnote_shaped_line():
    page = ["a", "b", "c", "_____", "dòng thường", "dòng thường 2"]
    pages, removed = remove_footnote_blocks([page])
    assert pages == [page]
    assert removed == 0


@pytest.mark.parametrize(
    "heading",
    ["Điều 9. Phạm vi", "Điều 9", "Điều", "Chương III", "Mục 2", "Phụ lục II", "Phần thứ hai", "Tiểu mục 1"],
)
def test_footnote_cut_refused_when_a_structural_heading_follows(heading):
    page = ["a", "b", "c", "_____", "1. chú thích", heading]
    pages, removed = remove_footnote_blocks([page])
    assert pages == [page]
    assert removed == 0


def test_stamp_only_pages_do_not_create_a_text_layer(tmp_path):
    with pytest.raises(IngestFailure) as exc:
        parse_pdf(_write_pdf(tmp_path / "stamps.pdf", [["Trang 1"], ["Trang 2"]]))
    _assert_failure(exc, NO_TEXT_LAYER, NO_TEXT_LAYER_REASON,
                    {"text_pages": 0, "non_blank_pages": 2, "pages_without_text": [1, 2]})


def test_all_image_pages_with_stamps_do_not_create_a_text_layer(tmp_path):
    path = tmp_path / "stamped.pdf"
    make_scanned_pdf(path, n_pages=3, stamp="Trang {n}")
    with pytest.raises(IngestFailure) as exc:
        parse_pdf(path)
    _assert_failure(exc, NO_TEXT_LAYER, NO_TEXT_LAYER_REASON,
                    {"text_pages": 0, "non_blank_pages": 3, "pages_without_text": [1, 2, 3]})


# ------------------------------------------------------- spans & integration


def test_parse_result_line_spans_are_consistent(pdf_dir):
    result = parse_pdf(pdf_dir / "luat_99_2024.pdf")
    lines = result.cleaned_lines
    assert lines == [line.text for line in result.index.lines]
    for art in result.index.articles:
        assert art.text == " ".join(lines[art.start_line:art.end_line])
        assert 0 <= art.start_line < art.end_line <= len(lines)
    for left, right in zip(result.index.articles, result.index.articles[1:]):
        assert left.start_line < right.start_line
        assert left.end_line <= right.start_line


def test_parse_rich_law_fixture(pdf_dir):
    result = parse_pdf(pdf_dir / "luat_99_2024.pdf")
    assert [a.article_id for a in result.index.articles] == ["1", "2", "3", "4", "5", "6", "7", "8"]
    assert [c.chapter_id for c in result.index.chapters] == ["I", "II"]
    assert [c.title for c in result.index.chapters] == ["NHỮNG QUY ĐỊNH CHUNG", "QUYỀN VÀ NGHĨA VỤ"]
    assert result.index.appendices == [{"appendix_id": "I", "title": "MẪU BẢNG MỨC PHÍ THỬ NGHIỆM",
                                        "start_page": 5, "end_page": 5}]
    assert result.detail == {
        "footnote_lines_removed": 0,
        "header_footer_lines_removed": 10,
        "text_pages": 5,
        "non_blank_pages": 5,
    }
    assert result.pages_without_text == []


def test_parse_amendment_fixture(pdf_dir):
    result = parse_pdf(pdf_dir / "luat_100_2024_sua_doi.pdf")
    assert [a.article_id for a in result.index.articles] == ["1", "2"]
    assert result.index.chapters == []
    assert result.index.appendices == []
    assert result.detail["text_pages"] == 2
    assert result.detail["non_blank_pages"] == 2


def test_parse_scanned_fixture_is_rejected(pdf_dir):
    with pytest.raises(IngestFailure) as exc:
        parse_pdf(pdf_dir / "scanned_nghi_dinh.pdf")
    _assert_failure(exc, NO_TEXT_LAYER, NO_TEXT_LAYER_REASON,
                    {"text_pages": 0, "non_blank_pages": 3, "pages_without_text": [1, 2, 3]})


# ------------------------------------------------------------------ literals


def test_externally_visible_literals_are_pinned():
    assert MAX_FILE_BYTES == 52_428_800
    assert MIN_TEXT_PAGE_PERCENT == 90
    assert MIN_TEXT_LAYER_CHARS == 200
    assert (FILE_TOO_LARGE, NO_TEXT_LAYER, NO_ARTICLES_FOUND) == (
        "file_too_large", "no_text_layer", "no_articles_found")
    assert FILE_TOO_LARGE_REASON == "tệp PDF vượt quá 50 MiB (52.428.800 byte)"
    assert NO_TEXT_LAYER_REASON == "không đủ 90% trang không trắng có lớp chữ"
    assert UNREADABLE_REASON == "không đọc được tệp PDF"
    assert ENCRYPTED_REASON == "tệp PDF được mã hóa"
    assert ZERO_PAGES_REASON == "tệp PDF không có trang nào"
    assert NO_HEADINGS_REASON == "không tìm thấy điều nào trong văn bản"
    assert INTERNAL_REASON == "lỗi nội bộ khi xử lý PDF"


def test_parse_result_field_contract():
    assert set(ParseResult.__dataclass_fields__) == {
        "index", "cleaned_lines", "pages_without_text", "detail"}
