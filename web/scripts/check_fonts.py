"""Font gate, run after `npm run build` (from any directory).

1. Every built woff2 family covers the Vietnamese codepoints (union of its files).
2. Every built CSS @font-face src is a same-origin relative URL under /_next/static/media/.
3. Built CSS and the prerendered index.html reference no Google font host.

Needs fonttools and brotli:
  uv run --python 3.12 --with fonttools==4.63.0 --with brotli==1.2.1 python web/scripts/check_fonts.py
"""

from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

from fontTools.ttLib import TTFont

NEXT_DIR = Path(__file__).resolve().parent.parent / ".next"
EXPECTED_FAMILIES = ("Be Vietnam Pro", "Noto Serif")
REQUIRED_WEIGHTS = {"Be Vietnam Pro": {400, 500, 600}, "Noto Serif": {400, 600}}
MEDIA_URL = re.compile(r"(?:/_next/static|\.\.)/media/[\w.-]+\.woff2")
GOOGLE_HOSTS = ("fonts.googleapis.com", "fonts.gstatic.com")

REQUIRED_CODEPOINTS = (
    set(map(ord, "đĐăĂâÂêÊôÔơƠưƯ"))
    | set(range(0x1EA0, 0x1EFA))
    | {0x0300, 0x0301, 0x0303, 0x0309, 0x0323}
)


def family_name(font: TTFont) -> str:
    names = font["name"]
    for name_id in (16, 1):
        record = names.getName(name_id, 3, 1, 0x409) or names.getName(name_id, 1, 0, 0)
        if record is not None:
            return record.toUnicode()
    raise ValueError("font has no family name (nameID 16 or 1)")


def base_family(name: str) -> str | None:
    """The EXPECTED_FAMILIES entry a name starts with ("Be Vietnam Pro SemiBold" -> "Be Vietnam Pro")."""
    return next((family for family in EXPECTED_FAMILIES if name.startswith(family)), None)


def font_weights(font: TTFont) -> set[int]:
    """Required weights a file provides: its usWeightClass, or the wght axis range if variable."""
    if "fvar" in font:
        for axis in font["fvar"].axes:
            if axis.axisTag == "wght":
                return {w for family in REQUIRED_WEIGHTS.values() for w in family
                        if axis.minValue <= w <= axis.maxValue}
    return {font["OS/2"].usWeightClass}


def check_coverage(errors: list[str], next_dir: Path = NEXT_DIR) -> None:
    files = sorted((next_dir / "static" / "media").glob("*.woff2"))
    if not files:
        errors.append(f"no woff2 files under {next_dir / 'static' / 'media'} (run npm run build first)")
        return
    coverage: dict[str, set[int]] = defaultdict(set)
    weights: dict[str, set[int]] = defaultdict(set)
    for path in files:
        font = TTFont(path)
        family = base_family(family_name(font))
        if family is None:
            continue
        coverage[family] |= set(font.getBestCmap())
        weights[family] |= font_weights(font)
    for family in EXPECTED_FAMILIES:
        if family not in coverage:
            errors.append(f"font family {family!r} missing from build (found: {sorted(coverage)})")
            continue
        for weight in sorted(REQUIRED_WEIGHTS[family] - weights[family]):
            errors.append(f"{family}: missing weight {weight}")
        missing = sorted(REQUIRED_CODEPOINTS - coverage[family])
        for codepoint in missing:
            errors.append(f"{family}: missing U+{codepoint:04X} ({chr(codepoint)})")
        if not missing:
            print(f"OK {family}: covers {len(REQUIRED_CODEPOINTS)} required Vietnamese codepoints")


def check_css(errors: list[str], next_dir: Path = NEXT_DIR) -> None:
    css_files = sorted((next_dir / "static").rglob("*.css"))
    if not css_files:
        errors.append("no built CSS found under .next/static")
    for css in css_files:
        text = css.read_text(encoding="utf-8")
        for host in GOOGLE_HOSTS:
            if host in text:
                errors.append(f"{css.name}: references {host}")
        for block in re.findall(r"@font-face\s*\{[^}]*\}", text):
            if "url(" not in block:
                continue  # next/font's metric-override fallback faces use local() only
            if "font-display:swap" not in block.replace(" ", ""):
                errors.append(f"{css.name}: @font-face without font-display: swap: {block[:80]}")
            src = re.search(r"src\s*:([^;}]*)", block)
            urls = re.findall(r"url\(\s*['\"]?([^)'\"]+)", src.group(1)) if src else []
            for url in urls:
                # Turbopack emits ../media/<file> relative to /_next/static/chunks/;
                # webpack emits the absolute /_next/static/media/ form. Both are same-origin.
                if not MEDIA_URL.fullmatch(url):
                    errors.append(f"{css.name}: @font-face src not same-origin media URL: {url}")


def check_html(errors: list[str], next_dir: Path = NEXT_DIR) -> None:
    pages = sorted((next_dir / "server" / "app").rglob("*.html"))
    if not pages:
        errors.append(f"no prerendered html under {next_dir / 'server' / 'app'} (run npm run build first)")
    for page in pages:
        text = page.read_text(encoding="utf-8")
        for host in GOOGLE_HOSTS:
            if host in text:
                errors.append(f"{page.name}: references {host}")


def main(next_dir: Path = NEXT_DIR) -> int:
    errors: list[str] = []
    check_coverage(errors, next_dir)
    check_css(errors, next_dir)
    check_html(errors, next_dir)
    for error in errors:
        print(f"FAIL {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
