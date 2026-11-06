"""The AD-4 truth table has no port or I/O dependencies."""
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from rag.status import compute

ROWS = json.loads((Path(__file__).parent / "fixtures/status-truth-table.json").read_text())
@pytest.mark.parametrize("row", ROWS, ids=lambda row: row["name"])
def test_truth_table(row):
    parts = [SimpleNamespace(part_id=p) for p in row["parts"]]
    claims = [SimpleNamespace(part_id=p, kind=k) for p, k in row["claims"]]
    gaps = [SimpleNamespace(part_id=p, kind=k) for p, k in row["gaps"]]
    assert compute(parts, claims, gaps).value == row["expected"]
