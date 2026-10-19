"""Convert ALQAC article labels (law_id, article_id) into PDF evidence (file, page range).

Input question (ALQAC-like; field names accepted in several variants):
  {"question_id": "train_alqac23_1", "text": "...", "question_type": "Đúng/Sai",
   "relevant_articles": [{"law_id": "05/2022/QH15", "article_id": "15"}], "answer": "Đúng",
   "choices": {"A": "...", ...}}

Output question: the schema in schema.py (without "split"), with
  "evidence": [{"file", "law_id", "article_id", "start_page", "end_page"}].

Example:
    python map_labels.py --questions alqac23_train.json --manifest ../data/manifest.csv \\
        --pdf-dir ../raw/pdfs --out ../data/questions_mapped.jsonl --report ../reports/unmapped.csv \\
        --source alqac_2023_train
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from article_pages import ArticleIndex, index_pdf
from manifest import read_manifest
from textutil import nfc, norm_article_id, norm_law_id, read_json_or_jsonl, write_json_or_jsonl

# ALQAC question_type values -> our answer_type
ANSWER_TYPE_MAP = {
    "đúng/sai": "true_false", "true/false": "true_false", "true_false": "true_false",
    "trắc nghiệm": "multiple_choice", "multiple_choice": "multiple_choice", "multiple choice": "multiple_choice",
    "tự luận": "free_text", "free_text": "free_text", "essay": "free_text",
}
TRUE_FALSE_NORMALIZE = {"đúng": "Đúng", "sai": "Sai", "true": "Đúng", "false": "Sai"}


class IndexCache:
    """Builds each PDF's article index once and reuses it."""

    def __init__(self, pdf_dir: str | Path):
        self.pdf_dir = Path(pdf_dir)
        self._cache: dict[str, ArticleIndex | None] = {}

    def get(self, file: str) -> ArticleIndex | None:
        if file not in self._cache:
            path = self.pdf_dir / file
            self._cache[file] = index_pdf(path) if path.is_file() else None
        return self._cache[file]


def _first(d: dict, *keys, default=None):
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    return default


def guess_answer_type(q: dict) -> str:
    raw = nfc(str(_first(q, "answer_type", "question_type", default=""))).strip().lower()
    if raw in ANSWER_TYPE_MAP:
        return ANSWER_TYPE_MAP[raw]
    if q.get("choices"):
        return "multiple_choice"
    ans = nfc(str(q.get("answer", ""))).strip().lower()
    if ans in TRUE_FALSE_NORMALIZE:
        return "true_false"
    return "free_text"


def map_question(q: dict, law_files: dict[str, list[str]], cache: IndexCache, source: str = "") -> tuple[dict, list[dict]]:
    """Map one question. Returns (output question, list of unmapped-label report rows)."""
    qid = str(_first(q, "id", "question_id", "qid"))
    answer_type = guess_answer_type(q)
    answer = nfc(str(_first(q, "answer", default=""))).strip()
    if answer_type == "true_false":
        answer = TRUE_FALSE_NORMALIZE.get(answer.lower(), answer)
    elif answer_type == "multiple_choice":
        answer = answer.upper().rstrip(".)")

    evidence, unmapped = [], []
    for label in _first(q, "relevant_articles", "labels", default=[]):
        law_id, art_id = norm_law_id(label["law_id"]), norm_article_id(label["article_id"])
        files = law_files.get(law_id, [])
        if not files:
            unmapped.append({"id": qid, "law_id": law_id, "article_id": art_id, "reason": "law not in manifest"})
            continue
        found, reasons = None, []
        for f in files:  # a law_id may have several files (e.g. a consolidated version); first hit wins
            idx = cache.get(f)
            if idx is None:
                reasons.append(f"{f}: file missing")
                continue
            art = idx.get(art_id)
            if art:
                found = {"file": f, "law_id": law_id, "article_id": art.article_id,
                         "start_page": art.start_page, "end_page": art.end_page}
                break
            reasons.append(f"{f}: article not found ({len(idx.articles)} articles indexed)")
        if found:
            evidence.append(found)
        else:
            unmapped.append({"id": qid, "law_id": law_id, "article_id": art_id, "reason": "; ".join(reasons)})

    out = {
        "id": qid,
        "question": nfc(str(_first(q, "question", "text", default=""))).strip(),
        "answer": answer,
        "answer_type": answer_type,
        "evidence": evidence,
        "question_type": q.get("question_type") if q.get("question_type") in
                         {"alqac", "table", "follow_up", "unanswerable", "compare"} else "alqac",
        "source": q.get("source") or source,
        "notes": q.get("notes", "") or ("UNMAPPED: " + "; ".join(r["reason"] for r in unmapped) if unmapped else ""),
    }
    if q.get("choices"):
        out["choices"] = {str(k).upper(): nfc(str(v)) for k, v in q["choices"].items()}
    if q.get("history"):
        out["history"] = q["history"]
    return out, unmapped


def map_labels(questions: list[dict], manifest_rows: list[dict], pdf_dir: str | Path,
               source: str = "") -> tuple[list[dict], list[dict]]:
    """Map all questions. Core documents are tried before guidance/distractor documents."""
    order = {"core": 0, "guidance": 1, "distractor": 2}
    law_files: dict[str, list[str]] = {}
    for r in sorted(manifest_rows, key=lambda r: order.get(r.get("role", ""), 3)):
        if r.get("law_id"):
            law_files.setdefault(norm_law_id(r["law_id"]), []).append(r["file"])
    cache = IndexCache(pdf_dir)
    out, report = [], []
    for q in questions:
        mq, um = map_question(q, law_files, cache, source)
        out.append(mq)
        report += um
    return out, report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Map ALQAC relevant_articles labels to PDF page evidence.")
    ap.add_argument("--questions", required=True, help="ALQAC-like questions (.json or .jsonl)")
    ap.add_argument("--manifest", required=True, help="manifest.csv")
    ap.add_argument("--pdf-dir", required=True, help="Folder with the PDFs listed in the manifest")
    ap.add_argument("--out", required=True, help="Output questions (.json or .jsonl)")
    ap.add_argument("--report", default="unmapped_labels.csv", help="CSV of labels that could not be mapped")
    ap.add_argument("--source", default="", help="Value for the 'source' field, e.g. alqac_2023_train")
    ap.add_argument("--drop-unmapped", action="store_true", help="Drop questions with no evidence at all")
    args = ap.parse_args(argv)

    qs = read_json_or_jsonl(args.questions)
    out, report = map_labels(qs, read_manifest(args.manifest), args.pdf_dir, args.source)
    if args.drop_unmapped:
        out = [q for q in out if q["evidence"]]
    write_json_or_jsonl(args.out, out)
    with open(args.report, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "law_id", "article_id", "reason"])
        w.writeheader()
        w.writerows(report)
    n_full = sum(1 for q in out if q["evidence"] and not q["notes"].startswith("UNMAPPED"))
    print(f"{len(qs)} questions: {n_full} fully mapped, {len(report)} unmapped labels -> {args.report}")
    print(f"Wrote {len(out)} questions to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
