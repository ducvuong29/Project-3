"""In-memory BM25 index over the ``work/`` corpus, for Story 3.1 dev trial runs.

It reads the same two artifacts the ingest pipeline checks against — the article index
(``work/data/article_index/*.json``) and the fulltext cache
(``work/data/fulltext_cache/*.txt``) — and maps each file to its ``law_id`` through
``work/corpus/manifest.csv``. One chunk per Article, so a query run can be scored with
``eval_retrieval.retrieval_metrics`` (article mode) without a database or Qdrant.

The index is a fixture, not the product retriever: tokenization is the deterministic
syllable tokenizer (no model download), and only BM25 lexical matching is implemented.
"""
from __future__ import annotations

import csv
import json
import math
import re
import sys
import warnings
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

# The CLI is documented from the repository root; make ``rag`` importable there too.
_API_ROOT = Path(__file__).resolve().parents[2] / "api"
if str(_API_ROOT) not in sys.path:
    sys.path.insert(0, str(_API_ROOT))

from rag.text import norm_article_id, norm_law_id, tokenize

WORK_ROOT = Path(__file__).resolve().parents[2] / "work"
K1 = 1.2
B = 0.75
TOKENIZER = "syllable"

_PAGE_MARKER = re.compile(r"^=====PAGE (\d+)=====\s*$")


@dataclass(frozen=True)
class FixtureHit:
    law_id: str
    article_id: str
    score: float
    text: str

    def as_chunk(self) -> dict:
        """The article-mode run chunk shape consumed by ``retrieval_metrics``."""
        return {
            "law_id": self.law_id,
            "article_id": self.article_id,
            "article_ids": [self.article_id],
            "score": self.score,
            "text": self.text,
        }


class FixtureSearchIndex:
    """One chunk per Article plus its BM25 statistics."""

    def __init__(self, chunks: list[dict]) -> None:
        if not chunks:
            raise ValueError("the fixture index needs at least one article chunk")
        self.chunks = list(chunks)
        self._lengths: list[int] = []
        self._postings: dict[str, list[tuple[int, int]]] = defaultdict(list)
        for position, chunk in enumerate(self.chunks):
            counts = Counter(tokenize(chunk["text"], TOKENIZER))
            self._lengths.append(sum(counts.values()))
            for term, frequency in counts.items():
                self._postings[term].append((position, frequency))
        self._average_length = sum(self._lengths) / len(self._lengths) or 1.0

    @classmethod
    def from_work(cls, work_root: str | Path = WORK_ROOT) -> "FixtureSearchIndex":
        """Build the fixture over ``work/``; a file missing from the manifest is an error."""
        root = Path(work_root)
        law_ids = _manifest_law_ids(root / "corpus" / "manifest.csv")
        chunks: list[dict] = []
        for index_path in sorted((root / "data" / "article_index").glob("*.json")):
            data = json.loads(index_path.read_text(encoding="utf-8"))
            file_name = str(data.get("file") or f"{index_path.stem}.pdf")
            law_id = law_ids.get(file_name)
            if law_id is None:
                raise ValueError(
                    f"{index_path}: file {file_name!r} is not in the corpus manifest"
                )
            cache_path = root / "data" / "fulltext_cache" / f"{index_path.stem}.txt"
            pages = _load_pages(cache_path)
            for article in data.get("articles") or []:
                article_id = norm_article_id(article["article_id"])
                text = _article_text(
                    pages,
                    article,
                    article_id,
                    int(article["start_page"]),
                    int(article["end_page"]),
                )
                if not text:
                    warnings.warn(
                        f"{index_path}: dropping Article {article_id!r} because its page "
                        f"range has no text",
                        stacklevel=2,
                    )
                    continue
                chunks.append(
                    {"law_id": law_id, "article_id": article_id, "text": text}
                )
        return cls(chunks)

    def search(self, query: str, k: int) -> list[FixtureHit]:
        """Return the top ``k`` Articles by BM25 score, ties broken by corpus order."""
        if k <= 0:
            raise ValueError("k must be positive")
        terms = list(dict.fromkeys(tokenize(query, TOKENIZER)))
        scores: dict[int, float] = defaultdict(float)
        total = len(self.chunks)
        for term in terms:
            postings = self._postings.get(term)
            if not postings:
                continue
            df = len(postings)
            inverse = math.log(1 + (total - df + 0.5) / (df + 0.5))
            for position, frequency in postings:
                length = self._lengths[position]
                denominator = frequency + K1 * (1 - B + B * length / self._average_length)
                scores[position] += inverse * frequency * (K1 + 1) / denominator
        ranked = sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))[:k]
        return [
            FixtureHit(
                law_id=self.chunks[position]["law_id"],
                article_id=self.chunks[position]["article_id"],
                score=score,
                text=self.chunks[position]["text"],
            )
            for position, score in ranked
        ]

    def __len__(self) -> int:
        return len(self.chunks)


def _manifest_law_ids(path: Path) -> dict[str, str]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return {
            row["file"]: norm_law_id(row["law_id"])
            for row in csv.DictReader(handle)
            if row.get("file") and row.get("law_id")
        }


def _load_pages(path: Path) -> dict[int, str]:
    pages: dict[int, str] = {}
    page = 1
    lines: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        marker = _PAGE_MARKER.match(line)
        if marker:
            pages[page] = "\n".join(lines)
            lines = []
            page = int(marker.group(1))
        else:
            lines.append(line)
    pages[page] = "\n".join(lines)
    return pages


def _article_text(
    pages: dict[int, str], article: dict, article_id: str, start_page: int, end_page: int
) -> str:
    text = "\n".join(pages.get(page, "") for page in range(start_page, end_page + 1))
    heading = re.search(rf"(?m)^[ \t]*Điều\s+{re.escape(article_id)}\s*[.:]", text)
    if heading:
        line_end = text.find("\n", heading.end())
        search_start = len(text) if line_end < 0 else line_end + 1
        following = re.search(r"(?m)^[ \t]*Điều\s+\d+", text[search_start:])
        end = len(text) if following is None else search_start + following.start()
        text = text[heading.start():end]
    else:
        following = re.search(r"(?m)^[ \t]*Điều\s+\d+", text[1:])
        if following:
            text = text[: 1 + following.start()]
    return text.strip()
