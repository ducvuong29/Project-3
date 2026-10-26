"""The expectations builder: shipped CSV shape, fail-no-write cases and the fixture round-trip."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from expectations import COLUMNS, EXCEPTIONS, build_rows, main, write_csv

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "expectations"
ROOT = Path(__file__).resolve().parents[3]
SHIPPED = ROOT / "corpus" / "expectations" / "article_counts.csv"
REAL_MANIFEST = ROOT / "work" / "corpus" / "manifest.csv"
REAL_INDEX = ROOT / "work" / "data" / "article_index"
HEADER = "file,law_id,title_vi\n"
EXPECTED_FIXTURE_CSV = (
    "law_id,expected,actual,exception_reason\n"
    "01/2020/QH14,3,3,\n"
    "02/2020/NĐ-CP,2,2,\n"
)


def shipped_rows() -> list[dict[str, str]]:
    with SHIPPED.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == list(COLUMNS)
        return list(reader)


def write_index(path: Path, count: int) -> None:
    articles = [{"article_id": str(number)} for number in range(1, count + 1)]
    path.write_text(json.dumps({"articles": articles}), encoding="utf-8")


def prepare(tmp_path: Path, manifest_text: str, indexes: dict[str, int | str]):
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(manifest_text, encoding="utf-8")
    index_dir = tmp_path / "article_index"
    index_dir.mkdir()
    for stem, content in indexes.items():
        path = index_dir / f"{stem}.json"
        if isinstance(content, int):
            write_index(path, content)
        else:
            path.write_text(content, encoding="utf-8")
    return manifest, index_dir


# --------------------------------------------------------------------------- #
# The committed CSV
# --------------------------------------------------------------------------- #
def test_the_shipped_csv_has_49_rows_and_the_pinned_totals() -> None:
    rows = shipped_rows()

    assert len(rows) == 49
    assert len({row["law_id"] for row in rows}) == 49
    assert sum(int(row["expected"]) for row in rows) == 4_887
    assert sum(int(row["actual"]) for row in rows) == 4_885
    assert all(
        row["expected"].isdigit() and row["actual"].isdigit() for row in rows
    )

    exceptions = {row["law_id"]: row for row in rows if row["exception_reason"]}
    assert set(exceptions) == set(EXCEPTIONS)
    assert exceptions["33/2005/QH11"] == {
        "law_id": "33/2005/QH11",
        "expected": "777",
        "actual": "775",
        "exception_reason": "source-PDF defect",
    }
    assert exceptions["283/2026/NĐ-CP"] == {
        "law_id": "283/2026/NĐ-CP",
        "expected": "66",
        "actual": "66",
        "exception_reason": "Điều 17 and Điều 67 missing",
    }


@pytest.mark.skipif(
    not (REAL_MANIFEST.is_file() and REAL_INDEX.is_dir()),
    reason="work/data is gitignored; the full-data equality test runs only where it exists",
)
def test_a_fresh_build_matches_the_committed_csv() -> None:
    built = build_rows(REAL_MANIFEST, REAL_INDEX)

    assert [
        {column: str(row[column]) for column in COLUMNS} for row in built
    ] == shipped_rows()


# --------------------------------------------------------------------------- #
# The committed fixture pin: build -> write -> exact file text (runs in CI)
# --------------------------------------------------------------------------- #
def test_the_committed_fixture_builds_and_writes_the_exact_csv(tmp_path, capsys) -> None:
    manifest = FIXTURES / "manifest.csv"
    index_dir = FIXTURES / "article_index"

    assert build_rows(manifest, index_dir) == [
        {"law_id": "01/2020/QH14", "expected": 3, "actual": 3, "exception_reason": ""},
        {"law_id": "02/2020/NĐ-CP", "expected": 2, "actual": 2, "exception_reason": ""},
    ]

    out = tmp_path / "nested" / "article_counts.csv"
    assert main(
        ["--manifest", str(manifest), "--index-dir", str(index_dir), "--out", str(out)]
    ) == 0

    assert out.read_bytes() == EXPECTED_FIXTURE_CSV.encode("utf-8")
    assert b"\r\n" not in out.read_bytes()
    assert "wrote 2 row(s)" in capsys.readouterr().out


def test_write_csv_creates_the_parent_directory(tmp_path) -> None:
    out = tmp_path / "a" / "b" / "article_counts.csv"

    write_csv(
        [{"law_id": "01/2020/QH14", "expected": 3, "actual": 3, "exception_reason": ""}],
        out,
    )

    assert out.read_text(encoding="utf-8") == (
        "law_id,expected,actual,exception_reason\n01/2020/QH14,3,3,\n"
    )


# --------------------------------------------------------------------------- #
# Every input defect fails without writing
# --------------------------------------------------------------------------- #
def duplicate_law_id(tmp_path):
    return prepare(
        tmp_path,
        HEADER + "a.pdf,01/2020/QH14,Luật\nb.pdf,01/2020/QH14,Luật\n",
        {"a": 1, "b": 1},
    )


def missing_index_file(tmp_path):
    return prepare(tmp_path, HEADER + "a.pdf,01/2020/QH14,Luật\n", {})


def extra_index_file(tmp_path):
    return prepare(tmp_path, HEADER, {"a": 1})


def duplicate_file_stem(tmp_path):
    return prepare(
        tmp_path,
        HEADER + "a.pdf,01/2020/QH14,Luật\na.PDF,02/2020/NĐ-CP,Nghị định\n",
        {"a": 1},
    )


def exception_count_mismatch(tmp_path):
    return prepare(tmp_path, HEADER + "a.pdf,33/2005/QH11,Bộ luật\n", {"a": 3})


def malformed_index(tmp_path):
    return prepare(
        tmp_path, HEADER + "a.pdf,01/2020/QH14,Luật\n", {"a": '{"articles": "many"}'}
    )


def invalid_json(tmp_path):
    return prepare(tmp_path, HEADER + "a.pdf,01/2020/QH14,Luật\n", {"a": "not json"})


def manifest_without_law_id(tmp_path):
    return prepare(tmp_path, "file,title_vi\na.pdf,Luật\n", {"a": 1})


def missing_manifest(tmp_path):
    index_dir = tmp_path / "article_index"
    index_dir.mkdir()
    write_index(index_dir / "a.json", 1)
    return tmp_path / "absent.csv", index_dir


def empty_law_id(tmp_path):
    return prepare(tmp_path, HEADER + "a.pdf,,Luật\n", {"a": 1})


def empty_manifest(tmp_path):
    return prepare(tmp_path, HEADER, {})


@pytest.mark.parametrize(
    ("setup", "message"),
    [
        (duplicate_law_id, "duplicate law_id"),
        (missing_index_file, "has no article index file"),
        (extra_index_file, "without a manifest row"),
        (duplicate_file_stem, "duplicate file stem"),
        (exception_count_mismatch, "pinned exception expects 775"),
        (malformed_index, "needs an 'articles' list"),
        (invalid_json, "Expecting value"),
        (manifest_without_law_id, "missing column(s): law_id"),
        (missing_manifest, "cannot read manifest"),
        (empty_law_id, "empty law_id"),
        (empty_manifest, "has no rows"),
    ],
    ids=[
        "duplicate_law_id",
        "missing_index_file",
        "extra_index_file",
        "duplicate_file_stem",
        "exception_count_mismatch",
        "malformed_index",
        "invalid_json",
        "manifest_without_law_id",
        "missing_manifest",
        "empty_law_id",
        "empty_manifest",
    ],
)
def test_each_build_defect_exits_one_without_writing(tmp_path, capsys, setup, message) -> None:
    manifest, index_dir = setup(tmp_path)
    out = tmp_path / "should-not-exist.csv"

    code = main(
        ["--manifest", str(manifest), "--index-dir", str(index_dir), "--out", str(out)]
    )

    assert code == 1
    assert not out.exists()
    lines = capsys.readouterr().err.strip().splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("expectations: ")
    assert message in lines[0]
