"""Parse the portal's full-text HTML into the same :class:`ParseResult` as ``parse_pdf``.

The HTML has no page structure, so the whole document is page 1 and there is no
text-layer gate, footnote or header/footer cleaning. Block elements, table cells
and ``<br>`` become line breaks; entities are unescaped, text is NFC-normalised,
whitespace collapsed and empty lines dropped. Zero articles is a
``no_articles_found`` failure with ``detail.cause = "html_no_articles"``.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

from rag.text import nfc

from .article_index import index_lines
from .parse import NO_ARTICLES_FOUND, NO_HEADINGS_REASON, IngestFailure, ParseResult

_BREAK_TAGS = frozenset({
    "p", "div", "br", "tr", "td", "th", "li", "ul", "ol", "table", "tbody", "thead",
    "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "section", "article", "hr", "pre",
})
_SKIP_TAGS = frozenset({"script", "style", "head"})
_WHITESPACE = re.compile(r"\s+")  # also matches U+00A0 (&nbsp;)


class _LineCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in _SKIP_TAGS:
            self._skip += 1
        elif tag in _BREAK_TAGS:
            self.parts.append("\n")

    def handle_startendtag(self, tag: str, attrs) -> None:
        if tag in _BREAK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP_TAGS:
            self._skip = max(0, self._skip - 1)
        elif tag in _BREAK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)


def html_to_lines(html: str) -> list[str]:
    collector = _LineCollector()
    collector.feed(html)
    collector.close()
    text = nfc("".join(collector.parts))
    lines = (_WHITESPACE.sub(" ", line).strip() for line in text.split("\n"))
    return [line for line in lines if line]


def parse_html(html: str) -> ParseResult:
    """Parse portal full-text HTML; raise :class:`IngestFailure` when no article is found."""
    lines = html_to_lines(html)
    index = index_lines([lines], file="content.html") if lines else None
    if index is None or not index.articles:
        raise IngestFailure(NO_ARTICLES_FOUND, NO_HEADINGS_REASON, {"cause": "html_no_articles"})
    return ParseResult(
        index=index,
        cleaned_lines=[line.text for line in index.lines],
        pages_without_text=[],
        detail={"source": "html", "lines": len(lines)},
    )
