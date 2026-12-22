"""web/scripts/check_fonts.py against synthetic build trees (no real build needed)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("check_fonts", ROOT / "web" / "scripts" / "check_fonts.py")
check_fonts = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_fonts)

GOOD_FACE = (
    "@font-face{font-family:x;src:url(../media/a.woff2) format('woff2');font-display:swap}"
    "@font-face{font-family:x Fallback;src:local(\"Arial\")}"
)


def _font(
    path: Path,
    family: str,
    codepoints: set[int],
    weight: int = 400,
    wght_axis: tuple[int, int] | None = None,
) -> None:
    """Write a minimal TrueType font; TTFont sniffs the format, so a .woff2 name is fine."""
    names = [".notdef"] + [f"u{cp:04X}" for cp in sorted(codepoints)]
    builder = FontBuilder(1000, isTTF=True)
    builder.setupGlyphOrder(names)
    builder.setupCharacterMap({cp: f"u{cp:04X}" for cp in codepoints})
    empty = TTGlyphPen(None).glyph()
    builder.setupGlyf({name: empty for name in names})
    builder.setupHorizontalMetrics({name: (500, 0) for name in names})
    builder.setupHorizontalHeader(ascent=800, descent=-200)
    builder.setupNameTable({"familyName": family, "styleName": "Regular"})
    builder.setupOS2(usWeightClass=weight)
    if wght_axis:
        lo, hi = wght_axis
        builder.setupFvar([("wght", lo, lo, hi, "Weight")], [])
    builder.setupPost()
    builder.save(str(path))


def _build(
    tmp_path: Path,
    *,
    drop: int | None = None,
    css: str = GOOD_FACE,
    html: str = "<html></html>",
    skip_weight: int | None = None,
    serif_axis: tuple[int, int] | None = (400, 700),
) -> Path:
    """Be Vietnam Pro as static 400/500/600 files (500/600 named like the real "Medium"/"SemiBold" families);
    Noto Serif as one variable file (the real build) or, with serif_axis=None, static 400/600."""
    next_dir = tmp_path / ".next"
    media = next_dir / "static" / "media"
    media.mkdir(parents=True)
    codepoints = set(check_fonts.REQUIRED_CODEPOINTS)
    sans = "Be Vietnam Pro"
    files = [
        (sans, 400, None),
        (f"{sans} SemiBold", 600, None),
        (f"{sans} Medium", 500, None),
    ]
    files += [("Noto Serif", 400, serif_axis)] if serif_axis else [("Noto Serif", 400, None), ("Noto Serif", 600, None)]
    for i, (family, weight, axis) in enumerate(files):
        if weight == skip_weight:
            continue
        cps = codepoints - ({drop} if drop and family.startswith(sans) else set())
        _font(media / f"{i}.woff2", family, cps, weight, axis)
    chunks = next_dir / "static" / "chunks"
    chunks.mkdir()
    (chunks / "app.css").write_text(css, encoding="utf-8")
    app = next_dir / "server" / "app"
    app.mkdir(parents=True)
    (app / "index.html").write_text(html, encoding="utf-8")
    return next_dir


def test_clean_build_passes(tmp_path, capsys):
    assert check_fonts.main(_build(tmp_path)) == 0
    out = capsys.readouterr().out
    for family in check_fonts.EXPECTED_FAMILIES:
        assert f"OK {family}" in out


@pytest.mark.parametrize("char", ["ạ", "Đ"])
def test_missing_vietnamese_glyph_fails_naming_codepoint_and_family(tmp_path, capsys, char):
    assert check_fonts.main(_build(tmp_path, drop=ord(char))) == 1
    err = capsys.readouterr().err
    assert f"FAIL {check_fonts.EXPECTED_FAMILIES[0]}: missing U+{ord(char):04X}" in err


@pytest.mark.parametrize("host", ["fonts.googleapis.com", "fonts.gstatic.com"])
def test_google_host_in_built_css_fails(tmp_path, capsys, host):
    css = f"@font-face{{font-family:x;src:url(https://{host}/s/x.woff2);font-display:swap}}"
    assert check_fonts.main(_build(tmp_path, css=css)) == 1
    err = capsys.readouterr().err
    assert f"app.css: references {host}" in err
    assert "not same-origin media URL" in err


def test_google_link_in_prerendered_html_fails(tmp_path, capsys):
    html = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro">'
    assert check_fonts.main(_build(tmp_path, html=html)) == 1
    assert "index.html: references fonts.googleapis.com" in capsys.readouterr().err


def test_font_face_without_swap_fails(tmp_path, capsys):
    css = "@font-face{font-family:x;src:url(/_next/static/media/a.woff2)}"
    assert check_fonts.main(_build(tmp_path, css=css)) == 1
    assert "without font-display: swap" in capsys.readouterr().err


def test_missing_build_fails(tmp_path, capsys):
    assert check_fonts.main(tmp_path / ".next") == 1
    assert "run npm run build first" in capsys.readouterr().err


def test_missing_static_weight_fails_naming_family_and_weight(tmp_path, capsys):
    assert check_fonts.main(_build(tmp_path, skip_weight=600)) == 1
    assert "FAIL Be Vietnam Pro: missing weight 600" in capsys.readouterr().err


def test_static_noto_serif_weights_pass(tmp_path):
    assert check_fonts.main(_build(tmp_path, serif_axis=None)) == 0


def test_missing_static_noto_serif_weight_fails(tmp_path, capsys):
    assert check_fonts.main(_build(tmp_path, serif_axis=None, skip_weight=600)) == 1
    assert "FAIL Noto Serif: missing weight 600" in capsys.readouterr().err


def test_variable_font_axis_covering_400_to_600_passes(tmp_path):
    assert check_fonts.main(_build(tmp_path, serif_axis=(400, 600))) == 0


def test_variable_font_axis_missing_600_fails(tmp_path, capsys):
    assert check_fonts.main(_build(tmp_path, serif_axis=(300, 500))) == 1
    assert "FAIL Noto Serif: missing weight 600" in capsys.readouterr().err


def test_traversal_media_url_fails(tmp_path, capsys):
    css = "@font-face{font-family:x;src:url(../media/../../x.woff2);font-display:swap}"
    assert check_fonts.main(_build(tmp_path, css=css)) == 1
    assert "not same-origin media URL" in capsys.readouterr().err


def test_google_host_in_nested_prerendered_html_fails(tmp_path, capsys):
    next_dir = _build(tmp_path)
    nested = next_dir / "server" / "app" / "_not-found.html"
    nested.write_text("https://fonts.gstatic.com/x", encoding="utf-8")
    assert check_fonts.main(next_dir) == 1
    assert "_not-found.html: references fonts.gstatic.com" in capsys.readouterr().err
