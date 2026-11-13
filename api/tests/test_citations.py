"""Owner-approved short and accessible citation fixtures."""
import pytest

from rag.citations import format_citation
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


def test_pipeline_citation_carries_the_documents_expiry_date():
    from datetime import date
    from dataclasses import replace

    from rag.pipeline import _citation
    from test_pipeline import make_chunk

    open_ended = make_chunk()
    assert _citation(open_ended).expiry_date is None
    expired = replace(open_ended, expiry_date=date(2025, 12, 31))
    assert _citation(expired).expiry_date == date(2025, 12, 31)
