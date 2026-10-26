"""Guard the promoted corpus manifest and the frozen article-count expectations.

Stdlib-only so it runs under ``uv run --with pytest`` without the API environment.
"""

from __future__ import annotations

import csv
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "corpus" / "manifest.csv"
WORK_MANIFEST = ROOT / "work" / "corpus" / "manifest.csv"
EXPECTATIONS = ROOT / "corpus" / "expectations" / "article_counts.csv"

COLUMNS = [
    "file", "law_id", "title_vi", "doc_type", "role", "issued_date", "effective_date",
    "source_url", "downloaded_at", "pages", "has_text_layer", "n_table_pages", "notes",
    "url_kind", "scan_risk", "table_note", "amended_by", "est_pages", "domain",
    "effective_status", "expiry_date", "replaced_by",
]
DOMAINS = {
    "dan_su", "hon_nhan_gia_dinh", "hinh_su", "lao_dong", "an_ninh_mang", "ma_tuy",
    "vien_chuc", "cu_tru", "giao_duc", "dien_anh", "du_lich", "trong_tai", "khac",
}


def _norm(value: str) -> str:
    text = unicodedata.normalize("NFC", value)
    return "".join(text.split()).upper()


def read_manifest() -> tuple[list[str], list[list[str]]]:
    with open(MANIFEST, newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))
    return rows[0], rows[1:]


def read_expectations() -> list[dict[str, str]]:
    with open(EXPECTATIONS, newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def test_manifest_has_the_22_column_header_and_49_rows() -> None:
    header, rows = read_manifest()
    assert header == COLUMNS
    assert len(rows) == 49, f"manifest has {len(rows)} data rows, expected 49"
    assert all(len(row) == 22 for row in rows), "every manifest row must have 22 cells"


def test_manifest_law_ids_are_unique_after_normalization() -> None:
    _, rows = read_manifest()
    normalized = [_norm(row[COLUMNS.index("law_id")]) for row in rows]
    assert len(normalized) == len(set(normalized)), "normalized law_id values are not unique"


def test_manifest_domains_are_the_thirteen_known_values() -> None:
    _, rows = read_manifest()
    found = {row[COLUMNS.index("domain")] for row in rows}
    assert found == DOMAINS


def test_the_vbhn_pin_is_the_2017_penal_code_consolidation() -> None:
    _, rows = read_manifest()
    matches = [
        row for row in rows if _norm(row[COLUMNS.index("law_id")]) == "01/VBHN-VPQH"
    ]
    assert len(matches) == 1
    row = matches[0]
    assert "Bộ luật Hình sự" in row[COLUMNS.index("title_vi")]
    assert row[COLUMNS.index("issued_date")] == "2017-07-10"


def test_frozen_expectations_hold_the_two_exceptions_and_the_totals() -> None:
    rows = read_expectations()
    assert len(rows) == 49
    assert len({row["law_id"] for row in rows}) == 49
    assert sum(int(row["actual"]) for row in rows) == 4885
    assert sum(int(row["expected"]) for row in rows) == 4887
    exceptions = [
        (row["law_id"], int(row["actual"]), int(row["expected"]), row["exception_reason"])
        for row in rows
        if row["exception_reason"]
    ]
    assert exceptions == [
        ("33/2005/QH11", 775, 777, "source-PDF defect"),
        ("283/2026/NĐ-CP", 66, 66, "Điều 17 and Điều 67 missing"),
    ]


def test_promoted_manifest_is_a_verbatim_copy_of_the_work_manifest() -> None:
    assert MANIFEST.is_file(), "corpus/manifest.csv is missing"
    promoted = MANIFEST.read_bytes().replace(b"\r\n", b"\n")
    source = WORK_MANIFEST.read_bytes().replace(b"\r\n", b"\n")
    assert promoted == source, (
        "corpus/manifest.csv differs from work/corpus/manifest.csv; promote it verbatim"
    )
