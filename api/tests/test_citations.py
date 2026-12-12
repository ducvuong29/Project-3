"""Owner-approved short and accessible citation fixtures."""
import pytest

from rag.citations import format_citation, short_name
from test_pipeline import make_chunk


@pytest.mark.parametrize("clause,suffix", [("khoản 2", " k2"), ("k2", " k2"),
    (" Khoản 2 ", " k2"), (None, ""), ("điểm a", ""), ("2 extra", "")])
def test_hngd_fixture_and_clause_normalization(clause, suffix):
    chunk = make_chunk(article_ids=("81",), title_vi="Luật Hôn nhân và gia đình", law_id="52/2014/QH13")
    assert format_citation(chunk, chunk, clause) == (
        f"Điều 81{suffix} · Luật HNGĐ 2014",
        f"Điều 81{suffix}, Luật Hôn nhân và gia đình 2014. Mở nguồn.")


@pytest.mark.parametrize("title,law_id,short,full", [
    ("Luật Hôn nhân và gia đình 2014", "52/2014/QH13", "Luật HNGĐ 2014", "Luật Hôn nhân và gia đình 2014"),
    ("Bộ luật Dân sự", "91/2015/QH13", "BLDS 2015", "Bộ luật Dân sự 2015"),
    ("Bộ luật Hình sự", "100/2015/QH13", "BLHS 2015", "Bộ luật Hình sự 2015"),
    ("Nghị định quy định chi tiết", "126/2014/NĐ-CP", "NĐ 126/2014", "Nghị định quy định chi tiết 2014"),
    ("Hiến pháp", "18/2013/L-CTN", "Hiến pháp 2013", "Hiến pháp 2013"),
])
def test_document_short_name_rules_and_no_duplicate_year(title, law_id, short, full):
    chunk = make_chunk(title_vi=title, law_id=law_id)
    assert format_citation(chunk, chunk, None) == (f"Điều 1 · {short}", f"Điều 1, {full}. Mở nguồn.")


def test_law_id_year_overrides_mismatched_title_year():
    chunk = make_chunk(title_vi="Luật Hôn nhân và gia đình 2000", law_id="52/2014/QH13")
    assert format_citation(chunk, chunk, None) == (
        "Điều 1 · Luật HNGĐ 2014",
        "Điều 1, Luật Hôn nhân và gia đình 2014. Mở nguồn.")


def test_title_year_is_fallback_when_law_id_has_no_year():
    chunk = make_chunk(title_vi="Luật Hôn nhân và gia đình 2014", law_id="UNKNOWN")
    assert format_citation(chunk, chunk, None)[0] == "Điều 1 · Luật HNGĐ 2014"


@pytest.mark.parametrize("title,law_id,short", [
    # The five corpus titles whose parenthetical glosses used to leak into the
    # initialism (QA 2026-12-12, F2).
    ("Bộ luật Hình sự (văn bản hợp nhất 01/VBHN-VPQH ngày 10/7/2017: BLHS 100/2015/QH13 + Luật 12/2017/QH14)", "01/VBHN-VPQH", "BLHS"),
    ("Luật Cư trú (văn bản hợp nhất 2013 của Luật 81/2006/QH11 và Luật sửa đổi 2013)", "03/VBHN-VPQH", "Luật CT"),
    ("Luật Giáo dục (văn bản hợp nhất 2015 của Luật 38/2005/QH11 và các luật sửa đổi)", "07/VBHN-VPQH", "Luật GD"),
    ("Bộ luật Hình sự 2015 (văn bản gốc, trước sửa đổi 2017)", "100/2015/QH13", "BLHS 2015"),
    ("Luật Điện ảnh (văn bản hợp nhất 2013, Luật 62/2006/QH11 sửa đổi 2009)", "26/VBHN-VPQH", "Luật ĐẢ"),
    # A year inside the gloss must not become part of the abbreviation.
    ("Luật X (văn bản hợp nhất 2020 của Luật 1/2005/QH11)", "99/VBHN-VPQH", "Luật X"),
])
def test_parenthesized_titles_abbreviate_only_the_head_words(title, law_id, short):
    chunk = make_chunk(title_vi=title, law_id=law_id)
    assert short_name(chunk) == short


def test_pipeline_citation_carries_the_documents_expiry_date():
    from datetime import date
    from dataclasses import replace

    from rag.pipeline import _citation
    from test_pipeline import make_chunk

    open_ended = make_chunk()
    assert _citation(open_ended).expiry_date is None
    expired = replace(open_ended, expiry_date=date(2025, 12, 31))
    assert _citation(expired).expiry_date == date(2025, 12, 31)
