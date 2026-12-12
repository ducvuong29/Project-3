"""Short and accessible citation forms derived from source metadata."""
from __future__ import annotations

import re
from typing import Protocol

from rag.text import nfc


class CitationChunk(Protocol):
    article_ids: tuple[str, ...]


class CitationDocument(Protocol):
    title_vi: str
    law_id: str


_SHORT_OVERRIDES = {"Hiến pháp": "Hiến pháp"}


def _initialism(text: str) -> str:
    """Uppercase initials of alphabetic words, skipping parenthesized glosses.

    ``"Hình sự (văn bản hợp nhất 01/VBHN-VPQH ngày 10/7/2017: ...)"`` becomes
    ``"HS"`` instead of the mangled ``"HS(BHN0N1B1+L1"``.
    """
    bare = re.sub(r"\([^)]*\)", " ", text)
    out = []
    for word in bare.split():
        if word.casefold() == "và":
            continue
        if word[0].isalpha():
            out.append(word[0].upper())
    return "".join(out)


def normalize_clause(clause: str | None) -> str | None:
    match = re.fullmatch(r"(?:khoản\s*|k)([1-9]\d*)", (clause or "").strip(), re.IGNORECASE)
    return f"k{match[1]}" if match else None


def _title_with_year(doc: CitationDocument) -> tuple[str, str]:
    title = nfc(doc.title_vi).strip()
    year_match = re.search(r"/(\d{4})(?:/|$)", doc.law_id)
    year = year_match[1] if year_match else ""
    bare = re.sub(r"\s+\d{4}$", "", title)
    title_year = re.search(r"\b(\d{4})$", title)
    year = year or (title_year[1] if title_year else "")
    suffix = f" {year}" if year else ""
    if bare in _SHORT_OVERRIDES:
        short = _SHORT_OVERRIDES[bare]
    elif bare.casefold().startswith("bộ luật "):
        short = "BL" + _initialism(bare[7:])
    elif bare.casefold().startswith("luật "):
        short = "Luật " + _initialism(bare[5:])
    else:
        abbreviation = next((abbr for name, abbr in (
            ("nghị định", "NĐ"), ("thông tư", "TT"), ("nghị quyết", "NQ"),
            ("quyết định", "QĐ"), ("pháp lệnh", "PL"), ("văn bản hợp nhất", "VBHN"),
        ) if bare.casefold().startswith(name)), bare)
        number = re.match(r"([^/]+/\d{4})", doc.law_id)
        return f"{abbreviation} {number[1]}" if number else abbreviation + suffix, bare + suffix
    return short + suffix, bare + suffix


def short_name(doc: CitationDocument) -> str:
    """The short visible document name, e.g. ``"Luật HNGĐ 2014"``."""
    return _title_with_year(doc)[0]


def format_citation(chunk: CitationChunk, doc: CitationDocument, clause: str | None) -> tuple[str, str]:
    clause_label = normalize_clause(clause)
    article = f"Điều {chunk.article_ids[0]}" + (f" {clause_label}" if clause_label else "")
    short, full = _title_with_year(doc)
    return nfc(f"{article} · {short}"), nfc(f"{article}, {full}. Mở nguồn.")
