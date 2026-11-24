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


def test_holm_adjusts_monotonically_in_input_order():
    from metrics.stats import holm
    out = holm([0.04, 0.001, 0.03, 0.5])
    assert [round(o["adjusted"], 4) for o in out] == [0.09, 0.004, 0.09, 0.5]
    assert [o["reject"] for o in out] == [False, True, False, False]
    assert holm([0.9])[0]["adjusted"] == 0.9


def test_bootstrap_p_is_two_sided_floored_and_seeded():
    from metrics.stats import bootstrap_p
    assert bootstrap_p([1.0] * 30) == pytest.approx(1 / 10001)  # d > 0 in every draw: floored
    assert bootstrap_p([0.0] * 30) == 1.0
    mixed = [1.0, -1.0, 0.0, 1.0, -1.0, 1.0, 0.0, -1.0]
    assert bootstrap_p(mixed) == bootstrap_p(mixed) and 0 < bootstrap_p(mixed) <= 1


def test_bootstrap_p_matches_a_replay_of_the_seeded_draws_and_is_sign_symmetric():
    import random
    from metrics.stats import bootstrap_p
    values, weights = [1.0, 1.0, 1.0, 1.0, -1.0], [1, 2, 1, 1, 3]
    rng, le, ge = random.Random(0), 0, 0
    for _ in range(10000):
        picked = rng.choices(range(5), k=5)
        d = sum(values[i] for i in picked) / sum(weights[i] for i in picked)
        le += d <= 0
        ge += d >= 0
    expected = 2 * min(le, ge) / 10000
    assert 0 < expected < 1  # the factor 2 matters here
    assert bootstrap_p(values, weights) == pytest.approx(expected)
    assert bootstrap_p([-v for v in values], weights) == pytest.approx(expected)
