"""Story 4.2a: citation precision/recall, SM-6, version stratum and SM-7."""

from __future__ import annotations

import copy

import pytest
from metrics.citations import citation_rows, exception_fact
from metrics.load import MetricsError, build_run_data
from metrics.stats import format_proportion
from metrics_fixtures import fixture, gold_for, row, run_data


@pytest.fixture
def fx():
    return fixture("citations.json")


def _rows(fx, tmp_path):
    return citation_rows(run_data(fx), gold_for(fx, tmp_path))


def _pair(r):
    return [r["numerator"], r["denominator"]]


def test_citation_outside_the_gold_set_lowers_precision_and_recall_counts_gold_articles(fx, tmp_path):
    rows, _ = _rows(fx, tmp_path)
    assert _pair(row(rows, "citation_precision")) == fx["expected"]["precision"]
    assert _pair(row(rows, "citation_recall")) == fx["expected"]["recall"]
    # the unanswerable item (u1) and its absent gold never enter either metric
    assert row(rows, "citation_precision")["denominator"] == 5


def test_expired_document_counts_for_sm6_even_when_its_manifest_role_is_core(fx, tmp_path):
    rows, _ = _rows(fx, tmp_path)
    cited = [c for item in run_data(fx).items for claim in item.record["claims"] for c in claim["citations"]]
    assert any(c.get("role") == "core" and c["expiry_date"] for c in cited)
    assert _pair(row(rows, "SM-6")) == fx["expected"]["SM-6"]


def test_version_stratum_counts_citations_hitting_distractor_evidence(fx, tmp_path):
    rows, _ = _rows(fx, tmp_path)
    version = row(rows, "citations_hitting_distractor", "version")
    assert _pair(version) == fx["expected"]["version"] and version["descriptive"] is True


def test_zero_out_of_force_citations_render_the_rule_of_three(fx, tmp_path):
    fx = copy.deepcopy(fx)
    for result in fx["results"]:
        for claim in result["record"]["claims"]:
            for citation in claim["citations"]:
                citation["expiry_date"] = None
    rows, _ = _rows(fx, tmp_path)
    sm6 = row(rows, "SM-6")
    assert (sm6["numerator"], sm6["denominator"]) == (0, 5)
    assert format_proportion(sm6["numerator"], sm6["denominator"]) == "0/5, upper bound ≈ 3/5"


def test_a_citation_with_a_version_note_is_not_counted(fx, tmp_path):
    fx = copy.deepcopy(fx)
    fx["results"][0]["record"]["claims"][1]["citations"][0]["version_note"] = "Văn bản cũ, đã thay thế"
    rows, _ = _rows(fx, tmp_path)
    assert row(rows, "SM-6")["numerator"] == 0


@pytest.mark.parametrize("bad", [
    {"effective_date": "2021-01-01", "expiry_date": "2020-01-01"},  # expiry < effective
    {"effective_date": "not-a-date"},
])
def test_a_bad_date_is_a_hard_error_naming_the_question_id(fx, tmp_path, bad):
    fx = copy.deepcopy(fx)
    fx["results"][1]["record"]["claims"][0]["citations"][0].update(bad)
    with pytest.raises(MetricsError) as err:
        _rows(fx, tmp_path)
    assert "c2" in str(err.value)


def test_sm7_counts_omitted_exceptions_and_lists_the_unmapped_item(fx, tmp_path):
    rows, lists = _rows(fx, tmp_path)
    sm7 = row(rows, "SM-7", "all|baseline")
    assert _pair(sm7) == fx["expected"]["SM-7"]
    assert lists["exception_fact_unmapped"] == fx["expected"]["exception_fact_unmapped"]


@pytest.mark.parametrize(("facts", "article", "expected"), [
    (["Điều 36: quyền", "Ngoại lệ Điều 37: x"], "37", "Ngoại lệ Điều 37: x"),   # ngoại lệ wins
    (["Điều 37: khác", "Điều 30 abc"], "3", None),                            # Điều 37 is not Điều 3
    (["Điều 37: khác", "điều  3: y"], "3", "điều  3: y"),
    ([], "3", None),
])
def test_exception_fact_selection(facts, article, expected):
    assert exception_fact(facts, article) == expected


def test_a_retrieval_only_run_has_no_citation_rows_to_score(fx, tmp_path):
    fx = copy.deepcopy(fx)
    for result in fx["results"]:
        result.update(answer_status=None, stop_after="retrieve")
    data = build_run_data(fx["run"], fx["results"])
    rows, lists = citation_rows(data, gold_for(fx, tmp_path))
    assert row(rows, "SM-6")["denominator"] == 0 and lists["exception_fact_unmapped"] == []
