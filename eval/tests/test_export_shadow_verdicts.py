"""Story 4.6b: shadow-verdict export format (fake store; the byte check against Dev ran on the local stack)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from uuid import UUID

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import export_shadow_verdicts as ex  # noqa: E402
from grading.sample import load_verdicts  # noqa: E402

REQ = UUID("0b559554-c8c6-4c5f-8885-cc491dad4493")
VERDICTS = [{"verdict": "grounded", "claim_id": "c1", "support_ids": ["s1"]}]


class FakeStore:
    def __init__(self, rung="V6_shadow", rows=True):
        self.rung = rung
        self.rows = ([{"question_id": "q1", "request_id": REQ, "shadow_verdicts": None},
                      {"question_id": "q2", "request_id": REQ, "shadow_verdicts": VERDICTS}] if rows else [])

    def get_run(self, run_id):
        return {"rung": self.rung} if run_id == "r1" else None

    def shadow_verdicts(self, run_id):
        return self.rows


def test_export_writes_the_documented_format_and_sample_can_read_it(tmp_path):
    path = ex.export(FakeStore(), "r1", "local test", runs_dir=tmp_path)
    raw = path.read_bytes()
    assert path.name == "r1.shadow-verdicts.json" and not raw.endswith(b"\n") and b"\r" not in raw
    data = json.loads(raw)
    assert list(data) == ["run_id", "source", "items"] and data["source"] == "local test"
    assert list(data["items"][0]) == ["question_id", "request_id", "shadow_verdicts"]
    assert raw.startswith(b'{\n "run_id"')
    assert load_verdicts(path) == {("q2", "c1"): "grounded"}


@pytest.mark.parametrize("store, message",
                         [(FakeStore("V6"), "not_a_shadow_run"), (FakeStore(rows=False), "run_has_no_results")])
def test_export_refuses_other_runs_and_empty_runs(tmp_path, store, message):
    with pytest.raises(SystemExit, match=message):
        ex.export(store, "r1", "s", runs_dir=tmp_path)
    assert not list(tmp_path.iterdir())


def test_export_refuses_an_unknown_run(tmp_path):
    with pytest.raises(SystemExit, match="run_not_found"):
        ex.export(FakeStore(), "nope", "s", runs_dir=tmp_path)
