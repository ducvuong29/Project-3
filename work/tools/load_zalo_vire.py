"""Load the ViRE ZaloLegalQA subset (dataset.csv + qrels) into unified JSONL files.

Outputs:
  queries.jsonl : {"qid", "question", "positives": [doc_id, ...]}
  corpus.jsonl  : {"doc_id", "text", "title"}

The main CSV has one row per (question, gold article). Rows are grouped by qid; each
distinct doc_id becomes one corpus entry. Positives come from the qrels file if given
(rows with score > 0), otherwise from the CSV rows themselves.

Example (ViRE layout):
    python load_zalo_vire.py --csv ../raw/vire/data/ZaloLegalQA/dataset.csv \\
        --qrels ../raw/vire/data/ZaloLegalQA/all.jsonl \\
        --csv-qid-col qid --csv-docid-col doc_id \\
        --qid-col query-id --docid-col corpus-id --rel-col score \\
        --out-dir ../data/zalo
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import OrderedDict
from pathlib import Path

from textutil import nfc, write_json_or_jsonl

csv.field_size_limit(min(sys.maxsize, 2**31 - 1))  # contexts can be long


def read_table(path: str | Path) -> list[dict]:
    """Read CSV, TSV or JSONL into a list of dicts."""
    path = Path(path)
    if path.suffix == ".jsonl":
        with path.open(encoding="utf-8-sig") as f:
            return [json.loads(l) for l in f if l.strip()]
    delim = "\t" if path.suffix == ".tsv" else ","
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=delim))


def _col(row: dict, name: str, path) -> str:
    if name not in row:
        raise KeyError(f"column '{name}' not found in {path}; available: {list(row)}")
    return row[name]


def load_zalo(csv_path, qrels_path=None, csv_qid_col="qid", csv_docid_col="doc_id",
              question_col="question", context_col="context", title_col="title",
              qid_col="query-id", docid_col="corpus-id", rel_col="score"):
    """Return (queries, corpus) as lists of dicts."""
    rows = read_table(csv_path)
    queries: "OrderedDict[str, dict]" = OrderedDict()
    corpus: "OrderedDict[str, dict]" = OrderedDict()
    for r in rows:
        qid = str(_col(r, csv_qid_col, csv_path)).strip()
        did = str(_col(r, csv_docid_col, csv_path)).strip()
        q = queries.setdefault(qid, {"qid": qid, "question": nfc(_col(r, question_col, csv_path)).strip(),
                                     "positives": []})
        if did not in q["positives"]:
            q["positives"].append(did)
        if did not in corpus:
            title = nfc(r.get(title_col, "") or "").strip()
            text = nfc(_col(r, context_col, csv_path)).strip()
            corpus[did] = {"doc_id": did, "text": text, "title": title}

    if qrels_path:
        qrels: dict[str, list[str]] = {}
        for r in read_table(qrels_path):
            if float(_col(r, rel_col, qrels_path)) > 0:
                qrels.setdefault(str(_col(r, qid_col, qrels_path)), []).append(str(_col(r, docid_col, qrels_path)))
        for qid, q in queries.items():
            if qid in qrels:
                q["positives"] = list(dict.fromkeys(qrels[qid]))
        missing = {d for ps in qrels.values() for d in ps} - set(corpus)
        if missing:
            print(f"warning: {len(missing)} qrels doc_ids have no text in the CSV", file=sys.stderr)
    return list(queries.values()), list(corpus.values())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Convert ViRE ZaloLegalQA CSV + qrels to queries/corpus JSONL.")
    ap.add_argument("--csv", required=True, help="Main CSV (question/context rows)")
    ap.add_argument("--qrels", help="Optional qrels file (CSV/TSV/JSONL)")
    ap.add_argument("--csv-qid-col", default="qid")
    ap.add_argument("--csv-docid-col", default="doc_id")
    ap.add_argument("--question-col", default="question")
    ap.add_argument("--context-col", default="context")
    ap.add_argument("--title-col", default="title")
    ap.add_argument("--qid-col", default="query-id", help="qrels column for query id")
    ap.add_argument("--docid-col", default="corpus-id", help="qrels column for doc id")
    ap.add_argument("--rel-col", default="score", help="qrels column for relevance (>0 = relevant)")
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args(argv)

    queries, corpus = load_zalo(args.csv, args.qrels, args.csv_qid_col, args.csv_docid_col,
                                args.question_col, args.context_col, args.title_col,
                                args.qid_col, args.docid_col, args.rel_col)
    out = Path(args.out_dir)
    write_json_or_jsonl(out / "queries.jsonl", queries)
    write_json_or_jsonl(out / "corpus.jsonl", corpus)
    n_pos = sum(len(q["positives"]) for q in queries)
    print(f"{len(queries)} queries ({n_pos} positives), {len(corpus)} corpus docs -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
