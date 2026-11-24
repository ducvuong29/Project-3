"""Story 4.6b: ``test-report`` end to end on nine synthetic runs, plus the Civil-Family SM-2 stratum."""

from __future__ import annotations

import copy
import json

import pytest
from metrics.__main__ import D8_ARMS, main
from metrics.answer import answer_rows
from metrics.load import build_run_data, load_gold
from metrics_fixtures import FIXTURES, fixture, judged_fixture, row


@pytest.fixture
def fx():
    return fixture("answers-3x3.json")


def stage(tmp_path, fx, tier="dev", mutate=None):
    """Nine runs (same results for every arm) as stored artifacts; ``mutate(arm, run, results)`` may edit one."""
    questions, runs_dir = tmp_path / "questions", tmp_path / "runs"
    questions.mkdir(), runs_dir.mkdir()
    (questions / "dev.json").write_text(json.dumps(fx["gold"], ensure_ascii=False), encoding="utf-8")
    ids = []
    for arm in D8_ARMS:
        run = {**fx["run"], "rung": arm, "run_id": f"run-{arm}", "tier": tier, "git_commit": "c0ffee",
               "freeze_tag": "freeze-test-2026-11-26" if tier == "test" else None, "cost_usd": "0.100000",
               "run_date": "2026-11-26T20:00:00.000000Z", "price_tier": "off_peak", "cache_hits": {"generate": 3}}
        results = copy.deepcopy(fx["results"])
        if mutate:
            mutate(arm, run, results)
        (runs_dir / f"{run['run_id']}.json").write_text(json.dumps({"run": run, "results": results}),
                                                         encoding="utf-8")
        ids.append(run["run_id"])
    base = ["--runs-dir", str(runs_dir), "--questions-dir", str(questions)]
    return base, ids, tmp_path / "out"


def run_cli(base, tier, ids, out, *extra):
    return main([*base, "test-report", "--tier", tier, "--runs", *ids, "--out-dir", str(out),
                 "--grades-dir", str(out.parent / "no-grades"), *extra])


def edit(arm_name, **fields):
    return lambda arm, run, results: run.update(fields) if arm == arm_name else None


def test_dev_rehearsal_writes_report_and_metrics_with_every_section(tmp_path, fx):
    base, ids, out = stage(tmp_path, fx)
    assert run_cli(base, "dev", ids, out) == 0
    text = (out / "report.md").read_text(encoding="utf-8")
    payload = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
    for needle in ("corpus v1", "project3-confirmatory", "separate thesis-phase experiment", "freeze_tag", "run_date",
                   "price_tier", "Holm", "Identity check", "SM-1", "SM-2", "SM-4 (article Recall@5)",
                   "SM-5 (citation precision)", "SM-6", "3x3 refusal matrix", "SM-C1", "SM-12", "Parse failures",
                   "estimate (F + BL)", "format check only", "human calibration pending", "exploratory"):
        assert needle in text, needle
    assert payload["primary"]["family"] == 8 and len(payload["primary"]["rows"]) == 8
    assert len(payload["pairs"]) == 9 and payload["identity"]["ok"] is True
    assert "sm1_claimable=false" in text and b"\r" not in (out / "report.md").read_bytes()


def test_report_is_reproducible(tmp_path, fx):
    base, ids, out = stage(tmp_path, fx)
    run_cli(base, "dev", ids, out)
    first = (out / "report.md").read_bytes(), (out / "metrics.json").read_bytes()
    run_cli(base, "dev", ids, out)
    assert first == ((out / "report.md").read_bytes(), (out / "metrics.json").read_bytes())


def test_fewer_than_nine_runs_or_a_non_completed_run_exits_1_and_writes_nothing(tmp_path, fx, capsys):
    base, ids, out = stage(tmp_path, fx)
    assert run_cli(base, "dev", ids[:8], out) == 1
    assert "report_incomplete_runs" in capsys.readouterr().err and not out.exists()
    path = tmp_path / "runs" / "run-V0.json"
    art = json.loads(path.read_text(encoding="utf-8"))
    art["run"]["status"] = "running"
    path.write_text(json.dumps(art), encoding="utf-8")
    assert run_cli(base, "dev", ids, out) == 1
    assert "report_incomplete_runs" in capsys.readouterr().err and not out.exists()


@pytest.mark.parametrize("field", ["corpus_version", "question_set_sha256"])
def test_arms_that_differ_in_corpus_or_question_set_are_a_provenance_mismatch(tmp_path, fx, capsys, field):
    base, ids, out = stage(tmp_path, fx, mutate=edit("B0", **{field: "x"}))
    assert run_cli(base, "dev", ids, out) == 1
    assert "report_provenance_mismatch" in capsys.readouterr().err and not out.exists()


@pytest.mark.parametrize("fields", [{"git_commit": "other"}, {"freeze_tag": None}])
def test_test_tier_needs_one_commit_and_one_non_null_freeze_tag(tmp_path, fx, capsys, fields):
    base, ids, out = stage(tmp_path, fx, "test", edit("V0", **fields))
    assert run_cli(base, "test", ids, out) == 1
    assert "report_provenance_mismatch" in capsys.readouterr().err and not out.exists()


def test_test_tier_report_has_labels_run_date_and_no_peak_tier(tmp_path, fx):
    base, ids, out = stage(tmp_path, fx, "test")
    assert run_cli(base, "test", ids, out) == 0
    text = (out / "report.md").read_text(encoding="utf-8")
    assert "# Confirmatory Test report" in text and "Peak price tier: none" in text
    assert "2026-11-26T20:00:00.000000Z" in text and "freeze-test-2026-11-26" in text
    assert "format check only" not in text and "actual (sum of cost_usd, 9 runs) | 0.900000" in text
    assert "delta (actual - estimate) | -5.40 | -10.10" in text


def test_a_peak_arm_is_named_in_the_provenance_note(tmp_path, fx):
    base, ids, out = stage(tmp_path, fx, mutate=edit("V3", price_tier="peak"))
    run_cli(base, "dev", ids, out)
    assert "Peak price tier: V3." in (out / "report.md").read_text(encoding="utf-8")


def test_identity_check_warns_when_v6_and_b_prompt_differ(tmp_path, fx, capsys):
    def mutate(arm, run, results):
        if arm == "B_prompt":
            results[0]["answer_status"] = "refused" if results[0]["answer_status"] != "refused" else "fully"

    base, ids, out = stage(tmp_path, fx, mutate=mutate)
    assert run_cli(base, "dev", ids, out) == 0
    assert "not identical" in capsys.readouterr().err
    assert "WARNING: not identical" in (out / "report.md").read_text(encoding="utf-8")


def test_parse_failure_is_listed_per_stage_and_arm(tmp_path, fx):
    def mutate(arm, run, results):
        if arm == "V5b":
            results[0]["parse_failures"] = {"generate": 1}

    base, ids, out = stage(tmp_path, fx, mutate=mutate)
    run_cli(base, "dev", ids, out)
    text = (out / "report.md").read_text(encoding="utf-8")
    qid = fx["results"][0]["question_id"]
    line = next(x for x in text.splitlines() if x.startswith("- V5b:") and "parse failure" in x)
    # the fixture already holds one ground parse failure (pf); the new generate one is listed apart
    assert f"- V5b: 2/{len(fx['results'])} items" in line and f"generate: 1 ({qid})" in line and "ground: 1 (pf)" in line
    assert "- V3: 1/" in text


def test_sm2_has_all_unanswerable_and_a_descriptive_civil_family_stratum(tmp_path, fx):
    gold = copy.deepcopy(fx["gold"])
    unans = [g for g in gold if g["question_type"] == "unanswerable"]
    assert unans
    unans[0]["domain"] = "dan_su"
    (tmp_path / "dev.json").write_text(json.dumps(gold, ensure_ascii=False), encoding="utf-8")
    rows, _ = answer_rows(build_run_data(fx["run"], fx["results"]), load_gold(tmp_path))
    civil, everything = row(rows, "SM-2", "domain=civil_family"), row(rows, "SM-2", "all")
    assert civil["descriptive"] is True and civil["denominator"] == 1
    assert everything["denominator"] == len(unans)


def test_zero_events_print_the_rule_of_three(tmp_path, fx):
    base, ids, out = stage(tmp_path, fx)
    run_cli(base, "dev", ids, out)
    assert "upper bound ≈ 3/" in (out / "report.md").read_text(encoding="utf-8")


def test_the_non_d8_pair_is_refused_on_test_by_compare(tmp_path, fx, capsys):
    base, ids, out = stage(tmp_path, fx, "test")
    assert main([*base, "compare", "run-V3", "run-V5a"]) == 1
    assert "pair_not_preregistered" in capsys.readouterr().err


@pytest.mark.parametrize("fields, arm, code", [
    ({"rung": "V3"}, "V0", "report_incomplete_runs"),  # two V3 runs
    ({"rung": "V9"}, "B0", "report_incomplete_runs"),  # an arm outside the 9
    ({"tier": "test"}, "V0", "report_provenance_mismatch"),  # a run of another tier than --tier
])
def test_arm_set_and_tier_errors_exit_1_and_write_nothing(tmp_path, fx, capsys, fields, arm, code):
    base, ids, out = stage(tmp_path, fx, mutate=edit(arm, **fields))
    assert run_cli(base, "dev", ids, out) == 1
    assert code in capsys.readouterr().err and not out.exists()


def test_a_missing_price_tier_is_derived_from_run_date_and_naive_dates_are_utc(tmp_path, fx):
    def mutate(arm, run, results):
        if arm in ("V3", "V0"):  # Tuesday 08:00 UTC is inside the peak window
            run.update(price_tier=None, run_date="2026-11-24T08:00:00Z" if arm == "V3" else "2026-11-24T08:00:00")
        if arm == "V5a":
            run.update(price_tier=None, run_date="2026-11-24T12:00:00Z")

    base, ids, out = stage(tmp_path, fx, mutate=mutate)
    run_cli(base, "dev", ids, out)
    text = (out / "report.md").read_text(encoding="utf-8")
    assert "Peak price tier: V3, V0." in text
    assert "peak (derived from run_date; no stored price_tier)" in text
    assert "off_peak (derived from run_date; no stored price_tier)" in text


def test_graded_sm1_branch_prints_n_and_sm1_claimable_from_the_agreement_file(tmp_path, fx):
    base, ids, out = stage(tmp_path, judged_fixture(fx))
    agreement = tmp_path / "agreement-2026-11-26.json"
    agreement.write_text(json.dumps({"sm1_claimable": True}), encoding="utf-8")
    assert run_cli(base, "dev", ids, out, "--grades-dir", str(FIXTURES / "grades"), "--agreement", str(agreement)) == 0
    text = (out / "report.md").read_text(encoding="utf-8")
    assert "- V3: AI-judged, human-calibrated on 1 Claims; n=3; sm1_claimable=true; claimed=false" in text
    assert "human calibration pending" not in text.split("## SM-2")[0].split("## SM-1")[1]
