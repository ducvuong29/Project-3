"""Story 4.2b: grade reader, SM-1, paired SM-1 and the key-fact judge."""

from __future__ import annotations

import copy
import csv
import json
from pathlib import Path

import pytest
from grading.grades import load_grades
from metrics.__main__ import build_metrics, main
from metrics.compare import compare_runs
from metrics.graded import keyfact_rows, paired_sm1, sm1_rows
from metrics.load import MetricsError, build_run_data
from metrics.stats import wilson
from metrics_fixtures import FIXTURES, fixture, gold_for, judged_fixture, row, run_data

SAMPLE = FIXTURES / "grades"
KEY = ("sample_id", "claim_id", "question_id", "rung", "runtime_verdict")
GRADE = ("claim_id", "grader_id", "claim_label", "citation_label", "note")


@pytest.fixture
def fx():
    return fixture("answers-3x3.json")


def _write(path: Path, header, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


QIDS = ["a1", "a2", "t1", "t2", "u2"]  # answered items of the answers-3x3 fixture


def make_sample(root: Path, claims: int, bad: int, human: int = 0, rung: str = "V3", sample: str = "s1",
                human_label: str = "supported", qids=QIDS) -> Path:
    """``claims`` AI-graded Claims spread over ``qids``, the first ``bad`` unsupported; ``human`` calibration rows."""
    base = root / sample
    ids = [f"{qids[n % len(qids)]}:{sample}-{rung}-c{n}" for n in range(claims)]
    _write(base / "key.csv", KEY, [(sample, c, qids[n % len(qids)], rung, "grounded") for n, c in enumerate(ids)])
    _write(base / "grades" / "ai_judge_m.csv", GRADE,
           [(c, "ai_judge:m", "unsupported" if n < bad else "supported", "correct", "") for n, c in enumerate(ids)])
    if human:
        _write(base / "grades" / "human_v.csv", GRADE, [(c, "human:v", human_label, "correct", "") for c in ids[:human]])
    return root


def attach(fx, root: Path, rung: str = "V3", run_id: str = "run-x", samples=None):
    """A run of ``rung`` whose records display every Claim that the key files of ``samples`` list for it."""
    results = copy.deepcopy(fx["results"])
    by_q = {r["question_id"]: r for r in results}
    for key in sorted(Path(root).glob("*/key.csv")):
        if samples and key.parent.name not in samples:
            continue
        for row_ in csv.DictReader(key.open(encoding="utf-8")):
            if row_["rung"] == rung and row_["question_id"] in by_q:
                by_q[row_["question_id"]]["record"]["claims"].append(
                    {"claim_id": row_["claim_id"].split(":", 1)[1], "part_id": "p", "text": "x", "kind": "answer",
                     "verdict": "grounded", "citations": []})
    return build_run_data({**fx["run"], "rung": rung, "run_id": run_id}, results)


def _sm1(fx, root, agreement, rung="V3"):
    return sm1_rows(attach(fx, root, rung), load_grades(root), agreement)


def test_400_claims_with_11_unsupported_is_claimed_with_upper_bound_4_9(fx, tmp_path):
    root = make_sample(tmp_path / "g", 400, 11, human=100)
    rows, lists = _sm1(fx, root, {"sm1_claimable": True})
    r = row(rows, "SM-1", "all|ai_graded_claims=400|human_calibrated=100")
    assert (r["numerator"], r["denominator"]) == (11, 400)
    assert round(r["ci_high"] * 100, 1) == 4.9 and (r["ci_low"], r["ci_high"]) == wilson(11, 400)
    assert lists["sm1"]["claimed"] is True and lists["sm1"]["ai_graded_claims"] == 400
    assert lists["sm1"]["human_graded_claims"] == 100


def test_250_claims_is_not_claimed_and_keeps_the_ci(fx, tmp_path):
    root = make_sample(tmp_path / "g", 250, 5, human=100)
    rows, lists = _sm1(fx, root, {"sm1_claimable": False})
    assert row(rows, "SM-1", "all|ai_graded_claims=250|human_calibrated=100")["ci_high"] is not None
    assert lists["sm1"]["claimed"] is False


def test_a_claimable_sample_above_the_5_percent_bound_is_not_claimed(fx, tmp_path):
    root = make_sample(tmp_path / "g", 400, 20, human=100)
    assert _sm1(fx, root, {"sm1_claimable": True})[1]["sm1"]["claimed"] is False


def test_without_an_agreement_report_nothing_is_claimed(fx, tmp_path):
    root = make_sample(tmp_path / "g", 400, 0, human=100)
    assert _sm1(fx, root, None)[1]["sm1"]["claimed"] is False


def test_human_labels_never_replace_ai_labels(fx, tmp_path):
    root = make_sample(tmp_path / "g", 10, 4, human=10, human_label="supported")  # humans disagree on all 4 bad
    rows, _ = _sm1(fx, root, {"sm1_claimable": True})
    r = row(rows, "SM-1", "all|ai_graded_claims=10|human_calibrated=10")
    assert (r["numerator"], r["denominator"]) == (4, 10)


def test_an_arm_without_ai_grades_has_no_sm1_row(fx, tmp_path):
    root = make_sample(tmp_path / "g", 4, 1, rung="V5b")  # the fx run is V3
    assert _sm1(fx, root, {"sm1_claimable": True}) == ([], {})


def test_no_grading_files_give_no_sm1_rows_and_the_run_metrics_are_unchanged(fx, tmp_path):
    assert sm1_rows(run_data(fx), load_grades(tmp_path / "missing"), None) == ([], {})
    gold = gold_for(fx, tmp_path)
    assert build_metrics(run_data(fx), gold) == build_metrics(run_data(fx), gold, grades=None, agreement=None)


def test_parse_failure_items_are_excluded_and_listed(fx, tmp_path):
    root = tmp_path / "g"
    _write(root / "s1" / "key.csv", KEY, [("s1", "a1:c1", "a1", "V3", "g"), ("s1", "pf:c2", "pf", "V3", "g")])
    _write(root / "s1" / "grades" / "ai_judge_m.csv", GRADE,
           [("a1:c1", "ai_judge:m", "supported", "correct", ""), ("pf:c2", "ai_judge:m", "unsupported", "incorrect", "")])
    rows, lists = _sm1(fx, root, {"sm1_claimable": False})
    assert (rows[0]["numerator"], rows[0]["denominator"]) == (0, 1)
    assert lists["sm1"]["parse_failure_items"] == ["pf"]


@pytest.mark.parametrize(("column", "value"), [("claim_label", "maybe"), ("citation_label", "unsure")])
def test_a_label_outside_the_enum_exits_1_naming_the_claim_id(tmp_path, column, value):
    root = make_sample(tmp_path / "g", 3, 0)
    path = root / "s1" / "grades" / "ai_judge_m.csv"
    rows = list(csv.reader(path.open(encoding="utf-8")))
    rows[2][GRADE.index(column)] = value
    _write(path, rows[0], rows[1:])
    with pytest.raises(MetricsError) as err:
        load_grades(root)
    assert err.value.code == "bad_grade_label" and "claim_id=a2:s1-V3-c1" in str(err.value)


def test_a_repeated_claim_id_exits_1(tmp_path):
    root = make_sample(tmp_path / "g", 3, 0)
    path = root / "s1" / "grades" / "ai_judge_m.csv"
    rows = list(csv.reader(path.open(encoding="utf-8")))
    _write(path, rows[0], rows[1:] + [rows[1]])
    with pytest.raises(MetricsError) as err:
        load_grades(root)
    assert err.value.code == "duplicate_claim_id"


def test_the_cli_writes_nothing_on_a_bad_label(tmp_path, fx, capsys):
    root = make_sample(tmp_path / "g", 3, 0)
    path = root / "s1" / "grades" / "ai_judge_m.csv"
    rows = list(csv.reader(path.open(encoding="utf-8")))
    rows[1][2] = "maybe"
    _write(path, rows[0], rows[1:])
    questions, runs = tmp_path / "q", tmp_path / "r"
    questions.mkdir(), runs.mkdir()
    (questions / "dev.json").write_text(json.dumps(fx["gold"], ensure_ascii=False), encoding="utf-8")
    (runs / "run-v3.json").write_text(json.dumps({"run": fx["run"], "results": fx["results"]}), encoding="utf-8")
    code = main(["--runs-dir", str(runs), "--questions-dir", str(questions), "run", "run-v3",
                 "--grades-dir", str(root)])
    assert code == 1 and "bad_grade_label" in capsys.readouterr().err
    assert not list(runs.glob("*.metrics.json"))


def test_grader_kinds_are_separate_and_unknown_graders_are_refused(tmp_path):
    root = make_sample(tmp_path / "g", 4, 1, human=2)
    grades = load_grades(root)
    assert len(grades.claims("ai")) == 4 and len(grades.claims("human")) == 2
    path = root / "s1" / "grades" / "ai_judge_m.csv"
    path.write_text(path.read_text(encoding="utf-8").replace("ai_judge:m", "someone"), encoding="utf-8")
    with pytest.raises(MetricsError) as err:
        load_grades(root)
    assert err.value.code == "bad_grader_id"


# --- paired SM-1 ------------------------------------------------------------------------------

def _paired(fx, tmp_path):
    root = tmp_path / "g"
    make_sample(root, 40, 8, rung="V5b", sample="a")
    make_sample(root, 40, 2, rung="B_thr", sample="b")
    a, b = attach(fx, root, "V5b", "run-b5"), attach(fx, root, "B_thr", "run-bt")
    return a, b, load_grades(root), gold_for(fx, tmp_path)


def test_paired_sm1_has_a_bootstrap_ci_and_no_not_graded_tag(fx, tmp_path):
    a, b, grades, gold = _paired(fx, tmp_path)
    payload = compare_runs(a, b, gold, grades)
    sm1 = [r for r in payload["rows"] if r["metric"] == "SM-1"]
    assert len(sm1) == 1 and "not_graded" not in sm1[0]["stratum"]
    assert sm1[0]["denominator"] == 5 and sm1[0]["n_dropped"] == 0
    assert sm1[0]["value"] == pytest.approx(2 / 40 - 8 / 40)  # ratio of sums, second - first
    assert sm1[0]["ci_low"] <= sm1[0]["value"] <= sm1[0]["ci_high"]
    assert compare_runs(a, b, gold, grades) == payload  # seed 0: reproducible


def test_paired_sm1_uses_only_questions_graded_in_both_arms_and_reports_the_dropped(fx, tmp_path):
    root = tmp_path / "g"
    make_sample(root, 40, 8, rung="V5b", sample="a")
    make_sample(root, 20, 2, rung="B_thr", sample="b", qids=["a1", "a2"])
    boot = paired_sm1(load_grades(root), attach(fx, root, "V5b"), attach(fx, root, "B_thr"))
    assert boot["n"] == 2 and boot["n_dropped"] == 3


def test_paired_sm1_excludes_parse_failure_items_of_both_runs(fx, tmp_path):
    root = tmp_path / "g"
    make_sample(root, 30, 3, rung="V5b", sample="a", qids=["a1", "a2", "pf"])
    make_sample(root, 30, 3, rung="B_thr", sample="b", qids=["a1", "a2", "pf"])
    boot = paired_sm1(load_grades(root), attach(fx, root, "V5b"), attach(fx, root, "B_thr"))
    assert boot["n"] == 2 and boot["n_dropped"] == 0


def test_paired_sm1_stays_not_graded_when_an_arm_has_no_grades(fx, tmp_path):
    a, b, _, gold = _paired(fx, tmp_path)
    for none in (None, load_grades(tmp_path / "missing")):
        sm1 = [r for r in compare_runs(a, b, gold, none)["rows"] if r["metric"] == "SM-1"]
        assert sm1[0]["stratum"] == "all|not_graded" and sm1[0]["value"] is None


def test_grades_of_claims_the_run_never_displayed_are_ignored(fx, tmp_path):
    root = tmp_path / "g"
    make_sample(root, 10, 2, sample="s1")
    make_sample(root, 10, 9, sample="s2")  # another run's Claims: same rung and questions, other claim ids
    rows, lists = sm1_rows(attach(fx, root, samples=("s1",)), load_grades(root), {"sm1_claimable": True})
    assert (rows[0]["numerator"], rows[0]["denominator"]) == (2, 10) and lists["sm1"]["ai_graded_claims"] == 10


def test_a_string_sm1_claimable_is_not_claimable(fx, tmp_path):
    root = make_sample(tmp_path / "g", 400, 0, human=100)
    assert _sm1(fx, root, {"sm1_claimable": "false"})[1]["sm1"]["claimed"] is False
    assert _sm1(fx, root, {"sm1_claimable": True})[1]["sm1"]["claimed"] is True


def test_a_grader_id_that_only_starts_like_a_kind_is_refused(tmp_path):
    root = make_sample(tmp_path / "g", 2, 0, human=1)
    path = root / "s1" / "grades" / "human_v.csv"
    path.write_text(path.read_text(encoding="utf-8").replace("human:v", "humanoid"), encoding="utf-8")
    with pytest.raises(MetricsError) as err:
        load_grades(root)
    assert err.value.code == "bad_grader_id"


# --- key-fact judge ---------------------------------------------------------------------------

@pytest.fixture
def judged(fx):
    return judged_fixture(fx)


def test_judge_values_decide_and_the_script_rows_stay(judged, tmp_path):
    data, gold = run_data(judged), gold_for(judged, tmp_path)
    script = build_metrics(data, gold)["rows"]
    rows, lists = keyfact_rows(data, gold, load_grades(SAMPLE))
    script_12, script_8 = row(script, "SM-12"), row(script, "SM-8")
    assert (script_12["numerator"], script_12["denominator"]) == (2, 4) and script_8["numerator"] == 1
    judge_12, judge_8 = row(rows, "SM-12", "all|judge"), row(rows, "SM-8", "all|judge")
    assert (judge_12["numerator"], judge_12["denominator"]) == (3, 4)
    assert (judge_8["numerator"], judge_8["denominator"]) == (2, 3)
    dis = row(rows, "keyfact_disagreements", "all|judge")
    assert (dis["numerator"], dis["denominator"]) == (3, 4)
    res = row(rows, "keyfact_human_resolved", "all|judge")
    assert (res["numerator"], res["denominator"]) == (1, 3)
    shown = {(d["question_id"], d["fact_index"]): d for d in lists["keyfact_disagreements"]}
    assert shown[("a1", 0)]["human"] is False and shown[("a1", 0)]["judge"] is False
    assert shown[("a2", 0)]["human"] is None and shown[("a2", 0)]["script"] is False


def test_full_metrics_keep_script_rows_next_to_the_judge_rows(judged, tmp_path):
    payload = build_metrics(run_data(judged), gold_for(judged, tmp_path), grades=load_grades(SAMPLE),
                            agreement={"sm1_claimable": False})
    assert [r["stratum"] for r in payload["rows"] if r["metric"] == "SM-12"] == ["all", "all|judge"]
    assert row(payload["rows"], "SM-1", "all|ai_graded_claims=3|human_calibrated=1")["numerator"] == 1


def test_without_a_keyfacts_file_there_are_no_judge_rows(judged, tmp_path):
    root = make_sample(tmp_path / "g", 4, 1)
    gold = gold_for(judged, tmp_path)
    assert keyfact_rows(run_data(judged), gold, load_grades(root)) == ([], {})
    assert keyfact_rows(run_data(judged), gold, None) == ([], {})


@pytest.mark.parametrize(("body", "code"), [("a1,0,maybe\n", "bad_keyfact_label"),
                                            ("a1,0,true\na1,0,false\n", "duplicate_keyfact")])
def test_bad_keyfact_files_exit_1(tmp_path, body, code):
    root = make_sample(tmp_path / "g", 2, 0)
    path = root / "s1" / "keyfacts" / "ai_judge_m.csv"
    path.parent.mkdir()
    path.write_text("question_id,fact_index,covered\n" + body, encoding="utf-8")
    with pytest.raises(MetricsError) as err:
        load_grades(root)
    assert err.value.code == code


def _keyfact_sample(root: Path, sample: str, rung: str, rows: str, extra_key=()) -> None:
    _write(root / sample / "key.csv", KEY, [(sample, "a1:c1", "a1", rung, "g"), *extra_key])
    _write(root / sample / "grades" / "ai_judge_m.csv", GRADE, [("a1:c1", "ai_judge:m", "supported", "correct", "")])
    path = root / sample / "keyfacts" / "ai_judge_m.csv"
    path.parent.mkdir()
    path.write_text("question_id,fact_index,covered\n" + rows, encoding="utf-8")


def test_keyfact_verdicts_are_per_sample_and_only_the_arms_own_sample_counts(judged, tmp_path):
    root = tmp_path / "g"
    _keyfact_sample(root, "sA", "V3", "a1,0,false\na1,1,true\n")
    _keyfact_sample(root, "sB", "V5b", "a1,0,true\na1,1,true\n")  # same question, other arm: no duplicate
    rows, _ = keyfact_rows(run_data(judged), gold_for(judged, tmp_path), load_grades(root))
    r = row(rows, "SM-12", "all|judge")
    assert (r["numerator"], r["denominator"]) == (1, 4)  # a1 [F,T] from sA; a2 and p1 stay on the script


def test_an_arm_without_a_keyfacts_sample_has_no_judge_rows(judged, tmp_path):
    root = tmp_path / "g"
    _keyfact_sample(root, "sB", "V5b", "a1,0,true\n")
    assert keyfact_rows(run_data(judged), gold_for(judged, tmp_path), load_grades(root)) == ([], {})


def test_a_keyfacts_sample_with_two_rungs_exits_1(tmp_path):
    _keyfact_sample(tmp_path / "g", "sA", "V3", "a1,0,true\n", extra_key=[("sA", "a2:c2", "a2", "V5b", "g")])
    with pytest.raises(MetricsError) as err:
        load_grades(tmp_path / "g")
    assert err.value.code == "bad_grade_file"


@pytest.mark.parametrize("index", [2, -1])
def test_a_fact_index_outside_the_item_facts_exits_1_naming_it(judged, tmp_path, index):
    root = tmp_path / "g"
    _keyfact_sample(root, "sA", "V3", f"a1,{index},true\n")
    with pytest.raises(MetricsError) as err:
        keyfact_rows(run_data(judged), gold_for(judged, tmp_path), load_grades(root))
    assert err.value.code == "bad_keyfact_label" and f"a1#{index}" in str(err.value)


def test_a_key_row_with_another_run_id_is_not_this_runs_claim(fx, tmp_path):
    root = make_sample(tmp_path / "g", 10, 2)
    path = root / "s1" / "key.csv"
    rows = list(csv.reader(path.open(encoding="utf-8")))
    _write(path, (*rows[0], "run_id"), [(*r, "run-x" if n < 6 else "run-other") for n, r in enumerate(rows[1:])])
    data = attach(fx, root, run_id="run-x")
    out, lists = sm1_rows(data, load_grades(root), {"sm1_claimable": False})
    assert lists["sm1"]["ai_graded_claims"] == 6 and out[0]["denominator"] == 6


def test_the_same_record_claim_id_in_two_questions_is_two_claims(fx, tmp_path):
    root = tmp_path / "g"
    _write(root / "s1" / "key.csv", KEY, [("s1", "a1:c1", "a1", "V3", "g"), ("s1", "a2:c1", "a2", "V3", "g")])
    _write(root / "s1" / "grades" / "ai_judge_m.csv", GRADE,
           [("a1:c1", "ai_judge:m", "supported", "correct", ""), ("a2:c1", "ai_judge:m", "unsupported", "incorrect", "")])
    rows, _ = _sm1(fx, root, {"sm1_claimable": False})
    assert (rows[0]["numerator"], rows[0]["denominator"]) == (1, 2)
