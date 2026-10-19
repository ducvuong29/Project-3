"""Small text helpers shared by the tools (Unicode normalization, ID normalization, IO)."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

# Look-alike characters that appear in real PDFs instead of Vietnamese "Đ/đ".
# U+00D0 (Icelandic Eth) looks identical to U+0110 (Vietnamese D with stroke).
_LOOKALIKES = str.maketrans({"Ð": "Đ", "ð": "đ"})


def nfc(text: str) -> str:
    """Normalize to NFC and replace look-alike characters.

    Vietnamese text can be stored decomposed (NFD: 'e' + combining marks) or
    composed (NFC). Regexes only work reliably on one form, so we always use NFC.
    """
    text = unicodedata.normalize("NFC", text)
    text = text.translate(_LOOKALIKES)
    # Non-breaking / zero-width spaces sometimes appear in PDF text.
    return text.replace(" ", " ").replace("​", "")


def norm_law_id(law_id: str) -> str:
    """Canonical form of a document number, e.g. ' 05/2022/qh15 ' -> '05/2022/QH15'."""
    s = nfc(str(law_id)).strip().upper()
    s = re.sub(r"\s+", "", s)
    return s


def norm_article_id(article_id) -> str:
    """Canonical article id: 'Điều 15' / ' 15 ' / 15 -> '15'; '15A' -> '15a'."""
    s = nfc(str(article_id)).strip().lower()
    s = re.sub(r"^điều\s*", "", s)
    s = s.rstrip(".: ")
    return s


def read_json_or_jsonl(path: str | Path) -> list[dict]:
    """Read a .jsonl file (one object per line) or a .json file (list, or dict with a list)."""
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    data = json.loads(text)
    if isinstance(data, dict):
        # Accept {"data": [...]} / {"items": [...]} / {"questions": [...]}
        for key in ("data", "items", "questions"):
            if isinstance(data.get(key), list):
                return data[key]
        raise ValueError(f"{path}: JSON object has no list under data/items/questions")
    return data


def write_json_or_jsonl(path: str | Path, items: list[dict]) -> None:
    """Write items as .jsonl (one per line) or pretty .json depending on the extension."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        if path.suffix == ".jsonl":
            for item in items:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
        else:
            json.dump(items, f, ensure_ascii=False, indent=2)
