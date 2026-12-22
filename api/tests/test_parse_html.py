"""parse_html: portal full-text HTML -> ParseResult (whole document is page 1)."""
from __future__ import annotations

import re
import unicodedata
import uuid
from pathlib import Path

import pytest

from rag.ingest.chunk import LAYOUTS, ChunkConfig, ChunkDocument, chunk
from rag.ingest.parse import NO_ARTICLES_FOUND, IngestFailure, ParseResult
from rag.ingest.parse_html import parse_html

FIXTURES = Path(__file__).parent / "fixtures"
HNGD = FIXTURES / "luat_hngd_52_2014.html"


@pytest.fixture(scope="module")
def hngd() -> ParseResult:
    return parse_html(HNGD.read_text(encoding="utf-8"))


def test_hngd_has_133_continuous_articles(hngd):
    ids = [a.article_id for a in hngd.index.articles]
    assert ids == [str(n) for n in range(1, 134)]


def test_hngd_first_and_last_article_text(hngd):
    first, last = hngd.index.articles[0], hngd.index.articles[-1]
    assert first.text.startswith("Điều 1. Phạm vi điều chỉnh")
    assert first.title == "Phạm vi điều chỉnh"
    assert last.text.startswith("Điều 133.")


def test_hngd_is_single_page(hngd):
    assert hngd.pages_without_text == []
    assert hngd.index.n_pages == 1
    assert {a.start_page for a in hngd.index.articles} == {1}
    assert hngd.cleaned_lines == [ln.text for ln in hngd.index.lines]


def test_hngd_clean_text(hngd):
    joined = "\n".join(hngd.cleaned_lines)
    assert unicodedata.is_normalized("NFC", joined)
    assert not re.search(r"</?[a-zA-Z][^>]*>", joined)
    assert not re.search(r"&(?:[a-z]+|#\d+);", joined)
    assert "\xa0" not in joined
    assert all(ln == ln.strip() and ln and "  " not in ln for ln in hngd.cleaned_lines)


def test_block_elements_become_lines_and_entities_are_unescaped():
    html = (
        "<p>Điều 1. Phạm vi&nbsp;áp dụng</p><p>1. Nội dung<br>dòng hai &amp; ba</p>"
        "<table><tr><td>Điều 2.</td><td>Hai</td></tr></table>"
        "<script>var x = 'Điều 9. Ma';</script><style>.a{}</style>"
    )
    result = parse_html(html)
    assert result.cleaned_lines == [
        "Điều 1. Phạm vi áp dụng", "1. Nội dung", "dòng hai & ba", "Điều 2.", "Hai",
    ]
    assert [a.article_id for a in result.index.articles] == ["1", "2"]


def test_decomposed_unicode_is_nfc_normalised():
    decomposed = unicodedata.normalize("NFD", "<p>Điều 1. Tên</p>")
    assert parse_html(decomposed).cleaned_lines == ["Điều 1. Tên"]


@pytest.mark.parametrize("html", ["", "   ", "<p></p>", "<p>Không có điều nào ở đây.</p>"])
def test_no_articles_raises_failure(html):
    with pytest.raises(IngestFailure) as exc:
        parse_html(html)
    assert exc.value.failure_code == NO_ARTICLES_FOUND
    assert exc.value.detail["cause"] == "html_no_articles"


def test_hngd_chunks(hngd):
    cfg = ChunkConfig(100, 10, 20, 50, 10, 10)
    doc = ChunkDocument(uuid.uuid4(), "Luật HNGĐ", hngd.index)
    chunks = chunk(doc, LAYOUTS[0], cfg)
    assert chunks
    assert {a for c in chunks for a in c.article_ids} == {a.article_id for a in hngd.index.articles}
