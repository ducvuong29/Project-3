"""Build ``corpus/expectations/article_counts.csv`` from the manifest and article index.

One row per manifest ``law_id``, in manifest order: the frozen article-count expectations
Story 2.3b's verify stage reads. The article index is the source of the ``actual`` count;
two owner-approved exceptions pin a different ``expected`` and its reason.

Examples:
    # One-shot build from the real inputs (defaults resolve from this file)
    python expectations.py

    # Explicit paths (useful from a different working directory)
    python expectations.py --manifest ../corpus/manifest.csv \
        --index-dir ../data/article_index --out ../../corpus/expectations/article_counts.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

COLUMNS = ("law_id", "expected", "actual", "exception_reason")
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = ROOT / "work" / "corpus" / "manifest.csv"
DEFAULT_INDEX_DIR = ROOT / "work" / "data" / "article_index"
DEFAULT_OUT = ROOT / "corpus" / "expectations" / "article_counts.csv"

# Owner decisions 2026-10-26: law_id -> (expected, actual, exception_reason).
# BLDS 2005's source PDFs are defective (775 parsed vs 777 Articles); 283/2026/NĐ-CP is
# missing Điều 17 and Điều 67 in the source (expected equals actual, the reason documents
# the known gap).
EXCEPTIONS: dict[str, tuple[int, int, str]] = {
    "33/2005/QH11": (777, 775, "source-PDF defect"),
    "283/2026/NĐ-CP": (66, 66, "Điều 17 and Điều 67 missing"),
}


def _read_manifest(path: Path) -> list[dict]:
    try:
        with open(path, newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            fieldnames = reader.fieldnames or []
            missing = [column for column in ("file", "law_id") if column not in fieldnames]
            if missing:
                raise ValueError(
                    f"manifest {str(path)!r} is missing column(s): {', '.join(missing)}"
                )
            return [{key: (value or "").strip() for key, value in row.items()} for row in reader]
    except OSError as exc:
        raise ValueError(f"cannot read manifest {str(path)!r}: {exc}") from exc


def _article_count(path: Path) -> int:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"cannot read article index {str(path)!r}: {exc}") from exc
    articles = data.get("articles") if isinstance(data, dict) else None
    if not isinstance(articles, list):
        raise ValueError(f"article index {str(path)!r} needs an 'articles' list")
    return len(articles)


def build_rows(manifest_path: str | Path, index_dir: str | Path) -> list[dict]:
    """Return the CSV rows for one manifest/index pair, or raise ``ValueError``.

    Fails (without writing) on duplicate ``law_id``, duplicate file stems, a manifest row
    without an index file, an index file without a manifest row, an unreadable manifest and
    a malformed index file.
    """
    manifest_path = Path(manifest_path)
    index_dir = Path(index_dir)
    rows = _read_manifest(manifest_path)
    try:
        index_files = {path.stem: path for path in index_dir.glob("*.json")}
    except OSError as exc:
        raise ValueError(f"cannot list article index directory {str(index_dir)!r}: {exc}") from exc

    out: list[dict] = []
    seen_law_ids: set[str] = set()
    seen_stems: set[str] = set()
    for row in rows:
        law_id = row.get("law_id", "")
        file_name = row.get("file", "")
        if not law_id:
            raise ValueError(f"manifest row for file {file_name!r} has an empty law_id")
        if law_id in seen_law_ids:
            raise ValueError(f"duplicate law_id in manifest: {law_id!r}")
        seen_law_ids.add(law_id)

        stem = Path(file_name).stem
        if not stem:
            raise ValueError(f"manifest row for law_id {law_id!r} has an empty file name")
        if stem in seen_stems:
            raise ValueError(
                f"duplicate file stem {stem!r} in manifest (law_id {law_id!r})"
            )
        seen_stems.add(stem)
        path = index_files.get(stem)
        if path is None:
            raise ValueError(
                f"manifest row for law_id {law_id!r} has no article index file: {stem}.json"
            )

        actual = _article_count(path)
        if law_id in EXCEPTIONS:
            expected, pinned_actual, reason = EXCEPTIONS[law_id]
            if actual != pinned_actual:
                raise ValueError(
                    f"article index for {law_id!r} has {actual} article(s); "
                    f"the pinned exception expects {pinned_actual}"
                )
            out.append(
                {
                    "law_id": law_id,
                    "expected": expected,
                    "actual": actual,
                    "exception_reason": reason,
                }
            )
        else:
            out.append(
                {
                    "law_id": law_id,
                    "expected": actual,
                    "actual": actual,
                    "exception_reason": "",
                }
            )

    extra = sorted(set(index_files) - seen_stems)
    if extra:
        raise ValueError(
            "article index file(s) without a manifest row: " + ", ".join(extra)
        )
    if not out:
        raise ValueError(f"manifest {str(manifest_path)!r} has no rows")
    return out


def write_csv(rows: list[dict], path: str | Path) -> None:
    """Write the expectations CSV in ``COLUMNS`` order with LF endings."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows({column: row[column] for column in COLUMNS} for row in rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build corpus/expectations/article_counts.csv from the article index."
    )
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--index-dir", type=Path, default=DEFAULT_INDEX_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    try:
        rows = build_rows(args.manifest, args.index_dir)
        write_csv(rows, args.out)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"expectations: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {len(rows)} row(s) to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
