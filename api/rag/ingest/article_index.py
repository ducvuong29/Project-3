"""Build an article index (Điều -> page and line span) for a Vietnamese legal PDF.

This is the promoted library of ``work/tools/article_pages.py``; the CLI stays in
``work/``. Ingest callers must go through :func:`rag.ingest.parse.parse_pdf`, which
owns the size/text-layer gate and the cleaning steps; :func:`index_pdf` and
:func:`extract_page_lines` are the raw building blocks and apply no gate.

Pipeline:
  1. Extract text lines per page, normalize Unicode (NFC + look-alike fixes).
  2. Remove repeated headers/footers and bare page numbers.
  3. Find candidate headings at line start: "Điều 15. Title", "Điều 15: Title",
     "Điều 15 . Title", "ĐIỀU 15.", and headings split across lines
     ("Điều" / "15. Title" or "Điều 15" / "Title").
  4. Reject candidates inside quotation marks (amendment text) or that look like a
     wrapped cross-reference ("... quy định tại\\nĐiều 15. ...").
  5. Keep the longest strictly increasing sequence of article numbers (removes
     stray quoted/cross-referenced headings that slipped through).
  6. Each article runs from its heading line to the nearest boundary line: the
     next article, a new chapter ("Chương"), section ("Mục") or appendix
     ("Phụ lục"), the first signature-block line (``Candidate.kind == "end"``),
     or the end of the stream. The span is recorded as ``start_line``/``end_line``
     into the cleaned line stream and ``text`` is the joined span.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

import pymupdf

from rag.text import nfc, norm_article_id

# "Điều" written with D/Đ, any case, with or without diacritics on the vowels.
_DIEU = r"[ĐđD][iI][eEềỀêÊệỆ][uU]"
# Full heading on one line: "Điều 15. Title" / "Điều 15: Title" / "Điều 15 . Title" / "Điều 15a."
RE_ARTICLE = re.compile(rf"^\s*{_DIEU}\s+(\d+[a-zđ]?)\s*[.:]\s*(.*)$")
# Heading with only the number on the line: "Điều 15" (title on the next line)
RE_ARTICLE_BARE = re.compile(rf"^\s*{_DIEU}\s+(\d+[a-zđ]?)\s*$")
# The word alone on a line: "Điều" (number on the next line)
RE_DIEU_ALONE = re.compile(rf"^\s*{_DIEU}\s*$")
# Number line that continues a split heading: "15. Title" / "15"
RE_NUM_CONT = re.compile(r"^\s*(\d+[a-zđ]?)\s*(?:[.:]\s*(.*))?$")

# Chapter / section / appendix headings. The number must be followed by end of line or
# "."/":" so that body text such as "Chương II của Luật này ..." is not matched.
RE_CHAPTER = re.compile(r"^\s*(?:CHƯƠNG|Chương)\s+([IVXLCDM]+|\d+)\s*(?:[.:\-–]\s*(.*))?$")
RE_SECTION = re.compile(r"^\s*(?:MỤC|Mục)\s+(\d+)\s*(?:[.:\-–]\s*(.*))?$")
RE_APPENDIX = re.compile(r"^\s*(?:PHỤ LỤC|Phụ lục)\s*([IVXLCDM]+|\d+|[A-Z])?\s*(?:[.:\-–]\s*(.*))?$")
# Start of the signature / distribution block that follows the last article.
RE_END = re.compile(r"^\s*(?:Nơi nhận\s*:|TM\.\s|KT\.\s|Luật này (?:đã )?được Quốc hội)")

# Bare page numbers: "12", "- 12 -", "Trang 12", "12/40"
RE_PAGE_NUMBER = re.compile(r"^\s*(?:trang\s*)?[-–]?\s*\d{1,4}\s*(?:/\s*\d{1,4})?\s*[-–]?\s*$", re.IGNORECASE)

OPEN_QUOTES = "“«"
CLOSE_QUOTES = "”»"


@dataclass
class Line:
    page: int          # 1-based page number
    text: str
    idx: int = 0       # position in the global line stream


@dataclass
class Candidate:
    line_idx: int
    page: int
    kind: str          # article | chapter | section | appendix | end
    number: str
    title: str
    accepted: bool = True
    reason: str = ""


@dataclass
class Article:
    article_id: str
    title: str
    start_page: int
    end_page: int
    chapter: str = ""
    start_line: int = 0   # first line of the heading in ArticleIndex.lines
    end_line: int = 0     # exclusive: the nearest boundary line, or len(lines)
    text: str = ""        # " ".join(lines[start_line:end_line])


@dataclass
class Chapter:
    chapter_id: str
    title: str
    start_page: int


@dataclass
class ArticleIndex:
    file: str
    n_pages: int
    articles: list[Article] = field(default_factory=list)
    chapters: list[Chapter] = field(default_factory=list)
    appendices: list[dict] = field(default_factory=list)
    # Debugging fields for --dump; ``to_dict()`` intentionally omits them.
    candidates: list[Candidate] = field(default_factory=list)
    lines: list[Line] = field(default_factory=list)

    def get(self, article_id: str) -> Article | None:
        key = norm_article_id(article_id)
        for article in self.articles:
            if norm_article_id(article.article_id) == key:
                return article
        return None

    def to_dict(self) -> dict:
        return {
            "file": self.file,
            "n_pages": self.n_pages,
            "articles": [asdict(a) for a in self.articles],
            "chapters": [asdict(c) for c in self.chapters],
            "appendices": self.appendices,
        }


# --------------------------------------------------------------------------- #
# Step 1-2: text extraction and header/footer removal
# --------------------------------------------------------------------------- #
def extract_page_lines(pdf_path: str | Path) -> list[list[str]]:
    """Return the non-empty, NFC-normalized text lines of each page (reading order).

    Raw extraction: no size/text-layer gate and no cleaning. Ingest callers use
    :func:`rag.ingest.parse.parse_pdf` instead.
    """
    with pymupdf.open(pdf_path) as doc:
        pages = []
        for page in doc:
            text = nfc(page.get_text("text", sort=True))
            pages.append([ln.strip() for ln in text.splitlines() if ln.strip()])
    return pages


def _shape(line: str) -> str:
    """Line 'shape' used to recognise repeated headers/footers (digits ignored)."""
    return re.sub(r"\d+", "#", line.lower()).strip()


def remove_headers_footers(pages: list[list[str]], edge: int = 2, min_ratio: float = 0.5) -> list[list[str]]:
    """Drop lines that repeat at the top/bottom of many pages, and bare page numbers.

    A line among the first/last `edge` lines of a page is treated as header/footer
    if the same shape appears in the edge zone of at least 2 pages and >= `min_ratio`
    of all pages.
    """
    n = len(pages)
    counts = Counter()
    for lines in pages:
        counts.update(set(_shape(l) for l in lines[:edge] + lines[-edge:]))
    repeated = {s for s, c in counts.items() if c >= 2 and c / n >= min_ratio}

    cleaned = []
    for lines in pages:
        out = []
        for i, l in enumerate(lines):
            in_edge = i < edge or i >= len(lines) - edge
            if in_edge and (_shape(l) in repeated or RE_PAGE_NUMBER.match(l)):
                continue
            out.append(l)
        cleaned.append(out)
    return cleaned


def build_stream(pages: list[list[str]]) -> list[Line]:
    stream = []
    for p, lines in enumerate(pages, start=1):
        for l in lines:
            stream.append(Line(page=p, text=l, idx=len(stream)))
    return stream


# --------------------------------------------------------------------------- #
# Step 3-4: candidate detection with quote tracking
# --------------------------------------------------------------------------- #
def _quote_delta(text: str, state: dict) -> None:
    """Update quote state with the quote characters of one line."""
    for ch in text:
        if ch in OPEN_QUOTES:
            state["depth"] += 1
        elif ch in CLOSE_QUOTES:
            state["depth"] = max(0, state["depth"] - 1)
        elif ch == '"':
            state["straight"] = not state["straight"]


def _is_continuation(prev: str | None) -> bool:
    """True if the previous line looks like an unfinished sentence (so the next line is a wrap,
    not a new heading). E.g. '... theo quy định tại' or '... khoản 2,'."""
    if not prev:
        return False
    last = prev.rstrip()[-1:]
    return last == "," or last.islower()


def find_candidates(stream: list[Line], max_quote_lines: int = 400) -> list[Candidate]:
    """Scan the line stream and return structural heading candidates (accepted or rejected)."""
    cands: list[Candidate] = []
    state = {"depth": 0, "straight": False, "open_since": None}
    prev_text: str | None = None
    last_struct_idx = -10  # index of the last chapter/section heading line

    i = 0
    while i < len(stream):
        ln = stream[i]
        text = ln.text
        inside_quote = state["depth"] > 0 or state["straight"]
        # Safety valve: an unclosed quote (e.g. lost in extraction) must not hide the rest of the document.
        if inside_quote and state["open_since"] is not None and i - state["open_since"] > max_quote_lines:
            state.update(depth=0, straight=False, open_since=None)
            inside_quote = False
        starts_quoted = text[:1] in OPEN_QUOTES or text[:1] == '"'
        quoted = inside_quote or starts_quoted

        cand = None
        consumed = 0  # extra lines consumed by a split heading
        m = RE_ARTICLE.match(text)
        if m:
            title = m.group(2).strip()
            if not title and i + 1 < len(stream):
                title = _title_from_next(stream[i + 1].text)
            cand = Candidate(i, ln.page, "article", m.group(1).lower(), title)
        elif RE_ARTICLE_BARE.match(text):
            num = RE_ARTICLE_BARE.match(text).group(1).lower()
            title = _title_from_next(stream[i + 1].text) if i + 1 < len(stream) else ""
            cand = Candidate(i, ln.page, "article", num, title)
        elif RE_DIEU_ALONE.match(text) and i + 1 < len(stream):
            m2 = RE_NUM_CONT.match(stream[i + 1].text)
            if m2:
                cand = Candidate(i, ln.page, "article", m2.group(1).lower(), (m2.group(2) or "").strip())
                consumed = 1
        elif RE_CHAPTER.match(text):
            m = RE_CHAPTER.match(text)
            title = (m.group(2) or "").strip() or (_title_from_next(stream[i + 1].text) if i + 1 < len(stream) else "")
            cand = Candidate(i, ln.page, "chapter", m.group(1).upper(), title)
        elif RE_SECTION.match(text):
            m = RE_SECTION.match(text)
            cand = Candidate(i, ln.page, "section", m.group(1), (m.group(2) or "").strip())
        elif RE_APPENDIX.match(text):
            m = RE_APPENDIX.match(text)
            title = (m.group(2) or "").strip() or (_title_from_next(stream[i + 1].text) if i + 1 < len(stream) else "")
            cand = Candidate(i, ln.page, "appendix", (m.group(1) or "").upper(), title)
        elif RE_END.match(text):
            cand = Candidate(i, ln.page, "end", "", text)

        if cand:
            if quoted:
                cand.accepted, cand.reason = False, "inside quotes"
            elif cand.kind == "article" and _is_continuation(prev_text) and i - last_struct_idx > 3:
                # Could be a wrapped cross-reference ("... quy định tại / Điều 15"). Keep it only
                # if it is exactly the next expected article (checked in select_increasing).
                cand.reason = "weak"
            if cand.accepted and cand.kind in ("chapter", "section"):
                last_struct_idx = i
            cands.append(cand)

        # Update quote state after processing the line (quotes opened on a heading line
        # affect the following lines, not the line itself).
        for j in range(i, i + consumed + 1):
            before = state["depth"] > 0 or state["straight"]
            _quote_delta(stream[j].text, state)
            after = state["depth"] > 0 or state["straight"]
            if after and not before:
                state["open_since"] = j
            elif not after:
                state["open_since"] = None
        prev_text = stream[i + consumed].text
        i += consumed + 1
    return cands


def _title_from_next(next_text: str) -> str:
    """Use the next line as title unless it looks like body text (a clause '1.' or point 'a)')."""
    if re.match(r"^\s*(\d+\.|[a-zđ]\)|[-–•])", next_text) or RE_ARTICLE.match(next_text):
        return ""
    return next_text.strip()


# --------------------------------------------------------------------------- #
# Step 5: keep a strictly increasing article sequence
# --------------------------------------------------------------------------- #
def _article_key(article_id: str) -> tuple[int, str]:
    m = re.match(r"(\d+)(.*)", article_id)
    return (int(m.group(1)), m.group(2)) if m else (0, article_id)


def select_increasing(cands: list[Candidate]) -> None:
    """Among accepted article candidates, keep the longest strictly increasing subsequence
    (ties broken by the smallest total jump between consecutive numbers). Others are rejected.
    """
    arts = [c for c in cands if c.kind == "article" and c.accepted]
    n = len(arts)
    if n == 0:
        return
    keys = [_article_key(c.number) for c in arts]
    # best[i] = (length, -total_gap) of the best chain ending at i; prev[i] = predecessor
    best = [(1, -(keys[i][0] - 1)) for i in range(n)]  # starting far from "Điều 1" costs a gap
    prev = [-1] * n
    for i in range(n):
        for j in range(i):
            if keys[j] < keys[i]:
                gap = keys[i][0] - keys[j][0]
                score = (best[j][0] + 1, best[j][1] - gap)
                if score > best[i]:
                    best[i], prev[i] = score, j
    end = max(range(n), key=lambda i: best[i])
    keep = set()
    while end != -1:
        keep.add(end)
        end = prev[end]
    for i, c in enumerate(arts):
        if i not in keep:
            c.accepted, c.reason = False, "breaks increasing article order"
    # "Weak" candidates (previous line unfinished) survive only if they continue the numbering by +1.
    prev_num = 0
    for c in arts:
        if not c.accepted:
            continue
        num = _article_key(c.number)[0]
        if c.reason == "weak" and num not in (prev_num, prev_num + 1):
            c.accepted, c.reason = False, "previous line unfinished (likely cross-reference wrap)"
            continue
        prev_num = num


# --------------------------------------------------------------------------- #
# Step 6: page and line spans
# --------------------------------------------------------------------------- #
def build_index(stream: list[Line], cands: list[Candidate], file: str, n_pages: int) -> ArticleIndex:
    """Build the index, anchoring every article to a line span in ``stream``.

    An article's span ends at the nearest boundary line: the next accepted
    article, chapter, section or appendix heading, the first signature-block
    candidate (``kind == "end"``) after the last article, or the end of the
    stream. Its page range ends on the page of the last line before that boundary.
    """
    idx = ArticleIndex(file=file, n_pages=n_pages, candidates=cands, lines=stream)
    accepted = [c for c in cands if c.accepted]
    arts = [c for c in accepted if c.kind == "article"]
    last_art_line = arts[-1].line_idx if arts else -1
    # Only the first signature-block line after the last article counts as an end boundary.
    ends = [c for c in accepted if c.kind == "end" and c.line_idx > last_art_line][:1]
    for c in accepted:
        if c.kind == "end" and c not in ends:
            c.accepted, c.reason = False, "not after the last article"
    # Any structural heading ends the previous article (its title is not article text).
    boundaries = sorted({c.line_idx for c in accepted if c.kind != "end"} | {c.line_idx for c in ends})

    def boundary_after(line_idx: int) -> int:
        """First boundary line after line_idx, or the end of the stream."""
        later = [b for b in boundaries if b > line_idx]
        return later[0] if later else len(stream)

    chapters = [c for c in accepted if c.kind == "chapter"]
    idx.chapters = [Chapter(c.number, c.title, c.page) for c in chapters]
    for a in arts:
        start_line = a.line_idx
        end_line = boundary_after(start_line)
        current = [c.number for c in chapters if c.line_idx < a.line_idx]
        idx.articles.append(Article(
            article_id=a.number,
            title=a.title,
            start_page=a.page,
            end_page=stream[end_line - 1].page,
            chapter=current[-1] if current else "",
            start_line=start_line,
            end_line=end_line,
            text=" ".join(line.text for line in stream[start_line:end_line]),
        ))

    apps = [c for c in accepted if c.kind == "appendix"]
    for k, c in enumerate(apps):
        # An appendix runs until the next appendix or the end of the document.
        end = stream[apps[k + 1].line_idx - 1].page if k + 1 < len(apps) else n_pages
        idx.appendices.append({"appendix_id": c.number, "title": c.title, "start_page": c.page, "end_page": end})
    return idx


def index_pdf(pdf_path: str | Path, *, file: str | None = None, max_quote_lines: int = 400) -> ArticleIndex:
    """Build the ArticleIndex for one raw PDF.

    ``file`` overrides the stored file name (defaults to the path's name). For
    ingest use :func:`rag.ingest.parse.parse_pdf`, which gates and cleans first.
    """
    pages = extract_page_lines(pdf_path)
    pages = remove_headers_footers(pages)
    return index_lines(pages, file=file or Path(pdf_path).name, max_quote_lines=max_quote_lines)


def index_lines(pages: list[list[str]], file: str = "", max_quote_lines: int = 400) -> ArticleIndex:
    """Build the index from already-extracted page lines (useful for tests)."""
    pages = [[nfc(l) for l in p] for p in pages]
    stream = build_stream(pages)
    cands = find_candidates(stream, max_quote_lines=max_quote_lines)
    select_increasing(cands)
    return build_index(stream, cands, file, len(pages))
