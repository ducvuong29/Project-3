import copy
from collections import Counter

from schema import validate_dataset, validate_question
from split import split_questions

EV = [{"file": "a.pdf", "law_id": "05/2022/QH15", "article_id": "15", "start_page": 3, "end_page": 4}]


def q(**kw):
    base = {"id": "q1", "question": "Câu hỏi?", "answer": "Đúng", "answer_type": "true_false",
            "evidence": copy.deepcopy(EV), "question_type": "alqac", "source": "alqac_2023_train",
            "split": "dev", "notes": ""}
    base.update(kw)
    return base


def test_valid_question():
    assert validate_question(q()) == []
    assert validate_question(q(answer="B", answer_type="multiple_choice", choices={"A": "x", "B": "y"})) == []
    assert validate_question(q(answer="", answer_type="unanswerable", question_type="unanswerable",
                               evidence=[])) == []
    assert validate_question(q(question_type="follow_up", answer_type="free_text", answer="Có",
                               history=[{"question": "Trước?", "answer": "Ừ"}])) == []


def test_invalid_questions():
    def has(errs, text):
        return any(text in e for e in errs)

    assert has(validate_question(q(evidence=[])), "evidence is required")
    assert has(validate_question(q(answer="Yes")), "true_false answer")
    assert has(validate_question(q(answer="E", answer_type="multiple_choice", choices={"A": "x"})), "not a key")
    assert has(validate_question(q(answer_type="multiple_choice", answer="A")), "requires non-empty 'choices'")
    assert has(validate_question(q(split="train")), "split 'train'")
    assert has(validate_question(q(question_type="foo")), "question_type 'foo'")
    assert has(validate_question(q(evidence=[dict(EV[0], start_page=5, end_page=4)])), "invalid page range")
    assert has(validate_question(q(evidence=[dict(EV[0], start_page="3")])), "start_page must be int")
    assert has(validate_question(q(question_type="follow_up")), "requires non-empty 'history'")
    assert has(validate_question(q(question_type="compare")), "at least 2 different articles")
    assert has(validate_question(q(answer_type="unanswerable", evidence=[])), "both be 'unanswerable'")
    bad = q()
    del bad["notes"]
    assert has(validate_question(bad), "missing field 'notes'")
    assert has(validate_question(q(extra=1)), "unknown fields")


def test_duplicate_ids():
    errs = validate_dataset([q(), q()])
    assert any("duplicate id" in e for e in errs)


def make_pool():
    qs = [q(id=f"a{i}") for i in range(30)]
    qs += [q(id=f"t{i}", question_type="table") for i in range(9)]
    qs += [q(id=f"conv{i}#{t}", question_type="follow_up", answer_type="free_text", answer="x",
             history=[{"question": "h"}]) for i in range(6) for t in range(2)]
    for x in qs:
        x.pop("split")
    return qs


def test_split_deterministic_and_stratified():
    pool = make_pool()
    a = split_questions(pool, dev_ratio=1 / 3, seed=7)
    b = split_questions(list(reversed(pool)), dev_ratio=1 / 3, seed=7)
    assert {x["id"]: x["split"] for x in a} == {x["id"]: x["split"] for x in b}  # order-independent
    c = Counter((x["question_type"], x["split"]) for x in a)
    assert (c[("alqac", "dev")], c[("alqac", "test")]) == (10, 20)
    assert (c[("table", "dev")], c[("table", "test")]) == (3, 6)
    assert (c[("follow_up", "dev")], c[("follow_up", "test")]) == (4, 8)  # 2 of 6 conversations x 2 turns
    # conversation turns stay together
    conv = {}
    for x in a:
        if "#" in x["id"]:
            conv.setdefault(x["id"].split("#")[0], set()).add(x["split"])
    assert all(len(s) == 1 for s in conv.values())
    assert validate_dataset(a) == []
    # a different seed gives a different split
    d = split_questions(pool, dev_ratio=1 / 3, seed=8)
    assert [x["split"] for x in a] != [x["split"] for x in d]


# ---- eval v2 schema extensions ------------------------------------------------------------

def has(errs, text):
    return any(text in e for e in errs)


def part(pid, answerable, **kw):
    p = {"part_id": pid, "answerable": answerable, "answer": "x", "key_facts": ["k"],
         "evidence": copy.deepcopy(EV) if answerable else []}
    p.update(kw)
    return p


def partial_q(**kw):
    base = q(id="p1", question_type="partial", answer_type="free_text", answer="x",
             parts=[part("p1", True), part("p2", False)])
    base.update(kw)
    return base


def test_new_question_types_accepted():
    for qt in ("everyday", "version"):
        assert validate_question(q(question_type=qt, answer_type="free_text", answer="x")) == []
    assert validate_question(q(question_type="exception", answer_type="free_text", answer="x",
                               exception_article={"law_id": "05/2022/QH15", "article_id": "16"})) == []
    assert validate_question(partial_q()) == []


def test_optional_v2_fields_accepted():
    ev = dict(copy.deepcopy(EV[0]), clause="2", quote="trích dẫn")
    good = q(evidence=[ev], key_facts=["a"], subtype="x", domain="lao_dong", question_date="2025-06-01",
             distractor_evidence=[dict(ev)], author="a", created="2026-10-16", review_status="needs_human",
             review_log={"reviewer": "pass"}, inspiration_url=None, tags=["t"],
             context_evidence=[dict(ev)], paraphrase_of="src", cluster_id="c1", smoke=True)
    good.pop("paraphrase_of")  # reference checks are tested separately
    assert validate_question(good) == []


def test_partial_rules():
    assert has(validate_question(partial_q(parts=[part("p1", True), part("p2", True)])), "non-answerable part")
    assert has(validate_question(partial_q(parts=[part("p1", False)])), "answerable")
    assert has(validate_question(partial_q(parts=[])), "requires non-empty 'parts'")
    assert has(validate_question(partial_q(parts=[part("p1", True), part("p1", False)])), "duplicate part_id")
    bad = part("p2", False)
    del bad["key_facts"]
    assert has(validate_question(partial_q(parts=[part("p1", True), bad])), "missing 'key_facts'")
    assert has(validate_question(partial_q(parts=[part("p1", True), part("p2", False, evidence=copy.deepcopy(EV))])),
               "evidence must be empty")
    assert has(validate_question(partial_q(parts=[part("p1", True, evidence=[]), part("p2", False)])),
               "answerable but has no evidence")
    assert has(validate_question(q(parts=[part("p1", True), part("p2", False)])), "only allowed for question_type 'partial'")
    # part evidence is validated like normal evidence
    badev = part("p1", True, evidence=[dict(EV[0], start_page=9, end_page=2)])
    assert has(validate_question(partial_q(parts=[badev, part("p2", False)])), "invalid page range")


def test_exception_and_dates_and_status():
    assert has(validate_question(q(question_type="exception")), "requires 'exception_article'")
    assert has(validate_question(q(exception_article={"law_id": "x"})), "exception_article must be")
    assert has(validate_question(q(question_date="2025-13-01")), "not an ISO date")
    assert has(validate_question(q(question_date="1/6/2025")), "not an ISO date")
    assert has(validate_question(q(created="yesterday")), "not an ISO date")
    assert has(validate_question(q(review_status="draft")), "review_status 'draft'")
    for st in ("ai_verified", "needs_human", "human_verified", "pending"):
        assert validate_question(q(review_status=st)) == []
    assert has(validate_question(q(evidence=[dict(EV[0], quote=" ")])), "quote is empty")
    assert has(validate_question(q(evidence=[dict(EV[0], clause=3)])), "clause must be str")
    assert has(validate_question(q(evidence=[dict(EV[0], foo=1)])), "unknown fields")
    assert has(validate_question(q(key_facts="a")), "must be list")


def test_follow_up_first_turn_may_have_empty_history():
    first = q(id="conv1#1", question_type="follow_up", answer_type="free_text", answer="x", history=[])
    assert validate_question(first) == []
    second = q(id="conv1#2", question_type="follow_up", answer_type="free_text", answer="x", history=[])
    assert has(validate_question(second), "requires non-empty 'history'")


def test_paraphrase_references():
    src = q(id="s1", source="self_written", question_type="everyday", answer_type="free_text", answer="x")
    para = dict(src, id="s1p", paraphrase_of="s1")
    assert validate_dataset([src, para]) == []
    assert has(validate_dataset([para]), "not found")
    assert validate_dataset([para], check_refs=False) == []
    alq = q(id="a1")  # source alqac_2023_train
    assert has(validate_dataset([alq, dict(src, id="a1p", paraphrase_of="a1")]), "not self_written")
    assert has(validate_dataset([src, para, dict(src, id="s1pp", paraphrase_of="s1p")]), "itself a paraphrase")
    assert has(validate_dataset([src, dict(para, split="test")]), "different split")
    assert has(validate_question(dict(src, paraphrase_of="s1")), "points to the question itself")
