"""Story 4.2a: pre-registered pairs, pairing checks, intersection and per-pair metric lists."""

from __future__ import annotations

import copy

import pytest
from metrics.compare import COMPARE_KEYS, PAIRS, compare_runs, normalize_pair
from metrics.load import MetricsError, build_run_data
from metrics.stats import cluster_bootstrap, paired_bootstrap
from metrics_fixtures import fixture, gold_for


@pytest.fixture
def fx():
    return fixture("answers-3x3.json")


def _runs(fx, first="V3", second="V5a", **second_run):
    a = build_run_data({**fx["run"], "rung": first, "run_id": "run-a"}, fx["results"])
    b = build_run_data({**fx["run_v5a"], "rung": second, "run_id": "run-b", **second_run}, fx["results_v5a"])
    return a, b


def _by_metric(payload):
    return {(r["metric"], r["stratum"]): r for r in payload["rows"]}


def test_the_comparison_plan_is_the_registered_pairs():
    assert PAIRS == (("V0", "V3"), ("V3", "V5a"), ("V5a", "V5b"), ("V0", "B0"), ("V3", "B0"),
                     ("V5a", "B0"), ("V5b", "B0"), ("V5b", "B_thr"), ("V5b", "B_prompt"),
                     ("V6", "B_prompt"), ("V6", "B_thr"), ("V6", "V5b"), ("V3", "V6"), ("V6", "B0"))


def test_arguments_in_either_order_normalize_to_the_registered_order():
    assert normalize_pair("V3", "V0") == ("V0", "V3", True)
    assert normalize_pair("V0", "V3") == ("V0", "V3", True)
    assert normalize_pair("V3", "V5b")[2] is False


def test_swapped_runs_give_the_same_comparison(fx, tmp_path):
    gold = gold_for(fx, tmp_path)
    a, b = _runs(fx)
    forward, backward = compare_runs(a, b, gold), compare_runs(b, a, gold)
    assert (backward["first"], backward["second"]) == ("V3", "V5a")
    assert forward == backward


def test_ladder_pair_reports_retrieval_and_answer_metrics_with_the_pinned_row_keys(fx, tmp_path):
    a, b = _runs(fx)
    payload = compare_runs(a, b, gold_for(fx, tmp_path))
    rows = _by_metric(payload)
    assert payload["preregistered"] is True
    assert all(tuple(r) == COMPARE_KEYS for r in payload["rows"])
    assert ("hit@5", "all|stage=fused") in rows and ("SM-12", "all") in rows
    # only a2 differs: V3 refused it, V5a displays the draft (diff = second - first)
    c1 = rows[("SM-C1", "all")]
    assert (c1["a_only"], c1["b_only"], c1["denominator"]) == (1, 0, 5)
    assert c1["value"] == pytest.approx(-0.2)
    assert rows[("SM-12", "all")]["value"] == pytest.approx(0.25)


def test_baseline_pair_reports_exactly_five_metrics_and_sm1_is_not_graded(fx, tmp_path):
    a, b = _runs(fx, "V5b", "B_thr")
    payload = compare_runs(a, b, gold_for(fx, tmp_path))
    assert [r["metric"] for r in payload["rows"]] == ["SM-1", "SM-2", "SM-C1", "SM-11", "SM-12"]
    sm1 = payload["rows"][0]
    assert sm1["stratum"].endswith("not_graded")
    assert sm1["numerator"] is sm1["denominator"] is sm1["value"] is None


def test_pair_with_b0_skips_retrieval_metrics(fx, tmp_path):
    a, b = _runs(fx, "V3", "B0")
    metrics = {r["metric"] for r in compare_runs(a, b, gold_for(fx, tmp_path))["rows"]}
    assert not metrics & {"hit@5", "recall@5", "mrr@5"} and "SM-2" in metrics


def test_unlisted_pair_on_dev_runs_and_is_tagged(fx, tmp_path):
    a, b = _runs(fx, "V3", "V5b")
    payload = compare_runs(a, b, gold_for(fx, tmp_path))
    assert payload["preregistered"] is False
    assert all(r["stratum"].endswith("|preregistered=false") for r in payload["rows"])


def test_unlisted_pair_on_the_test_tier_is_refused(fx, tmp_path):
    fx = copy.deepcopy(fx)
    fx["run"]["tier"] = fx["run_v5a"]["tier"] = "test"
    a, b = _runs(fx, "V3", "V5b")
    with pytest.raises(MetricsError) as err:
        compare_runs(a, b, gold_for(fx, tmp_path))
    assert err.value.code == "pair_not_preregistered"
    a, b = _runs(fx, "V3", "V5a")  # in PAIRS (Dev) but not a D8 pair: refused on Test
    with pytest.raises(MetricsError) as err:
        compare_runs(a, b, gold_for(fx, tmp_path))
    assert err.value.code == "pair_not_preregistered"
    a, b = _runs(fx, "V0", "V3")
    assert compare_runs(a, b, gold_for(fx, tmp_path))["preregistered"] is True


@pytest.mark.parametrize("field", ["tier", "corpus_version", "question_set_sha256", "scope", "sm2_override"])
def test_runs_that_differ_in_a_pairing_field_are_not_paired(fx, tmp_path, field):
    value = True if field == "sm2_override" else "other"
    a, b = _runs(fx, **{field: value})
    with pytest.raises(MetricsError) as err:
        compare_runs(a, b, gold_for(fx, tmp_path))
    assert err.value.code == "runs_not_paired"


def test_runs_with_different_question_ids_are_not_paired(fx, tmp_path):
    a, _ = _runs(fx)
    b = build_run_data({**fx["run_v5a"], "run_id": "run-b"}, fx["results_v5a"][:-1])
    with pytest.raises(MetricsError) as err:
        compare_runs(a, b, gold_for(fx, tmp_path))
    assert err.value.code == "runs_not_paired"


def test_each_metric_uses_the_intersection_and_reports_n_dropped(fx, tmp_path):
    fx = copy.deepcopy(fx)
    broken = next(r for r in fx["results_v5a"] if r["question_id"] == "a1")
    broken["parse_failures"] = {"ground": 1}  # a1 becomes invalid for V5a only
    a, b = _runs(fx)
    rows = _by_metric(compare_runs(a, b, gold_for(fx, tmp_path)))
    c1 = rows[("SM-C1", "all")]
    assert (c1["denominator"], c1["n_dropped"]) == (4, 1)


def test_retrieval_hit_ci_resamples_by_cluster_and_keeps_mcnemar(tmp_path):
    fx = fixture("retrieval-stages.json")
    better = copy.deepcopy(fx["results"])
    r3 = next(r for r in better if r["question_id"] == "r3")  # r3 now hits at fused rank 1
    r3["record"]["debug_chunks"].insert(0, {**r3["record"]["debug_chunks"][0], "rank": 1,
                                            "article_ids": ["7"], "chunk_id": "c-new"})
    a = build_run_data({**fx["run"], "rung": "V3", "run_id": "run-a"}, fx["results"])
    b = build_run_data({**fx["run"], "rung": "V5a", "run_id": "run-b"}, better)
    gold = gold_for(fx, tmp_path)
    hit = _by_metric(compare_runs(a, b, gold))[("hit@5", "all|stage=fused")]
    # fused n=4: r1, r2 share cluster c1; only r3 (c2) changes from miss to hit
    expected = cluster_bootstrap([0.0, 0.0, 1.0, 0.0], ["c1", "c1", "c2", "c3"])
    assert (hit["ci_low"], hit["ci_high"], hit["value"]) == (
        expected["ci_low"], expected["ci_high"], expected["mean"])
    per_item = paired_bootstrap([1, 1, 0, 1], [1, 1, 1, 1], 10000, 0)
    assert (hit["ci_low"], hit["ci_high"]) != (per_item["ci_low"], per_item["ci_high"])
    assert (hit["a_only"], hit["b_only"], hit["p_value"]) == (0, 1, 1.0)


def test_d8_test_pairs_are_the_nine_registered_pairs_and_all_are_in_pairs():
    from metrics.compare import D8_TEST_PAIRS, PRIMARY_METRIC
    assert len(D8_TEST_PAIRS) == 9 and set(D8_TEST_PAIRS) <= set(PAIRS)
    assert set(PRIMARY_METRIC) == set(D8_TEST_PAIRS) - {("V6", "B_prompt")}


def test_d8_view_gives_a_non_baseline_pair_the_five_metrics_with_a_bootstrap_p_on_sm12(fx, tmp_path):
    a, b = _runs(fx, "V3", "V5a")
    payload = compare_runs(a, b, gold_for(fx, tmp_path), d8_view=True)
    assert [r["metric"] for r in payload["rows"]] == ["SM-1", "SM-2", "SM-C1", "SM-11", "SM-12"]
    assert payload["rows"][0]["stratum"].endswith("not_graded")
    sm12 = payload["rows"][-1]
    assert 0 < sm12["p_value"] <= 1


def test_primary_table_applies_holm_over_eight_and_leaves_the_identity_pair_out(fx, tmp_path):
    from metrics.compare import D8_TEST_PAIRS, PRIMARY_METRIC, identity_check, primary_table
    gold, payloads = gold_for(fx, tmp_path), []
    for first, second in D8_TEST_PAIRS:
        a, b = _runs(fx, first, second)
        payloads.append(compare_runs(a, b, gold, d8_view=True))
    table = primary_table(payloads)
    assert {(r["first"], r["second"]): r["metric"] for r in table} == PRIMARY_METRIC
    assert len(table) == 8 and ("V6", "B_prompt") not in {(r["first"], r["second"]) for r in table}
    assert all(r["holm_p"] >= (r["p_value"] or 1.0) for r in table)
    with pytest.raises(MetricsError) as err:
        primary_table(payloads[2:])
    assert err.value.code == "report_incomplete_runs"
    a, b = _runs(fx, "V6", "B_prompt")
    assert identity_check(a, a)["ok"] is True
    assert identity_check(a, b)["discordant"] == 1  # a2 differs between the two fixture runs
