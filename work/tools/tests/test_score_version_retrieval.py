import json

import pytest

from score_version_retrieval import (main as score_main, normalize_expectation, score_all,
                                     score_item, summarize)

OLD = "33/2005/QH11"
NEW = "91/2015/QH13"


def question(qid="civ-ver-002", must=((NEW, "623"),), forbidden=(OLD,), k=5,
             qtype="version", split="test", extra=None):
    expectation = {
        "k": k,
        "must_include_topk": [{"law_id": law, "article_id": article} for law, article in must],
        "must_not_be_current_in_topk_law_ids": list(forbidden),
        "scoring": "test fixture",
    }
    expectation.update(extra or {})
    return {
        "id": qid,
        "question_type": qtype,
        "split": split,
        "retrieval_expectation": expectation,
    }


def chunk(rank, law, articles, stage="rerank", **extra):
    data = {"chunk_id": f"c{rank}", "law_id": law, "rank": rank,
            "score": 1.0 / rank if rank else 0.0, "stage": stage}
    if articles is not None:
        data["article_ids"] = list(articles)
    data.update(extra)
    if data.get("stage") is None:
        data.pop("stage", None)
    return data


def result(qid="civ-ver-002", chunks=(), citations=None, date_filter=None):
    data = {"question_id": qid, "chunks": list(chunks)}
    if citations is not None:
        data["citations"] = citations
    if date_filter is not None:
        data["date_filter"] = date_filter
    return data


# --------------------------------------------------------------------------- #
# Hit and miss
# --------------------------------------------------------------------------- #
def test_hit_when_all_must_units_are_in_topk():
    q = question(must=((NEW, "623"), (NEW, "429")))
    r = result(chunks=[chunk(1, NEW, ["623"]), chunk(2, NEW, ["429"])])
    act = score_item(q, r)
    assert act["hit"] is True and act["missing"] == [] and act["violations"] == []


def test_one_chunk_covers_every_article_in_article_ids():
    q = question(must=((NEW, "623"), (NEW, "429")))
    act = score_item(q, result(chunks=[chunk(1, NEW, ["623", "429"])]))
    assert act["hit"] is True


def test_miss_when_a_unit_is_outside_topk():
    q = question(must=((NEW, "623"), (NEW, "429")), k=2)
    r = result(chunks=[chunk(1, NEW, ["623"]), chunk(2, NEW, ["999"]), chunk(3, NEW, ["429"])])
    act = score_item(q, r)
    assert act["hit"] is False
    assert act["missing"] == ["91/2015/QH13#429"]


def test_rank_sorting_decides_the_topk():
    q = question(must=((NEW, "623"),), k=1)
    r = result(chunks=[chunk(2, OLD, ["645"]), chunk(1, NEW, ["623"])])  # file order is not rank order
    act = score_item(q, r)
    assert act["hit"] is True and act["violations"] == []


def test_partial_rank_still_sorts_ranked_chunks_first():
    q = question(must=((NEW, "623"),), k=1)
    r = result(chunks=[chunk(2, OLD, ["645"]), chunk(1, NEW, ["623"]), chunk(None, NEW, ["999"])])
    assert score_item(q, r)["hit"] is True


def test_article_ids_are_normalized():
    q = question(must=((NEW, "15"),))
    act = score_item(q, result(chunks=[chunk(1, NEW, ["Điều 15"])]))
    assert act["hit"] is True


def test_article_ids_null_falls_back_to_singular_article_id():
    q = question(must=((NEW, "623"),))
    c = chunk(1, NEW, None)
    c["article_ids"] = None
    c["article_id"] = "623"
    assert score_item(q, result(chunks=[c]))["hit"] is True


# --------------------------------------------------------------------------- #
# Stages (AD-15, addendum E2)
# --------------------------------------------------------------------------- #
def test_mixed_stages_without_stage_is_an_input_error():
    q = question(must=((NEW, "623"),), k=1)
    r = result(chunks=[chunk(1, "1/1", ["9"], stage="dense"),
                       chunk(1, NEW, ["623"], stage="rerank")])
    act = score_item(q, r)
    assert act["hit"] is False and "span stages" in act["error"]
    assert score_item(q, r, stage="rerank")["hit"] is True
    assert score_item(q, r, stage="dense")["hit"] is False


def test_stage_keyed_debug_payload_requires_and_uses_the_stage():
    q = question(must=((NEW, "623"),), k=1)
    r = {"question_id": "civ-ver-002",
         "debug": {"dense": [chunk(1, "1/1", ["9"])],
                   "rerank": [chunk(1, NEW, ["623"])]}}
    without = score_item(q, r)
    assert without["hit"] is False and "keyed by stage" in without["error"]
    assert score_item(q, r, stage="rerank")["hit"] is True
    assert score_item(q, r, stage="dense")["hit"] is False
    assert "no 'fused' list" in score_item(q, r, stage="fused")["error"]


def test_single_stage_is_detected_automatically():
    q = question(must=((NEW, "623"),))
    assert score_item(q, result(chunks=[chunk(1, NEW, ["623"], stage="dense")]))["hit"] is True
    assert score_item(q, result(chunks=[chunk(1, NEW, ["623"], stage=None)]))["hit"] is True


def test_stage_requested_but_chunks_have_no_stage_is_an_error():
    q = question(must=((NEW, "623"),))
    act = score_item(q, result(chunks=[chunk(1, NEW, ["623"], stage=None)]), stage="rerank")
    assert act["hit"] is False and "carry no stage" in act["error"]


# --------------------------------------------------------------------------- #
# Date filter on: top-k law check
# --------------------------------------------------------------------------- #
def test_violation_when_old_law_is_in_topk_with_filter_on():
    r = result(chunks=[chunk(1, NEW, ["623"]), chunk(2, OLD, ["645"])])
    act = score_item(question(), r)
    assert act["hit"] is True
    assert [v["where"] for v in act["violations"]] == ["topk"]
    assert act["violations"][0]["law_id"] == OLD


def test_filter_on_does_not_read_citations():
    r = result(chunks=[chunk(1, NEW, ["623"])], citations=[{"law_id": OLD, "article_id": "645"}])
    act = score_item(question(), r)
    assert act["violations"] == []


def test_filter_on_ignores_old_law_outside_topk():
    r = result(chunks=[chunk(1, NEW, ["623"]), chunk(2, "1/1", ["1"]), chunk(3, OLD, ["645"])])
    act = score_item(question(k=2), r)
    assert act["violations"] == []


# --------------------------------------------------------------------------- #
# Date filter off: citation check
# --------------------------------------------------------------------------- #
def test_violation_when_old_law_is_cited_without_version_note():
    r = result(chunks=[chunk(1, NEW, ["623"])],
               citations=[{"law_id": NEW, "article_id": "623"},
                          {"law_id": OLD, "article_id": "645"}],
               date_filter=False)
    act = score_item(question(), r)
    assert [v["where"] for v in act["violations"]] == ["citation"]


def test_version_note_allows_the_old_law_citation():
    r = result(chunks=[chunk(1, NEW, ["623"])],
               citations=[{"law_id": OLD, "article_id": "645", "version_note": True}],
               date_filter=False)
    assert score_item(question(), r)["violations"] == []


def test_version_note_string_false_is_not_a_version_note():
    r = result(chunks=[chunk(1, NEW, ["623"])],
               citations=[{"law_id": OLD, "article_id": "645", "version_note": "false"}],
               date_filter=False)
    assert score_item(question(), r)["violations"]


def test_version_note_bad_type_is_an_input_error():
    r = result(chunks=[chunk(1, NEW, ["623"])],
               citations=[{"law_id": OLD, "article_id": "645", "version_note": 0}],
               date_filter=False)
    act = score_item(question(), r)
    assert act["hit"] is False and "version_note" in act["error"]


def test_filter_off_does_not_check_topk_chunks():
    r = result(chunks=[chunk(1, NEW, ["623"]), chunk(2, OLD, ["645"])],
               citations=[{"law_id": NEW, "article_id": "623"}],
               date_filter=False)
    assert score_item(question(), r)["violations"] == []


def test_filter_off_without_citations_is_an_input_error():
    r = result(chunks=[chunk(1, NEW, ["623"])], date_filter=False)
    act = score_item(question(), r)
    assert act["error"] is not None and "citations" in act["error"]

    summary = summarize([act])
    assert summary["errors"] == 1 and summary["hit"] == 0 and summary["violation_questions"] == 0


@pytest.mark.parametrize("bad_citations", [None, {}, "abc"])
def test_filter_off_with_non_list_citations_is_an_input_error(bad_citations):
    r = result(chunks=[chunk(1, NEW, ["623"])], date_filter=False)
    r["citations"] = bad_citations
    act = score_item(question(), r)
    assert act["hit"] is False and "citations" in act["error"]


@pytest.mark.parametrize("bad_entry", ["oops", None, ["nested"]])
def test_filter_off_with_non_object_citation_entry_is_an_input_error(bad_entry):
    r = result(chunks=[chunk(1, NEW, ["623"])], date_filter=False)
    r["citations"] = [{"law_id": NEW, "article_id": "623"}, bad_entry]
    act = score_item(question(), r)
    assert act["hit"] is False and "citations" in act["error"]


def test_filter_off_with_empty_citations_is_valid():
    r = result(chunks=[chunk(1, NEW, ["623"])], citations=[], date_filter=False)
    act = score_item(question(), r)
    assert act["error"] is None and act["violations"] == []


def test_legacy_old_law_needs_version_note_in_citations():
    q = question(must=((OLD, "136"),), forbidden=(), k=10,
                 extra={"old_law_allowed_only_with_version_note": True,
                        "required_expired_flag": {"law_id": OLD}})
    without = score_item(q, result(citations=[{"law_id": OLD, "article_id": "136"}],
                                   date_filter=False))
    assert [v["where"] for v in without["violations"]] == ["citation"]
    with_note = score_item(q, result(
        citations=[{"law_id": OLD, "article_id": "136", "version_note": True}],
        date_filter=False))
    assert with_note["violations"] == []


# --------------------------------------------------------------------------- #
# Strict boolean parsing
# --------------------------------------------------------------------------- #
def test_date_filter_null_uses_the_default():
    q = question(must=((NEW, "623"),))
    r = result(chunks=[chunk(1, NEW, ["623"])], citations=[])
    r["date_filter"] = None
    act = score_item(q, r, default_date_filter=True)
    assert act["date_filter"] is True and act["error"] is None


@pytest.mark.parametrize("value,expected", [("false", False), ("true", True)])
def test_date_filter_accepts_boolean_strings(value, expected):
    q = question(must=((NEW, "623"),))
    r = result(chunks=[chunk(1, NEW, ["623"])], citations=[])
    r["date_filter"] = value
    act = score_item(q, r, default_date_filter=not expected)
    assert act["date_filter"] is expected


@pytest.mark.parametrize("value", [0, 1, {}, "yes"])
def test_date_filter_rejects_other_types(value):
    q = question(must=((NEW, "623"),))
    r = result(chunks=[chunk(1, NEW, ["623"])], citations=[])
    r["date_filter"] = value
    act = score_item(q, r)
    assert act["hit"] is False and "date_filter" in act["error"]


# --------------------------------------------------------------------------- #
# Malformed expectations and duplicate results (M3)
# --------------------------------------------------------------------------- #
def test_empty_must_list_is_an_error_not_a_hit():
    q = question(must=())
    act = score_item(q, None)
    assert act["hit"] is False and act["missing_result"] is True
    assert "empty" in act["error"]


def test_malformed_must_unit_is_an_error():
    q = question()
    q["retrieval_expectation"]["must_include_topk"] = [{"law_id": NEW}]
    act = score_item(q, None)
    assert act["hit"] is False and "needs law_id and article_id" in act["error"]


def test_must_list_as_string_is_an_error():
    q = question()
    q["retrieval_expectation"]["must_include_topk"] = "not-a-list"
    act = score_item(q, None)
    assert act["hit"] is False and "must be a list" in act["error"]


@pytest.mark.parametrize("bad_k", [0, -1, "5", True])
def test_invalid_k_is_an_error(bad_k):
    q = question(k=bad_k)
    act = score_item(q, result(chunks=[chunk(1, NEW, ["623"])]))
    assert act["hit"] is False and "k must be a positive integer" in act["error"]


def test_non_object_expectation_is_an_error_in_score_all():
    q = {"id": "bad", "question_type": "version", "retrieval_expectation": "oops"}
    acts = score_all([q], [])
    assert len(acts) == 1 and "retrieval_expectation must be an object" in acts[0]["error"]


def test_duplicate_result_qid_is_an_error():
    q = question()
    results = [result(chunks=[chunk(1, NEW, ["623"])]),
               result(chunks=[chunk(1, NEW, ["623"])])]
    acts = score_all([q], results)
    assert acts[0]["hit"] is False and "duplicate result" in acts[0]["error"]


# --------------------------------------------------------------------------- #
# Legacy fields and selection
# --------------------------------------------------------------------------- #
def test_legacy_expectation_fields_are_aliases():
    q = {"id": "w3-ver-001", "question_type": "version", "split": "test",
         "retrieval_expectation": {"k": 10,
                                   "must_include": [{"law_id": NEW, "article_id": "623"}],
                                   "must_not_appear_as_current": [{"law_id": OLD, "article_id": "645"}]}}
    spec = normalize_expectation(q["retrieval_expectation"])
    assert spec["k"] == 10 and spec["must"] == [("91/2015/QH13", "623")]
    assert spec["forbidden"] == ["33/2005/QH11"]

    act = score_item(q, result(chunks=[chunk(1, NEW, ["623"]), chunk(2, OLD, ["645"])]))
    assert act["hit"] is True and act["violations"]


def test_missing_result_is_scored_as_a_miss():
    acts = score_all([question()], [])
    assert acts[0]["hit"] is False and acts[0]["missing_result"] is True
    summary = summarize(acts)
    assert summary["miss"] == 1 and summary["missing_results"] == 1


def test_only_version_questions_are_scored_by_default():
    questions = [question(qid="v", qtype="version"), question(qid="p", qtype="partial")]
    results = [result("v", [chunk(1, NEW, ["623"])]), result("p", [chunk(1, NEW, ["623"])])]

    acts = score_all(questions, results)
    assert [act["question_id"] for act in acts] == ["v"]

    acts = score_all(questions, results, all_types=True)
    assert [act["question_id"] for act in acts] == ["v", "p"]


def test_split_filter():
    questions = [question(qid="dev1", split="dev"), question(qid="test1", split="test")]
    acts = score_all(questions, [], split="dev")
    assert [act["question_id"] for act in acts] == ["dev1"]


def test_item_date_filter_overrides_the_run_default():
    r = result(chunks=[chunk(1, NEW, ["623"])], citations=[{"law_id": OLD, "article_id": "645"}],
               date_filter=False)
    act = score_item(question(), r, default_date_filter=True)
    assert act["date_filter"] is False and act["violations"]


def test_override_wins_over_the_item_flag():
    r = result(chunks=[chunk(1, NEW, ["623"]), chunk(2, OLD, ["645"])],
               citations=[{"law_id": NEW, "article_id": "623"}], date_filter=False)
    act = score_item(question(), r, date_filter_override=True)
    assert act["date_filter"] is True and [v["where"] for v in act["violations"]] == ["topk"]


def test_result_aliases_qid_retrieved_and_cited():
    r = {"qid": "civ-ver-002", "retrieved": [chunk(1, NEW, ["623"])],
         "cited": [{"law_id": OLD, "article_id": "645"}]}
    r["date_filter"] = False
    act = score_item(question(), r)
    assert act["hit"] is True and [v["where"] for v in act["violations"]] == ["citation"]


def test_answer_level_fields_are_reported_as_unscored():
    q = question(extra={"answer_text_must_contain": ["01/01/2017"],
                        "old_law_allowed_only_with_version_note": True,
                        "required_expired_flag": {"law_id": OLD}})
    act = score_item(q, result(chunks=[chunk(1, NEW, ["623"])], citations=[],
                               date_filter=False))
    assert set(act["unscored_answer_fields"]) == {"answer_text_must_contain",
                                                  "required_expired_flag"}
    assert summarize([act])["items_with_unscored_answer_fields"] == 1


def test_summary_counts():
    q_hit = question("hit")
    q_miss = question("miss")
    q_bad = question("bad")
    results = [result("hit", [chunk(1, NEW, ["623"])], citations=[]),
               result("miss", [chunk(1, NEW, ["999"])], citations=[]),
               result("bad", [chunk(1, NEW, ["623"])])]  # filter off + no citations -> error
    acts = [score_item(q_hit, results[0], date_filter_override=False),
            score_item(q_miss, results[1], date_filter_override=False),
            score_item(q_bad, results[2], date_filter_override=False)]
    summary = summarize(acts)
    assert summary == {
        "items": 3, "scored": 2, "hit": 1, "miss": 1,
        "violation_questions": 0, "violation_occurrences": 0, "clean": 1,
        "missing_results": 0, "errors": 1, "items_with_unscored_answer_fields": 0,
        "by_question_type": {"version": {"items": 3, "hit": 1, "miss": 1,
                                         "violation_questions": 0, "missing_results": 0,
                                         "errors": 1, "items_with_unscored_answer_fields": 0}},
    }


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def write_run(tmp_path, questions, results_doc, name="results.json"):
    qpath = tmp_path / "questions.json"
    rpath = tmp_path / name
    qpath.write_text(json.dumps(questions, ensure_ascii=False), encoding="utf-8")
    rpath.write_text(json.dumps(results_doc, ensure_ascii=False), encoding="utf-8")
    return qpath, rpath


def test_cli_end_to_end(tmp_path, capsys):
    qpath, rpath = write_run(
        tmp_path, [question()],
        {"date_filter": True,
         "questions": [result(chunks=[chunk(1, NEW, ["623"]), chunk(2, OLD, ["645"])])]})
    out = tmp_path / "report.json"
    rc = score_main(["--questions", str(qpath), "--results", str(rpath), "--json-out", str(out)])
    assert rc == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["summary"]["hit"] == 1 and report["summary"]["violation_questions"] == 1
    assert report["items"][0]["question_id"] == "civ-ver-002"
    assert "violation: 33/2005/QH11 in topk" in capsys.readouterr().out


def test_cli_mixed_stages_requires_stage(tmp_path):
    qpath, rpath = write_run(
        tmp_path, [question(must=((NEW, "623"),), k=1)],
        {"date_filter": True,
         "questions": [result(chunks=[chunk(1, "1/1", ["9"], stage="dense"),
                                      chunk(1, NEW, ["623"], stage="rerank")])]})
    assert score_main(["--questions", str(qpath), "--results", str(rpath)]) == 1
    out = tmp_path / "report.json"
    assert score_main(["--questions", str(qpath), "--results", str(rpath),
                       "--stage", "rerank", "--json-out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["summary"]["hit"] == 1


def test_cli_filter_off_requires_citations(tmp_path):
    qpath, rpath = write_run(
        tmp_path, [question()],
        {"date_filter": False, "questions": [result(chunks=[chunk(1, NEW, ["623"])])]})
    assert score_main(["--questions", str(qpath), "--results", str(rpath)]) == 1


def test_cli_date_filter_override(tmp_path):
    qpath, rpath = write_run(
        tmp_path, [question()],
        {"date_filter": True,
         "questions": [result(chunks=[chunk(1, NEW, ["623"])],
                              citations=[{"law_id": OLD, "article_id": "645"}])]})
    out = tmp_path / "report.json"
    rc = score_main(["--questions", str(qpath), "--results", str(rpath),
                     "--date-filter", "off", "--json-out", str(out)])
    assert rc == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["items"][0]["date_filter"] is False
    assert report["summary"]["violation_questions"] == 1


def test_cli_non_object_result_item_fails(tmp_path, capsys):
    qpath = tmp_path / "questions.json"
    qpath.write_text(json.dumps([question()]), encoding="utf-8")
    rpath = tmp_path / "results.json"
    rpath.write_text(json.dumps({"questions": ["oops"]}), encoding="utf-8")
    rc = score_main(["--questions", str(qpath), "--results", str(rpath)])
    assert rc == 1
    out = capsys.readouterr().out
    assert "error:" in out and "not an object" in out


def test_cli_missing_results_file(tmp_path, capsys):
    qpath = tmp_path / "questions.json"
    qpath.write_text(json.dumps([question()]), encoding="utf-8")
    rc = score_main(["--questions", str(qpath), "--results", str(tmp_path / "nope.json")])
    assert rc == 1
    assert "error:" in capsys.readouterr().out


def test_load_results_jsonl_defaults_filter_on(tmp_path):
    qpath = tmp_path / "questions.json"
    qpath.write_text(json.dumps([question()]), encoding="utf-8")
    rpath = tmp_path / "results.jsonl"
    rpath.write_text(json.dumps(result(chunks=[chunk(1, NEW, ["623"]),
                                               chunk(2, OLD, ["645"])])), encoding="utf-8")
    out = tmp_path / "report.json"
    assert score_main(["--questions", str(qpath), "--results", str(rpath),
                       "--json-out", str(out)]) == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["items"][0]["date_filter"] is True
    assert report["summary"]["violation_questions"] == 1
