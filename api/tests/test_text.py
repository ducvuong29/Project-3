"""Golden tests for the canonical text utilities (AD-7)."""

from __future__ import annotations

import os
import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest

import rag.text
from rag.text import nfc, norm_article_id, norm_law_id, strip_diacritics, tokenize

API_ROOT = Path(__file__).resolve().parents[1]


def test_exports_exactly_the_canonical_functions():
    assert rag.text.__all__ == [
        "nfc",
        "norm_law_id",
        "norm_article_id",
        "strip_diacritics",
        "tokenize",
    ]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Điều 5", "dieu 5"),
        ("Pháp luật", "phap luat"),
        ("Thời hiệu", "thoi hieu"),
        ("đ/Đ", "d/d"),
    ],
)
def test_strip_diacritics_folds_vietnamese_to_ascii(raw, expected):
    assert strip_diacritics(raw) == expected


# --------------------------------------------------------------------- nfc


def test_nfc_composes_nfd_input():
    decomposed = unicodedata.normalize("NFD", "Thời hiệu")
    assert decomposed != "Thời hiệu"
    assert nfc(decomposed) == "Thời hiệu"
    assert nfc(decomposed) == unicodedata.normalize("NFC", decomposed)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Ðiều 5", "Điều 5"),          # U+00D0 look-alike instead of U+0110
        ("ðiều", "điều"),              # U+00F0 look-alike instead of U+0111
        ("a\u00a0b", "a b"),           # no-break space -> normal space
        ("a\u200bb", "ab"),            # zero-width space removed
    ],
)
def test_nfc_repairs_known_pdf_artifacts(raw, expected):
    assert nfc(raw) == expected


def test_nfc_leaves_bom_and_soft_hyphen_alone():
    # Frozen work/ parity: these are not repaired (documented limitation).
    assert nfc("\ufeffa") == "\ufeffa"
    assert nfc("a\u00adb") == "a\u00adb"


def test_nfc_does_not_write_invisible_literals_in_this_source():
    source = (API_ROOT / "rag" / "text.py").read_text(encoding="utf-8")
    assert chr(0x200b) not in source
    assert chr(0x00a0) not in source
    assert "\\u200b" in source and "\\u00a0" in source


# ---------------------------------------------------------------- law ids


def test_norm_law_id_is_case_and_space_insensitive():
    assert norm_law_id(" 52/2014/QH13 ") == norm_law_id("52/2014/qh13") == "52/2014/QH13"


def test_norm_law_id_removes_internal_whitespace_and_lookalikes():
    assert norm_law_id(" Ðiều  52 / 2014 ") == "ĐIỀU52/2014"


# ------------------------------------------------------------- article ids


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Điều 5a", "5a"),
        ("Điều 5 khoản 2", "5"),
        ("Điều 5 khoản 2,", "5"),
        ("Điều 5, khoản 2", "5"),
        ("Điều 5 khoản 2;", "5"),
        ("Điều 15.", "15"),
        (" 15 ", "15"),
        (15, "15"),
        ("ĐIỀU 3A", "3a"),
        ("Ðiều 3", "3"),
    ],
)
def test_norm_article_id(raw, expected):
    assert norm_article_id(raw) == expected


def test_norm_law_id_accepts_int():
    assert norm_law_id(52) == "52"


@pytest.mark.parametrize("func", [norm_law_id, norm_article_id])
@pytest.mark.parametrize("bad", [None, 1.5, b"5", ["5"]])
def test_norm_ids_reject_other_types(func, bad):
    with pytest.raises(TypeError, match="must be str or int"):
        func(bad)


class _MisleadingStr:
    def __str__(self):
        return "5"


def test_norm_ids_do_not_coerce_via_dunder_str():
    with pytest.raises(TypeError, match="must be str or int"):
        norm_article_id(_MisleadingStr())
    with pytest.raises(TypeError, match="must be str or int"):
        norm_law_id(_MisleadingStr())


# ---------------------------------------------------------------- tokenize

GOLDEN = [
    (
        "Thời hiệu khởi kiện là gì?",
        ["thời hiệu", "khởi kiện", "là", "gì", "?"],
        ["thời", "hiệu", "khởi", "kiện", "là", "gì"],
    ),
    (
        "quy định tại Điều 5 khoản 2",
        ["quy định", "tại", "điều", "5", "khoản", "2"],
        ["quy", "định", "tại", "điều", "5", "khoản", "2"],
    ),
    (
        "Luật số 99/2024/QH15",
        ["luật", "số", "99/2024", "/", "qh15"],
        ["luật", "số", "99", "2024", "qh15"],
    ),
    (
        unicodedata.normalize("NFD", "Hợp đồng dân sự vô hiệu"),
        ["hợp đồng", "dân sự", "vô hiệu"],
        ["hợp", "đồng", "dân", "sự", "vô", "hiệu"],
    ),
    (
        "HỢP ĐỒNG DÂN SỰ VÔ HIỆU",
        ["hợp đồng", "dân sự", "vô hiệu"],
        ["hợp", "đồng", "dân", "sự", "vô", "hiệu"],
    ),
    (
        "Hợp\u00a0đồng dân sự vô hiệu",
        ["hợp đồng", "dân sự", "vô hiệu"],
        ["hợp", "đồng", "dân", "sự", "vô", "hiệu"],
    ),
    (
        "Điều 5, khoản 2.",
        ["điều", "5", ",", "khoản", "2", "."],
        ["điều", "5", "khoản", "2"],
    ),
    (
        "điều 15a khoản 2",
        ["điều", "15", "a khoản", "2"],
        ["điều", "15a", "khoản", "2"],
    ),
    ("   ", [], []),
]


@pytest.mark.parametrize(("text", "word_tokens", "syllables"), GOLDEN)
def test_tokenize_golden_io(text, word_tokens, syllables):
    assert tokenize(text, "word") == word_tokens
    assert tokenize(text, "syllable") == syllables


def test_tokenize_rejects_unknown_mode():
    with pytest.raises(ValueError, match="unknown tokenizer"):
        tokenize("Điều 5", "char")


def test_importing_rag_text_does_not_import_underthesea():
    code = (
        "import sys, rag.text; "
        "assert 'underthesea' not in sys.modules, sorted(sys.modules); "
        "print('lazy-ok')"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=API_ROOT,
        env={**os.environ, "PYTHONPATH": str(API_ROOT)},
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "lazy-ok"


def test_calling_word_tokenizer_imports_underthesea_in_process():
    tokenize("Điều 5", "word")
    assert "underthesea" in sys.modules
