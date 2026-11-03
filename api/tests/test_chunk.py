"""Legal-structure chunker (story 2.1b): config, splitting, merging, layouts, ids, end-to-end."""

from __future__ import annotations

import dataclasses
import uuid

import pytest

from fixtures.make_synthetic_pdfs import write_doc
from rag.ingest.article_index import index_lines
from rag.ingest.chunk import (
    DEFAULT_CONFIG_PATH,
    LAYOUTS,
    Chunk,
    ChunkConfig,
    ChunkDocument,
    chunk,
    count_tokens,
    load_chunk_config,
)
from rag.ingest.parse import parse_pdf

# long, tiny_clause, tiny_article, fixed_window, fixed_overlap, split_overlap
CFG = ChunkConfig(100, 10, 20, 50, 10, 10)
TITLE = "Luật thử nghiệm"
DOC_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")


def words(n: int, tag: str = "w") -> str:
    return " ".join(f"{tag}{i}" for i in range(n))


def make_doc(*pages: list[str], doc_id: uuid.UUID = DOC_ID, title: str = TITLE) -> ChunkDocument:
    return ChunkDocument(doc_id, title, index_lines(list(pages)))


def check_invariants(doc: ChunkDocument, chunks: list[Chunk], cfg: ChunkConfig, layout: str) -> None:
    """The structural guarantees every layout must keep, on any input."""
    assert [c.ordinal for c in chunks] == list(range(len(chunks)))
    assert len({c.chunk_id for c in chunks}) == len(chunks)
    arts = {a.article_id: a for a in doc.index.articles}
    for c in chunks:
        assert c.chunk_id == uuid.uuid5(doc.doc_id, f"{layout}:{c.ordinal}")
        assert c.layout == layout and c.doc_id == doc.doc_id
        assert len(c.article_ids) >= 1 and c.start_page <= c.end_page
        if layout == "fixed":
            assert c.merge_record is None and c.breadcrumb == "" and c.article_title == ""
            continue
        assert count_tokens(c.text) <= cfg.long_article_split_tokens
        if len(c.article_ids) > 1:
            rec = c.merge_record
            assert rec and rec["reason"] == "tiny_article" and rec["article_ids"] == c.article_ids
            assert rec["threshold"] == cfg.tiny_article_merge_tokens
            keys = {(a.part, a.chapter, a.section, a.subsection) for a in map(arts.get, c.article_ids)}
            assert len(keys) == 1, "merge crossed a Part/Chapter/Section/Subsection"
        else:
            art = arts[c.article_ids[0]]
            assert c.text in art.text
            if c.merge_record:
                assert c.merge_record["reason"] == "tiny_clause"
                assert c.merge_record["article_ids"] == c.article_ids
        if c.merge_record:
            assert set(c.merge_record) == {"reason", "threshold", "article_ids", "chapter_ids"}


# ------------------------------------------------------------------- config


def test_shipped_config_holds_the_placeholders():
    assert load_chunk_config() == ChunkConfig(1200, 80, 50, 512, 64, 64)
    assert DEFAULT_CONFIG_PATH.name == "chunking.yaml"


def _write_cfg(tmp_path, body: str):
    path = tmp_path / "c.yaml"
    path.write_text(body, encoding="utf-8")
    return path


_ALL = {"long_article_split_tokens": 1200, "tiny_clause_merge_tokens": 80, "tiny_article_merge_tokens": 50,
        "fixed_window_tokens": 512, "fixed_overlap_tokens": 64, "split_overlap_tokens": 64}


def _yaml(values: dict) -> str:
    return "chunk:\n" + "".join(f"  {k}: {v}\n" for k, v in values.items())


@pytest.mark.parametrize("key", sorted(_ALL))
def test_config_missing_key_names_the_key(tmp_path, key):
    values = {k: v for k, v in _ALL.items() if k != key}
    with pytest.raises(ValueError, match=key):
        load_chunk_config(_write_cfg(tmp_path, _yaml(values)))


def test_config_unknown_key(tmp_path):
    with pytest.raises(ValueError, match="surprise"):
        load_chunk_config(_write_cfg(tmp_path, _yaml({**_ALL, "surprise": 1})))


@pytest.mark.parametrize("key", sorted(_ALL))
@pytest.mark.parametrize("bad", ["0", "-5", "1.5", "abc", "true", "null"])
def test_config_bad_values_name_the_key(tmp_path, key, bad):
    with pytest.raises(ValueError, match=key):
        load_chunk_config(_write_cfg(tmp_path, _yaml({**_ALL, key: bad})))


@pytest.mark.parametrize("values", [
    {"fixed_window_tokens": 64},                      # overlap == window
    {"fixed_overlap_tokens": 600},                    # overlap > window
    {"split_overlap_tokens": 1200},                   # overlap == cap
])
def test_config_overlap_must_be_smaller_than_window(tmp_path, values):
    with pytest.raises(ValueError, match="overlap"):
        load_chunk_config(_write_cfg(tmp_path, _yaml({**_ALL, **values})))


def test_config_io_and_yaml_errors_are_value_errors(tmp_path):
    missing = tmp_path / "nope.yaml"
    with pytest.raises(ValueError, match="nope.yaml"):
        load_chunk_config(missing)
    with pytest.raises(ValueError, match="c.yaml"):
        load_chunk_config(_write_cfg(tmp_path, "chunk: [unclosed"))
    with pytest.raises(ValueError, match="'chunk:'"):
        load_chunk_config(_write_cfg(tmp_path, "- just\n- a list\n"))


def test_config_is_frozen_and_rejects_bool():
    with pytest.raises(dataclasses.FrozenInstanceError):
        CFG.fixed_window_tokens = 1  # type: ignore[misc]
    with pytest.raises(ValueError, match="fixed_window_tokens"):
        ChunkConfig(100, 10, 20, True, 1, 10)  # type: ignore[arg-type]


def test_unknown_layout_names_the_layout():
    with pytest.raises(ValueError, match="foo"):
        chunk(make_doc(["Điều 1. A", "x"]), "foo", CFG)
    assert LAYOUTS == ("fixed", "article", "article_bc")


# --------------------------------------------------------------- splitting


def _long_khoan_doc():
    return make_doc([
        "Chương I", "CHUNG", "Điều 5. Quy tắc",
        f"1. {words(38, 'a')}", f"2. {words(38, 'b')}", f"3. {words(38, 'c')}", f"4. {words(38, 'd')}",
    ])


def test_long_article_splits_per_khoan_with_heading_on_the_first():
    doc = _long_khoan_doc()
    chunks = chunk(doc, "article_bc", CFG)
    check_invariants(doc, chunks, CFG, "article_bc")
    assert len(chunks) == 4
    assert chunks[0].text.startswith("Điều 5. Quy tắc 1. a0 ")
    assert [c.text.split()[0] for c in chunks[1:]] == ["2.", "3.", "4."]
    assert all(c.article_ids == ["5"] and c.merge_record is None for c in chunks)
    assert chunks[0].breadcrumb == f"{TITLE} > Chương I. CHUNG"
    for c in chunks[1:]:
        assert c.breadcrumb == f"{TITLE} > Chương I. CHUNG > Điều 5. Quy tắc"
    # " ".join of all pieces equals the Article text.
    assert " ".join(c.text for c in chunks) == doc.index.get("5").text


def test_long_khoan_splits_per_diem_with_lead_in():
    lead = "1. Các hành vi sau đây bị cấm:"
    doc = make_doc([
        "Điều 7. Hành vi bị cấm", lead,
        *[f"{ch}) {words(30, ch)}" for ch in "abcde"],
    ])
    chunks = chunk(doc, "article_bc", CFG)
    check_invariants(doc, chunks, CFG, "article_bc")
    assert len(chunks) == 5
    assert chunks[0].text.startswith(f"Điều 7. Hành vi bị cấm {lead} a) a0")
    assert chunks[0].breadcrumb == TITLE
    for c, ch in zip(chunks[1:], "bcde"):
        assert c.text.startswith(f"{ch}) ")
        assert c.breadcrumb == f"{TITLE} > Điều 7. Hành vi bị cấm > {lead}"
    assert " ".join(c.text for c in chunks) == doc.index.get("7").text


def test_diem_piece_starting_its_khoan_has_no_lead_in_suffix():
    doc = make_doc([
        "Điều 7. T", f"1. {words(40, 'k')}",
        "2. Lead hai:", *[f"{ch}) {words(60, ch)}" for ch in "ab"],
    ])
    chunks = chunk(doc, "article_bc", CFG)
    second_khoan_first = next(c for c in chunks if c.text.startswith("2. Lead hai: a)"))
    assert second_khoan_first.breadcrumb == f"{TITLE} > Điều 7. T"
    b_piece = next(c for c in chunks if c.text.startswith("b) "))
    assert b_piece.breadcrumb == f"{TITLE} > Điều 7. T > 2. Lead hai:"


def test_article_without_khoan_splits_per_diem():
    doc = make_doc(["Điều 8. Không khoản", "Các trường hợp sau:",
                    *[f"{ch}) {words(40, ch)}" for ch in "abc"]])
    chunks = chunk(doc, "article_bc", CFG)
    check_invariants(doc, chunks, CFG, "article_bc")
    assert [c.text.split()[0] for c in chunks] == ["Điều", "b)", "c)"]
    assert chunks[1].breadcrumb == f"{TITLE} > Điều 8. Không khoản > Các trường hợp sau:"
    assert " ".join(c.text for c in chunks) == doc.index.get("8").text


def test_no_structure_falls_back_to_overlapping_windows():
    doc = make_doc(["Điều 9. Dài", words(250)])
    chunks = chunk(doc, "article_bc", CFG)
    check_invariants(doc, chunks, CFG, "article_bc")
    tokens = doc.index.get("9").text.split()
    sizes = [count_tokens(c.text) for c in chunks]
    assert sizes[:-1] == [100] * (len(sizes) - 1)
    # Windows step by 100 - 10 and the last one ends at the last token.
    for k, c in enumerate(chunks):
        assert c.text.split() == tokens[k * 90:k * 90 + 100]
    assert chunks[-1].text.split()[-1] == tokens[-1]
    assert chunks[0].breadcrumb == TITLE
    assert chunks[1].breadcrumb == f"{TITLE} > Điều 9. Dài"


def test_oversized_khoan_without_diem_becomes_windows_inside_the_khoan():
    doc = make_doc(["Điều 3. T", f"1. {words(10, 'a')}", f"2. {words(150, 'b')}"])
    chunks = chunk(doc, "article", CFG)
    check_invariants(doc, chunks, CFG, "article")
    assert all(count_tokens(c.text) <= 100 for c in chunks)
    assert len(chunks) >= 2


def test_tiny_khoan_joins_the_next_piece_and_is_recorded():
    doc = make_doc(["Điều 4. T", f"1. {words(50, 'a')}", "2. Ngắn.", f"3. {words(50, 'c')}"])
    chunks = chunk(doc, "article", CFG)
    check_invariants(doc, chunks, CFG, "article")
    assert len(chunks) == 2
    assert chunks[1].text.startswith("2. Ngắn. 3. c0")
    assert chunks[1].merge_record == {"reason": "tiny_clause", "threshold": 10,
                                      "article_ids": ["4"], "chapter_ids": []}
    assert chunks[0].merge_record is None


def test_last_tiny_khoan_joins_the_previous_piece():
    doc = make_doc(["Điều 4. T", f"1. {words(50, 'a')}", f"2. {words(50, 'b')}", "3. Hết."])
    chunks = chunk(doc, "article", CFG)
    check_invariants(doc, chunks, CFG, "article")
    assert len(chunks) == 2 and chunks[1].text.endswith("3. Hết.")
    assert chunks[1].merge_record["reason"] == "tiny_clause"


def test_tiny_piece_stays_alone_only_when_the_cap_forbids_the_join():
    doc = make_doc(["Điều 4. T", f"1. {words(95, 'a')}", "2. Ngắn gọn.", f"3. {words(97, 'c')}"])
    chunks = chunk(doc, "article", CFG)
    check_invariants(doc, chunks, CFG, "article")
    assert [c.merge_record for c in chunks] == [None, None, None]
    assert chunks[1].text == "2. Ngắn gọn."


def test_tiny_khoan_next_to_a_sub_split_khoan_joins_the_adjacent_diem_piece():
    doc = make_doc([
        "Điều 6. T", "1. Ngắn:",
        *[f"{ch}) {words(45, ch)}" for ch in "abc"],
        "2. Bé.",
    ])
    chunks = chunk(doc, "article", CFG)
    check_invariants(doc, chunks, CFG, "article")
    # "2. Bé." (2 tokens) joined the previous piece "c) ..." (the cap fits 45 + 2).
    assert chunks[-1].text.startswith("c) ") and chunks[-1].text.endswith("2. Bé.")
    assert chunks[-1].merge_record["reason"] == "tiny_clause"


def test_quoted_numbered_lines_never_start_a_piece():
    doc = make_doc([
        "Điều 1. Sửa đổi",
        f"1. Sửa đổi Điều 5 như sau: {words(10, 'x')}",
        "“Điều 5. Mới",
        f"1. {words(25, 'q')}",
        f"a) {words(15, 'r')}",
        f"2. {words(15, 's')}”",
        f"2. {words(40, 'z')}",
    ])
    chunks = chunk(doc, "article", CFG)
    check_invariants(doc, chunks, CFG, "article")
    for c in chunks:
        assert not c.text.startswith(("a) ", "“"))
    # The amendment item stays in one piece with its quoted block.
    first = chunks[0].text
    assert "q0" in first and "s0" in first and "z0" not in first
    assert " ".join(c.text for c in chunks) == doc.index.get("1").text


def test_year_like_number_does_not_start_a_khoan():
    doc = make_doc(["Điều 2. T", f"1. {words(60, 'a')}", f"Căn cứ Luật năm", f"2025. {words(60, 'b')}"])
    chunks = chunk(doc, "article", CFG)
    check_invariants(doc, chunks, CFG, "article")
    assert any("2025. b0" in c.text and not c.text.startswith("2025.") for c in chunks)


# ---------------------------------------------------------- tiny articles


def test_adjacent_tiny_articles_merge_until_threshold_and_are_recorded():
    doc = make_doc(["Chương I", "CHUNG",
                    "Điều 1. A", words(6, "a"), "Điều 2. B", words(6, "b"), "Điều 3. C", words(6, "c"),
                    "Điều 4. D", words(6, "d")])
    chunks = chunk(doc, "article_bc", CFG)
    check_invariants(doc, chunks, CFG, "article_bc")
    # Each Article ~ 9 tokens; the group closes once the sum reaches 20.
    assert [c.article_ids for c in chunks] == [["1", "2", "3"], ["4"]]
    assert chunks[0].merge_record == {"reason": "tiny_article", "threshold": 20,
                                      "article_ids": ["1", "2", "3"], "chapter_ids": ["I"]}
    assert chunks[0].article_title == "A; B; C" and chunks[1].article_title == "D"
    assert chunks[0].text == doc.index.get("1").text + " " + doc.index.get("2").text + " " + doc.index.get("3").text
    assert chunks[0].breadcrumb == f"{TITLE} > Chương I. CHUNG"


def test_lone_tiny_article_stays_alone_and_unmerged():
    doc = make_doc(["Điều 1. A", words(5), "Điều 2. B", words(60)])
    chunks = chunk(doc, "article", CFG)
    assert [c.article_ids for c in chunks] == [["1"], ["2"]]
    assert all(c.merge_record is None for c in chunks)


@pytest.mark.parametrize("separator", [
    ["Chương II", "T"], ["Mục 1", "T"], ["Tiểu mục 1", "T"], ["Phần thứ hai", "T"],
])
def test_tiny_articles_are_not_merged_across_a_structural_boundary(separator):
    doc = make_doc(["Điều 1. A", words(3), *separator, "Điều 2. B", words(3)])
    chunks = chunk(doc, "article", CFG)
    check_invariants(doc, chunks, CFG, "article")
    assert [c.article_ids for c in chunks] == [["1"], ["2"]]


def test_tiny_article_merge_never_exceeds_the_cap():
    cfg = ChunkConfig(30, 5, 29, 50, 10, 10)
    doc = make_doc(["Điều 1. A", words(20), "Điều 2. B", words(20), "Điều 3. C", words(20)])
    chunks = chunk(doc, "article", cfg)
    check_invariants(doc, chunks, cfg, "article")
    assert [c.article_ids for c in chunks] == [["1"], ["2"], ["3"]]


def test_repeated_part_heading_is_not_a_boundary():
    doc = make_doc(["Phần thứ nhất", "P", "Điều 1. A", words(3), "Phần thứ nhất", "Điều 2. B", words(3)])
    chunks = chunk(doc, "article", CFG)
    check_invariants(doc, chunks, CFG, "article")
    assert [c.article_ids for c in chunks] == [["1", "2"]]


def test_boluat_signature_is_not_in_the_last_article():
    doc = make_doc(["Điều 1. A", words(30), "Điều 2. Hiệu lực", "Bộ luật này có hiệu lực từ năm 2026.",
                    "Bộ luật này đã được Quốc hội thông qua ngày 1 tháng 1.", "CHỦ TỊCH QUỐC HỘI", "Nguyễn A"])
    for layout in ("fixed", "article", "article_bc"):
        chunks = chunk(doc, layout, CFG)
        assert not any("CHỦ TỊCH" in c.text or "đã được Quốc hội" in c.text for c in chunks)


# ------------------------------------------------------------------ layouts


def _mixed_doc():
    return make_doc(
        ["Phần thứ nhất", "P1", "Chương I", "C1", "Mục 1", "S1",
         "Điều 1. A", words(5), "Điều 2. B", words(5),
         "Điều 3. C", f"1. {words(60, 'a')}", f"2. {words(60, 'b')}"],
        ["Chương II", "C2", "Điều 4. D", words(300), "Điều 5. E", words(70)],
    )


def test_article_and_article_bc_differ_only_by_breadcrumb():
    doc = _mixed_doc()
    a = chunk(doc, "article", CFG)
    b = chunk(doc, "article_bc", CFG)
    check_invariants(doc, a, CFG, "article")
    check_invariants(doc, b, CFG, "article_bc")
    assert len(a) == len(b) > 4
    for x, y in zip(a, b):
        assert (x.article_ids, x.text, x.start_page, x.end_page, x.merge_record) == \
               (y.article_ids, y.text, y.start_page, y.end_page, y.merge_record)
        assert x.breadcrumb == "" and x.embedded_text == x.text
        assert y.embedded_text == y.breadcrumb + "\n" + y.text
        assert y.embedded_text.startswith(y.breadcrumb + "\n")
    # article_title appears in a breadcrumb only for split pieces after the first.
    for y in b:
        in_crumb = f"Điều {y.article_ids[0]}. " in y.breadcrumb
        split_follow = len(y.article_ids) == 1 and not y.text.startswith("Điều ")
        assert in_crumb == split_follow
    # the full hierarchy path is in the breadcrumb
    assert b[0].breadcrumb == f"{TITLE} > Phần thứ nhất. P1 > Chương I. C1 > Mục 1. S1"


def test_every_chunk_of_a_not_split_article_lies_inside_its_span():
    doc = _mixed_doc()
    for c in chunk(doc, "article", CFG):
        if len(c.article_ids) == 1:
            assert c.text in doc.index.get(c.article_ids[0]).text


def test_fixed_windows_cover_articles_in_order():
    doc = _mixed_doc()
    chunks = chunk(doc, "fixed", CFG)
    check_invariants(doc, chunks, CFG, "fixed")
    tokens = [t for a in doc.index.articles for t in a.text.split()]
    assert len(chunks[0].text.split()) == 50
    for k, c in enumerate(chunks):
        assert c.text.split() == tokens[k * 40:k * 40 + 50]
        assert c.embedded_text == c.text
    assert chunks[-1].text.split()[-1] == tokens[-1]
    assert any(len(c.article_ids) > 1 for c in chunks)
    assert chunks[0].article_ids[0] == "1"
    covered = [a for c in chunks for a in c.article_ids]
    assert set(covered) == {"1", "2", "3", "4", "5"}


def test_fixed_single_short_document_is_one_window():
    chunks = chunk(make_doc(["Điều 1. A", "x y z"]), "fixed", CFG)
    assert len(chunks) == 1 and chunks[0].article_ids == ["1"] and chunks[0].text == "Điều 1. A x y z"


def test_document_without_articles_has_no_chunks():
    doc = ChunkDocument(DOC_ID, TITLE, index_lines([["không có điều nào"]]))
    assert all(chunk(doc, layout, CFG) == [] for layout in LAYOUTS)


# ---------------------------------------------------------------------- ids


def test_chunking_is_deterministic():
    doc = _mixed_doc()
    for layout in LAYOUTS:
        assert chunk(doc, layout, CFG) == chunk(_mixed_doc(), layout, CFG)


def test_ids_are_disjoint_across_documents_and_layouts():
    other = uuid.UUID("22222222-2222-2222-2222-222222222222")
    ids = []
    for doc_id in (DOC_ID, other):
        doc = dataclasses.replace(_mixed_doc(), doc_id=doc_id)
        for layout in LAYOUTS:
            ids += [c.chunk_id for c in chunk(doc, layout, CFG)]
    assert len(ids) == len(set(ids))


# --------------------------------------------------------------- end to end


def _footnote_pages():
    return [
        ["Điều 1. Một", "Nội dung điều một có chữ.", "x" * 60, "y" * 60, "z" * 60, "w" * 60, "_____",
         "1. Ghi chú chân trang một"],
        ["Điều 2. Hai", "Nội dung điều hai có chữ.", "x" * 60, "y" * 60, "z" * 60, "w" * 60, "-----",
         "2. Ghi chú chân trang hai"],
    ]


@pytest.mark.parametrize("fname", ["luat_99_2024.pdf", "luat_100_2024_sua_doi.pdf"])
@pytest.mark.parametrize("layout", LAYOUTS)
def test_end_to_end_synthetic_pdfs(pdf_dir, fname, layout):
    parsed = parse_pdf(pdf_dir / fname)
    doc = ChunkDocument(uuid.uuid4(), "Tiêu đề", parsed.index)
    chunks = chunk(doc, layout, CFG)
    check_invariants(doc, chunks, CFG, layout)
    assert chunks
    covered = {a for c in chunks for a in c.article_ids}
    assert covered == {a.article_id for a in parsed.index.articles}


def test_end_to_end_signature_and_appendix_are_in_no_chunk(pdf_dir):
    parsed = parse_pdf(pdf_dir / "luat_99_2024.pdf")
    doc = ChunkDocument(uuid.uuid4(), "Tiêu đề", parsed.index)
    for layout in LAYOUTS:
        for c in chunk(doc, layout, CFG):
            assert "CHỦ TỊCH" not in c.text and "PHỤ LỤC" not in c.text


def test_end_to_end_footnote_text_is_in_no_chunk(tmp_path):
    path = tmp_path / "fn.pdf"
    write_doc(path, _footnote_pages(), footer=False)
    parsed = parse_pdf(path)
    doc = ChunkDocument(uuid.uuid4(), "Tiêu đề", parsed.index)
    for layout in LAYOUTS:
        chunks = chunk(doc, layout, CFG)
        check_invariants(doc, chunks, CFG, layout)
        assert chunks and not any("Ghi chú chân trang" in c.text or "_____" in c.text for c in chunks)


def test_chunker_is_the_only_implementation_for_all_layouts():
    import rag.ingest.chunk as module

    public = [n for n, v in vars(module).items() if callable(v) and n.startswith("chunk") and v.__module__ == module.__name__]
    assert public == ["chunk"]


# ------------------------------------------------------ review follow-ups


def test_split_heading_title_line_does_not_start_a_khoan():
    doc = make_doc(["Điều", "8. Tiêu đề dài", f"1. {words(60, 'a')}", f"2. {words(60, 'b')}"])
    assert doc.index.get("8").title == "Tiêu đề dài"
    chunks = chunk(doc, "article_bc", CFG)
    check_invariants(doc, chunks, CFG, "article_bc")
    assert len(chunks) == 2
    assert chunks[0].text.startswith("Điều 8. Tiêu đề dài 1. a0")
    assert chunks[1].text.startswith("2. b0")


def test_split_heading_without_khoan_uses_diem_lead_in_after_both_heading_lines():
    doc = make_doc(["Điều", "8. Tiêu đề", "Các trường hợp:", *[f"{ch}) {words(60, ch)}" for ch in "ab"]])
    chunks = chunk(doc, "article_bc", CFG)
    assert chunks[1].breadcrumb == f"{TITLE} > Điều 8. Tiêu đề > Các trường hợp:"


def test_merged_article_titles_skip_empty_ones():
    doc = make_doc(["Điều 1. A", words(3), "Điều 2.", "1. x y z", "Điều 3. C", words(3)])
    assert doc.index.get("2").title == ""
    chunks = chunk(doc, "article", CFG)
    assert [c.article_ids for c in chunks] == [["1", "2", "3"]]
    assert chunks[0].article_title == "A; C"


def test_exact_pages_on_a_multi_page_document():
    # Page 1: Điều 1 (tiny) + start of Điều 2; page 2: rest of Điều 2; page 3: Điều 3, 4, 5.
    doc = make_doc(
        ["Điều 1. A", "t1 t2", "Điều 2. B", f"1. {words(30, 'a')}"],
        [f"2. {words(30, 'b')}", f"3. {words(30, 'c')}"],
        ["Điều 3. C", "u1 u2", "Điều 4. D", "u3 u4", "Điều 5. E", words(250, 'e')],
    )
    chunks = chunk(doc, "article", CFG)
    check_invariants(doc, chunks, CFG, "article")
    pages = [(c.article_ids, c.start_page, c.end_page) for c in chunks]
    # Điều 1 is tiny but its neighbour group is closed by the Điều 2 split: it stays alone.
    assert pages[0] == (["1"], 1, 1)
    # Điều 2 (93 tokens, unsplit) crosses the page 1/2 break.
    assert pages[1] == (["2"], 1, 2)
    # Điều 3 + 4 merge, both on page 3.
    assert pages[2] == (["3", "4"], 3, 3)
    # Điều 5 falls back to windows, all on page 3.
    assert all(p == (["5"], 3, 3) for p in pages[3:]) and len(pages) >= 5


def test_merged_tiny_article_group_spanning_pages():
    # Điều 1 ends page 1, Điều 2 sits on page 2: the merged chunk runs page 1 -> 2.
    doc = make_doc(["Điều 1. A", "t1 t2"], ["Điều 2. B", "t3 t4"])
    chunks = chunk(doc, "article", CFG)
    assert [(c.article_ids, c.start_page, c.end_page) for c in chunks] == [(["1", "2"], 1, 2)]
    assert chunks[0].merge_record["reason"] == "tiny_article"


def test_split_piece_crossing_a_page_break_and_piece_starting_on_page_two():
    doc = make_doc(
        ["Điều 1. A", f"1. {words(50, 'a')}", f"2. {words(30, 'b')}"],
        [f"{words(30, 'c')}", f"3. {words(50, 'd')}"],
    )
    chunks = chunk(doc, "article", CFG)
    check_invariants(doc, chunks, CFG, "article")
    assert [(c.start_page, c.end_page) for c in chunks] == [(1, 1), (1, 2), (2, 2)]
    assert chunks[1].text.startswith("2. b0") and chunks[2].text.startswith("3. d0")


def test_window_fallback_pages_follow_the_tokens():
    doc = make_doc(["Điều 1. A", words(60, 'a')], [words(100, 'b')])
    chunks = chunk(doc, "article", CFG)
    assert [(c.start_page, c.end_page) for c in chunks] == [(1, 2), (2, 2)]


def test_fixed_window_crossing_a_page_boundary():
    doc = make_doc(["Điều 1. A", words(46, 'a')], [words(60, 'b')])
    chunks = chunk(doc, "fixed", CFG)
    assert [(c.start_page, c.end_page) for c in chunks] == [(1, 2), (1, 2), (2, 2)]


def test_tiny_middle_piece_that_cannot_join_forward_joins_the_previous_piece():
    # pieces 61 (heading + K1), 3 (tiny), 98: 3 + 98 > 100, so the tiny one joins the first.
    cfg = CFG
    doc = make_doc(["Điều 4. T", f"1. {words(57, 'a')}", "2. Ngắn gọn.", f"3. {words(97, 'c')}"])
    chunks = chunk(doc, "article", cfg)
    check_invariants(doc, chunks, cfg, "article")
    assert [count_tokens(c.text) for c in chunks] == [64, 98]
    assert chunks[0].text.endswith("2. Ngắn gọn.")
    assert chunks[0].merge_record == {"reason": "tiny_clause", "threshold": 10,
                                      "article_ids": ["4"], "chapter_ids": []}
    assert chunks[1].merge_record is None

@pytest.mark.parametrize('layout', ['fixed', 'article_bc'])
def test_seed_layouts_and_rebuild_parser_support_both_layouts(layout, monkeypatch):
    import importlib.util
    from pathlib import Path
    from rag.ingest.stages import SEED_LAYOUTS
    assert SEED_LAYOUTS == (('fixed', 'word'), ('article_bc', 'word'))
    path = Path(__file__).resolve().parents[2] / 'scripts' / 'rebuild_index.py'
    spec = importlib.util.spec_from_file_location('rebuild_layout_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    seen = []
    def resolve(settings, version, selected_layout, tokenizer, **kwargs):
        seen.append((selected_layout, tokenizer))
        raise ValueError('stop after argument parsing')
    monkeypatch.setattr(module.index_sync, 'resolve_target', resolve)
    module.main(['--version', 'dev', '--layout', layout, '--tokenizer', 'word'],
                environ={'APP_ENV': 'dev'})
    assert seen == [(layout, 'word')]
