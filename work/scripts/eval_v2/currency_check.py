"""Currency check: is each question's gold evidence in force on the question date?

question_date missing = run date (RUN_DATE). Status comes from manifest.status_on (effective_date /
expiry_date), never from `role`. Writes questions/eval_v2/currency_check.csv (one row per flagged
gold file) and prints a summary. Informational: it does not change any question.

    python scripts/eval_v2/currency_check.py [--run-date 2026-10-18]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / "tools"))
from manifest import read_manifest, status_on  # noqa: E402

OUT = BASE / "questions" / "eval_v2"
BAD = {"expired", "superseded_text", "not_yet_in_force"}


def gold_files(q: dict) -> list[dict]:
    evs = list(q.get("evidence") or [])
    for p in q.get("parts") or []:
        evs += p.get("evidence") or []
    return evs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-date", default="2026-10-18")
    args = ap.parse_args()
    man = {r["file"]: r for r in read_manifest(BASE / "corpus" / "manifest.csv")}
    master = json.loads((OUT / "master.json").read_text(encoding="utf-8"))
    rows, flagged_ids = [], {}
    for q in master:
        d = q.get("question_date") or args.run_date
        seen = set()
        for e in gold_files(q):
            if e["file"] in seen:
                continue
            seen.add(e["file"])
            st = status_on(man[e["file"]], d)
            if st in BAD:
                rows.append({"id": q["id"], "split": q["split"], "question_type": q["question_type"],
                             "source": q["source"], "question_date": q.get("question_date", ""), "date_used": d,
                             "file": e["file"], "status_at_date": st, "replaced_by": man[e["file"]]["replaced_by"]})
                flagged_ids[q["id"]] = q
    with open(OUT / "currency_check.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["id"])
        w.writeheader()
        w.writerows(rows)
    print(f"{len(flagged_ids)} of {len(master)} questions cite gold that is not in force on the date used "
          f"(question_date, else {args.run_date})")
    print("by question_date present:", dict(Counter("with question_date" if q.get("question_date") else "no question_date"
                                                      for q in flagged_ids.values())))
    print("by type:", dict(Counter(q["question_type"] for q in flagged_ids.values())))
    print("by source group:", dict(Counter("alqac" if q["source"].startswith("alqac_") else "self_written"
                                           for q in flagged_ids.values())))
    print("by file:", dict(Counter(r["file"][:22] for r in rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
