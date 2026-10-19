"""Score `retrieval_expectation` for version questions without an LLM (AD-16, AD-18).

The question file carries the expectations; the result file carries one ranked chunk list per
question in the shape of the `debug` event of ARCHITECTURE-SPINE (AD-15):
`chunks[{chunk_id, file, law_id, article_ids, start_page, end_page, rank, score, stage}]`.
When the date filter is off, the answer citations are also needed, in the shape of the
`claim` event: `citations[{chunk_id, doc_id, law_id, article_id, clause?, version_note?}]`.

Question file: the normal eval item (default questions/eval_v2/master.json). Only items with
`retrieval_expectation` are scored, and by default only question_type == "version".

Result file (JSON object, or JSONL):
{
  "date_filter": true,                    # run-level default; V1a onward and prod have it on
  "questions": [
    {"question_id": "civ-ver-002",
     "date_filter": true,                 # optional per-item override
     "chunks": [{"chunk_id": "c1", "file": "core_91-2015-QH13_bo-luat-dan-su.pdf",
                 "law_id": "91/2015/QH13", "article_ids": ["623"],
                 "start_page": 154, "end_page": 154, "rank": 1, "score": 0.91,
                 "stage": "rerank"}],
     "citations": [{"chunk_id": "c1", "law_id": "91/2015/QH13",
                    "article_id": "623", "version_note": false}]}
  ]
}
Aliases: question_id/qid/id; chunks/retrieved/ranked; citations/cited.

Stages (AD-15, addendum E2). The debug event is a retrieved chunk list *per stage*, and rank
is 1-based inside one stage. A result item is scored at one stage:
  * all chunks carry the same `stage` -> that stage is used automatically;
  * chunks span several stages, or `chunks`/`debug` is a dict keyed by stage -> `--stage` is
    required, otherwise the report is an input error (never a silent merge);
  * chunks carry no `stage` at all -> treated as one legacy single-stage list.
The official version report uses one invocation per stage; rerank is the usual choice
(`--stage rerank`), and `--stage context` scores the final context after cross-reference.
`eval_retrieval.py` takes the same `--stage` guard for run files that carry several stages.

Scoring for one item (k = retrieval_expectation.k, default 5):
  * hit: every (law_id, article_id) in `must_include_topk` is covered by a chunk in the top k
    of the selected stage. A chunk covers every Article in its `article_ids` (AD-14).
  * violation, date filter on: a chunk of a law in `must_not_be_current_in_topk_law_ids`
    appears in the top k.
  * violation, date filter off: a Citation of such a law appears in the answer without
    `version_note: true`; a Version Note is allowed. Top-k chunks are not checked in this case.
  * legacy expectation fields (`must_include`, `must_not_appear_as_current`, `must_not_appear`)
    are accepted as aliases. For legacy `old_law_allowed_only_with_version_note`, the
    `required_expired_flag.law_id` is checked against citations when the date filter is off.
A malformed expectation (non-object, empty/malformed must list, non-positive k) and a
duplicate result qid are input errors, reported as ERROR and a non-zero exit; they can never
silently become a HIT. When the date filter is off, an item without a list-valued `citations`
field is also an input error.

Answer-level fields (`answer_text_must_contain`, `answer_must_contain_one_of_each_group`,
`required_expired_flag`) are not scored without an answer text; the report lists them under
`unscored_answer_fields` and counts them in the summary, so nothing is dropped silently.

Examples:
    cd F:/RAG/work && python tools/score_version_retrieval.py --results runs/v3_debug.json \\
        --stage rerank
    python tools/score_version_retrieval.py --questions questions/eval_v2/test.json \\
        --results runs/v3_debug.json --split test --stage rerank --json-out reports/version.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from textutil import norm_article_id, norm_law_id, read_json_or_jsonl

STAGES = ("dense", "sparse", "fused", "rerank", "context", "final_context")
ANSWER_LEVEL_FIELDS = ("answer_text_must_contain", "answer_must_contain_one_of_each_group",
                       "required_expired_flag")


# --------------------------------------------------------------------------- #
# Loading and type parsing
# --------------------------------------------------------------------------- #
def parse_bool(value, default: bool, field: str) -> bool:
    """Strict boolean: None -> default; bool -> itself; 'true'/'false' -> bool."""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        text = value.strip().lower()
        if text == "true":
            return True
        if text == "false":
            return False
    raise ValueError(f"{field} must be a boolean (true/false), got {value!r}")


def qid_of(item: dict) -> str:
    """Question id under the names accepted in question and result files."""
    for key in ("question_id", "qid", "id"):
        if item.get(key) not in (None, ""):
            return str(item[key])
    return "<no id>"


def load_questions(path: str | Path) -> list[dict]:
    return [item for item in read_json_or_jsonl(path) if isinstance(item, dict)]


def _check_result_items(path: Path, items: list) -> list[dict]:
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"{path}: result item {i} is not an object")
    return items


def load_results(path: str | Path) -> tuple[list[dict], bool]:
    """Return (result items, run-level date_filter). JSONL defaults to date_filter=True."""
    path = Path(path)
    if path.suffix == ".jsonl":
        return _check_result_items(path, read_json_or_jsonl(path)), True
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(data, list):
        return _check_result_items(path, data), True
    if isinstance(data, dict):
        for key in ("questions", "results", "items", "data"):
            if isinstance(data.get(key), list):
                default = parse_bool(data.get("date_filter"), True, "run date_filter")
                return _check_result_items(path, data[key]), default
    raise ValueError(f"{path}: expected a list or an object with questions/results/items/data")


def _rank(chunk: dict) -> int | None:
    try:
        return int(chunk.get("rank"))
    except (TypeError, ValueError):
        return None


def ranked_chunks(result: dict, stage: str | None = None) -> list[dict]:
    """Chunks of one stage, best rank first, without merging stages.

    A stage-keyed debug payload requires `stage`. A flat list with several stages also
    requires `stage`; a single-stage list is accepted without it. Chunks without a valid
    rank are kept after the ranked ones (stable), never mixed into the top-k by file order.
    """
    raw = None
    keyed_by_stage = False
    for key in ("chunks", "retrieved", "ranked", "debug"):
        if key in result:
            raw = result[key]
            break
    if isinstance(raw, dict):  # debug payload keyed by stage
        keyed_by_stage = True
        if stage is None:
            raise ValueError("chunks are keyed by stage; pass --stage to select one")
        if stage not in raw:
            raise ValueError(f"no '{stage}' list in the stage-keyed chunks "
                             f"(keys: {sorted(raw)})")
        raw = raw[stage]
        if not isinstance(raw, list):
            raise ValueError(f"stage '{stage}' must hold a list of chunks")
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError("chunks must be a list or an object keyed by stage")
    chunks = [chunk for chunk in raw if isinstance(chunk, dict)]
    if not chunks:
        return []

    stages = {str(chunk["stage"]) for chunk in chunks if chunk.get("stage") not in (None, "")}
    if stage is None:
        if len(stages) > 1:
            raise ValueError(f"chunks span stages {sorted(stages)}; pass --stage to select one")
        if stages and any(chunk.get("stage") in (None, "") for chunk in chunks):
            raise ValueError("some chunks have no stage while others do; pass --stage")
    elif keyed_by_stage:
        pass  # the dict key already selected the stage
    else:
        if not stages:
            raise ValueError(f"chunks carry no stage; cannot select --stage {stage!r}")
        if any(chunk.get("stage") in (None, "") for chunk in chunks):
            raise ValueError("some chunks have no stage while --stage is set")
        chunks = [chunk for chunk in chunks if str(chunk.get("stage")) == stage]
        if not chunks:
            raise ValueError(f"no chunk at stage {stage!r}")

    valid = [chunk for chunk in chunks if _rank(chunk) is not None]
    invalid = [chunk for chunk in chunks if _rank(chunk) is None]
    valid.sort(key=_rank)  # stable
    return valid + invalid


def citations_of(result: dict) -> list[dict] | None:
    """Citation objects, or None when the field is missing/non-list or holds a non-object."""
    for key in ("citations", "cited", "answer_citations"):
        if key in result:
            value = result[key]
            if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
                return None
            return value
    return None


# --------------------------------------------------------------------------- #
# Expectation normalization and scoring
# --------------------------------------------------------------------------- #
def normalize_expectation(exp: dict) -> dict:
    """Read the primary fields and the legacy aliases, collecting malformed-input errors."""
    errors: list[str] = []
    if not isinstance(exp, dict):
        return {"k": 5, "must": [], "forbidden": [], "version_note_required": [],
                "errors": ["retrieval_expectation must be an object"]}

    raw_must = exp.get("must_include_topk")
    if raw_must is None:
        raw_must = exp.get("must_include")
    must: list[tuple[str, str]] = []
    seen_units: set[tuple[str, str]] = set()
    if raw_must is None:
        errors.append("missing must_include_topk/must_include")
    elif not isinstance(raw_must, list):
        errors.append("must_include_topk/must_include must be a list")
    elif not raw_must:
        errors.append("must_include_topk/must_include is empty")
    else:
        for i, unit in enumerate(raw_must):
            if not isinstance(unit, dict):
                errors.append(f"must unit {i} is not an object")
                continue
            law = norm_law_id(unit.get("law_id") or "")
            article = norm_article_id(unit.get("article_id") or "")
            if not law or not article:
                errors.append(f"must unit {i} needs law_id and article_id")
                continue
            if (law, article) not in seen_units:
                seen_units.add((law, article))
                must.append((law, article))

    raw_forbidden = exp.get("must_not_be_current_in_topk_law_ids")
    if raw_forbidden is not None and not isinstance(raw_forbidden, list):
        errors.append("must_not_be_current_in_topk_law_ids must be a list")
        raw_forbidden = []
    elif raw_forbidden is None:
        raw_forbidden = []
        for key in ("must_not_appear_as_current", "must_not_appear"):
            value = exp.get(key)
            if value is None:
                continue
            if not isinstance(value, list):
                errors.append(f"{key} must be a list")
                continue
            raw_forbidden += value
    forbidden: list[str] = []
    for i, unit in enumerate(raw_forbidden):
        law = unit.get("law_id") if isinstance(unit, dict) else unit
        law = norm_law_id(law or "")
        if not law:
            errors.append(f"forbidden unit {i} needs a law_id")
            continue
        if law not in forbidden:
            forbidden.append(law)

    version_note_required: list[str] = []
    if exp.get("old_law_allowed_only_with_version_note") is True:
        flag = exp.get("required_expired_flag")
        law = norm_law_id(flag.get("law_id") if isinstance(flag, dict) else "")
        if law:
            version_note_required.append(law)

    raw_k = exp.get("k", 5)
    if isinstance(raw_k, bool) or not isinstance(raw_k, int) or raw_k <= 0:
        errors.append(f"k must be a positive integer, got {raw_k!r}")
        k = 5
    else:
        k = raw_k
    return {"k": k, "must": must, "forbidden": forbidden,
            "version_note_required": version_note_required, "errors": errors}


def covered_units(chunks: list[dict]) -> set[tuple[str, str]]:
    """Every (law_id, article_id) covered by the chunks (a chunk covers all its article_ids)."""
    covered: set[tuple[str, str]] = set()
    for chunk in chunks:
        law = norm_law_id(chunk.get("law_id") or "")
        ids = chunk.get("article_ids") or chunk.get("article_id")
        if ids is None:
            continue
        if isinstance(ids, (str, int)):
            ids = [ids]
        if not isinstance(ids, (list, tuple)):
            continue
        covered |= {(law, norm_article_id(article)) for article in ids if article is not None}
    return covered


def _unscored_answer_fields(exp: dict) -> list[str]:
    return [field for field in ANSWER_LEVEL_FIELDS
            if field in exp and exp.get(field) not in (None, [], "")]


def score_item(question: dict, result: dict | None, default_date_filter: bool = True,
               date_filter_override: bool | None = None, stage: str | None = None) -> dict:
    """Score one question against its result item (None when the run has no result for it)."""
    qid = qid_of(question)
    exp = question.get("retrieval_expectation")
    spec = normalize_expectation(exp)
    errors = list(spec["errors"])

    act = {
        "question_id": qid,
        "question_type": question.get("question_type"),
        "k": spec["k"],
        "stage": stage,
        "date_filter": default_date_filter,
        "hit": False,
        "missing": [],
        "violations": [],
        "missing_result": result is None,
        "unscored_answer_fields": _unscored_answer_fields(exp if isinstance(exp, dict) else {}),
        "error": None,
    }
    if result is None:
        act["error"] = "; ".join(errors) if errors else None
        return act

    try:
        date_filter = parse_bool(result.get("date_filter"), default_date_filter,
                                 "date_filter")
    except ValueError as exc:
        errors.append(str(exc))
        date_filter = default_date_filter
    if date_filter_override is not None:
        date_filter = date_filter_override
    act["date_filter"] = date_filter

    try:
        chunks = ranked_chunks(result, stage)[:spec["k"]]
    except ValueError as exc:
        errors.append(str(exc))
        chunks = []
    covered = covered_units(chunks)
    missing = [f"{law}#{article}" for law, article in spec["must"]
               if (law, article) not in covered]
    act["missing"] = missing

    if date_filter:
        for chunk in chunks:
            law = norm_law_id(chunk.get("law_id") or "")
            if law in spec["forbidden"]:
                act["violations"].append({"law_id": law, "where": "topk",
                                          "rank": _rank(chunk), "chunk_id": chunk.get("chunk_id")})
    else:
        citations = citations_of(result)
        if citations is None:
            errors.append("date_filter is off but the result item has no list-valued "
                          "'citations'; cannot check the Version Note rule")
        else:
            for citation in citations:
                law = norm_law_id(citation.get("law_id") or "")
                if law not in spec["forbidden"] and law not in spec["version_note_required"]:
                    continue
                try:
                    version_note = parse_bool(citation.get("version_note"), False,
                                              "citation version_note")
                except ValueError as exc:
                    errors.append(str(exc))
                    continue
                if law in spec["forbidden"] and not version_note:
                    act["violations"].append({"law_id": law, "where": "citation",
                                              "chunk_id": citation.get("chunk_id"),
                                              "article_id": citation.get("article_id")})
                elif law in spec["version_note_required"] and not version_note:
                    act["violations"].append({"law_id": law, "where": "citation",
                                              "chunk_id": citation.get("chunk_id"),
                                              "article_id": citation.get("article_id"),
                                              "reason": "old law needs a Version Note"})

    act["error"] = "; ".join(errors) if errors else None
    act["hit"] = act["error"] is None and not missing
    return act


def score_all(questions: list[dict], results: list[dict], *, split: str | None = None,
              all_types: bool = False, default_date_filter: bool = True,
              date_filter_override: bool | None = None, stage: str | None = None) -> list[dict]:
    """Score every selected question that carries a retrieval_expectation."""
    by_id: dict[str, dict] = {}
    duplicates: set[str] = set()
    for result in results:
        qid = qid_of(result)
        if qid in by_id:
            duplicates.add(qid)
        else:
            by_id[qid] = result

    acts: list[dict] = []
    for question in questions:
        if "retrieval_expectation" not in question:
            continue
        if not all_types and question.get("question_type") != "version":
            continue
        if split and question.get("split") != split:
            continue
        qid = qid_of(question)
        act = score_item(question, by_id.get(qid), default_date_filter,
                         date_filter_override, stage)
        if qid in duplicates:
            message = f"duplicate result items for question id '{qid}'"
            act["error"] = f"{act['error']}; {message}" if act["error"] else message
            act["hit"] = False
        acts.append(act)
    return acts


def summarize(acts: list[dict]) -> dict:
    """Aggregate hit/miss/violation counts, overall and per question type."""
    scored = [act for act in acts if act["error"] is None]
    summary = {
        "items": len(acts),
        "scored": len(scored),
        "hit": sum(1 for act in scored if act["hit"]),
        "miss": sum(1 for act in scored if not act["hit"]),
        "violation_questions": sum(1 for act in scored if act["violations"]),
        "violation_occurrences": sum(len(act["violations"]) for act in scored),
        "clean": sum(1 for act in scored if act["hit"] and not act["violations"]),
        "missing_results": sum(1 for act in acts if act["missing_result"]),
        "errors": len(acts) - len(scored),
        "items_with_unscored_answer_fields": sum(
            1 for act in acts if act["unscored_answer_fields"]),
        "by_question_type": {},
    }
    for act in acts:
        qtype = act.get("question_type") or "?"
        bucket = summary["by_question_type"].setdefault(
            qtype, {"items": 0, "hit": 0, "miss": 0, "violation_questions": 0,
                    "missing_results": 0, "errors": 0,
                    "items_with_unscored_answer_fields": 0})
        bucket["items"] += 1
        bucket["missing_results"] += int(act["missing_result"])
        bucket["items_with_unscored_answer_fields"] += int(bool(act["unscored_answer_fields"]))
        if act["error"] is not None:
            bucket["errors"] += 1
            continue
        bucket["hit"] += int(act["hit"])
        bucket["miss"] += int(not act["hit"])
        bucket["violation_questions"] += int(bool(act["violations"]))
    return summary


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main(argv=None) -> int:
    work = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(
        description="Score retrieval_expectation of version questions without an LLM (AD-16, AD-18).")
    ap.add_argument("--questions", default=str(work / "questions" / "eval_v2" / "master.json"),
                    help="Question file with retrieval_expectation (default: master.json)")
    ap.add_argument("--results", required=True,
                    help="Retrieval results: one ranked debug chunk list per question")
    ap.add_argument("--split", choices=("dev", "test"), help="Only score this split")
    ap.add_argument("--all-types", action="store_true",
                    help="Score every question type with an expectation, not only 'version'")
    ap.add_argument("--stage", choices=STAGES,
                    help="Stage to score (required when the result carries several stages)")
    ap.add_argument("--date-filter", choices=("on", "off"),
                    help="Override the run/item date-filter flag for every question")
    ap.add_argument("--json-out", help="Write the full report as JSON")
    args = ap.parse_args(argv)

    try:
        questions = load_questions(args.questions)
        results, run_default = load_results(args.results)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}")
        return 1

    override = None if args.date_filter is None else args.date_filter == "on"
    acts = score_all(questions, results, split=args.split, all_types=args.all_types,
                     default_date_filter=run_default, date_filter_override=override,
                     stage=args.stage)

    for act in acts:
        status = "ERROR" if act["error"] else ("HIT " if act["hit"] else "MISS")
        print(f"{act['question_id']:<28} {status} k={act['k']:<2} "
              f"stage={act['stage'] or 'auto':<12} "
              f"filter={'on ' if act['date_filter'] else 'off'} "
              f"violations={len(act['violations'])}")
        if act["missing"]:
            print(f"    missing: {', '.join(act['missing'])}")
        for violation in act["violations"]:
            extra = f" rank={violation['rank']}" if violation.get("rank") is not None else ""
            print(f"    violation: {violation['law_id']} in {violation['where']}{extra}")
        if act["missing_result"]:
            print("    no result for this question (scored as a miss)")
        if act["unscored_answer_fields"]:
            print(f"    unscored answer-level fields: {', '.join(act['unscored_answer_fields'])}")
        if act["error"]:
            print(f"    error: {act['error']}")

    summary = summarize(acts)
    print(f"retrieval_expectation: {summary['items']} items, hit={summary['hit']}, "
          f"miss={summary['miss']}, violations={summary['violation_questions']} question(s)"
          f"/{summary['violation_occurrences']} occurrence(s), "
          f"clean={summary['clean']}, missing_results={summary['missing_results']}, "
          f"errors={summary['errors']}, "
          f"unscored_answer_fields={summary['items_with_unscored_answer_fields']}")
    for qtype, bucket in sorted(summary["by_question_type"].items()):
        print(f"  {qtype}: n={bucket['items']} hit={bucket['hit']} miss={bucket['miss']} "
              f"violations={bucket['violation_questions']} "
              f"missing_results={bucket['missing_results']} errors={bucket['errors']} "
              f"unscored_answer_fields={bucket['items_with_unscored_answer_fields']}")

    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"summary": summary, "items": acts}, ensure_ascii=False, indent=2),
                       encoding="utf-8")
    return 1 if summary["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
