"""Final question schema of the evaluation dataset + validator.

One question (JSON object):
{
  "id": "alqac23_0001",
  "question": "...",
  "answer": "Đúng",
  "answer_type": "true_false | multiple_choice | free_text | unanswerable",
  "choices": {"A": "...", "B": "..."},            # optional, required for multiple_choice
  "evidence": [{"file": "...pdf", "law_id": "05/2022/QH15", "article_id": "15",
                "start_page": 4, "end_page": 5,
                "clause": "2", "quote": "..."}],  # clause/quote optional; list may be empty only if unanswerable
  "question_type": "alqac | table | follow_up | unanswerable | compare | everyday | partial | version | exception",
  "history": [{"question": "...", "answer": "..."}],  # optional, required for follow_up turns after the first
  "source": "alqac_2023_train | self_written | ...",
  "split": "dev | test",
  "notes": ""
}

Optional fields (eval v2):
  key_facts          list of short strings the answer must contain
  subtype, domain    free strings (stratum label, legal domain)
  question_date      ISO date the question is asked at (frozen items: always set, default 2025-06-01). Effective status of the
                     cited documents is computed relative to it.
  parts              partial items only: [{part_id, answerable, answer, key_facts, evidence}] with >= 1
                     answerable and >= 1 non-answerable part (optional per part: text, context_evidence)
  distractor_evidence  the wrong-version Article (version items)
  exception_article  {law_id, article_id}; required for question_type 'exception'
  paraphrase_of      id of the self-written source question (never an ALQAC question)
  context_evidence, related_evidence   extra evidence lists (not gold)
  author, created (ISO date), review_status (ai_verified | needs_human | human_verified | pending),
  review_log, inspiration_url, tags, standalone_rewrite
  cluster_id, smoke (bool), provenance   written by the eval_v2 build scripts
  date_rationale     why question_date differs from the 2025-06-01 reference date (PRD FR-39)
  depends_on_text_signal  explicit old-law question: gold may be a repealed Document (FR-18)
  retrieval_expectation   Documents/Articles that must / must not appear as current law (no-LLM scoring)
  version_diff, expected_behavior, near_miss_articles, absence_check, correct_source, confidence,
  counter_note       v3 drafting and review metadata

Example:
    python schema.py data/questions.jsonl
"""
from __future__ import annotations

import argparse
import sys
from datetime import date

from textutil import read_json_or_jsonl

ANSWER_TYPES = {"true_false", "multiple_choice", "free_text", "unanswerable"}
QUESTION_TYPES = {"alqac", "table", "follow_up", "unanswerable", "compare",
                  "everyday", "partial", "version", "exception"}
SPLITS = {"dev", "test"}
REVIEW_STATUSES = {"ai_verified", "needs_human", "human_verified", "pending"}
TRUE_FALSE_VALUES = {"Đúng", "Sai"}

REQUIRED = {
    "id": str, "question": str, "answer": str, "answer_type": str, "evidence": list,
    "question_type": str, "source": str, "split": str, "notes": str,
}
OPTIONAL = {
    "choices": dict, "history": list, "key_facts": list, "subtype": str, "domain": str, "parts": list,
    "question_date": str, "distractor_evidence": list, "exception_article": dict, "paraphrase_of": str,
    "context_evidence": list, "related_evidence": list, "author": str, "created": str,
    "review_status": str, "review_log": dict, "inspiration_url": str, "tags": list,
    "standalone_rewrite": str, "cluster_id": str, "smoke": bool, "provenance": dict,
    # v3 (2026-10-18): version and unanswerable gold, scored without an LLM where possible
    "date_rationale": str, "depends_on_text_signal": bool, "retrieval_expectation": dict,
    "version_diff": dict, "expected_behavior": str, "near_miss_articles": list, "absence_check": dict,
    "correct_source": dict, "confidence": str, "counter_note": str,
}
EVIDENCE_FIELDS = {"file": str, "law_id": str, "article_id": str, "start_page": int, "end_page": int}
EVIDENCE_OPTIONAL = {"clause": str, "quote": str}
PART_FIELDS = {"part_id": str, "answerable": bool, "answer": str, "key_facts": list, "evidence": list}
PART_OPTIONAL = {"text": str, "context_evidence": list}


def _is_iso_date(v) -> bool:
    if not isinstance(v, str) or len(v) != 10:
        return False
    try:
        date.fromisoformat(v)
    except ValueError:
        return False
    return True


def _check_evidence_list(items, name: str, qid: str) -> list[str]:
    """Validate a list of evidence objects (file, law_id, article_id, pages; optional clause/quote)."""
    errs: list[str] = []
    for k, ev in enumerate(items):
        if not isinstance(ev, dict):
            errs.append(f"[{qid}] {name}[{k}] must be an object")
            continue
        for f, typ in EVIDENCE_FIELDS.items():
            if f not in ev:
                errs.append(f"[{qid}] {name}[{k}] missing '{f}'")
            elif not isinstance(ev[f], typ) or isinstance(ev[f], bool):
                errs.append(f"[{qid}] {name}[{k}].{f} must be {typ.__name__}")
        for f, typ in EVIDENCE_OPTIONAL.items():
            if ev.get(f) is not None and not isinstance(ev[f], typ):
                errs.append(f"[{qid}] {name}[{k}].{f} must be {typ.__name__}")
        if isinstance(ev.get("quote"), str) and not ev["quote"].strip():
            errs.append(f"[{qid}] {name}[{k}].quote is empty")
        unknown = set(ev) - set(EVIDENCE_FIELDS) - set(EVIDENCE_OPTIONAL)
        if unknown:
            errs.append(f"[{qid}] {name}[{k}] unknown fields: {sorted(unknown)}")
        sp, ep = ev.get("start_page"), ev.get("end_page")
        if isinstance(sp, int) and isinstance(ep, int) and (sp < 1 or ep < sp):
            errs.append(f"[{qid}] {name}[{k}] invalid page range {sp}-{ep}")
    return errs


def _check_parts(q: dict) -> list[str]:
    """Validate 'parts' (partial questions only)."""
    qid = q.get("id", "<no id>")
    parts = q.get("parts")
    if q["question_type"] != "partial":
        return [f"[{qid}] 'parts' is only allowed for question_type 'partial'"] if parts else []
    if not parts:
        return [f"[{qid}] partial question requires non-empty 'parts'"]
    errs: list[str] = []
    seen: set[str] = set()
    n_ans = n_gap = 0
    for k, p in enumerate(parts):
        if not isinstance(p, dict):
            errs.append(f"[{qid}] parts[{k}] must be an object")
            continue
        bad = False
        for f, typ in PART_FIELDS.items():
            if f not in p:
                errs.append(f"[{qid}] parts[{k}] missing '{f}'")
                bad = True
            elif not isinstance(p[f], typ):
                errs.append(f"[{qid}] parts[{k}].{f} must be {typ.__name__}")
                bad = True
        for f, typ in PART_OPTIONAL.items():
            if p.get(f) is not None and not isinstance(p[f], typ):
                errs.append(f"[{qid}] parts[{k}].{f} must be {typ.__name__}")
                bad = True
        unknown = set(p) - set(PART_FIELDS) - set(PART_OPTIONAL)
        if unknown:
            errs.append(f"[{qid}] parts[{k}] unknown fields: {sorted(unknown)}")
        if bad:
            continue
        if not p["part_id"].strip():
            errs.append(f"[{qid}] parts[{k}] empty part_id")
        elif p["part_id"] in seen:
            errs.append(f"[{qid}] duplicate part_id '{p['part_id']}'")
        seen.add(p["part_id"])
        if not p["answer"].strip():
            errs.append(f"[{qid}] parts[{k}] empty answer")
        if not all(isinstance(x, str) for x in p["key_facts"]):
            errs.append(f"[{qid}] parts[{k}].key_facts must be a list of strings")
        errs += _check_evidence_list(p["evidence"], f"parts[{k}].evidence", qid)
        errs += _check_evidence_list(p.get("context_evidence") or [], f"parts[{k}].context_evidence", qid)
        if p["answerable"]:
            n_ans += 1
            if not p["evidence"]:
                errs.append(f"[{qid}] parts[{k}] is answerable but has no evidence")
        else:
            n_gap += 1
            if p["evidence"]:
                errs.append(f"[{qid}] parts[{k}] is not answerable, so evidence must be empty (use context_evidence)")
    if n_ans < 1 or n_gap < 1:
        errs.append(f"[{qid}] partial question needs >= 1 answerable and >= 1 non-answerable part "
                    f"(got {n_ans} and {n_gap})")
    return errs


def validate_question(q: dict, require_split: bool = True) -> list[str]:
    """Return a list of error messages for one question (empty list = valid)."""
    errs: list[str] = []
    qid = q.get("id", "<no id>")

    def err(msg):
        errs.append(f"[{qid}] {msg}")

    for key, typ in REQUIRED.items():
        if key not in q:
            if key == "split" and not require_split:
                continue
            err(f"missing field '{key}'")
        elif not isinstance(q[key], typ):
            err(f"field '{key}' must be {typ.__name__}, got {type(q[key]).__name__}")
    for key, typ in OPTIONAL.items():
        if key in q and q[key] is not None and not isinstance(q[key], typ):
            err(f"field '{key}' must be {typ.__name__}")
    unknown = set(q) - set(REQUIRED) - set(OPTIONAL)
    if unknown:
        err(f"unknown fields: {sorted(unknown)}")
    if errs:  # type errors make the remaining checks unreliable
        return errs

    if not q["id"].strip():
        err("empty id")
    if not q["question"].strip():
        err("empty question")
    at, qt = q["answer_type"], q["question_type"]
    if at not in ANSWER_TYPES:
        err(f"answer_type '{at}' not in {sorted(ANSWER_TYPES)}")
    if qt not in QUESTION_TYPES:
        err(f"question_type '{qt}' not in {sorted(QUESTION_TYPES)}")
    if "split" in q and q["split"] not in SPLITS:
        err(f"split '{q['split']}' not in {sorted(SPLITS)}")

    # Answer-type specific checks
    if at == "true_false" and q["answer"] not in TRUE_FALSE_VALUES:
        err(f"true_false answer must be one of {sorted(TRUE_FALSE_VALUES)}, got '{q['answer']}'")
    if at == "multiple_choice":
        choices = q.get("choices")
        if not choices:
            err("multiple_choice requires non-empty 'choices'")
        elif q["answer"] not in choices:
            err(f"answer '{q['answer']}' is not a key of choices {sorted(choices)}")
    if at == "free_text" and not q["answer"].strip():
        err("free_text answer is empty")
    unanswerable = at == "unanswerable" or qt == "unanswerable"
    if (at == "unanswerable") != (qt == "unanswerable"):
        err("answer_type and question_type must both be 'unanswerable' or neither")

    # Evidence
    if not unanswerable and not q["evidence"]:
        err("evidence is required unless the question is unanswerable")
    if unanswerable and q["evidence"]:
        err("unanswerable question should have empty evidence")
    errs += _check_evidence_list(q["evidence"], "evidence", qid)
    for field in ("distractor_evidence", "context_evidence", "related_evidence"):
        if q.get(field):
            errs += _check_evidence_list(q[field], field, qid)

    if qt == "compare" and len({(e.get("law_id"), e.get("article_id")) for e in q["evidence"]}) < 2:
        err("compare question needs evidence from at least 2 different articles")
    first_turn = str(q["id"]).endswith("#1")  # the first turn of a conversation has no history yet
    if qt == "follow_up" and not q.get("history") and not first_turn:
        err("follow_up question requires non-empty 'history'")
    for k, turn in enumerate(q.get("history") or []):
        if not isinstance(turn, dict) or "question" not in turn:
            err(f"history[{k}] must be an object with at least 'question'")

    # Eval v2 fields
    if q.get("review_status") is not None and q["review_status"] not in REVIEW_STATUSES:
        err(f"review_status '{q['review_status']}' not in {sorted(REVIEW_STATUSES)}")
    for f in ("question_date", "created"):
        if q.get(f) is not None and not _is_iso_date(q[f]):
            err(f"{f} '{q[f]}' is not an ISO date (YYYY-MM-DD)")
    if q.get("key_facts") is not None and not all(isinstance(x, str) and x.strip() for x in q["key_facts"]):
        err("key_facts must be a list of non-empty strings")
    if q.get("tags") is not None and not all(isinstance(x, str) for x in q["tags"]):
        err("tags must be a list of strings")
    if q.get("paraphrase_of") is not None and q["paraphrase_of"] == q["id"]:
        err("paraphrase_of points to the question itself")
    ea = q.get("exception_article")
    if ea is not None and not (isinstance(ea.get("law_id"), str) and isinstance(ea.get("article_id"), str)):
        err("exception_article must be an object with string law_id and article_id")
    if qt == "exception" and not ea:
        err("exception question requires 'exception_article'")
    errs += _check_parts(q)
    return errs


def validate_dataset(questions: list[dict], require_split: bool = True, check_refs: bool = True) -> list[str]:
    """Validate all questions and check that ids are unique.

    With check_refs, paraphrase_of must name a self-written, non-paraphrase question in the same file
    (and on the same split). Use check_refs=False for subsets such as smoke.json.
    """
    errs: list[str] = []
    seen: dict[str, int] = {}
    for i, q in enumerate(questions):
        if not isinstance(q, dict):
            errs.append(f"item {i} is not an object")
            continue
        errs += validate_question(q, require_split)
        qid = q.get("id")
        if qid in seen:
            errs.append(f"[{qid}] duplicate id (items {seen[qid]} and {i})")
        else:
            seen[qid] = i
    if check_refs:
        by_id = {q["id"]: q for q in questions if isinstance(q, dict) and "id" in q}
        for q in by_id.values():
            src = q.get("paraphrase_of")
            if not src:
                continue
            if src not in by_id:
                errs.append(f"[{q['id']}] paraphrase_of '{src}' not found in dataset")
            elif by_id[src].get("source") != "self_written":
                errs.append(f"[{q['id']}] paraphrase_of '{src}' is not self_written (ALQAC is never paraphrased)")
            elif by_id[src].get("paraphrase_of"):
                errs.append(f"[{q['id']}] paraphrase_of '{src}' is itself a paraphrase")
            elif require_split and by_id[src].get("split") != q.get("split"):
                errs.append(f"[{q['id']}] paraphrase is on a different split than its source '{src}'")
    return errs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Validate a question file (.json or .jsonl) against the dataset schema.")
    ap.add_argument("path", help="Questions file")
    ap.add_argument("--no-split", action="store_true", help="Do not require the 'split' field (before split.py)")
    ap.add_argument("--no-refs", action="store_true",
                    help="Skip paraphrase_of reference checks (for subsets such as smoke.json)")
    args = ap.parse_args(argv)
    qs = read_json_or_jsonl(args.path)
    errs = validate_dataset(qs, require_split=not args.no_split, check_refs=not args.no_refs)
    for e in errs:
        print(e)
    print(f"{len(qs)} questions, {len(errs)} errors")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
