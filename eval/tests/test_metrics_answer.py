"""Story 4.2a: 3x3 matrix, TF/MC, key-fact matcher, SM-8, SM-11, SM-12, SM-C2, SM-C3."""

from __future__ import annotations

import copy
import unicodedata

import pytest
from metrics.answer import answer_rows, fact_covered, signature, sm12_side_by_side
from metrics.load import exclusion_lists
from metrics.stats import cluster_bootstrap
from metrics_fixtures import fixture, gold_for, row, run_data


@pytest.fixture
def fx():
    return fixture("answers-3x3.json")


@pytest.fixture
def computed(fx, tmp_path):
    data, gold = run_data(fx), gold_for(fx, tmp_path)
    rows, lists = answer_rows(data, gold)
    return rows, lists, data, gold


def _pair(r):
    return [r["numerator"], r["denominator"]]


def test_3x3_cells_sm2_leakage_and_smc1_equal_the_fixture(fx, computed):
    rows = computed[0]
    for gold_class, cells in fx["expected"]["cells"].items():
        for status, count in cells.items():
            assert row(rows, "matrix", f"gold={gold_class}|status={status}")["numerator"] == count
    exp = fx["expected"]
    for metric in ("SM-2", "leakage", "SM-C1"):
        assert _pair(row(rows, metric)) == exp[metric]
    assert _pair(row(rows, "partial_refused")) == exp["partial_refused"]


def test_parse_failure_error_and_retrieval_only_items_are_listed_and_not_counted(fx, computed):
    data = computed[2]
    assert exclusion_lists(data.items) == fx["expected"]["lists"]
    total = sum(r["numerator"] for r in computed[0] if r["metric"] == "matrix")
    assert total == 8  # 11 items minus pf, ro and e1


def test_tf_mc_counts_and_lists_the_record_without_a_choice(fx, computed):
    rows, lists = computed[:2]
    assert _pair(row(rows, "tf_mc_exact")) == fx["expected"]["tf_mc"]
    assert lists["choice_missing"] == fx["expected"]["choice_missing"]


def test_sm8_overall_and_per_status_bucket(fx, computed):
    rows, exp = computed[0], fx["expected"]
    assert _pair(row(rows, "SM-8")) == exp["SM-8"]
    assert _pair(row(rows, "SM-8", "status=fully")) == exp["SM-8_fully"]
    assert _pair(row(rows, "SM-8", "status=refused")) == exp["SM-8_refused"]
    assert row(rows, "SM-8")["descriptive"] is True


def test_sm11_counts_part_not_found_and_reports_claim_dropped_separately(fx, computed):
    rows, exp = computed[0], fx["expected"]
    assert _pair(row(rows, "SM-11")) == exp["SM-11"]
    assert _pair(row(rows, "SM-11_claim_dropped")) == exp["SM-11_claim_dropped"]


def test_sm12_shows_v5a_and_v5b_on_the_same_items(fx, computed):
    gold = computed[3]
    v5b = run_data(fx)
    v5a = run_data(fx, "results_v5a", "run_v5a")
    rows = sm12_side_by_side(v5b, v5a, gold)
    by_arm = {r["arm"]: r for r in rows}
    assert {a: _pair(r) for a, r in by_arm.items()} == {
        arm: pair for arm, pair in fx["expected"]["sm12_side_by_side"].items()}
    assert _pair(row(computed[0], "SM-12")) == fx["expected"]["SM-12"]


def test_sm12_ci_resamples_whole_items_not_facts(fx, computed):
    sm12 = row(computed[0], "SM-12")
    assert [sm12["ci_low"], sm12["ci_high"]] == fx["expected"]["SM-12_ci"]
    # items a1 (2/2), a2 (0/1), p1 (0/1): the by-item ratio bootstrap, seed 0
    direct = cluster_bootstrap([2, 0, 0], ["a1", "a2", "p1"], weights=[2, 1, 1])
    assert (sm12["ci_low"], sm12["ci_high"]) == (direct["ci_low"], direct["ci_high"])


def test_smc2_and_smc3_use_every_item_with_a_status(fx, computed):
    rows, exp = computed[0], fx["expected"]
    assert _pair(row(rows, "SM-C2")) == exp["SM-C2"]
    assert _pair(row(rows, "SM-C3_claims_mean")) == exp["claims_mean"]
    assert row(rows, "SM-C3_claims_median")["value"] == exp["claims_median"]
    assert row(rows, "SM-C3_chars_mean")["numerator"] == sum(
        len(c["text"]) for item in computed[2].items for c in item.record["claims"]
        if item.answer_status is not None)


def test_every_row_has_exactly_the_ten_pinned_keys(computed):
    keys = {"metric", "arm", "tier", "stratum", "numerator", "denominator", "value",
            "ci_low", "ci_high", "descriptive"}
    assert all(set(r) == keys for r in computed[0])


@pytest.mark.parametrize(("fact", "text", "expected"), [
    ("06 tháng", "bình quân của 6 tháng liền kề", True),      # leading zero stripped
    ("0,5 tháng lương", "mỗi năm 0,5 tháng lương", True),
    ("0,5 tháng lương", "mỗi năm 5 tháng lương", False),      # fraction kept as written
    ("Điều 46", "Theo điều 46 của Bộ luật", True),            # NFC + casefold
    ("Điều 46", "Theo Điều 460 của Bộ luật", False),          # article numbers are numbers
    ("a b c d e", "a b c", True),                             # 3/5 = 60% of tokens
    ("a b c d e", "a b", False),                              # 2/5 < 60%
    ("Thời hạn 12 tháng", "thời hạn 12", True),               # 2/3 of the tokens
    ("Thời hạn 12 tháng", "thời 12", False),                  # 1/3 of the tokens
])
def test_key_fact_matcher(fact, text, expected):
    assert fact_covered(fact, signature(text)) is expected


def test_matcher_normalizes_nfc_and_ignores_stopwords_and_number_words():
    decomposed = unicodedata.normalize("NFD", "Điều 46")
    assert decomposed != "Điều 46"
    assert fact_covered("Điều 46", signature(decomposed))
    assert not fact_covered("ba năm", signature("3 năm"))  # no number-word conversion


def test_unusable_evals_are_choice_missing_not_wrong_and_a_valid_choice_scores(fx, tmp_path):
    fx = copy.deepcopy(fx)
    final = {r["question_id"]: r["record"]["final"] for r in fx["results"]}
    final["t1"]["eval"] = {"choice": "Đúng"}
    final["t2"]["eval"] = {"choice_invalid": True}
    final["t3"]["eval"] = {"reason": "no_generation"}
    rows, lists = answer_rows(run_data(fx), gold_for(fx, tmp_path))

    assert _pair(row(rows, "tf_mc_exact")) == [1, 1]
    assert lists["choice_missing"] == ["t2", "t3"]
