"""Story 4.2a: the CLI end to end (offline) and the I/O matrix error rows."""

from __future__ import annotations

import copy
import json
import socket

import httpx
import pytest
from metrics.__main__ import main, render
from metrics_fixtures import FIXTURES, fixture

ROW_KEYS = {"metric", "arm", "tier", "stratum", "numerator", "denominator", "value",
            "ci_low", "ci_high", "descriptive"}


@pytest.fixture
def fx():
    return fixture("answers-3x3.json")


@pytest.fixture
def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("the metrics CLI must make no network request")

    monkeypatch.setattr(httpx.Client, "send", refuse)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)


def _stage(tmp_path, fx, *runs):
    """Write gold as a frozen-style dev.json and each (run, results) pair as a stored run artifact."""
    questions, runs_dir = tmp_path / "questions", tmp_path / "runs"
    questions.mkdir(), runs_dir.mkdir()
    (questions / "dev.json").write_text(json.dumps(fx["gold"], ensure_ascii=False), encoding="utf-8")
    for run, results in runs:
        (runs_dir / f"{run['run_id']}.json").write_text(
            json.dumps({"run": run, "results": results}, ensure_ascii=False), encoding="utf-8")
    return ["--runs-dir", str(runs_dir), "--questions-dir", str(questions)], runs_dir


def _written(runs_dir):
    return sorted(p.name for p in runs_dir.glob("*.metrics.json")) + sorted(
        p.name for p in runs_dir.glob("*.compare.json"))


def test_run_writes_metrics_json_equal_to_the_golden_file_with_zero_requests(tmp_path, fx, no_network):
    base, runs_dir = _stage(tmp_path, fx, (fx["run"], fx["results"]))
    assert main([*base, "run", "run-v3"]) == 0
    produced = (runs_dir / "run-v3.metrics.json").read_bytes()
    assert produced == (FIXTURES / "golden.metrics.json").read_bytes()
    assert b"\r" not in produced
    payload = json.loads(produced)
    assert set(payload) == {"rows", "lists"}
    assert all(set(r) == ROW_KEYS for r in payload["rows"])
    assert set(payload["lists"]) >= {"retrieval_only", "parse_failures", "errors", "choice_missing",
                                     "exception_fact_unmapped", "stage_missing"}


def test_mixed_run_keeps_retrieve_only_and_failed_items_out_of_answer_metrics(tmp_path, fx):
    base, runs_dir = _stage(tmp_path, fx, (fx["run"], fx["results"]))
    main([*base, "run", "run-v3"])
    payload = json.loads((runs_dir / "run-v3.metrics.json").read_text(encoding="utf-8"))
    lists = payload["lists"]
    assert lists["retrieval_only"] == ["ro"]
    assert lists["parse_failures"] == {"ground": ["pf"]} and lists["errors"] == {"internal": ["e1"]}
    assert sum(r["numerator"] for r in payload["rows"] if r["metric"] == "matrix") == 8


def test_running_it_twice_is_byte_identical(tmp_path, fx):
    base, runs_dir = _stage(tmp_path, fx, (fx["run"], fx["results"]))
    main([*base, "run", "run-v3"])
    first = (runs_dir / "run-v3.metrics.json").read_bytes()
    main([*base, "run", "run-v3"])
    assert (runs_dir / "run-v3.metrics.json").read_bytes() == first


@pytest.mark.parametrize("status", ["running", "failed"])
def test_a_run_that_is_not_completed_exits_1_and_writes_nothing(tmp_path, fx, capsys, status):
    base, runs_dir = _stage(tmp_path, fx, ({**fx["run"], "status": status}, fx["results"]))
    assert main([*base, "run", "run-v3"]) == 1
    assert "run_not_completed" in capsys.readouterr().err
    assert _written(runs_dir) == []


def test_a_bad_citation_date_exits_1_naming_the_question_and_writes_nothing(tmp_path, capsys):
    fx = fixture("citations.json")
    fx["results"][0]["record"]["claims"][0]["citations"][0].update(
        effective_date="2021-01-01", expiry_date="2020-01-01")
    base, runs_dir = _stage(tmp_path, fx, (fx["run"], fx["results"]))
    assert main([*base, "run", "run-v3"]) == 1
    assert "c1" in capsys.readouterr().err
    assert _written(runs_dir) == []


def test_v5a_run_adds_sm12_for_both_arms_on_the_same_items(tmp_path, fx):
    v5b = {**fx["run"], "rung": "V5b", "run_id": "run-v5b"}
    base, runs_dir = _stage(tmp_path, fx, (v5b, fx["results"]), (fx["run_v5a"], fx["results_v5a"]))
    assert main([*base, "run", "run-v5b", "--v5a-run", "run-v5a"]) == 0
    payload = json.loads((runs_dir / "run-v5b.metrics.json").read_text(encoding="utf-8"))
    side = {r["arm"]: [r["numerator"], r["denominator"]]
            for r in payload["rows"] if r["metric"] == "SM-12" and r["stratum"] == "all|intersection"}
    assert side == {"V5b": fx["expected"]["sm12_side_by_side"]["V3"],
                    "V5a": fx["expected"]["sm12_side_by_side"]["V5a"]}


def test_v5a_run_that_is_not_paired_with_the_main_run_exits_1(tmp_path, fx, capsys):
    other = {**fx["run_v5a"], "scope": "all"}
    v5b = {**fx["run"], "rung": "V5b", "run_id": "run-v5b"}
    base, runs_dir = _stage(tmp_path, fx, (v5b, fx["results"]), (other, fx["results_v5a"]))
    assert main([*base, "run", "run-v5b", "--v5a-run", "run-v5a"]) == 1
    assert "scope differs" in capsys.readouterr().err
    assert _written(runs_dir) == []


def test_compare_writes_the_normalized_file_whatever_the_argument_order(tmp_path, fx):
    v0 = {**fx["run"], "rung": "V0", "run_id": "run-v0"}
    v3 = {**fx["run_v5a"], "rung": "V3", "run_id": "run-v3b"}
    base, runs_dir = _stage(tmp_path, fx, (v0, fx["results"]), (v3, fx["results_v5a"]))
    assert main([*base, "compare", "run-v3b", "run-v0"]) == 0
    assert _written(runs_dir) == ["run-v0__run-v3b.compare.json"]
    payload = json.loads((runs_dir / "run-v0__run-v3b.compare.json").read_text(encoding="utf-8"))
    assert (payload["first"], payload["second"], payload["preregistered"]) == ("V0", "V3", True)


def test_compare_of_an_unlisted_pair_on_test_exits_1_and_writes_nothing(tmp_path, fx, capsys):
    fx = copy.deepcopy(fx)
    v3 = {**fx["run"], "tier": "test"}
    v5b = {**fx["run_v5a"], "rung": "V5b", "run_id": "run-v5b", "tier": "test"}
    base, runs_dir = _stage(tmp_path, fx, (v3, fx["results"]), (v5b, fx["results_v5a"]))
    assert main([*base, "compare", "run-v3", "run-v5b"]) == 1
    assert "pair_not_preregistered" in capsys.readouterr().err
    assert _written(runs_dir) == []


def test_compare_of_an_unlisted_pair_on_dev_runs_with_the_untagged_flag(tmp_path, fx):
    v5b = {**fx["run_v5a"], "rung": "V5b", "run_id": "run-v5b"}
    base, runs_dir = _stage(tmp_path, fx, (fx["run"], fx["results"]), (v5b, fx["results_v5a"]))
    assert main([*base, "compare", "run-v3", "run-v5b"]) == 0
    payload = json.loads((runs_dir / "run-v3__run-v5b.compare.json").read_text(encoding="utf-8"))
    assert payload["preregistered"] is False
    assert all("preregistered=false" in r["stratum"] for r in payload["rows"])


@pytest.mark.parametrize(("field", "value"), [
    ("corpus_version", "corpus-v2"), ("question_set_sha256", "zzz"), ("scope", "all"), ("sm2_override", True)])
def test_compare_of_runs_that_are_not_paired_exits_1_and_writes_nothing(tmp_path, fx, capsys, field, value):
    other = {**fx["run_v5a"], field: value}
    base, runs_dir = _stage(tmp_path, fx, (fx["run"], fx["results"]), (other, fx["results_v5a"]))
    assert main([*base, "compare", "run-v3", "run-v5a"]) == 1
    assert "runs_not_paired" in capsys.readouterr().err
    assert _written(runs_dir) == []


def test_render_is_sorted_lf_and_ends_with_a_newline():
    out = render({"b": 1, "a": "đ"}).decode("utf-8")
    assert out == '{\n  "a": "đ",\n  "b": 1\n}\n'


@pytest.mark.parametrize(("main_rung", "v5a_rung"), [("V3", "V5a"), ("V5b", "V3")])
def test_v5a_run_needs_a_v5b_main_run_and_a_v5a_run(tmp_path, fx, capsys, main_rung, v5a_rung):
    main_run = {**fx["run"], "rung": main_rung}
    other = {**fx["run_v5a"], "rung": v5a_rung}
    base, runs_dir = _stage(tmp_path, fx, (main_run, fx["results"]), (other, fx["results_v5a"]))
    assert main([*base, "run", "run-v3", "--v5a-run", "run-v5a"]) == 1
    assert "runs_not_paired" in capsys.readouterr().err
    assert _written(runs_dir) == []
