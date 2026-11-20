"""Story 4.4c: checker false-rejection proxy and verdict-flip list (offline)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import checker_rejections as cr  # noqa: E402

CITE = {"law_id": "45/2019/QH14", "article_id": "1"}
OTHER = {"law_id": "45/2019/QH14", "article_id": "9"}


def _claim(cid, kind, verdict, text, cite=CITE):
    return {"claim_id": cid, "part_id": "p1", "kind": kind, "verdict": verdict, "text": text, "citations": [cite]}


def _result(qid, claims, status="fully"):
    return {"answer_status": status, "degraded": False, "error_code": None, "parse_failures": {},
            "question_id": qid, "record": {"claims": claims, "gaps": [], "terminal": "final"},
            "request_id": f"r-{qid}", "stop_after": None}


def _gold():
    base = {"answer": "", "answer_type": "free_text", "question_date": "2025-06-01", "split": "dev"}
    return [{**base, "id": "a1", "cluster_id": "k1", "question_type": "everyday", "evidence": [CITE]},
            {**base, "id": "u1", "cluster_id": "k2", "question_type": "unanswerable", "evidence": []}]


def _run(run_id, results, rung="V5a", tier="dev"):
    run = {"corpus_version": "c", "question_set_sha256": "x", "run_id": run_id, "rung": rung,
           "scope": "civil_family", "sm2_override": True, "status": "completed", "tier": tier,
           "config_hash": f"h-{run_id}"}
    return {"run": run, "results": results}


def _stage(tmp_path, *runs):
    questions, runs_dir = tmp_path / "q", tmp_path / "runs"
    questions.mkdir(), runs_dir.mkdir()
    (questions / "dev.json").write_text(json.dumps(_gold()), encoding="utf-8")
    for r in runs:
        (runs_dir / f"{r['run']['run_id']}.json").write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    return ["--runs-dir", str(runs_dir), "--questions-dir", str(questions), "--date", "2026-11-20"], runs_dir


OLD = _run("old", [
    _result("a1", [_claim("c1", "answer", "unsupported", "Quy tắc."), _claim("c2", "exception", "grounded", "Trừ X."),
                   _claim("c3", "answer", "unsupported", "Khác.", OTHER)]),
    _result("u1", [_claim("c1", "answer", "unsupported", "Không liên quan.")], status="refused"),
])
NEW = _run("new", [
    _result("a1", [_claim("c1", "answer", "grounded", "Quy tắc."), _claim("c2", "exception", "grounded", "Trừ X."),
                   _claim("c3", "answer", "unsupported", "Khác.", OTHER)]),
    _result("u1", [_claim("c1", "answer", "unsupported", "Không liên quan.")], status="refused"),
])


def test_counts_proxy_and_flips(tmp_path, capsys):
    base, runs_dir = _stage(tmp_path, OLD, NEW)
    assert cr.main([*base, "old", "new"]) == 0
    out = json.loads((runs_dir / "checker-rejections-2026-11-20.json").read_text(encoding="utf-8"))
    old, new = out["runs"]
    # only the answerable item counts; the unanswerable item is out of scope
    assert old["claim_counts"] == {"answer.unsupported": 2, "exception.grounded": 1}
    assert old["probable_false_rejection_items"] == ["a1"]
    assert old["probable_false_rejections"] == {"a1": ["c1"]}  # c3 cites a non-gold article
    assert new["probable_false_rejection_claims"] == 0 and new["answer_claims_rejected"] == 1
    assert (out["claims_only_in_old"], out["claims_only_in_new"], out["claims_changed_text"]) == (0, 0, 0)
    assert out["flipped_claims"] == [{"question_id": "a1", "claim_id": "c1", "kind": "answer", "part_id": "p1",
                                      "old_verdict": "unsupported", "new_verdict": "grounded", "text": "Quy tắc."}]


def test_output_is_byte_reproducible(tmp_path):
    base, runs_dir = _stage(tmp_path, OLD)
    cr.main([*base, "old"])
    first = (runs_dir / "checker-rejections-2026-11-20.json").read_bytes()
    cr.main([*base, "old"])
    assert (runs_dir / "checker-rejections-2026-11-20.json").read_bytes() == first


@pytest.mark.parametrize("rung,tier", [("V5b", "dev"), ("V5a", "smoke")])
def test_wrong_run_exits_1_and_writes_nothing(tmp_path, capsys, rung, tier):
    base, runs_dir = _stage(tmp_path, _run("bad", OLD["results"], rung=rung, tier=tier))
    assert cr.main([*base, "bad"]) == 1
    assert "wrong_run" in capsys.readouterr().err
    assert list(runs_dir.glob("checker-rejections-*")) == []


def test_unmatched_claims_are_counted_not_flipped(tmp_path):
    old = _run("old", [_result("a1", [_claim("c1", "answer", "unsupported", "Quy tắc."),
                                      _claim("c2", "exception", "grounded", "Trừ X.")])])
    new = _run("new", [_result("a1", [_claim("c1", "answer", "grounded", "Quy tắc khác."),
                                      _claim("c4", "answer", "grounded", "Mới.")])])
    base, runs_dir = _stage(tmp_path, old, new)
    assert cr.main([*base, "old", "new"]) == 0
    out = json.loads((runs_dir / "checker-rejections-2026-11-20.json").read_text(encoding="utf-8"))
    assert (out["claims_only_in_old"], out["claims_only_in_new"], out["claims_changed_text"]) == (1, 1, 1)
    assert out["flipped_claims"] == []
