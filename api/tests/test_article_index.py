"""Behavior parity and line-span tests for the promoted article index."""

from __future__ import annotations

import unicodedata

import pytest

from fixtures.make_synthetic_pdfs import EXPECTED
from rag.ingest.article_index import (
    extract_page_lines,
    index_lines,
    index_pdf,
    remove_headers_footers,
)
from rag.ingest.parse import parse_pdf


# ------------------------------------------------------------------ fixtures


@pytest.mark.parametrize("fname", sorted(EXPECTED))
def test_synthetic_pdf_page_ranges(pdf_dir, fname):
    idx = index_pdf(pdf_dir / fname)
    got = {a.article_id: (a.start_page, a.end_page) for a in idx.articles}
    assert got == EXPECTED[fname]


def test_extraction_restores_visual_order(pdf_dir):
    # The fixture page is written bottom-to-top; sorted extraction must not keep
    # insertion order.
    expected = ["Điều 1. Thứ tự đọc", "Dòng thứ hai.", "Dòng thứ ba."] + ["x" * 40] * 6
    path = pdf_dir / "out_of_order.pdf"
    assert extract_page_lines(path) == [expected]
    assert parse_pdf(path).cleaned_lines == expected


def test_chapters_titles_and_appendix(pdf_dir):
    idx = index_pdf(pdf_dir / "luat_99_2024.pdf")
    assert [(c.chapter_id, c.title, c.start_page) for c in idx.chapters] == [
        ("I", "NHỮNG QUY ĐỊNH CHUNG", 1),
        ("II", "QUYỀN VÀ NGHĨA VỤ", 3),
    ]
    assert idx.get("5").title == "Quyền của tổ chức"              # split "Điều" / "5. ..."
    assert idx.get("6").title == "Nghĩa vụ của tổ chức"           # "Điều 6" / title on next line
    assert idx.get("Điều 7").title == "Trách nhiệm của cá nhân"   # "Điều 7 ." variant
    assert idx.get("1").chapter == "I"
    assert idx.get("4").chapter == "I"
    assert idx.get("5").chapter == "II"
    assert idx.get("8").chapter == "II"
    assert idx.appendices == [{"appendix_id": "I", "title": "MẪU BẢNG MỨC PHÍ THỬ NGHIỆM",
                               "start_page": 5, "end_page": 5}]


def test_quoted_amendment_headings_rejected(pdf_dir):
    idx = index_pdf(pdf_dir / "luat_100_2024_sua_doi.pdf")
    rejected = {c.number: c.reason for c in idx.candidates if c.kind == "article" and not c.accepted}
    assert rejected == {"3a": "inside quotes", "3b": "inside quotes"}
    # "“Điều 5." starts with a quote mark on the same line, so it is never a candidate.
    assert all(c.number != "5" for c in idx.candidates if c.accepted)


def test_header_footer_removed(pdf_dir):
    idx = index_pdf(pdf_dir / "luat_99_2024.pdf")
    texts = [line.text for line in idx.lines]
    assert not any(t.startswith("Trang ") for t in texts)
    assert not any("LUẬT THỬ NGHIỆM DỮ LIỆU PHÁP LÝ - SỐ" in t for t in texts)


# ----------------------------------------------------------------- line spans


def test_article_spans_match_the_cleaned_stream(pdf_dir):
    idx = index_pdf(pdf_dir / "luat_99_2024.pdf")
    texts = [line.text for line in idx.lines]
    for art in idx.articles:
        assert art.text == " ".join(texts[art.start_line:art.end_line])
        assert 0 <= art.start_line < art.end_line <= len(texts)
        assert art.start_page <= art.end_page
    starts = [a.start_line for a in idx.articles]
    assert starts == sorted(starts) and len(set(starts)) == len(starts)

    no_heading_between = {("1", "2"), ("2", "3"), ("3", "4"),
                          ("5", "6"), ("6", "7"), ("7", "8")}
    for left, right in zip(idx.articles, idx.articles[1:]):
        assert left.end_line <= right.start_line
        if (left.article_id, right.article_id) in no_heading_between:
            assert left.end_line == right.start_line
        else:  # a chapter heading intervenes
            assert left.end_line < right.start_line


def test_heading_line_and_title_are_anchored(pdf_dir):
    idx = index_pdf(pdf_dir / "luat_99_2024.pdf")
    texts = [line.text for line in idx.lines]
    for art in idx.articles:
        first = texts[art.start_line]
        assert first.startswith("Điều")
        if art.article_id == "5":          # split "Điều" / "5. Title"
            assert first == "Điều"
            assert texts[art.start_line + 1].startswith("5.")
            assert art.title == "Quyền của tổ chức"
        elif art.article_id == "6":        # bare "Điều 6" / title on the next line
            assert first == "Điều 6"
            assert texts[art.start_line + 1] == art.title
        else:
            assert art.title in first


def test_final_article_ends_at_end_of_stream():
    idx = index_lines([["Điều 1. A", "một", "hai"]])
    art = idx.get("1")
    assert art.end_line == len(idx.lines) == 3
    assert art.text == "Điều 1. A một hai"


def test_last_article_excludes_the_signature_block(pdf_dir):
    idx = index_pdf(pdf_dir / "luat_99_2024.pdf")
    art = idx.get("8")
    texts = [line.text for line in idx.lines]
    assert texts[art.end_line] == "Luật này được Quốc hội khóa XV thông qua ngày 20 tháng 6 năm 2024."
    assert art.text.endswith("Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025.")
    assert "thông qua ngày" not in art.text


@pytest.mark.parametrize(
    "signature",
    [
        "Luật này được Quốc hội khóa XV thông qua ngày 20 tháng 6 năm 2024.",
        "Luật này đã được Quốc hội khóa XV thông qua ngày 20 tháng 6 năm 2024.",
        "Nơi nhận:",
        "TM. ỦY BAN THƯỜNG VỤ QUỐC HỘI",
        "KT. CHỦ TỊCH",
    ],
)
def test_signature_block_starts_at_end_line(signature):
    pages = [["Điều 1. A", "nội dung.", signature, "CHỦ TỊCH QUỐC HỘI"]]
    art = index_lines(pages).get("1")
    assert art.end_line == 2
    assert signature not in art.text
    assert "CHỦ TỊCH QUỐC HỘI" not in art.text


def test_end_candidate_before_and_after_the_last_article():
    pages = [["Điều 1. A", "Nơi nhận:", "- Lưu: VT.", "Điều 2. B", "nội dung",
              "TM. CHỦ TỊCH", "KT. PHÓ CHỦ TỊCH"]]
    idx = index_lines(pages)
    ends = [(c.line_idx, c.accepted, c.reason) for c in idx.candidates if c.kind == "end"]
    assert ends == [(1, False, "not after the last article"),
                    (5, True, ""),
                    (6, False, "not after the last article")]
    art = idx.get("2")
    assert art.end_line == 5
    assert "TM. CHỦ TỊCH" not in art.text and "KT. PHÓ CHỦ TỊCH" not in art.text


def test_only_the_first_signature_line_after_the_last_article_is_accepted():
    pages = [["Điều 1. A", "nội dung", "Nơi nhận:", "TM. CHỦ TỊCH"]]
    idx = index_lines(pages)
    ends = [(c.line_idx, c.accepted) for c in idx.candidates if c.kind == "end"]
    assert ends == [(2, True), (3, False)]
    assert idx.get("1").end_line == 2


def test_section_heading_ends_the_previous_article():
    pages = [["Điều 1. A", "nội dung", "Mục 1. Phạm vi", "tiếp"], ["Điều 2. B"]]
    idx = index_lines(pages)
    art = idx.get("1")
    assert (art.start_line, art.end_line) == (0, 2)
    assert art.text == "Điều 1. A nội dung"
    assert idx.lines[art.end_line].text == "Mục 1. Phạm vi"
    assert [c.kind for c in idx.candidates] == ["article", "section", "article"]


def test_multi_appendix_end_page():
    pages = [
        ["Điều 1. A", "nội dung"],
        ["PHỤ LỤC I", "BẢNG MỘT", "dòng"],
        ["PHỤ LỤC II", "BẢNG HAI", "dòng khác"],
    ]
    idx = index_lines(pages)
    assert idx.appendices == [
        {"appendix_id": "I", "title": "BẢNG MỘT", "start_page": 2, "end_page": 2},
        {"appendix_id": "II", "title": "BẢNG HAI", "start_page": 3, "end_page": 3},
    ]


# --------------------------------------------------------------- parity cases


def test_nfd_and_case_variants():
    pages = [[unicodedata.normalize("NFD", "Điều 1. Một"), "nội dung."],
             ["ĐIỀU 2. Hai", "nội dung."],
             ["Ðiều 3: Ba"]]  # U+00D0 look-alike instead of U+0110
    idx = index_lines(pages)
    assert [(a.article_id, a.start_page, a.end_page) for a in idx.articles] == [
        ("1", 1, 1), ("2", 2, 2), ("3", 3, 3)]


def test_not_at_line_start_is_ignored():
    idx = index_lines([["Điều 1. Một", "Theo quy định tại Điều 5. Luật này thì..."], ["Điều 2. Hai"]])
    assert [a.article_id for a in idx.articles] == ["1", "2"]


def test_out_of_order_reference_rejected_by_increasing_constraint():
    pages = [["Điều 1. A", "x."], ["Điều 2. B", "Điều 40. Bộ luật dân sự trích dẫn", "y."], ["Điều 3. C"]]
    idx = index_lines(pages)
    assert [a.article_id for a in idx.articles] == ["1", "2", "3"]
    assert idx.get("2").end_page == 2
    rejected = next(c for c in idx.candidates if c.number == "40")
    assert not rejected.accepted and rejected.reason == "breaks increasing article order"


def test_wrapped_cross_reference_with_wrong_number_is_rejected():
    pages = [["Điều 1. A", "Áp dụng theo quy định tại", "Điều 7. Luật Đất đai.", "Điều 2. B"]]
    idx = index_lines(pages)
    assert [a.article_id for a in idx.articles] == ["1", "2"]
    rejected = next(c for c in idx.candidates if c.number == "7")
    assert not rejected.accepted and rejected.reason == "breaks increasing article order"


def test_weak_candidate_accepted_as_the_next_article():
    pages = [["Điều 1. A", "theo quy định tại", "Điều 2. B"]]
    idx = index_lines(pages)
    cand = next(c for c in idx.candidates if c.number == "2")
    assert cand.accepted and cand.reason == "weak"
    assert [a.article_id for a in idx.articles] == ["1", "2"]


def test_weak_candidate_accepted_when_it_continues_the_same_number():
    pages = [["Điều 1. A", "theo quy định tại", "Điều 1a. B"]]
    idx = index_lines(pages)
    cand = next(c for c in idx.candidates if c.number == "1a")
    assert cand.accepted and cand.reason == "weak"
    assert [a.article_id for a in idx.articles] == ["1", "1a"]


def test_lettered_articles_keep_order_and_spans():
    pages = [[
        "Điều 3. Ba", "nội dung ba.",
        "Điều 3a. Ba a", "nội dung 3a.",
        "Điều 3b. Ba b", "nội dung 3b.",
        "Điều 4. Bốn", "nội dung bốn.",
    ]]
    idx = index_lines(pages)
    assert [a.article_id for a in idx.articles] == ["3", "3a", "3b", "4"]
    assert [(a.start_line, a.end_line) for a in idx.articles] == [(0, 2), (2, 4), (4, 6), (6, 8)]
    assert idx.get("3a").title == "Ba a"
    assert idx.get("3a").text == "Điều 3a. Ba a nội dung 3a."


def test_headings_inside_straight_quotes_are_rejected():
    pages = [["Điều 1. A", 'Mở ngoặc "', "Điều 2. Trích dẫn", 'đóng ngoặc"', "Điều 3. B"]]
    idx = index_lines(pages)
    assert [a.article_id for a in idx.articles] == ["1", "3"]
    cand = next(c for c in idx.candidates if c.number == "2")
    assert not cand.accepted and cand.reason == "inside quotes"


def test_quote_valve_resets_after_max_quote_lines():
    pages = [["Điều 1. A", '"trích dẫn mở'] + ["dòng trích dẫn"] * 420 + ["Điều 2. B"]]
    idx = index_lines(pages, max_quote_lines=400)
    assert [a.article_id for a in idx.articles] == ["1", "2"]
    hidden = index_lines(pages, max_quote_lines=1000)
    assert [a.article_id for a in hidden.articles] == ["1"]


def test_article_spanning_pages_until_next_chapter():
    pages = [["Chương I", "CHUNG", "Điều 1. A", "x"], ["y"], ["z", "Chương II", "RIÊNG", "Điều 2. B"]]
    idx = index_lines(pages)
    art = idx.get("1")
    assert (art.start_page, art.end_page) == (1, 3)
    assert (art.start_line, art.end_line) == (2, 6)
    assert art.text == "Điều 1. A x y z"
    assert idx.get("2").chapter == "II"


def test_body_mention_of_chapter_is_not_a_heading():
    idx = index_lines([["Chương I", "Điều 1. A", "Chương II của Luật này quy định"], ["Điều 2. B"]])
    assert [c.chapter_id for c in idx.chapters] == ["I"]


def test_chapter_title_from_next_line_and_first_chapter_assignment():
    idx = index_lines([["Chương I", "NHỮNG QUY ĐỊNH CHUNG", "Điều 1. A", "x"], ["Điều 2. B"]])
    assert [(c.chapter_id, c.title) for c in idx.chapters] == [("I", "NHỮNG QUY ĐỊNH CHUNG")]
    assert idx.get("1").chapter == "I"
    assert idx.get("2").chapter == "I"


# ------------------------------------------------------------------ utilities


def test_remove_headers_footers_keeps_body():
    pages = [["CÔNG BÁO/Số 5", "Điều 1. A", "text", "- 1 -"],
             ["CÔNG BÁO/Số 6", "more text", "- 2 -"],
             ["CÔNG BÁO/Số 7", "Điều 2. B", "- 3 -"]]
    cleaned = remove_headers_footers(pages)
    assert cleaned == [["Điều 1. A", "text"], ["more text"], ["Điều 2. B"]]


def test_remove_headers_footers_at_exactly_half_the_pages():
    pages = [["Điều 1. A", "DÒNG LẶP", "text 1"],
             ["Điều 2. B", "DÒNG LẶP", "text 2"],
             ["Điều 3. C", "khác 3", "text 3"],
             ["Điều 4. D", "khác 4", "text 4"]]
    cleaned = remove_headers_footers(pages)  # edge=2, min_ratio=0.5, 2/4 == 0.5
    assert cleaned == [["Điều 1. A"], ["Điều 2. B"], ["Điều 3. C"], ["Điều 4. D"]]
    # One notch stricter and the same line survives.
    strict = remove_headers_footers(pages, min_ratio=0.51)
    assert strict[0] == ["Điều 1. A", "DÒNG LẶP"] and strict[1] == ["Điều 2. B", "DÒNG LẶP"]


def test_remove_headers_footers_edge_one_does_not_reach_the_second_line():
    pages = [["Điều 1. A", "DÒNG LẶP", "text 1"],
             ["Điều 2. B", "DÒNG LẶP", "text 2"],
             ["Điều 3. C", "khác 3", "text 3"],
             ["Điều 4. D", "khác 4", "text 4"]]
    cleaned = remove_headers_footers(pages, edge=1)
    assert cleaned[0] == ["Điều 1. A", "DÒNG LẶP"]
    assert cleaned[1] == ["Điều 2. B", "DÒNG LẶP"]


def test_index_pdf_accepts_file_kwarg(pdf_dir):
    idx = index_pdf(pdf_dir / "luat_99_2024.pdf", file="custom-name.pdf")
    assert idx.file == "custom-name.pdf"
    assert idx.to_dict()["file"] == "custom-name.pdf"


def test_to_dict_omits_debug_fields():
    idx = index_lines([["Điều 1. A", "x"]], file="f.pdf")
    payload = idx.to_dict()
    assert set(payload) == {"file", "n_pages", "articles", "chapters", "appendices"}
    assert payload["file"] == "f.pdf" and payload["n_pages"] == 1
    assert set(payload["articles"][0]) == {
        "article_id", "title", "start_page", "end_page",
        "chapter", "start_line", "end_line", "text", "part", "section", "subsection"}
    assert "candidates" not in payload and "lines" not in payload and "headings" not in payload


# ------------------------------------------------- Part / Subsection / hierarchy


def _kinds(idx, accepted=True):
    return [(c.kind, c.number, c.title) for c in idx.candidates
            if c.kind in ("part", "chapter", "section", "subsection") and c.accepted == accepted]


def test_part_ordinal_forms_and_next_line_title():
    idx = index_lines([[
        "Phần thứ nhất", "NHỮNG QUY ĐỊNH CHUNG", "Điều 1. A", "x",
        "PHẦN THỨ HAI. Tiêu đề cùng dòng", "Điều 2. B", "y",
        "Phần thứ mười một", "Điều 3. C", "z",
    ]])
    assert [(h.kind, h.number, h.title) for h in idx.headings] == [
        ("part", "thứ nhất", "NHỮNG QUY ĐỊNH CHUNG"),
        ("part", "thứ hai", "Tiêu đề cùng dòng"),
        ("part", "thứ mười một", ""),
    ]
    assert [a.part for a in idx.articles] == ["thứ nhất", "thứ hai", "thứ mười một"]
    # Part headings are span boundaries: the title line is not article text.
    assert idx.get("1").text == "Điều 1. A x"


def test_part_roman_alone_is_a_heading_with_next_line_title():
    idx = index_lines([["PHẦN II", "QUY ĐỊNH RIÊNG", "Điều 1. A", "x"]])
    assert [(h.kind, h.number, h.title) for h in idx.headings] == [("part", "II", "QUY ĐỊNH RIÊNG")]


@pytest.mark.parametrize("line", [
    "Phần I: Kiến thức chung, 60 câu hỏi",
    "Phần II. Tóm tắt",
    "Phần thứ hai của hợp đồng",
    "Phần này quy định",
    "Chương IX Phần này.",
])
def test_part_lookalike_body_lines_are_not_headings(line):
    idx = index_lines([["Điều 1. A", "x", line, "y"]])
    assert idx.headings == []
    assert idx.get("1").text == f"Điều 1. A x {line} y"


def test_quoted_part_is_rejected():
    idx = index_lines([["Điều 1. A", "Sửa đổi như sau:", "“Phần thứ nhất", "nội dung", "Điều 2. B”"]])
    assert idx.headings == []


def test_repeated_part_is_rejected_and_not_a_boundary():
    idx = index_lines([
        ["Phần thứ nhất", "TIÊU ĐỀ", "Điều 1. A", "x"],
        ["Phần thứ nhất", "tiếp theo", "Điều 2. B", "y"],
    ])
    assert [h.number for h in idx.headings] == ["thứ nhất"]
    rejected = [c for c in idx.candidates if c.kind == "part" and not c.accepted]
    assert [c.reason for c in rejected] == ["repeated part heading"]
    assert "Phần thứ nhất" in idx.get("1").text   # still inside Điều 1's span


def test_subsection_and_section_next_line_title():
    idx = index_lines([[
        "Chương I", "CHUNG", "Mục 1", "QUY ĐỊNH MỤC", "Tiểu mục 1", "Tiêu đề tiểu mục", "Điều 1. A", "x",
        "Tiểu mục 2. Cùng dòng", "Điều 2. B", "y",
    ]])
    assert [(h.kind, h.number, h.title) for h in idx.headings] == [
        ("chapter", "I", "CHUNG"), ("section", "1", "QUY ĐỊNH MỤC"),
        ("subsection", "1", "Tiêu đề tiểu mục"), ("subsection", "2", "Cùng dòng"),
    ]
    assert (idx.get("1").subsection, idx.get("2").subsection) == ("1", "2")
    assert idx.get("1").text == "Điều 1. A x"  # subsection is a span boundary


def test_chapter_without_title_followed_by_section_gets_empty_title():
    idx = index_lines([["Chương I", "Mục 1", "TIÊU ĐỀ MỤC", "Điều 1. A", "x"]])
    assert [(h.kind, h.title) for h in idx.headings] == [("chapter", ""), ("section", "TIÊU ĐỀ MỤC")]
    assert idx.chapters[0].title == ""


def test_hierarchy_assignment_and_resets():
    idx = index_lines([[
        "Phần thứ nhất", "P1", "Chương I", "C1", "Mục 1", "S1", "Tiểu mục 1", "T1", "Điều 1. A", "x",
        "Tiểu mục 2", "T2", "Điều 2. B", "x",
        "Mục 2", "S2", "Điều 3. C", "x",                  # new Section resets subsection
        "Chương II", "C2", "Điều 4. D", "x",              # new Chapter resets section/subsection
        "Phần thứ hai", "P2", "Điều 5. E", "x",           # new Part resets chapter
    ]])
    got = {a.article_id: (a.part, a.chapter, a.section, a.subsection) for a in idx.articles}
    assert got == {
        "1": ("thứ nhất", "I", "1", "1"),
        "2": ("thứ nhất", "I", "1", "2"),
        "3": ("thứ nhất", "I", "2", ""),
        "4": ("thứ nhất", "II", "", ""),
        "5": ("thứ hai", "", "", ""),
    }
    assert [h.kind for h in idx.headings] == [
        "part", "chapter", "section", "subsection", "subsection", "section", "chapter", "part"]


def test_signature_end_variants_exclude_the_last_article_tail():
    for end in ("Bộ luật này đã được Quốc hội nước CHXHCN Việt Nam thông qua", "Bộ luật này được Quốc hội khóa XIII",
                "CHỦ TỊCH QUỐC HỘI"):
        idx = index_lines([["Điều 1. A", "x", "Điều 2. B", "y", end, "Nguyễn Văn A"]])
        assert idx.get("2").text == "Điều 2. B y"
    # A sentence that merely begins with the name is not the signature.
    idx = index_lines([["Điều 1. A", "CHỦ TỊCH QUỐC HỘI quy định", "x"]])
    assert "x" in idx.get("1").text


@pytest.mark.parametrize("line", ["PHẦN C", "Phần D", "Phần M", "PHẦN L"])
def test_lettered_form_sections_are_not_roman_parts(line):
    assert index_lines([["Điều 1. A", "x", line, "y"]]).headings == []


@pytest.mark.parametrize("line, number", [("PHẦN IV", "IV"), ("Phần XII", "XII"), ("PHẦN I", "I")])
def test_canonical_roman_part_alone_is_a_heading(line, number):
    idx = index_lines([[line, "TIÊU ĐỀ", "Điều 1. A", "x"]])
    assert [(h.kind, h.number) for h in idx.headings] == [("part", number)]
