#!/usr/bin/env python3
"""Build ``api/rag/data/vi_syllables_ascii.txt`` from the corpus fulltext cache.

The file is the vocabulary the ``lang.is_vietnamese`` second rule checks: the
alphabetic tokens of the Vietnamese corpus that carried a Vietnamese-only letter
or tone mark at least once, folded to lowercase ASCII (``strip_diacritics``),
sorted and unique, one syllable per line, LF endings.

Folding only marked tokens keeps English words that happen to occur in the
corpus (quoted titles, citations) out of the list: an unmarked corpus token
contributes nothing. The second rule is still a weak bag-of-syllables signal,
so it accepts Vietnamese typed without diacritics without accepting ordinary
English.

The fulltext cache (``work/data/fulltext_cache/*.txt``) is gitignored, so this
script is run by hand when the corpus changes; CI only reads the committed list.
Run from the repository root with ``api/`` on the path:

    PYTHONPATH=api python scripts/build_vi_syllables.py
"""
from __future__ import annotations

import argparse
import hashlib
import re
from pathlib import Path

from rag.text import VI_MARKS, nfc, strip_diacritics

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CACHE_DIR = ROOT / "work" / "data" / "fulltext_cache"
DEFAULT_OUTPUT = ROOT / "api" / "rag" / "data" / "vi_syllables_ascii.txt"

_LETTERS = re.compile(r"[^\W\d_]+")
_ASCII_WORD = re.compile(r"[a-z]+")


def build(cache_dir: Path) -> list[str]:
    """Folded marked letter tokens in ``cache_dir``'s ``*.txt`` files, sorted and unique."""
    vocabulary: set[str] = set()
    for path in sorted(cache_dir.glob("*.txt")):
        text = nfc(path.read_text(encoding="utf-8"))
        for token in _LETTERS.findall(text.lower()):
            if not any(character in VI_MARKS for character in token):
                continue
            folded = strip_diacritics(token)
            if _ASCII_WORD.fullmatch(folded):
                vocabulary.add(folded)
    return sorted(vocabulary)


def write(syllables: list[str], output: Path) -> bytes:
    payload = ("\n".join(syllables) + "\n").encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(payload)
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    syllables = build(args.cache_dir)
    if not syllables:
        parser.error(f"no syllables found under {args.cache_dir}")
    payload = write(syllables, args.output)
    digest = hashlib.sha256(payload).hexdigest()
    print(f"wrote {len(syllables)} syllables ({digest}) to {args.output}")
    print("Now update the pins in api/tests/test_lang.py:")
    print(f'  SYLLABLE_SHA256 = "{digest}"')
    print(f"  assert len(lines) == {len(syllables)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
