"""No-LLM language check: is a question Vietnamese? (Story 3.3a, FR-2).

The frozen two-rule heuristic:

1. the text contains at least one Vietnamese-only letter or tone mark, or
2. at least 60% of its alphabetic tokens (and at least 2 of them) are in the
   committed syllable list ``api/rag/data/vi_syllables_ascii.txt``.

The list is built once from the corpus's fulltext cache by
``scripts/build_vi_syllables.py`` (a committed script; it needs the gitignored
cache and is not run in CI). Only corpus tokens that carried a Vietnamese-only
letter or tone mark at least once are folded into it, so English words quoted or
cited in the corpus are not mistaken for Vietnamese syllables. The output is
sorted ASCII, one syllable per line, LF endings (pinned in ``.gitattributes``).

The second rule is deliberately a weak bag-of-syllables signal: it accepts
Vietnamese typed without diacritics and rejects ordinary English. The first rule
also accepts non-Vietnamese text that uses one of the same marks (for example
French ``café``); that is the frozen heuristic as approved (owner decision,
2026-11-02).
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from .text import VI_MARKS, nfc, strip_diacritics

DEFAULT_SYLLABLES_PATH = Path(__file__).resolve().parent / "data" / "vi_syllables_ascii.txt"

_LETTERS = re.compile(r"[^\W\d_]+")


@lru_cache(maxsize=1)
def _syllables(path: str = str(DEFAULT_SYLLABLES_PATH)) -> frozenset[str]:
    with open(path, encoding="utf-8") as handle:
        return frozenset(line.strip() for line in handle if line.strip())


def is_vietnamese(text: str) -> bool:
    """True when ``text`` is Vietnamese by either frozen rule."""
    lowered = nfc(text).lower()
    if any(character in VI_MARKS for character in lowered):
        return True
    tokens = _LETTERS.findall(lowered)
    if len(tokens) < 2:
        return False
    syllables = _syllables()
    folded = [strip_diacritics(token) for token in tokens]
    hits = sum(1 for token in folded if token in syllables)
    return hits * 5 >= len(tokens) * 3
