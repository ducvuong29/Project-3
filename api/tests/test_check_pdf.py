"""Parity tests for the promoted PDF diagnostics (library only, no CLI)."""

from __future__ import annotations

from fixtures.make_synthetic_pdfs import VENDORED_FONT, find_font
from rag.ingest.check_pdf import MIN_TEXT_LAYER_CHARS, check_folder, check_page


def test_find_font_prefers_the_vendored_font():
    assert VENDORED_FONT.is_file()
    assert find_font() == str(VENDORED_FONT)


def test_check_folder(pdf_dir):
    reps = {r.file: r for r in check_folder(pdf_dir)}
    law = reps["luat_99_2024.pdf"]
    assert law.pages == 5 and not law.is_scanned and law.has_text_layer
    assert law.table_pages == "5"
    scan = reps["scanned_nghi_dinh.pdf"]
    assert scan.is_scanned and scan.n_scanned_pages == 3 and not scan.has_text_layer


class _FakePage:
    def __init__(self, text: str, images: int = 0):
        self._text = text
        self._images = images
        self.number = 0

    def get_text(self, mode: str) -> str:
        return self._text

    def get_images(self, full: bool = False):
        return [None] * self._images

    def find_tables(self):
        class _Tables:
            tables: list = []

        return _Tables()


def test_check_page_counts_spaces_like_the_frozen_diagnostics():
    assert MIN_TEXT_LAYER_CHARS == 200
    # 200 characters total but only 150 non-whitespace: frozen diagnostics count
    # spaces, unlike the ingest gate.
    spaced = "x" * 75 + " " * 50 + "x" * 75
    info = check_page(_FakePage(spaced, images=1))
    assert info.chars == 200 and info.scanned is False
    assert check_page(_FakePage("x" * (MIN_TEXT_LAYER_CHARS - 1), images=1)).scanned is True
    assert check_page(_FakePage("x" * (MIN_TEXT_LAYER_CHARS - 1))).scanned is False
