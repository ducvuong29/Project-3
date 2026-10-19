import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "eval_v2"))
from cluster_lib import build_clusters, near_duplicate_pairs  # noqa: E402


def item(i, text="câu hỏi khác nhau " * 3, arts=(), **kw):
    q = {"id": i, "question": text, "evidence": [{"law_id": l, "article_id": a} for l, a in arts]}
    q.update(kw)
    return q


def same(cl, *ids):
    return len({cl[i] for i in ids}) == 1


def test_shared_gold_article_links_and_unrelated_does_not():
    qs = [item("a", "alpha beta gamma", [("91/2015/QH13", "468")]),
          item("b", "delta epsilon zeta", [(" 91/2015/qh13", "Điều 468")]),
          item("c", "eta theta iota", [("91/2015/QH13", "469")])]
    cl, merges = build_clusters(qs)
    assert same(cl, "a", "b") and not same(cl, "a", "c")
    assert merges["a_shared_gold_article"] == 1


def test_parts_and_exception_article_count_as_gold():
    p = item("p", "mot hai ba", question_type="partial", parts=[{"evidence": [{"law_id": "L", "article_id": "1"}]}])
    e = item("e", "bon nam sau", exception_article={"law_id": "L", "article_id": "1"})
    assert same(build_clusters([p, e])[0], "p", "e")


def test_paraphrase_conversation_near_duplicate_and_original_id():
    qs = [item("s", "mot cau hoi ve lai suat"), item("s-p", "tu khac hoan toan", paraphrase_of="s"),
          item("conv1#1", "xin chao ban"), item("conv1#2", "toi muon hoi them"),
          item("n1", "mot hai ba bon nam sau bay tam chin muoi"), item("n2", "mot hai ba bon nam sau bay tam chin muoi"),
          item("o1", "x y z", provenance={"alqac_refs": ["ALQAC_2023/train#DS-1"]}),
          item("o2", "k l m", provenance={"alqac_refs": ["ALQAC_2023/train#DS-1"]}),
          item("lone", "rieng le mot minh")]
    cl, merges = build_clusters(qs)
    assert same(cl, "s", "s-p") and same(cl, "conv1#1", "conv1#2") and same(cl, "n1", "n2") and same(cl, "o1", "o2")
    assert not same(cl, "lone", "s")
    assert {"b_paraphrase_of", "c_conversation", "d_near_duplicate_text", "e_same_alqac_original_id"} <= set(merges)


def test_near_duplicate_threshold():
    a = item("a", "mot hai ba bon nam sau bay tam chin muoi")  # 10 tokens
    b = item("b", "mot hai ba bon nam sau bay tam chin muoi mot muoi")  # +1 new token -> 10/11 = 0.91
    c = item("c", "mot hai ba bon nam sau bay tam xx yy zz")  # 8 common of 12 -> 0.67
    pairs = {(x, y) for x, y, _ in near_duplicate_pairs([a, b, c])}
    assert pairs == {("a", "b")}
