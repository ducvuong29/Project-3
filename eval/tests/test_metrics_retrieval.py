"""Story 4.2a: per-stage hit@5, Recall@5 and MRR@5."""

from __future__ import annotations

import pytest
from metrics.load import MetricsError, build_run_data
from metrics.retrieval import retrieval_rows
from metrics_fixtures import fixture, gold_for, row, run_data


def test_one_chunk_holding_two_gold_articles_counts_each_once(tmp_path):
    fx = fixture("merged-article.json")
    rows, _ = retrieval_rows(run_data(fx), gold_for(fx, tmp_path))
    exp = fx["expected"]
    hit = row(rows, "hit@5", "all|stage=fused")
    assert (hit["numerator"], hit["denominator"]) == tuple(exp["hit@5"])
    recall = row(rows, "recall@5", "all|stage=fused")
    assert (recall["value"], recall["denominator"]) == tuple(exp["recall@5"])
    assert row(rows, "mrr@5", "all|stage=fused")["value"] == exp["mrr@5"][0]


def test_unanswerable_item_is_in_neither_numerator_nor_denominator(tmp_path):
    fx = fixture("merged-article.json")
    rows, _ = retrieval_rows(run_data(fx), gold_for(fx, tmp_path))
    assert row(rows, "hit@5", "all|stage=fused")["denominator"] == 1


def test_each_stage_reports_its_own_n_and_values(tmp_path):
    fx = fixture("retrieval-stages.json")
    rows, lists = retrieval_rows(run_data(fx), gold_for(fx, tmp_path))
    for stage, exp in fx["expected"].items():
        tag = f"all|stage={stage}"
        hit = row(rows, "hit@5", tag)
        assert (hit["numerator"], hit["denominator"]) == (exp["hits"], exp["n"])
        recall, mrr = row(rows, "recall@5", tag), row(rows, "mrr@5", tag)
        assert recall["numerator"] == pytest.approx(exp["recall_sum"])
        assert mrr["numerator"] == pytest.approx(exp["mrr_sum"])
        assert mrr["value"] == pytest.approx(exp["mrr_sum"] / exp["n"])
        assert mrr["ci_low"] <= mrr["value"] <= mrr["ci_high"]
        if "missing" in exp:
            assert lists["stage_missing"][stage] == exp["missing"]
    assert lists["stage_missing"]["fused"] == []


def test_gate_refused_item_is_excluded_from_the_context_n_only(tmp_path):
    fx = fixture("retrieval-stages.json")
    rows, lists = retrieval_rows(run_data(fx), gold_for(fx, tmp_path))
    assert "r2" in lists["stage_missing"]["context"]
    assert row(rows, "hit@5", "all|stage=rerank")["denominator"] == 3


def test_dense_and_sparse_are_always_stage_missing(tmp_path):
    fx = fixture("retrieval-stages.json")
    rows, lists = retrieval_rows(run_data(fx), gold_for(fx, tmp_path))
    assert lists["stage_missing"]["dense"] == lists["stage_missing"]["sparse"] == "all"
    for leg in ("dense", "sparse"):
        for metric in ("hit@5", "recall@5", "mrr@5"):
            missing = row(rows, metric, f"all|stage={leg}|stage_missing")
            assert missing["value"] is None and missing["denominator"] is None


def test_per_question_type_rows_are_descriptive(tmp_path):
    fx = fixture("retrieval-stages.json")
    rows, _ = retrieval_rows(run_data(fx), gold_for(fx, tmp_path))
    typed = [r for r in rows if r["stratum"].startswith("type=")]
    assert typed and all(r["descriptive"] for r in typed)


def test_rows_have_exactly_the_pinned_keys(tmp_path):
    fx = fixture("retrieval-stages.json")
    rows, _ = retrieval_rows(run_data(fx), gold_for(fx, tmp_path))
    keys = {"metric", "arm", "tier", "stratum", "numerator", "denominator", "value",
            "ci_low", "ci_high", "descriptive"}
    assert all(set(r) == keys for r in rows)


def test_a_run_that_is_not_completed_is_refused():
    fx = fixture("merged-article.json")
    with pytest.raises(MetricsError) as err:
        build_run_data({**fx["run"], "status": "running"}, fx["results"])
    assert err.value.code == "run_not_completed"
