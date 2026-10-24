"""Legal-structure chunker: the single entry point :func:`chunk` for every layout.

Layouts
-------
``article`` / ``article_bc``
    One Chunk per Article (Điều), built from ``ArticleIndex.lines[start_line:end_line]``.
    An Article over ``long_article_split_tokens`` is split Khoản -> Điểm -> overlapping
    token windows, recursing only into units that are still too long. Tiny split pieces
    join a neighbour (``tiny_clause``); adjacent tiny unsplit Articles merge inside one
    Part/Chapter/Section/Subsection (``tiny_article``). Every merge carries a
    ``merge_record``. ``article_bc`` differs from ``article`` only by its breadcrumb.
``fixed``
    Eval-only token windows over the Articles' text in order; may span Articles.

Token = whitespace token of the (already NFC) text; thresholds must be re-checked against
the embedder's max length once it is chosen (Story 3.1). Preamble, signature block and
appendices lie outside every Article span, so no layout covers them.

No DB, embedding or Qdrant access happens here.
"""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

import yaml

from ..ports import LAYOUTS  # noqa: F401 - re-exported; defined once in rag.ports
from .article_index import OPEN_QUOTES, RE_DIEU_ALONE, Article, ArticleIndex, hierarchy_at, _quote_delta

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "chunking.yaml"

_CONFIG_KEYS = (
    "long_article_split_tokens",
    "tiny_clause_merge_tokens",
    "tiny_article_merge_tokens",
    "fixed_window_tokens",
    "fixed_overlap_tokens",
    "split_overlap_tokens",
)

# 1-3 digits so a wrapped year ("2025. Chính phủ ...") never starts a Khoản.
_RE_KHOAN = re.compile(r"^\s*\d{1,3}\.\s+\S")
_RE_DIEM = re.compile(r"^\s*[a-zđ]\)\s")

_KIND_LABEL = {"part": "Phần", "chapter": "Chương", "section": "Mục", "subsection": "Tiểu mục"}


# --------------------------------------------------------------------------- #
# Config
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class ChunkConfig:
    long_article_split_tokens: int
    tiny_clause_merge_tokens: int
    tiny_article_merge_tokens: int
    fixed_window_tokens: int
    fixed_overlap_tokens: int
    split_overlap_tokens: int

    def __post_init__(self) -> None:
        for key in _CONFIG_KEYS:
            value = getattr(self, key)
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"chunk config {key!r} must be an integer, got {value!r}")
            if value <= 0:
                raise ValueError(f"chunk config {key!r} must be > 0, got {value}")
        if self.fixed_overlap_tokens >= self.fixed_window_tokens:
            raise ValueError("chunk config 'fixed_overlap_tokens' must be < 'fixed_window_tokens'")
        if self.split_overlap_tokens >= self.long_article_split_tokens:
            raise ValueError("chunk config 'split_overlap_tokens' must be < 'long_article_split_tokens'")


def load_chunk_config(path: str | Path = DEFAULT_CONFIG_PATH) -> ChunkConfig:
    """Load the strict ``chunk:`` mapping; every problem is a ``ValueError`` naming the path/key."""
    try:
        with open(path, encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    except (OSError, yaml.YAMLError) as exc:
        raise ValueError(f"cannot read chunk config {str(path)!r}: {exc}") from exc
    section = data.get("chunk") if isinstance(data, dict) else None
    if not isinstance(section, dict):
        raise ValueError(f"chunk config {str(path)!r} needs a 'chunk:' mapping")
    missing = [key for key in _CONFIG_KEYS if key not in section]
    if missing:
        raise ValueError(f"chunk config {str(path)!r} is missing key(s): {', '.join(missing)}")
    unknown = sorted(str(key) for key in section if key not in _CONFIG_KEYS)
    if unknown:
        raise ValueError(f"chunk config {str(path)!r} has unknown key(s): {', '.join(unknown)}")
    return ChunkConfig(**{key: section[key] for key in _CONFIG_KEYS})


# --------------------------------------------------------------------------- #
# Data
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class ChunkDocument:
    doc_id: uuid.UUID
    title: str
    index: ArticleIndex


@dataclass
class Chunk:
    chunk_id: uuid.UUID
    doc_id: uuid.UUID
    layout: str
    ordinal: int
    article_ids: list[str]
    chapter_ids: list[str]
    breadcrumb: str
    article_title: str
    text: str
    start_page: int
    end_page: int
    merge_record: dict | None = None

    @property
    def embedded_text(self) -> str:
        """The text that is embedded: breadcrumb, newline, text (just the text without a breadcrumb)."""
        return f"{self.breadcrumb}\n{self.text}" if self.breadcrumb else self.text


def count_tokens(text: str) -> int:
    return len(text.split())


class _Line(NamedTuple):
    text: str
    page: int
    quoted: bool


@dataclass
class _Piece:
    """A contiguous slice of one Article's text."""
    text: str
    tokens: int
    start_page: int
    end_page: int
    starts_article: bool   # begins at the Article heading
    starts_khoan: bool     # begins at its Khoản (or Article) start
    lead_in: str           # Khoản text before its first Điểm, for pieces of a Điểm-split Khoản
    merged: bool = False


# --------------------------------------------------------------------------- #
# Windows
# --------------------------------------------------------------------------- #
def _windows(n: int, size: int, overlap: int) -> list[tuple[int, int]]:
    """Half-open token ranges of ``size`` stepping by ``size - overlap``; the last ends at ``n``."""
    step = size - overlap
    out = []
    start = 0
    while True:
        end = min(start + size, n)
        out.append((start, end))
        if end == n:
            return out
        start += step


# --------------------------------------------------------------------------- #
# Article splitting
# --------------------------------------------------------------------------- #
_KHOAN, _DIEM, _WINDOW = 0, 1, 2


def _quoted_flags(texts: list[str]) -> list[bool]:
    """Per line: inside quotes “…” / "…" at line start, or the line opens with a quote mark."""
    state = {"depth": 0, "straight": False}
    flags = []
    for text in texts:
        inside = state["depth"] > 0 or state["straight"]
        flags.append(inside or text[:1] in OPEN_QUOTES or text[:1] == '"')
        _quote_delta(text, state)
    return flags


def _piece(unit: list[_Line], *, starts_article: bool, starts_khoan: bool, lead_in: str) -> _Piece:
    text = " ".join(line.text for line in unit)
    return _Piece(text, count_tokens(text), unit[0].page, unit[-1].page, starts_article, starts_khoan, lead_in)


def _split(unit: list[_Line], level: int, cfg: ChunkConfig, *, starts_article: bool, starts_khoan: bool,
           lead_in: str, offset: int) -> list[_Piece]:
    """Split ``unit`` into pieces of at most ``long_article_split_tokens``.

    ``offset`` is the index of the unit's own Khoản/body start (lines before it are the
    Article heading and preamble); the Khoản lead-in is ``unit[offset:first Điểm]``.
    """
    whole = _piece(unit, starts_article=starts_article, starts_khoan=starts_khoan, lead_in=lead_in)
    if whole.tokens <= cfg.long_article_split_tokens:
        return [whole]

    if level == _KHOAN:
        starts = [i for i, ln in enumerate(unit) if i >= offset and not ln.quoted and _RE_KHOAN.match(ln.text)]
        if starts:
            # The heading and preamble belong to the first Khoản's piece.
            bounds = [0, *starts[1:], len(unit)]
            out: list[_Piece] = []
            for k in range(len(bounds) - 1):
                out += _split(
                    unit[bounds[k]:bounds[k + 1]], _DIEM, cfg,
                    starts_article=starts_article and k == 0, starts_khoan=True, lead_in="",
                    offset=starts[0] if k == 0 else 0,
                )
            return out
        level = _DIEM

    if level == _DIEM:
        first = max(offset, 1)
        starts = [i for i, ln in enumerate(unit) if i >= first and not ln.quoted and _RE_DIEM.match(ln.text)]
        if starts:
            khoan_lead = " ".join(ln.text for ln in unit[offset:starts[0]])
            # Heading, preamble and the Khoản lead-in belong to the first Điểm's piece.
            bounds = [0, *starts[1:], len(unit)]
            out = []
            for k in range(len(bounds) - 1):
                out += _split(
                    unit[bounds[k]:bounds[k + 1]], _WINDOW, cfg,
                    starts_article=starts_article and k == 0, starts_khoan=starts_khoan and k == 0,
                    lead_in=khoan_lead, offset=0,
                )
            return out

    # Windows over the unit's tokens.
    tokens = [(tok, ln.page) for ln in unit for tok in ln.text.split()]
    out = []
    for w, (a, b) in enumerate(_windows(len(tokens), cfg.long_article_split_tokens, cfg.split_overlap_tokens)):
        chunk_tokens = tokens[a:b]
        out.append(_Piece(
            " ".join(tok for tok, _ in chunk_tokens), len(chunk_tokens),
            chunk_tokens[0][1], chunk_tokens[-1][1],
            starts_article and w == 0, starts_khoan and w == 0, lead_in,
        ))
    return out


def _join(a: _Piece, b: _Piece) -> _Piece:
    return _Piece(f"{a.text} {b.text}", a.tokens + b.tokens, a.start_page, b.end_page,
                  a.starts_article, a.starts_khoan, a.lead_in, merged=True)


def _merge_tiny(pieces: list[_Piece], cfg: ChunkConfig) -> list[_Piece]:
    """A piece below ``tiny_clause_merge_tokens`` joins the next piece (the last: the previous);
    only the ``long_article_split_tokens`` cap keeps a tiny piece alone."""
    tiny, cap = cfg.tiny_clause_merge_tokens, cfg.long_article_split_tokens
    out: list[_Piece] = []

    def flush(piece: _Piece) -> None:
        if piece.tokens < tiny and out and out[-1].tokens + piece.tokens <= cap:
            out[-1] = _join(out[-1], piece)
        else:
            out.append(piece)

    cur = pieces[0]
    for nxt in pieces[1:]:
        if cur.tokens < tiny and cur.tokens + nxt.tokens <= cap:
            cur = _join(cur, nxt)
        else:
            flush(cur)
            cur = nxt
    flush(cur)
    return out


# --------------------------------------------------------------------------- #
# Breadcrumb
# --------------------------------------------------------------------------- #
def _hierarchy_labels(index: ArticleIndex, article: Article) -> list[str]:
    current = hierarchy_at(index.headings, article.start_line)
    labels = []
    for kind in ("part", "chapter", "section", "subsection"):
        h = current.get(kind)
        if h is not None:
            label = f"{_KIND_LABEL[kind]} {h.number}"
            labels.append(f"{label}. {h.title}" if h.title else label)
    return labels


def _article_label(article: Article) -> str:
    return f"Điều {article.article_id}. {article.title}" if article.title else f"Điều {article.article_id}"


def _breadcrumb(document: ChunkDocument, article: Article, piece: _Piece | None) -> str:
    parts = [document.title] if document.title else []
    parts += _hierarchy_labels(document.index, article)
    if piece is not None:
        if not piece.starts_article:
            parts.append(_article_label(article))
        if piece.lead_in and not piece.starts_khoan:
            parts.append(piece.lead_in)
    return " > ".join(parts)


# --------------------------------------------------------------------------- #
# Layouts
# --------------------------------------------------------------------------- #
def _chapter_ids(articles: list[Article]) -> list[str]:
    seen: list[str] = []
    for art in articles:
        if art.chapter and art.chapter not in seen:
            seen.append(art.chapter)
    return seen


def _article_lines(index: ArticleIndex, article: Article) -> list[_Line]:
    lines = index.lines[article.start_line:article.end_line]
    flags = _quoted_flags([ln.text for ln in lines])
    return [_Line(ln.text, ln.page, q) for ln, q in zip(lines, flags)]


def _group_key(article: Article) -> tuple[str, str, str, str]:
    return (article.part, article.chapter, article.section, article.subsection)


def _article_chunks(document: ChunkDocument, layout: str, cfg: ChunkConfig) -> list[dict]:
    """Chunk field dicts (without id/ordinal) for ``article`` and ``article_bc``."""
    index = document.index
    cap = cfg.long_article_split_tokens
    with_breadcrumb = layout == "article_bc"

    def crumb(article: Article, piece: _Piece | None) -> str:
        return _breadcrumb(document, article, piece) if with_breadcrumb else ""

    out: list[dict] = []
    group: list[Article] = []   # consecutive tiny unsplit Articles being merged
    group_tokens = 0

    def flush_group() -> None:
        nonlocal group, group_tokens
        if not group:
            return
        first, last = group[0], group[-1]
        record = None
        if len(group) > 1:
            record = {
                "reason": "tiny_article",
                "threshold": cfg.tiny_article_merge_tokens,
                "article_ids": [a.article_id for a in group],
                "chapter_ids": _chapter_ids(group),
            }
        out.append({
            "article_ids": [a.article_id for a in group],
            "chapter_ids": _chapter_ids(group),
            "breadcrumb": crumb(first, None),
            "article_title": "; ".join(a.title for a in group if a.title),
            "text": " ".join(a.text for a in group),
            "start_page": first.start_page,
            "end_page": last.end_page,
            "merge_record": record,
        })
        group, group_tokens = [], 0

    for article in index.articles:
        tokens = count_tokens(article.text)
        if tokens > cap:
            flush_group()
            lines = _article_lines(index, article)
            pieces = _split(lines, _KHOAN, cfg, starts_article=True, starts_khoan=True, lead_in="",
                            offset=2 if RE_DIEU_ALONE.match(lines[0].text) else 1)
            for piece in _merge_tiny(pieces, cfg):
                record = None
                if piece.merged:
                    record = {
                        "reason": "tiny_clause",
                        "threshold": cfg.tiny_clause_merge_tokens,
                        "article_ids": [article.article_id],
                        "chapter_ids": _chapter_ids([article]),
                    }
                out.append({
                    "article_ids": [article.article_id],
                    "chapter_ids": _chapter_ids([article]),
                    "breadcrumb": crumb(article, piece),
                    "article_title": article.title,
                    "text": piece.text,
                    "start_page": piece.start_page,
                    "end_page": piece.end_page,
                    "merge_record": record,
                })
            continue

        if tokens < cfg.tiny_article_merge_tokens:
            same_group = group and _group_key(group[-1]) == _group_key(article)
            if group and not (same_group and group_tokens < cfg.tiny_article_merge_tokens
                              and group_tokens + tokens <= cap):
                flush_group()
            group.append(article)
            group_tokens += tokens
            continue

        flush_group()
        group.append(article)
        group_tokens = tokens
        flush_group()
    flush_group()
    return out


def _fixed_chunks(document: ChunkDocument, cfg: ChunkConfig) -> list[dict]:
    """Eval-only windows over all Articles' tokens, in order."""
    index = document.index
    tokens: list[tuple[str, int, int]] = []   # (token, page, article position)
    for pos, article in enumerate(index.articles):
        for line in index.lines[article.start_line:article.end_line]:
            tokens += [(tok, line.page, pos) for tok in line.text.split()]
    out = []
    for a, b in _windows(len(tokens), cfg.fixed_window_tokens, cfg.fixed_overlap_tokens) if tokens else []:
        window = tokens[a:b]
        covered = sorted({pos for _, _, pos in window})
        articles = [index.articles[pos] for pos in covered]
        out.append({
            "article_ids": [art.article_id for art in articles],
            "chapter_ids": _chapter_ids(articles),
            "breadcrumb": "",
            "article_title": "",
            "text": " ".join(tok for tok, _, _ in window),
            "start_page": window[0][1],
            "end_page": window[-1][1],
            "merge_record": None,
        })
    return out


def chunk(document: ChunkDocument, layout: str, config: ChunkConfig) -> list[Chunk]:
    """The single chunker: every layout goes through here. Deterministic for the same input."""
    if layout not in LAYOUTS:
        raise ValueError(f"unknown chunk layout {layout!r}; expected one of {', '.join(LAYOUTS)}")
    if layout == "fixed":
        rows = _fixed_chunks(document, config)
    else:
        rows = _article_chunks(document, layout, config)
    return [
        Chunk(
            chunk_id=uuid.uuid5(document.doc_id, f"{layout}:{ordinal}"),
            doc_id=document.doc_id,
            layout=layout,
            ordinal=ordinal,
            **row,
        )
        for ordinal, row in enumerate(rows)
    ]
