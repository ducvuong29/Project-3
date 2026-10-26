"""Strict loader for the frozen article-count expectations CSV (Story 2.3b).

``corpus/expectations/article_counts.csv`` ships with the worker image (the Dockerfile
copies ``corpus/expectations/``) and is loaded once before a job is claimed. The product
never reads ``work/``: this CSV is the only expectations input.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

DEFAULT_EXPECTATIONS_PATH = (
    Path(__file__).resolve().parents[3] / "corpus" / "expectations" / "article_counts.csv"
)
COLUMNS = ("law_id", "expected", "actual", "exception_reason")


@dataclass(frozen=True)
class ArticleCount:
    """One CSV row: the expected article count and its approved exception, if any."""

    expected: int
    actual: int
    exception_reason: str | None


def _count(value: str | None, column: str, line: int) -> int:
    try:
        number = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"expectations row {line}: {column} must be an integer, got {value!r}"
        ) from exc
    if number < 0:
        raise ValueError(f"expectations row {line}: {column} must not be negative")
    return number


def load_expectations(path: str | Path = DEFAULT_EXPECTATIONS_PATH) -> dict[str, ArticleCount]:
    """Load and validate the frozen CSV; every defect is a ``ValueError``.

    Strict by design: exactly the pinned header, unique non-empty ``law_id`` values, integer
    counts and an optional exception reason. A malformed artifact fails the worker before
    it claims a job instead of failing every job individually.
    """
    path = Path(path)
    try:
        with open(path, newline="", encoding="utf-8-sig") as handle:
            reader = csv.reader(handle)
            header = next(reader, None)
            if header is None:
                raise ValueError(f"expectations CSV {str(path)!r} is empty")
            if tuple(header) != COLUMNS:
                raise ValueError(
                    f"expectations CSV {str(path)!r} has header {header!r}; "
                    f"expected {list(COLUMNS)!r}"
                )
            rows: dict[str, ArticleCount] = {}
            for line, row in enumerate(reader, start=2):
                if len(row) != len(COLUMNS):
                    raise ValueError(
                        f"expectations row {line}: expected {len(COLUMNS)} columns, "
                        f"got {len(row)}"
                    )
                law_id = row[0].strip()
                if not law_id:
                    raise ValueError(f"expectations row {line}: empty law_id")
                if law_id in rows:
                    raise ValueError(f"expectations row {line}: duplicate law_id {law_id!r}")
                expected = _count(row[1], "expected", line)
                actual = _count(row[2], "actual", line)
                reason = row[3].strip() or None
                rows[law_id] = ArticleCount(
                    expected=expected, actual=actual, exception_reason=reason
                )
            if not rows:
                raise ValueError(f"expectations CSV {str(path)!r} has no data rows")
    except OSError as exc:
        raise ValueError(f"cannot read expectations CSV {str(path)!r}: {exc}") from exc
    return rows
