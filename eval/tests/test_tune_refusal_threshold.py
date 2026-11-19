"""Story 4.4b: B_thr threshold sweep (refusal F1 over the gate score), Dev only."""

from __future__ import annotations

import json

import pytest
import tune_refusal_threshold as tune

# (id, question_type, score); positive class = unanswerable. 12 distinct scores.
ITEMS = [
    ("u1", "unanswerable", 0.05), ("u2", "unanswerable", 0.10), ("u3", "unanswerable", 0.20),
    ("u4", "unanswerable", 0.45), ("a1", "factual", 0.15), ("a2", "factual", 0.30),
    ("a3", "factual", 0.50), ("a4", "factual", 0.60), ("a5", "factual", 0.70),
    ("a6", "factual", 0.80), ("a7", "factual", 0.90), ("a8", "factual", 0.95),
]


def _stage(tmp_path, items=ITEMS, *, extra_results=(), splits=None, status="completed",
           run_extra=None, stop_after="rerank"):
    questions, runs = tmp_path / "questions", tmp_path / "runs"
    questions.mkdir(), runs.mkdir()
    dev = [{"id": i, "question_type": kind} for i, kind, _ in items] + [
        {"id": "p1", "question_type": "partial"}, {"id": "d1", "question_type": "factual"},
        {"id": "m1", "question_type": "factual"}]
    (questions / "dev.json").write_text(json.dumps(dev), encoding="utf-8")
    manifest = {i: {"split": "dev"} for i, _, _ in items} | {k: {"split": "dev"} for k in ("p1", "d1", "m1")}
    manifest.update(splits or {})
    (questions / "split_manifest.json").write_text(json.dumps({"items": manifest}), encoding="utf-8")
    results = [{"question_id": i, "stop_after": stop_after, "degraded": False, "record": {"rerank_top_score": s}} for i, _, s in items]
    results += [{"question_id": "p1", "stop_after": stop_after, "degraded": False, "record": {"rerank_top_score": 0.5}},
                {"question_id": "d1", "stop_after": stop_after, "degraded": True, "record": {"rerank_top_score": None}},
                {"question_id": "m1", "stop_after": stop_after, "degraded": False, "record": {}}]
    results += list(extra_results)
    artifact = {"run": {"run_id": "run-1", "rung": "V3", "tier": "dev", "corpus_version": "c1",
                        "status": status, **(run_extra or {})},
                "results": results}
    (runs / "run-1.json").write_text(json.dumps(artifact), encoding="utf-8")
    argv = ["--run", "run-1", "--runs-dir", str(runs), "--questions-dir", str(questions),
            "--date", "2026-11-19"]
    return argv, runs


def test_happy_path_writes_candidates_chosen_threshold_hash_and_source(tmp_path):
    argv, runs = _stage(tmp_path)

    assert tune.main(argv) == 0
    out = json.loads((runs / "threshold-tune-2026-11-19.json").read_text(encoding="utf-8"))
    assert len(out["candidates"]) == 12
    assert out["source_run_id"] == "run-1" and len(out["split_manifest_sha256"]) == 64
    assert out["excluded"] == {"degraded": 1, "missing_score": 1, "partial": 1}
    assert (out["n_positive"], out["n_negative"]) == (4, 8)
    # threshold .5 refuses scores < .5: tp 4, fp 2 (a1, a2), fn 0 -> F1 = 8/10
    row = next(r for r in out["candidates"] if r["threshold"] == 0.5)
    assert (row["tp"], row["fp"], row["fn"]) == (4, 2, 0) and row["f1"] == pytest.approx(0.8)
    assert out["chosen_threshold"] == 0.5


def test_candidate_rows_use_refuse_iff_score_below_threshold():
    rows = tune.sweep([(0.2, True), (0.4, False)])

    assert rows == [{"threshold": 0.2, "f1": 0.0, "tp": 0, "fp": 0, "fn": 1},
                    {"threshold": 0.4, "f1": 1.0, "tp": 1, "fp": 0, "fn": 0}]


def test_f1_tie_picks_the_lower_threshold():
    rows = [{"threshold": 0.3, "f1": 0.5}, {"threshold": 0.1, "f1": 0.5}, {"threshold": 0.2, "f1": 0.4}]

    assert tune.choose(rows) == 0.1


def test_two_runs_on_the_same_input_are_byte_identical(tmp_path):
    argv, runs = _stage(tmp_path)
    tune.main(argv)
    first = (runs / "threshold-tune-2026-11-19.json").read_bytes()
    tune.main(argv)

    assert (runs / "threshold-tune-2026-11-19.json").read_bytes() == first


def test_a_test_id_exits_1_with_test_items_forbidden_and_writes_nothing(tmp_path, capsys):
    extra = [{"question_id": "t1", "degraded": False, "record": {"rerank_top_score": 0.5}}]
    argv, runs = _stage(tmp_path, extra_results=extra, splits={"t1": {"split": "test"}})

    assert tune.main(argv) == 1
    assert "test_items_forbidden" in capsys.readouterr().err
    assert list(runs.glob("threshold-tune-*")) == []


def test_a_run_that_is_not_completed_is_refused(tmp_path, capsys):
    argv, runs = _stage(tmp_path, status="failed")

    assert tune.main(argv) == 1
    assert "run_not_completed" in capsys.readouterr().err and list(runs.glob("threshold-tune-*")) == []


@pytest.mark.parametrize("kwargs", [{"run_extra": {"tier": "smoke"}}, {"run_extra": {"rung": "V5b"}},
                                    {"stop_after": "retrieve"}])
def test_a_run_that_is_not_a_dev_v3_rerank_sweep_is_wrong_run(tmp_path, capsys, kwargs):
    argv, runs = _stage(tmp_path, **kwargs)

    assert tune.main(argv) == 1
    assert "wrong_run" in capsys.readouterr().err and list(runs.glob("threshold-tune-*")) == []


def test_a_result_missing_keys_exits_1_without_a_traceback(tmp_path, capsys):
    argv, runs = _stage(tmp_path, extra_results=[{"stop_after": "rerank"}])  # no question_id

    assert tune.main(argv) == 1
    assert "KeyError" in capsys.readouterr().err and list(runs.glob("threshold-tune-*")) == []


def test_a_null_record_is_a_missing_score_not_a_crash(tmp_path):
    argv, runs = _stage(tmp_path, extra_results=[{"question_id": "a1", "stop_after": "rerank", "record": None}])
    artifact = json.loads((runs / "run-1.json").read_text(encoding="utf-8"))
    artifact["results"] = [r for r in artifact["results"] if r["question_id"] != "m1" or r.get("record") is None]
    artifact["results"][0]["record"] = None  # u1
    (runs / "run-1.json").write_text(json.dumps(artifact), encoding="utf-8")

    assert tune.main(argv) == 0
    out = json.loads((runs / "threshold-tune-2026-11-19.json").read_text(encoding="utf-8"))
    assert out["excluded"]["missing_score"] >= 1
