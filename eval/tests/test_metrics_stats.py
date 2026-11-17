"""Story 4.2a: statistics helpers and reuse of the promoted retrieval scorers."""

from __future__ import annotations

import eval_retrieval
import metrics
import pytest
from metrics.stats import cluster_bootstrap, format_proportion, wilson
from metrics_fixtures import fixture


def test_metrics_reuses_the_eval_retrieval_objects():
    assert metrics.retrieval_metrics is eval_retrieval.retrieval_metrics
    assert metrics.paired_bootstrap is eval_retrieval.paired_bootstrap
    assert metrics.mcnemar is eval_retrieval.mcnemar


def test_wilson_upper_bound_for_11_of_400_rounds_to_4_9_percent():
    lo, hi = wilson(11, 400)
    assert round(hi * 100, 1) == 4.9
    assert 0 < lo < 11 / 400 < hi


def test_wilson_with_no_trials_is_none():
    assert wilson(0, 0) is None


@pytest.mark.parametrize(("num", "den", "text"), [
    (0, 40, "0/40, upper bound ≈ 3/40"),
    (3, 40, "3/40"),
    (40, 40, "40/40"),
])
def test_format_proportion_never_renders_zero_as_equals_zero(num, den, text):
    assert format_proportion(num, den) == text
    assert "= 0" not in text


def test_paired_bootstrap_is_reproducible_and_matches_the_pinned_values():
    fx = fixture("bootstrap.json")
    first = metrics.paired_bootstrap(fx["a"], fx["b"], fx["resamples"], fx["seed"])
    second = metrics.paired_bootstrap(fx["a"], fx["b"], fx["resamples"], fx["seed"])
    assert first == second
    for key, pinned in fx["paired"].items():
        assert first[key] == pytest.approx(pinned, abs=1e-12)


def test_cluster_bootstrap_matches_the_cluster_fixture_and_is_reproducible():
    fx = fixture("bootstrap.json")
    diffs = [y - x for x, y in zip(fx["a"], fx["b"])]
    first = cluster_bootstrap(diffs, fx["clusters"])
    assert first == cluster_bootstrap(diffs, fx["clusters"])
    for key, pinned in fx["cluster"].items():
        assert first[key] == pytest.approx(pinned, abs=1e-12)


def test_cluster_bootstrap_with_singleton_clusters_equals_paired_bootstrap():
    fx = fixture("bootstrap.json")
    diffs = [y - x for x, y in zip(fx["a"], fx["b"])]
    paired = metrics.paired_bootstrap(fx["a"], fx["b"], 10000, 0)
    clustered = cluster_bootstrap(diffs, list(range(len(diffs))))
    assert clustered["mean"] == paired["diff"]
    assert clustered["ci_low"] == paired["ci_low"]
    assert clustered["ci_high"] == paired["ci_high"]


def test_mcnemar_on_a_paired_hit_table_equals_the_fixture():
    fx = fixture("bootstrap.json")["mcnemar"]
    result = metrics.mcnemar(fx["a"], fx["b"])
    assert (result["a_only"], result["b_only"]) == (fx["a_only"], fx["b_only"])
    assert result["p_value"] == pytest.approx(fx["p_value"])
