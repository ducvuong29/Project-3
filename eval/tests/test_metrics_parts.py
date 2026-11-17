"""Story 4.2b: SM-10 alignment, split/attribution and part-level SM-11."""

from __future__ import annotations

import pytest
from metrics.answer import answer_rows
from metrics.parts import OVERLAP_MIN, align, part_rows
from metrics_fixtures import fixture, gold_for, row, run_data


@pytest.fixture
def fx():
    return fixture("parts.json")


@pytest.fixture
def rows_lists(fx, tmp_path):
    return part_rows(run_data(fx), gold_for(fx, tmp_path))


def test_split_and_attribution_match_the_fixture(fx, rows_lists):
    rows, _ = rows_lists
    for metric, key in (("SM-10_split", "split"), ("SM-10_attribution", "attribution")):
        r = row(rows, metric, "all|parts")
        assert [r["numerator"], r["denominator"]] == fx["expected"][key]
        assert r["descriptive"] is True


def test_part_level_sm11_counts_answerable_mapped_parts_and_lists_the_unmapped(fx, rows_lists):
    rows, lists = rows_lists
    for metric, key in (("SM-11_part", "sm11_part"), ("SM-11_part_claim_dropped", "sm11_part_claim_dropped")):
        r = row(rows, metric, "all|parts")
        assert [r["numerator"], r["denominator"]] == fx["expected"][key]
    assert lists["sm11_part_unmapped"] == fx["expected"]["unmapped"]


def test_alignment_table_equals_the_fixture(fx, rows_lists):
    assert rows_lists[1]["sm10_alignment"] == fx["expected"]["alignment"]


def test_alignment_is_one_to_one_and_ties_go_to_the_earlier_system_part(fx):
    gold_parts = fx["gold"][0]["parts"]
    mapping, candidates, _ = align(gold_parts, fx["results"][0]["record"]["parts"])
    assert mapping == {"p1": "s1", "p2": "s2"}
    assert len(set(mapping.values())) == len(mapping)
    assert candidates["p2"] == 2 and OVERLAP_MIN == 0.3


def test_item_level_sm11_rows_are_not_changed_by_the_part_level_rows(fx, tmp_path):
    rows, _ = answer_rows(run_data(fx), gold_for(fx, tmp_path))
    assert not [r for r in rows if r["metric"].startswith("SM-11_part")]


def test_a_run_without_gold_parts_adds_no_part_rows(tmp_path):
    fx = fixture("answers-3x3.json")
    assert part_rows(run_data(fx), gold_for(fx, tmp_path)) == ([], {})


def test_two_gold_parts_sharing_one_system_part_count_split_only_for_the_mapped_one(fx, tmp_path):
    fx["gold"][0]["parts"] = [
        {"part_id": "p1", "text": "Mức trợ cấp thôi việc", "answerable": True, "answer": "", "key_facts": [], "evidence": []},
        {"part_id": "p2", "text": "Mức trợ cấp thôi việc", "answerable": True, "answer": "", "key_facts": [], "evidence": []},
    ]
    fx["results"][0]["record"]["parts"] = [{"part_id": "s1", "text": "Mức trợ cấp thôi việc"}]
    rows, _ = part_rows(run_data(fx), gold_for(fx, tmp_path))
    r = row(rows, "SM-10_split", "all|parts")
    assert (r["numerator"], r["denominator"]) == (1, 2)
