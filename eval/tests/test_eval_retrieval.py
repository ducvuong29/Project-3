"""Promoted retrieval scorer tests (Story 3.1).

Copied from ``work/tools/tests/test_eval_retrieval.py`` (which stays untouched) minus the
``load_zalo_vire`` case, plus the article-mode ``retrieval_metrics`` contract and the
page-mode "diagnostic" label.
"""

import importlib.util
import json
import math
import sys
from pathlib import Path

import pytest

from eval_retrieval import (covers, evaluate, filter_run_stage, has_article_chunks, load_qrels,
                            load_run, main as eval_main, mcnemar, mean_metrics, paired_bootstrap,
                            query_metrics, read_json_or_jsonl, retrieval_metrics)
from rag.text import norm_article_id

L2 = lambda r: 1 / math.log2(r + 1)  # noqa: E731

WORK_TOOLS = Path(__file__).resolve().parents[2] / "work" / "tools"


def _load_work_scorer():
    """Load the untouched ``work/tools`` scorer under a distinct module name."""
    name = "work_eval_retrieval_under_test"
    spec = importlib.util.spec_from_file_location(name, WORK_TOOLS / "eval_retrieval.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(WORK_TOOLS))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(WORK_TOOLS))
    return module


def test_text_metrics_hand_computed():
    # gold {d1, d2}; ranking: x, d2, y, d1
    m = query_metrics(["x", "d2", "y", "d1"], ["d1", "d2"], k=3, mode="text")
    assert m["hit"] == 1 and m["recall"] == 0.5 and m["mrr"] == 0.5
    assert m["ndcg"] == pytest.approx(L2(2) / (L2(1) + L2(2)))  # 0.6309/1.6309 = 0.3869
    m = query_metrics(["x", "d2", "y", "d1"], ["d1", "d2"], k=4, mode="text")
    assert m["recall"] == 1.0
    assert m["ndcg"] == pytest.approx((L2(2) + L2(4)) / (L2(1) + L2(2)))
    m = query_metrics(["x", "y"], ["d1"], k=2, mode="text")
    assert m == {"hit": 0.0, "recall": 0.0, "mrr": 0.0, "ndcg": 0.0}


def test_pdf_overlap_and_no_double_counting():
    gold = [{"file": "a.pdf", "start_page": 3, "end_page": 4},
            {"file": "b.pdf", "start_page": 10, "end_page": 10}]
    ranked = [{"file": "a.pdf", "page": 2},                    # no overlap
              {"file": "a.pdf", "page": 4},                    # covers unit 0 (rank 2)
              {"file": "a.pdf", "start_page": 3, "end_page": 3},  # unit 0 again: no extra gain
              {"file": "b.pdf", "page": 9},                    # wrong page
              {"file": "c.pdf", "page": 10},                   # wrong file
              {"file": "b.pdf", "start_page": 9, "end_page": 11}]  # covers unit 1 (rank 6)
    m5 = query_metrics(ranked, gold, k=5, mode="pdf")
    assert (m5["hit"], m5["recall"], m5["mrr"]) == (1.0, 0.5, 0.5)
    assert m5["ndcg"] == pytest.approx(L2(2) / (L2(1) + L2(2)))
    m6 = query_metrics(ranked, gold, k=6, mode="pdf")
    assert m6["recall"] == 1.0
    assert m6["ndcg"] == pytest.approx((L2(2) + L2(6)) / (L2(1) + L2(2)))


def test_mean_with_missing_query():
    gold = {"q1": ["d1"], "q2": ["d2"]}
    per = evaluate({"q1": ["d1"]}, gold, k=1, mode="text")  # q2 missing -> 0
    assert mean_metrics(per) == {"hit": 0.5, "recall": 0.5, "mrr": 0.5, "ndcg": 0.5}


def test_mcnemar_exact():
    a = [1, 1, 1, 1, 0, 0, 1, 1]
    b = [0, 0, 0, 1, 0, 1, 1, 1]
    r = mcnemar(a, b)
    assert (r["a_only"], r["b_only"]) == (3, 1)
    assert r["p_value"] == pytest.approx(2 * (1 + 4) / 16)  # 0.625
    assert mcnemar([1, 0], [1, 0])["p_value"] == 1.0


def test_paired_bootstrap():
    a = [0.0] * 50 + [1.0] * 50
    same = paired_bootstrap(a, a, n_resamples=500)
    assert same["diff"] == 0 and same["ci_low"] == 0 and same["ci_high"] == 0 and same["p_value"] == 1.0
    b = [1.0] * 100  # B fixes all 50 misses
    r = paired_bootstrap(a, b, n_resamples=2000, seed=1)
    assert r["diff"] == pytest.approx(0.5)
    assert 0.35 < r["ci_low"] < 0.5 < r["ci_high"] < 0.65
    assert r["p_value"] < 0.01
    assert paired_bootstrap(a, b, 300, seed=3) == paired_bootstrap(a, b, 300, seed=3)  # deterministic


def test_cli_pdf_mode_and_trec(tmp_path, capsys):
    qs = [{"id": "q1", "split": "test", "evidence": [{"file": "a.pdf", "law_id": "x", "article_id": "1",
                                                      "start_page": 1, "end_page": 2}]},
          {"id": "q2", "split": "test", "evidence": [{"file": "a.pdf", "law_id": "x", "article_id": "2",
                                                      "start_page": 5, "end_page": 5}]},
          {"id": "q3", "split": "dev", "evidence": []}]
    (tmp_path / "gold.jsonl").write_text("\n".join(json.dumps(x) for x in qs), encoding="utf-8")
    run_a = [{"qid": "q1", "ranked": [{"file": "a.pdf", "page": 2}]},
             {"qid": "q2", "ranked": [{"file": "a.pdf", "page": 1}]}]
    run_b = [{"qid": "q1", "ranked": [{"file": "a.pdf", "page": 2}]},
             {"qid": "q2", "ranked": [{"file": "a.pdf", "page": 5}]}]
    for name, run in (("a.jsonl", run_a), ("b.jsonl", run_b)):
        (tmp_path / name).write_text("\n".join(json.dumps(x) for x in run), encoding="utf-8")
    gold, mode = load_qrels(tmp_path / "gold.jsonl", split="test")
    assert mode == "pdf" and set(gold) == {"q1", "q2"}
    rc = eval_main(["--qrels", str(tmp_path / "gold.jsonl"), "--split", "test", "--run", str(tmp_path / "a.jsonl"),
                    "--run-b", str(tmp_path / "b.jsonl"), "--k", "1", "--bootstrap", "200",
                    "--json-out", str(tmp_path / "res.json")])
    assert rc == 0
    res = json.loads((tmp_path / "res.json").read_text())
    assert res["runs"]["A"]["1"]["hit"] == 0.5 and res["runs"]["B"]["1"]["hit"] == 1.0
    assert res["compare"]["1"]["mcnemar_hit"]["b_only"] == 1

    out = capsys.readouterr().out
    assert "mode=pdf (diagnostic)" in out
    assert "not Recall@k" in out
    assert "@1   A (diagnostic):" in out

    (tmp_path / "run.trec").write_text("q1 Q0 d2 2 0.5 bm25\nq1 Q0 d1 1 0.9 bm25\n")
    assert load_run(tmp_path / "run.trec") == {"q1": ["d1", "d2"]}


def test_retrieval_metrics_equals_the_work_tool_on_the_same_inputs(tmp_path):
    work = _load_work_scorer()
    gold = {"q1": [{"law_id": "91/2015/QH13", "article_id": "623"},
                   {"law_id": "33/2005/QH11", "article_id": "645"}],
            "q2": [{"law_id": "45/2019/QH14", "article_id": "15a"}]}
    run = {"q1": [{"law_id": "91/2015/QH13", "article_ids": ["623"]},
                  {"law_id": "91/2015/QH13", "article_ids": ["429"]},
                  {"law_id": "33/2005/QH11", "article_ids": ["645"]}],
           "q2": []}
    for k in (1, 5):
        assert retrieval_metrics(run, gold, k) == work.evaluate(run, gold, k, "article")

    evidence = [
        {"id": "q1",
         "evidence": [{"law_id": "91/2015/QH13", "article_id": "623"}],
         "parts": [{"evidence": [{"law_id": "33/2005/QH11", "article_id": "645"}]}]},
        {"id": "q2", "evidence": []},
    ]
    (tmp_path / "gold.jsonl").write_text(
        "\n".join(json.dumps(item) for item in evidence), encoding="utf-8")
    assert load_qrels(tmp_path / "gold.jsonl", mode="article") == work.load_qrels(
        tmp_path / "gold.jsonl", mode="article")


def test_clause_suffix_normalizer_divergence_is_pinned():
    work = _load_work_scorer()
    assert norm_article_id("Điều 5 khoản 2") == "5"
    assert work.norm_article_id("Điều 5 khoản 2") == "5 khoản 2"


def test_retrieval_metrics_is_article_mode_at_five_by_default():
    gold = {"q1": [{"law_id": "91/2015/QH13", "article_id": "623"}]}
    run = {"q1": [{"law_id": "91/2015/QH13", "article_ids": ["623"], "rank": 1, "stage": "rerank"}]}
    assert retrieval_metrics(run, gold) == evaluate(run, gold, 5, "article")
    assert retrieval_metrics(run, gold)["q1"]["hit"] == 1.0


def test_retrieval_metrics_counts_a_gold_pair_in_any_top_five_chunk():
    gold = {"q1": [{"law_id": "91/2015/QH13", "article_id": "623"}]}
    filler = [{"law_id": "x", "article_ids": [str(i)]} for i in range(4)]
    hit_at_five = {"q1": filler + [{"law_id": " 91/2015/qh13 ", "article_ids": ["623"]}]}
    assert retrieval_metrics(hit_at_five, gold)["q1"]["hit"] == 1.0
    assert retrieval_metrics(hit_at_five, gold)["q1"]["mrr"] == pytest.approx(1 / 5)
    hit_at_six = {"q1": filler + [{"law_id": "x", "article_ids": ["6"]},
                                  {"law_id": "91/2015/QH13", "article_ids": ["623"]}]}
    assert retrieval_metrics(hit_at_six, gold)["q1"]["hit"] == 0.0
    assert retrieval_metrics(hit_at_six, gold)["q1"]["recall"] == 0.0


def test_article_metrics_count_distinct_gold_articles():
    gold = [{"law_id": "91/2015/QH13", "article_id": "623"},
            {"law_id": "91/2015/QH13", "article_id": "429"},
            {"law_id": "33/2005/QH11", "article_id": "645"}]
    ranked = [{"law_id": "91/2015/QH13", "article_ids": ["623", "429"]},
              {"law_id": "1/1", "article_ids": ["1"]}]
    m = query_metrics(ranked, gold, k=2, mode="article")
    assert m["hit"] == 1.0 and m["recall"] == pytest.approx(2 / 3) and m["mrr"] == 1.0
    assert m["ndcg"] == pytest.approx(L2(1) / (L2(1) + L2(2)))  # IDCG is cut at k
    # the same pair at another rank does not earn credit twice
    m = query_metrics(ranked + [{"law_id": "91/2015/QH13", "article_ids": ["623"]}], gold, k=3,
                      mode="article")
    assert m["recall"] == pytest.approx(2 / 3)


def test_article_covers_singular_id_and_normalizes():
    unit = {"law_id": "91/2015/QH13", "article_id": "15"}
    assert covers({"law_id": " 91/2015/qh13 ", "article_id": "Điều 15"}, unit, "article")
    assert not covers({"law_id": "91/2015/QH13", "article_id": "16"}, unit, "article")
    assert not covers({"law_id": "33/2005/QH11", "article_ids": ["15"]}, unit, "article")


def test_load_qrels_article_mode_dedupes(tmp_path):
    evidence = {"file": "a.pdf", "law_id": "91/2015/QH13", "article_id": "1",
                "start_page": 1, "end_page": 1}
    qs = [{"id": "q1", "evidence": [evidence, dict(evidence),
                                     {**evidence, "article_id": "2"}]},
          {"id": "q2", "evidence": []}]
    (tmp_path / "gold.jsonl").write_text("\n".join(json.dumps(x) for x in qs), encoding="utf-8")

    gold, mode = load_qrels(tmp_path / "gold.jsonl", mode="article")
    assert mode == "article"
    assert gold == {"q1": [{"law_id": "91/2015/QH13", "article_id": "1"},
                           {"law_id": "91/2015/QH13", "article_id": "2"}]}
    _, mode = load_qrels(tmp_path / "gold.jsonl")  # auto keeps the historical pdf mode
    assert mode == "pdf"
    with pytest.raises(ValueError, match="requested mode 'text' but the qrels are 'pdf'"):
        load_qrels(tmp_path / "gold.jsonl", mode="text")


def test_load_qrels_article_mode_includes_part_evidence(tmp_path):
    qs = [{"id": "q1", "evidence": [{"law_id": "91/2015/QH13", "article_id": "1"}],
           "parts": [{"evidence": [{"law_id": "91/2015/QH13", "article_id": "2"}]}]}]
    (tmp_path / "gold.jsonl").write_text(json.dumps(qs[0]), encoding="utf-8")
    gold, mode = load_qrels(tmp_path / "gold.jsonl", mode="article")
    assert mode == "article"
    assert [u["article_id"] for u in gold["q1"]] == ["1", "2"]


@pytest.mark.parametrize("bad", [
    {"law_id": "91/2015/QH13"},
    {"article_id": "1"},
    "not-an-object",
])
def test_load_qrels_article_mode_rejects_evidence_without_ids(tmp_path, bad):
    qs = [{"id": "q1", "evidence": [bad]}]
    (tmp_path / "gold.jsonl").write_text(json.dumps(qs[0]), encoding="utf-8")
    with pytest.raises(ValueError):
        load_qrels(tmp_path / "gold.jsonl", mode="article")


@pytest.mark.parametrize("value", [3, "not-a-list", None, True])
def test_read_json_or_jsonl_rejects_a_scalar_top_level(tmp_path, value):
    path = tmp_path / "data.json"
    path.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(ValueError, match="top-level JSON must be a list") as caught:
        read_json_or_jsonl(path)
    assert str(path) in str(caught.value)


def test_load_qrels_rejects_non_object_and_idless_items(tmp_path):
    (tmp_path / "gold.jsonl").write_text('"not-an-object"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="must be an object"):
        load_qrels(tmp_path / "gold.jsonl", mode="article")

    (tmp_path / "gold.jsonl").write_text(
        json.dumps({"evidence": [{"law_id": "x", "article_id": "1"}]}), encoding="utf-8")
    with pytest.raises(ValueError, match="no id"):
        load_qrels(tmp_path / "gold.jsonl", mode="article")


def test_article_ids_null_or_empty_falls_back_to_singular_id():
    unit = {"law_id": "91/2015/QH13", "article_id": "623"}
    chunk = {"law_id": "91/2015/QH13", "article_ids": None, "article_id": "623"}
    assert covers(chunk, unit, "article")
    chunk["article_ids"] = []
    assert covers(chunk, unit, "article")
    assert has_article_chunks({"q": [{"law_id": "x", "article_ids": []}]}) is False
    assert has_article_chunks({"q": [{"law_id": "x", "article_ids": [None]}]}) is False
    assert has_article_chunks({"q": [{"law_id": "x", "article_ids": ["1"]}]}) is True
    assert has_article_chunks({"q": [{"law_id": "x", "article_id": "1"}]}) is True


def test_filter_run_stage_never_merges_ranks():
    run = {"q1": [{"law_id": "x", "article_ids": ["1"], "rank": 1, "stage": "dense"},
                  {"law_id": "x", "article_ids": ["2"], "rank": 1, "stage": "rerank"}]}
    with pytest.raises(ValueError, match="span stages"):
        filter_run_stage(run, None)
    rerank = filter_run_stage(run, "rerank")
    assert [c["article_ids"] for c in rerank["q1"]] == [["2"]]
    with pytest.raises(ValueError, match="no chunks at stage"):
        filter_run_stage(run, "fused")
    with pytest.raises(ValueError, match="carry no stage"):
        filter_run_stage({"q1": [{"law_id": "x", "article_ids": ["1"]}]}, "rerank")
    with pytest.raises(ValueError, match="no stage while --stage"):
        filter_run_stage({"q1": [{"law_id": "x", "stage": "dense"},
                                 {"law_id": "x"}]}, "dense")


def test_load_run_rejects_bad_shapes(tmp_path):
    (tmp_path / "run.jsonl").write_text(
        '{"qid": "q1", "ranked": ["a"]}\n{"qid": "q1", "ranked": ["b"]}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate qid"):
        load_run(tmp_path / "run.jsonl")

    (tmp_path / "obj.jsonl").write_text('["not", "an", "object"]\n', encoding="utf-8")
    with pytest.raises(ValueError, match="must be an object"):
        load_run(tmp_path / "obj.jsonl")

    (tmp_path / "null.jsonl").write_text('{"qid": "q1", "ranked": null}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="needs a list"):
        load_run(tmp_path / "null.jsonl")

    (tmp_path / "idless.jsonl").write_text('{"ranked": ["a"]}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="needs a qid/id"):
        load_run(tmp_path / "idless.jsonl")

    (tmp_path / "bad.trec").write_text("q1 Q0 d1 x 0.5 tag\n", encoding="utf-8")
    with pytest.raises(ValueError, match="bad TREC rank"):
        load_run(tmp_path / "bad.trec")


def test_cli_multi_stage_requires_stage_and_selects_one(tmp_path):
    qs = [{"id": "q1", "split": "test",
           "evidence": [{"law_id": "91/2015/QH13", "article_id": "1"}]}]
    run = [{"qid": "q1", "ranked": [
        {"law_id": "91/2015/QH13", "article_ids": ["1"], "rank": 1, "stage": "dense"},
        {"law_id": "91/2015/QH13", "article_ids": ["2"], "rank": 1, "stage": "rerank"}]}]
    (tmp_path / "gold.jsonl").write_text(json.dumps(qs[0]), encoding="utf-8")
    (tmp_path / "run.jsonl").write_text(json.dumps(run[0]), encoding="utf-8")

    assert eval_main(["--qrels", str(tmp_path / "gold.jsonl"), "--split", "test",
                      "--run", str(tmp_path / "run.jsonl"), "--k", "1"]) == 1
    out = tmp_path / "nested" / "res.json"
    rc = eval_main(["--qrels", str(tmp_path / "gold.jsonl"), "--split", "test",
                    "--run", str(tmp_path / "run.jsonl"), "--k", "1",
                    "--stage", "dense", "--json-out", str(out),
                    "--per-query", str(tmp_path / "nested" / "per.csv")])
    assert rc == 0 and out.is_file() and (tmp_path / "nested" / "per.csv").is_file()
    assert json.loads(out.read_text())["runs"]["A"]["1"]["hit"] == 1.0


def test_cli_text_qrels_with_article_run_fails_cleanly(tmp_path, capsys):
    (tmp_path / "gold.jsonl").write_text('{"qid": "q1", "positives": ["d1"]}',
                                        encoding="utf-8")
    (tmp_path / "run.jsonl").write_text(
        json.dumps({"qid": "q1", "ranked": [{"law_id": "x", "article_ids": ["1"]}]}),
        encoding="utf-8")
    rc = eval_main(["--qrels", str(tmp_path / "gold.jsonl"), "--run", str(tmp_path / "run.jsonl"),
                    "--k", "1"])
    assert rc == 1
    assert "requested mode 'article'" in capsys.readouterr().out


def test_cli_rejects_bad_k_and_empty_gold(tmp_path, capsys):
    qs = [{"id": "q1", "split": "test", "evidence": [{"law_id": "x", "article_id": "1"}]}]
    (tmp_path / "gold.jsonl").write_text(json.dumps(qs[0]), encoding="utf-8")
    (tmp_path / "run.jsonl").write_text(json.dumps({"qid": "q1", "ranked": []}), encoding="utf-8")
    assert eval_main(["--qrels", str(tmp_path / "gold.jsonl"), "--run", str(tmp_path / "run.jsonl"),
                      "--k", "0"]) == 1
    assert "positive" in capsys.readouterr().out
    assert eval_main(["--qrels", str(tmp_path / "gold.jsonl"), "--split", "dev",
                      "--run", str(tmp_path / "run.jsonl"), "--run-b", str(tmp_path / "run.jsonl"),
                      "--k", "1"]) == 1
    assert "no gold queries" in capsys.readouterr().out


def test_cli_rejects_non_positive_bootstrap(tmp_path, capsys):
    qs = [{"id": "q1", "split": "test", "evidence": [{"law_id": "x", "article_id": "1"}]}]
    (tmp_path / "gold.jsonl").write_text(json.dumps(qs[0]), encoding="utf-8")
    (tmp_path / "run.jsonl").write_text(json.dumps({"qid": "q1", "ranked": []}), encoding="utf-8")
    for value in ("0", "-1"):
        assert eval_main(["--qrels", str(tmp_path / "gold.jsonl"), "--run",
                          str(tmp_path / "run.jsonl"), "--bootstrap", value]) == 1
        assert "--bootstrap must be positive" in capsys.readouterr().out


def test_cli_auto_selects_article_mode_from_debug_chunks(tmp_path):
    qs = [{"id": "q1", "split": "test",
           "evidence": [{"file": "a.pdf", "law_id": "91/2015/QH13", "article_id": "1",
                         "start_page": 1, "end_page": 1}]}]
    run = [{"qid": "q1", "ranked": [{"chunk_id": "c1", "law_id": "91/2015/QH13",
                                    "article_ids": ["1"], "rank": 1}]}]
    (tmp_path / "gold.jsonl").write_text("\n".join(json.dumps(x) for x in qs), encoding="utf-8")
    (tmp_path / "run.jsonl").write_text("\n".join(json.dumps(x) for x in run), encoding="utf-8")

    rc = eval_main(["--qrels", str(tmp_path / "gold.jsonl"), "--split", "test",
                    "--run", str(tmp_path / "run.jsonl"), "--k", "1",
                    "--json-out", str(tmp_path / "res.json")])
    assert rc == 0
    res = json.loads((tmp_path / "res.json").read_text())
    assert res["mode"] == "article"
    assert res["runs"]["A"]["1"]["hit"] == 1.0
