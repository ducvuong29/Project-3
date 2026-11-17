"""Helpers for the Story 4.2a metrics tests: JSON fixtures under eval/fixtures/metrics."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from metrics.load import Gold, RunData, build_run_data, load_gold

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "metrics"


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def run_data(fx: dict, results: str = "results", run: str = "run") -> RunData:
    return build_run_data(fx[run], fx[results])


def gold_for(fx: dict, tmp_path: Path) -> Gold:
    """Write the fixture gold as a frozen-style ``dev.json`` and load it the way production does."""
    (tmp_path / "dev.json").write_text(json.dumps(fx["gold"], ensure_ascii=False), encoding="utf-8")
    return load_gold(tmp_path)


def row(rows: list[dict], metric: str, stratum: str = "all") -> dict:
    found = [r for r in rows if r["metric"] == metric and r["stratum"] == stratum]
    assert len(found) == 1, f"{metric}/{stratum}: {len(found)} rows"
    return found[0]


def judged_fixture(fx: dict) -> dict:
    """answers-3x3 where a1, a2 and p1 display Claims c1, c2, c3 (the ids of grades/sample-1).

    a2 and p1 become answered with an unrelated Claim, so the script leaves their key facts uncovered.
    """
    fx = copy.deepcopy(fx)
    for result in fx["results"]:
        qid = result["question_id"]
        if qid == "a1":
            result["record"]["claims"][0]["claim_id"] = "c1"
        elif qid in ("a2", "p1"):
            result["answer_status"] = "fully"
            result["record"]["claims"] = [{"claim_id": "c2" if qid == "a2" else "c3", "part_id": "p",
                                           "text": "Không liên quan.", "kind": "answer",
                                           "verdict": "grounded", "citations": []}]
    return fx
