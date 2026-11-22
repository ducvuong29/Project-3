"""Story 4.5: agreement (kappa, false-pass/false-fail, sm1_claimable, human-checker on calibration)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest
from grading.agreement import _kappa, compute, kappa_ci, main, run
from grading.grades import KEY_COLUMNS as _UNUSED  # noqa: F401  (contract import check)
from grading.sample import KEY_COLUMNS
from metrics.load import MetricsError

SAMPLE = "V6_shadow-seed1"
GRADE = ("claim_id", "grader_id", "claim_label", "citation_label", "note")


def write(path: Path, header, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def build(root: Path, ai: list[str], human: list[str] | None = None, verdicts: list[str] | None = None) -> Path:
    """Claims ``q<n>:c1`` with AI labels, the first ``len(human)`` also human-graded."""
    ids = [f"q{n % 40}:c{n // 40 + 1}" for n in range(len(ai))]
    base = root / SAMPLE
    write(base / "key.csv", KEY_COLUMNS,
          [(SAMPLE, c, c.split(":")[0], "V6_shadow", (verdicts or [""] * len(ai))[n], "run-1", "c1", "fully")
           for n, c in enumerate(ids)])
    if ai:
        write(base / "grades" / "ai_judge__m.csv", GRADE, [(c, "ai_judge:m", ai[n], "correct", "") for n, c in enumerate(ids)])
    if human:
        write(base / "grades" / "human_v.csv", GRADE, [(c, "human:v", human[n], "correct", "") for n, c in enumerate(ids[:len(human)])])
    return root


# hand-computed: 3 both wrong, 5 both fine, 1 false-fail (ai wrong, human fine), 1 false-pass (ai fine, human wrong)
AI10 = ["unsupported"] * 3 + ["supported"] * 5 + ["unsupported", "supported"]
HU10 = ["contradicted"] * 3 + ["supported"] * 5 + ["supported", "unsupported"]


def test_binary_kappa_matches_the_hand_computed_value():
    # po = 0.8, pe = 0.4*0.4 + 0.6*0.6 = 0.52, kappa = 0.28 / 0.48
    pairs = [(str(a != "supported"), str(h != "supported"), f"q{n}") for n, (a, h) in enumerate(zip(AI10, HU10))]
    assert _kappa(__import__("collections").Counter((a, b) for a, b, _ in pairs)) == pytest.approx(0.28 / 0.48)
    ci = kappa_ci(pairs)
    assert ci["value"] == pytest.approx(0.28 / 0.48) and ci["n"] == 10
    assert ci["ci_low"] <= ci["value"] <= ci["ci_high"] and kappa_ci(pairs) == ci  # seeded


def test_report_counts_kappas_false_pass_and_false_fail(tmp_path):
    report, rows = compute(SAMPLE, build(tmp_path, AI10, HU10), today="2026-11-22")
    assert (report["ai_graded_claims"], report["human_graded_claims"], report["calibration_n"]) == (10, 10, 10)
    assert report["kappa_binary"] == pytest.approx(0.28 / 0.48) and report["kappa_binary_n"] == 10
    assert report["kappa_4class"] is not None and report["kappa_4class_n"] == 10
    assert report["percent_agreement_binary"] == pytest.approx(0.8)
    assert (report["false_pass"], report["false_pass_denominator"]) == (1, 4)  # human wrong: 3 + 1
    assert (report["false_fail"], report["false_fail_denominator"]) == (1, 6)
    assert report["judge_calibrated"] is False and report["sm1_claimable"] is False
    assert {r["direction"] for r in rows} >= {"false_pass", "false_fail", "other"}


def test_250_ai_claims_is_not_claimable_but_400_with_100_calibration_and_kappa_is(tmp_path):
    labels = (["supported"] * 4 + ["unsupported"]) * 100
    root = build(tmp_path / "a", labels[:250], labels[:100])
    low = compute(SAMPLE, root)[0]
    assert low["ai_graded_claims"] == 250 and low["judge_calibrated"] is True and low["sm1_claimable"] is False
    full = compute(SAMPLE, build(tmp_path / "b", labels[:400], labels[:100]))[0]
    assert full["sm1_claimable"] is True and full["calibration_n"] == 100
    few = compute(SAMPLE, build(tmp_path / "c", labels[:400], labels[:99]))[0]
    assert few["sm1_claimable"] is False


def test_kappa_below_the_threshold_blocks_sm1(tmp_path):
    ai = (["supported"] * 4 + ["unsupported"]) * 80
    human = ["unsupported"] * 50 + ["supported"] * 50
    report = compute(SAMPLE, build(tmp_path, ai, human))[0]
    assert report["calibration_n"] == 100 and report["judge_calibrated"] is False and report["sm1_claimable"] is False


def test_without_an_ai_judge_nothing_is_claimable_and_humans_are_not_substituted(tmp_path):
    root = tmp_path / "g"
    build(root, ["supported"] * 3)
    (root / SAMPLE / "grades" / "ai_judge__m.csv").unlink()
    write(root / SAMPLE / "grades" / "human_v.csv", GRADE, [(f"q{n}:c1", "human:v", "supported", "correct", "") for n in range(3)])
    report = compute(SAMPLE, root)[0]
    assert report["ai_judge"] == "not_available" and report["ai_graded_claims"] == 0
    assert report["human_graded_claims"] == 3 and report["sm1_claimable"] is False and report["calibration_n"] == 0


def test_human_checker_agreement_on_the_calibration_claims_and_absent_150_file(tmp_path):
    verdicts = ["unsupported", "unsupported", "grounded", "grounded", "grounded", "unsupported", ""]
    human = ["unsupported", "supported", "supported", "supported", "unsupported", "supported", "supported"]
    report = compute(SAMPLE, build(tmp_path, ["supported"] * 7, human, verdicts),
                     checker_human_file=tmp_path / "missing.csv")[0]
    assert report["checker_human"] == "not_available" and report["checker_human_source"] == "calibration_sample"
    assert (report["checker_calibration_claims"], report["checker_missing_verdict"]) == (6, 1)
    assert (report["checker_catch_caught"], report["checker_catch_denominator"]) == (1, 2)
    assert (report["checker_false_flag_count"], report["checker_false_flag_denominator"]) == (2, 4)
    assert report["checker_catch_rate"] == 0.5 and report["checker_false_flag_rate"] == 0.5
    assert report["checker_kappa_n"] == 6


def test_run_writes_the_json_before_the_disagreement_list(tmp_path):
    root, runs = build(tmp_path / "g", AI10, HU10), tmp_path / "runs"
    runs.mkdir()
    path, report = run(SAMPLE, root, runs, today="2026-11-22")
    assert path == runs / "agreement-2026-11-22.json"
    assert json.loads(path.read_text(encoding="utf-8"))["sm1_claimable"] is False
    assert path.stat().st_mtime_ns <= (root / SAMPLE / "disagreements.csv").stat().st_mtime_ns
    rows = list(csv.DictReader((root / SAMPLE / "disagreements.csv").open(encoding="utf-8")))
    # 3 unsupported-vs-contradicted + 1 false-pass + 1 false-fail
    assert len(rows) == 5 and {r["direction"] for r in rows} == {"false_pass", "false_fail", "other"}


def test_a_bad_grade_label_exits_1_naming_the_claim_id(tmp_path, capsys):
    root = build(tmp_path, ["supported", "supported"])
    path = root / SAMPLE / "grades" / "ai_judge__m.csv"
    path.write_text(path.read_text(encoding="utf-8").replace("supported", "maybe", 1), encoding="utf-8")
    with pytest.raises(MetricsError) as err:
        compute(SAMPLE, root)
    assert err.value.code == "bad_grade_label" and "claim_id=q0:c1" in str(err.value)


def test_an_existing_checker_human_file_is_refused_not_guessed(tmp_path):
    f = tmp_path / "w2.csv"
    f.write_text("x", encoding="utf-8")
    with pytest.raises(MetricsError) as err:
        compute(SAMPLE, build(tmp_path / "g", ["supported"]), checker_human_file=f)
    assert err.value.code == "checker_human_file_unsupported"


def test_the_cli_exits_1_for_an_unknown_sample(capsys):
    assert main(["run", "no-such-sample"]) == 1
    assert "error:" in capsys.readouterr().err
