"""Story 4.1: tier resolution against the real frozen question files."""

from __future__ import annotations

import json

import pytest
from conftest import REAL_QUESTIONS
from rag.contracts import AskRequest
from runner.plan import build_plan, canonical_json, map_history


def _plan(tier, **kw):
    return build_plan(tier, questions_dir=REAL_QUESTIONS, rung="V3", corpus_version="corpus-v1", **kw)


def _ids(name):
    return [i["id"] for i in json.loads((REAL_QUESTIONS / f"{name}.json").read_text(encoding="utf-8"))]


def test_smoke_ids_equal_smoke_json_and_all_run_the_pipeline():
    plan = _plan("smoke")

    assert {i.question_id for i in plan.items} == set(_ids("smoke"))
    assert len(plan.items) == 24 and len(plan.llm_ids) == 24


def test_dev_without_override_splits_231_llm_and_296_retrieval():
    plan = _plan("dev")

    assert len(plan.items) == 527
    assert (len(plan.llm_ids), len(plan.retrieval_ids)) == (231, 296)
    assert plan.sm2_override is False


def test_dev_with_override_adds_the_27_outside_slice_unanswerable_items():
    base, plan = _plan("dev"), _plan("dev", sm2_override=True)

    assert (len(plan.items), len(plan.llm_ids), len(plan.retrieval_ids)) == (527, 258, 269)
    assert set(plan.llm_ids) - set(base.llm_ids) <= {
        i["id"] for i in json.loads((REAL_QUESTIONS / "dev.json").read_text(encoding="utf-8"))
        if i["question_type"] == "unanswerable"
    }
    assert len(set(plan.llm_ids) - set(base.llm_ids)) == 27
    assert plan.sm2_override is True


def test_override_plan_holds_all_43_dev_unanswerable_ids():
    dev = json.loads((REAL_QUESTIONS / "dev.json").read_text(encoding="utf-8"))
    unanswerable = {i["id"] for i in dev if i["question_type"] == "unanswerable"}

    assert unanswerable <= set(_plan("dev", sm2_override=True).llm_ids)
    assert len(unanswerable) == 43


def test_retrieval_gate_is_527_retrieval_only_requests():
    plan = _plan("retrieval_gate")

    assert len(plan.items) == 527 and plan.llm_ids == ()
    assert all(i.body["stop_after"] == "retrieve" for i in plan.items)


def test_test_tier_counts_with_and_without_override():
    plain, over = _plan("test"), _plan("test", sm2_override=True)

    assert (len(plain.items), len(plain.llm_ids), len(plain.retrieval_ids)) == (1039, 441, 598)
    assert (len(over.items), len(over.llm_ids), len(over.retrieval_ids)) == (1039, 480, 559)


def test_retrieval_only_flag_makes_every_item_retrieval_only():
    plan = _plan("dev", retrieval_only=True, sm2_override=True)

    assert plan.llm_ids == () and plan.sm2_override is False


def test_every_body_is_a_valid_ask_request_without_domain_or_conversation_id():
    for item in _plan("dev").items:
        body = item.body
        AskRequest.model_validate(body)
        assert "domain" not in body and "conversation_id" not in body
        assert body["debug"] is True and body["stage_cache"] is False
        assert body["question_id"] == item.question_id


def test_history_mapping_counts_turns_not_pairs():
    def pair(n):
        return {"question": f"q{n}", "answer": f"a{n}"}

    assert [t["content"] for t in map_history([pair(1)])] == ["q1", "a1"]
    assert [t["content"] for t in map_history([pair(1), pair(2)])] == ["q2", "a2"]
    assert [t["content"] for t in map_history([pair(1), pair(2), pair(3)])] == ["q3", "a3"]
    assert map_history(None) == [] and map_history([]) == []


@pytest.mark.parametrize("tier,follow_up,with_history,non_follow_with_history", [("dev", 16, 11, 1), ("test", 33, 23, 4)])
def test_history_is_sent_for_any_question_type_and_missing_is_flagged(
    tier, follow_up, with_history, non_follow_with_history
):
    items = json.loads((REAL_QUESTIONS / f"{tier}.json").read_text(encoding="utf-8"))
    plan = _plan(tier)
    by_id = {i.question_id: i for i in plan.items}

    follow = [i for i in items if i["question_type"] == "follow_up"]
    assert len(follow) == follow_up
    assert sum(1 for i in follow if i.get("history")) == with_history
    assert sum(1 for i in items if i.get("history") and i["question_type"] != "follow_up") == non_follow_with_history
    for item in items:
        planned = by_id[item["id"]]
        assert ("history" in planned.body) == bool(item.get("history"))
        assert planned.history_missing == (item["question_type"] == "follow_up" and not item.get("history"))


def test_canonical_json_is_sorted_compact_and_not_ascii_escaped():
    assert canonical_json({"b": "Đ", "a": 1}) == '{"a":1,"b":"Đ"}'.encode("utf-8")


def test_the_plan_sends_each_items_id_as_question_id_and_the_stage_cache_flag_only_on_request():
    off, on = _plan("smoke"), _plan("smoke", stage_cache=True)

    assert all(i.body["stage_cache"] is False for i in off.items)
    assert all(i.body["stage_cache"] is True for i in on.items)
    assert {i.question_id for i in on.items} == {i.body["question_id"] for i in on.items}
    assert [i.question_id for i in off.items] == [i.question_id for i in on.items]


def _eval_mode_ids(plan):
    return {i.question_id for i in plan.items if "eval_mode" in i.body}


@pytest.mark.parametrize("tier, expected", [("dev", 54), ("test", 116)])
def test_eval_mode_goes_to_exactly_the_civil_family_tf_mc_items(tier, expected):
    plan = _plan(tier, sm2_override=True)
    items = json.loads((REAL_QUESTIONS / f"{tier}.json").read_text(encoding="utf-8"))
    want = {
        i["id"] for i in items
        if i["answer_type"] in ("true_false", "multiple_choice")
        and i["domain"] in ("dan_su", "hon_nhan_gia_dinh")
    }

    assert len(want) == expected
    assert _eval_mode_ids(plan) == want
    assert _eval_mode_ids(_plan(tier)) == want  # the SM-2 override adds none


def test_a_retrieval_only_plan_sends_no_eval_mode():
    assert _eval_mode_ids(_plan("retrieval_gate")) == set()
    assert _eval_mode_ids(_plan("dev", retrieval_only=True)) == set()


def test_eval_mode_shapes_and_every_body_validates_against_the_contract():
    plan = _plan("dev")
    bodies = {i.question_id: i.body for i in plan.items}
    assert bodies["alqac_0014"]["eval_mode"] == {
        "options": [{"key": "Đúng", "text": "Đúng"}, {"key": "Sai", "text": "Sai"}]
    }
    options = bodies["alqac_0154"]["eval_mode"]["options"]
    assert [o["key"] for o in options] == ["A", "B", "C", "D"]
    assert options[3]["text"].startswith("Chính phủ không có quyền")
    for body in bodies.values():
        AskRequest.model_validate(body)


def test_stop_after_rerank_plan_cuts_every_item_after_rerank_without_eval_mode():
    plan = _plan("dev", stop_after="rerank", sm2_override=True)

    assert len(plan.items) == 527 and plan.llm_ids == ()
    assert all(i.body["stop_after"] == "rerank" and "eval_mode" not in i.body for i in plan.items)
    assert plan.retrieval_only is True and plan.sm2_override is False


def test_an_unsupported_stop_after_is_rejected():
    with pytest.raises(ValueError):
        _plan("dev", stop_after="context")
