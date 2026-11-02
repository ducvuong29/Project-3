"""Canonical text utilities (AD-7): the only module that normalizes text.

Ingest, query building and planned BM25 validation tooling all call these
functions. No other module imports ``underthesea`` or ``unicodedata``.
"""
from __future__ import annotations

import re
import unicodedata

__all__ = ["nfc", "norm_law_id", "norm_article_id", "strip_diacritics", "tokenize"]

# Look-alike characters that appear in real PDFs instead of Vietnamese "Đ/đ".
# U+00D0 (Icelandic Eth) looks identical to U+0110 (Vietnamese D with stroke).
_LOOKALIKES = str.maketrans({"Ð": "Đ", "ð": "đ"})
_NO_BREAK_SPACE = "\u00a0"
_ZERO_WIDTH_SPACE = "\u200b"

# Lowercase Vietnamese-only letters and tone marks. A token carrying one of
# these is evidence of Vietnamese spelling; shared by the language check and
# the syllable-list builder so the two cannot drift apart.
VI_MARKS = frozenset(
    "àáảãạăằắẳẵặâầấẩẫậ"
    "èéẻẽẹêềếểễệ"
    "ìíỉĩị"
    "òóỏõọôồốổỗộơờớởỡợ"
    "ùúủũụưừứửữự"
    "ỳýỷỹỵ"
    "đ"
)

# One syllable: ASCII letters/digits plus the Vietnamese letters through "ỹ" and "đ".
_SYLLABLE = re.compile(r"[0-9a-zà-ỹđ]+")

# A trailing clause reference such as "khoản 2", optionally preceded/followed by punctuation.
_CLAUSE_REF = re.compile(r"\s*(?:[,;]\s*)?khoản\s+\d+[a-zđ]?\s*[,;.:]?\s*$")


def nfc(text: str) -> str:
    """Normalize to NFC and repair the PDF artifacts the corpus is known to contain.

    Besides composing NFD input, this replaces the look-alike ``Ð``/``ð`` with
    ``Đ``/``đ``, turns a no-break space into a normal space and removes a
    zero-width space. BOM and soft hyphens are intentionally left alone (frozen
    ``work/`` parity).
    """
    text = unicodedata.normalize("NFC", text)
    text = text.translate(_LOOKALIKES)
    return text.replace(_NO_BREAK_SPACE, " ").replace(_ZERO_WIDTH_SPACE, "")


def _id_text(value: str | int, name: str) -> str:
    """Reject anything that is not a str/int instead of coercing via ``str()``."""
    if not isinstance(value, (str, int)):
        raise TypeError(f"{name} must be str or int, not {type(value).__name__}")
    return str(value)


def norm_law_id(law_id: str | int) -> str:
    """Canonical document number: ``" 52/2014/qh13 "`` -> ``"52/2014/QH13"``."""
    normalized = nfc(_id_text(law_id, "law_id")).strip().upper()
    return re.sub(r"\s+", "", normalized)


def norm_article_id(article_id: str | int) -> str:
    """Canonical article id: ``"Điều 15"`` / ``" 15 "`` / ``15`` -> ``"15"``.

    A trailing clause reference is dropped too (``"Điều 5 khoản 2"`` and
    ``"Điều 5, khoản 2"`` both -> ``"5"``). Points after a clause
    (``khoản 2 điểm a``) are not handled; they are outside this story's contract.
    """
    normalized = nfc(_id_text(article_id, "article_id")).strip().lower()
    normalized = re.sub(r"^điều\s*", "", normalized)
    normalized = _CLAUSE_REF.sub("", normalized)
    return normalized.rstrip(".: ")


def strip_diacritics(text: str) -> str:
    """Fold Vietnamese text to lowercase ASCII: ``"Điều 5"`` -> ``"dieu 5"``.

    NFC first (so tone marks are single code points), then NFD and removal of
    combining marks. ``đ``/``Đ`` do not decompose, so they are mapped explicitly.
    Characters outside the Vietnamese alphabet are left as they are.
    """
    decomposed = unicodedata.normalize("NFD", nfc(text).lower())
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.replace("đ", "d")


def tokenize(text: str, tokenizer: str) -> list[str]:
    """Tokenize text after NFC and lowercase.

    ``word`` returns underthesea word units (multi-syllable compounds stay joined);
    ``syllable`` returns matches of ``[0-9a-zà-ỹđ]+``. ``underthesea`` is imported
    lazily so importing this module stays cheap for API startup.
    """
    normalized = nfc(text).lower()
    if tokenizer == "word":
        from underthesea import word_tokenize

        return word_tokenize(normalized)
    if tokenizer == "syllable":
        return _SYLLABLE.findall(normalized)
    raise ValueError(f"unknown tokenizer {tokenizer!r}; expected 'word' or 'syllable'")
