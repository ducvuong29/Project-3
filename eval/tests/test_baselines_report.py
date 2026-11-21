"""Story 4.4b: the ``baselines`` subcommand (V5b vs B_thr / B_prompt) and the cut row."""

from __future__ import annotations

import json

import pytest
from metrics.__main__ import main
from metrics.compare import BASELINE_METRICS
from metrics_fixtures import fixture


@pytest.fixture
def fx():
    return fixture("answers-3x3.json")


def _stage(tmp_path, fx, arms):
    questions, runs_dir = tmp_path / "questions", tmp_path / "runs"
    questions.mkdir(), runs_dir.mkdir()
    (questions / "dev.json").write_text(json.dumps(fx["gold"], ensure_ascii=False), encoding="utf-8")
    for arm, run_id in arms.items():
        run = {**fx["run"], "rung": arm, "run_id": run_id}
        (runs_dir / f"{run_id}.json").write_text(
            json.dumps({"run": run, "results": fx["results"]}, ensure_ascii=False), encoding="utf-8")
    return ["--runs-dir", str(runs_dir), "--questions-dir", str(questions)], runs_dir


def test_both_baselines_write_the_five_baseline_metrics_for_each_pair(tmp_path, fx):
    base, runs_dir = _stage(tmp_path, fx, {"V5b": "r-v5b", "B_thr": "r-thr", "B_prompt": "r-prompt"})

    assert main([*base, "baselines", "--v5b", "r-v5b", "--b-thr", "r-thr", "--b-prompt", "r-prompt",
                 "--grades-dir", str(tmp_path / "nogrades"), "--date", "2026-11-19"]) == 0
    out = json.loads((runs_dir / "baselines-dev-2026-11-19.json").read_text(encoding="utf-8"))
    assert out["cheap_refusal_baselines"] == "ran"
    for arm in ("B_thr", "B_prompt"):
        pair = out["pairs"][arm]
        assert (pair["first"], pair["second"]) == ("V5b", arm)
        assert {r["metric"] for r in pair["rows"]} == set(BASELINE_METRICS)


def test_absent_baseline_runs_write_not_run_and_exit_0(tmp_path, fx):
    base, runs_dir = _stage(tmp_path, fx, {"V5b": "r-v5b"})

    assert main([*base, "baselines", "--v5b", "r-v5b", "--grades-dir", str(tmp_path / "nogrades"),
                 "--date", "2026-11-19"]) == 0
    out = json.loads((runs_dir / "baselines-dev-2026-11-19.json").read_text(encoding="utf-8"))
    assert out["cheap_refusal_baselines"] == "not_run"


def test_a_wrong_arm_for_the_flag_exits_1(tmp_path, fx):
    base, runs_dir = _stage(tmp_path, fx, {"V5b": "r-v5b", "V3": "r-v3"})

    assert main([*base, "baselines", "--v5b", "r-v5b", "--b-thr", "r-v3",
                 "--grades-dir", str(tmp_path / "nogrades")]) == 1
    assert not list(runs_dir.glob("baselines-*"))


def test_suffix_is_appended_to_the_file_name_and_default_is_unchanged(tmp_path, fx):
    base, runs_dir = _stage(tmp_path, fx, {"V5b": "r-v5b"})

    assert main([*base, "baselines", "--v5b", "r-v5b", "--grades-dir", str(tmp_path / "nogrades"),
                 "--date", "2026-11-19", "--suffix", "ground-v4"]) == 0
    assert (runs_dir / "baselines-dev-2026-11-19-ground-v4.json").exists()
    assert not (runs_dir / "baselines-dev-2026-11-19.json").exists()


def test_v6_arm_pairs_against_b_prompt_b_thr_and_v5b(tmp_path, fx):
    base, runs_dir = _stage(tmp_path, fx, {"V6": "r-v6", "B_thr": "r-thr", "B_prompt": "r-prompt", "V5b": "r-v5b"})

    assert main([*base, "baselines", "--v6", "r-v6", "--b-thr", "r-thr", "--b-prompt", "r-prompt",
                 "--v5b-run", "r-v5b", "--grades-dir", str(tmp_path / "nogrades"), "--date", "2026-11-21"]) == 0
    out = json.loads((runs_dir / "baselines-dev-2026-11-21.json").read_text(encoding="utf-8"))
    assert out["v6_run_id"] == "r-v6" and "v5b_run_id" not in out
    for arm in ("B_thr", "B_prompt", "V5b"):
        pair = out["pairs"][arm]
        assert (pair["first"], pair["second"]) == ("V6", arm)
        assert {r["metric"] for r in pair["rows"]} == set(BASELINE_METRICS)


def test_v5b_run_without_v6_exits_1(tmp_path, fx):
    base, runs_dir = _stage(tmp_path, fx, {"V5b": "r-v5b"})
    assert main([*base, "baselines", "--v5b", "r-v5b", "--v5b-run", "r-v5b",
                 "--grades-dir", str(tmp_path / "nogrades")]) == 1
    assert not list(runs_dir.glob("baselines-*"))


def test_baselines_needs_exactly_one_reference_flag(tmp_path, fx):
    base, _ = _stage(tmp_path, fx, {"V6": "r-v6", "V5b": "r-v5b"})
    assert main([*base, "baselines", "--grades-dir", str(tmp_path / "nogrades")]) == 1
    assert main([*base, "baselines", "--v6", "r-v6", "--v5b", "r-v5b",
                 "--grades-dir", str(tmp_path / "nogrades")]) == 1
