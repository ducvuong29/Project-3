"""Story 4.2b: the Markdown evidence report, the RAGAS guard and the B1 case study."""

from __future__ import annotations

import csv
import json
import socket

import httpx
import pytest
import yaml
from metrics.__main__ import main
from metrics.load import REPO
from metrics_fixtures import FIXTURES, fixture, judged_fixture

GOLDEN = FIXTURES / "report.golden.md"
GRADED_GOLDEN = FIXTURES / "report.graded.golden.md"
B1_DIR = FIXTURES / "b1"
B1_HEADER = ("question_id", "asked_on", "assistant", "answer_summary", "screenshot", "note")


@pytest.fixture
def fx():
    return fixture("answers-3x3.json")


@pytest.fixture
def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("the report must make no network request")

    monkeypatch.setattr(httpx.Client, "send", refuse)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)


def stage(tmp_path, fx):
    """V3 and V5a runs, their metrics.json and the (V3, V5a) compare.json, ready for ``report``."""
    questions, runs = tmp_path / "questions", tmp_path / "runs"
    questions.mkdir(), runs.mkdir()
    (questions / "dev.json").write_text(json.dumps(fx["gold"], ensure_ascii=False), encoding="utf-8")
    for run, results in ((fx["run"], fx["results"]), (fx["run_v5a"], fx["results_v5a"])):
        (runs / f"{run['run_id']}.json").write_text(json.dumps({"run": run, "results": results}), encoding="utf-8")
    base = ["--runs-dir", str(runs), "--questions-dir", str(questions)]
    for command in (["run", "run-v3"], ["run", "run-v5a"], ["compare", "run-v3", "run-v5a"]):
        assert main([*base, *command]) == 0
    return base, runs


def report_args(runs):
    return ["report", "--metrics", str(runs / "run-v3.metrics.json"), str(runs / "run-v5a.metrics.json"),
            "--compare", str(runs / "run-v3__run-v5a.compare.json")]


def test_report_equals_the_golden_file_byte_for_byte_with_zero_requests(tmp_path, fx, no_network):
    base, runs = stage(tmp_path, fx)
    out = tmp_path / "report.md"
    assert main([*base, *report_args(runs), "--out", str(out)]) == 0
    produced = out.read_bytes()
    assert produced == GOLDEN.read_bytes() and b"\r" not in produced
    text = produced.decode("utf-8")
    assert "ragas: moved_to_thesis_phase" in text and "b1: not_available" in text
    assert "sm1: not_graded" in text and "keyfact_judge: not_available" in text


def test_report_is_reproducible(tmp_path, fx):
    base, runs = stage(tmp_path, fx)
    for name in ("a.md", "b.md"):
        assert main([*base, *report_args(runs), "--out", str(tmp_path / name)]) == 0
    assert (tmp_path / "a.md").read_bytes() == (tmp_path / "b.md").read_bytes()


def test_the_default_output_is_report_with_the_date_in_the_runs_dir(tmp_path, fx):
    base, runs = stage(tmp_path, fx)
    assert main([*base, *report_args(runs)]) == 0
    assert len(list(runs.glob("report-????-??-??.md"))) == 1


def test_provenance_lists_both_runs(tmp_path, fx):
    base, runs = stage(tmp_path, fx)
    main([*base, *report_args(runs), "--out", str(tmp_path / "r.md")])
    text = (tmp_path / "r.md").read_text(encoding="utf-8")
    assert "| run-v3 | V3 | dev | corpus-v1 |" in text and "| run-v5a | V5a | dev | corpus-v1 |" in text


# --- RAGAS guard ------------------------------------------------------------------------------

def _checker() -> str:
    return yaml.safe_load((REPO / "api" / "config" / "models.yaml").read_text(encoding="utf-8"))["checker"]["model"]


def test_ragas_with_the_checker_model_exits_1_and_writes_nothing(tmp_path, fx, capsys):
    base, runs = stage(tmp_path, fx)
    out = tmp_path / "r.md"
    code = main([*base, *report_args(runs), "--milestone", "--ragas-model", _checker(), "--out", str(out)])
    assert code == 1 and "ragas_model_is_checker" in capsys.readouterr().err and not out.exists()


def test_ragas_with_another_model_passes_the_guard_and_is_still_moved_to_the_thesis_phase(tmp_path, fx):
    base, runs = stage(tmp_path, fx)
    out = tmp_path / "r.md"
    assert main([*base, *report_args(runs), "--milestone", "--ragas-model", "some/other-model",
                 "--out", str(out)]) == 0
    assert "ragas: moved_to_thesis_phase" in out.read_text(encoding="utf-8")


def test_without_milestone_the_ragas_model_is_not_checked(tmp_path, fx):
    base, runs = stage(tmp_path, fx)
    assert main([*base, *report_args(runs), "--ragas-model", _checker(), "--out", str(tmp_path / "r.md")]) == 0


# --- B1 ---------------------------------------------------------------------------------------

def _b1(tmp_path, count, screenshots=True):
    folder = tmp_path / "b1"
    folder.mkdir()
    rows = []
    for n in range(count):
        shot = f"shots/{n:02d}.png"
        if screenshots:
            (folder / "shots").mkdir(exist_ok=True)
            (folder / shot).write_bytes(b"png")
        rows.append((f"b1-q{n:02d}", f"2026-11-{n % 28 + 1:02d}", "ChatGPT", f"Tom tat cau tra loi {n}", shot, ""))
    path = folder / "case-study.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(B1_HEADER)
        writer.writerows(rows)
    return path


def test_a_25_row_b1_file_gives_a_descriptive_section_and_no_compare_row(tmp_path, fx):
    base, runs = stage(tmp_path, fx)
    out = tmp_path / "r.md"
    assert main([*base, *report_args(runs), "--b1", str(_b1(tmp_path, 25)), "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "## B1 manual case study" in text and "b1: not_available" not in text
    assert "b1-q00" in text and "2026-11-01" in text and "b1-q24" in text
    compare = json.loads((runs / "run-v3__run-v5a.compare.json").read_text(encoding="utf-8"))
    assert not [r for r in compare["rows"] if "B1" in json.dumps(r)]
    assert "B1" not in text.split("## Paired comparisons")[1].split("## Grading")[0]


@pytest.mark.parametrize("count", [17, 31])
def test_a_b1_file_outside_20_to_30_rows_exits_1_and_writes_nothing(tmp_path, fx, capsys, count):
    base, runs = stage(tmp_path, fx)
    out = tmp_path / "r.md"
    assert main([*base, *report_args(runs), "--b1", str(_b1(tmp_path, count)), "--out", str(out)]) == 1
    assert "b1_count_out_of_range" in capsys.readouterr().err and not out.exists()


def test_a_missing_screenshot_exits_1(tmp_path, fx, capsys):
    base, runs = stage(tmp_path, fx)
    out = tmp_path / "r.md"
    assert main([*base, *report_args(runs), "--b1", str(_b1(tmp_path, 22, screenshots=False)),
                 "--out", str(out)]) == 1
    assert "b1_screenshot_missing" in capsys.readouterr().err and not out.exists()


def test_an_absent_b1_file_is_not_available(tmp_path, fx):
    base, runs = stage(tmp_path, fx)
    out = tmp_path / "r.md"
    assert main([*base, *report_args(runs), "--b1", str(tmp_path / "none.csv"), "--out", str(out)]) == 0
    assert "b1: not_available" in out.read_text(encoding="utf-8")


# --- grading section --------------------------------------------------------------------------

def test_the_grading_section_prints_ai_and_human_counts_apart(tmp_path, fx):
    base, runs = stage(tmp_path, fx)
    grades = tmp_path / "grades"
    (grades / "s1" / "grades").mkdir(parents=True)
    (grades / "s1" / "key.csv").write_text(
        "sample_id,claim_id,question_id,rung,runtime_verdict\ns1,a1:c0,a1,V3,grounded\n", encoding="utf-8")
    (grades / "s1" / "grades" / "ai_judge_m.csv").write_text(
        "claim_id,grader_id,claim_label,citation_label,note\na1:c0,ai_judge:m,unsupported,incorrect,\n", encoding="utf-8")
    (grades / "s1" / "grades" / "human_v.csv").write_text(
        "claim_id,grader_id,claim_label,citation_label,note\na1:c0,human:v,supported,correct,\n", encoding="utf-8")
    (runs / "agreement-2026-11-17.json").write_text(json.dumps({"sm1_claimable": False, "kappa": 0.7}),
                                                    encoding="utf-8")
    assert main([*base, "run", "run-v3", "--grades-dir", str(grades)]) == 0
    out = tmp_path / "r.md"
    assert main([*base, *report_args(runs), "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "AI-judged, human-calibrated on 1 Claims" in text
    assert "ai_graded_claims=1" in text and "human_graded_claims=1" in text
    assert "sm1_claimable=false" in text and "kappa=0.7" in text
    assert "sm1: not_graded" not in text


def stage_graded(tmp_path):
    """A V3 run graded by grades/sample-1 (SM-1, key-fact judge) and a V5b run with gold parts (SM-10/11)."""
    judged, parts = judged_fixture(fixture("answers-3x3.json")), fixture("parts.json")
    questions, runs = tmp_path / "questions", tmp_path / "runs"
    questions.mkdir(), runs.mkdir()
    (questions / "dev.json").write_text(json.dumps(judged["gold"] + parts["gold"], ensure_ascii=False), encoding="utf-8")
    for run, results in ((judged["run"], judged["results"]), (parts["run"], parts["results"])):
        (runs / f"{run['run_id']}.json").write_text(json.dumps({"run": run, "results": results}), encoding="utf-8")
    (runs / "agreement-2026-11-17.json").write_text(
        json.dumps({"sm1_claimable": False, "judge_calibrated": True, "kappa": 0.7}), encoding="utf-8")
    base = ["--runs-dir", str(runs), "--questions-dir", str(questions)]
    for run_id in ("run-v3", "run-parts"):
        assert main([*base, "run", run_id, "--grades-dir", str(FIXTURES / "grades")]) == 0
    return base, runs


def test_graded_report_equals_its_golden_file_byte_for_byte(tmp_path):
    base, runs = stage_graded(tmp_path)
    out = tmp_path / "report.md"
    args = ["report", "--metrics", str(runs / "run-v3.metrics.json"), str(runs / "run-parts.metrics.json")]
    assert main([*base, *args, "--out", str(out)]) == 0
    produced = out.read_bytes()
    assert produced == GRADED_GOLDEN.read_bytes() and b"\x0d" not in produced
    text = produced.decode("utf-8")
    for needle in ("SM-1 |", "claimed=false", "SM-10_split", "SM-10_attribution", "SM-11_part", "unmapped",
                   "| SM-12 | V3 | all\\|judge |", "keyfact_disagreements", "judge_calibrated=true"):
        assert needle in text, needle
    assert "keyfact_judge: not_available" not in text and "sm1: not_graded" not in text


def test_the_report_creates_the_parent_folder_of_out(tmp_path, fx):
    base, runs = stage(tmp_path, fx)
    out = tmp_path / "runs" / "test-2026-11-17" / "report.md"
    assert main([*base, *report_args(runs), "--out", str(out)]) == 0 and out.is_file()
