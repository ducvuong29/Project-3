"""v3 (2026-10-18): apply the legal patch and add the reviewed Civil–Family drafts to master.json, patch
manifest.csv, then re-split (split_clusters.py), verify and freeze as usual.

Inputs (questions/v3_work/final/): master_patch.json, manifest_patch.json (agent F3, from A1/A2/R3),
W1_final.json, W3_final.json, F1_moved_to_partial.json (agent F1, from R1), W2_partial_final.json,
W2_exception_final.json (agent F2, from R2). Every frozen item gets an explicit question_date
(default 2025-06-01, PRD FR-39). Re-runnable only from the pre-v3 master (backup in the scratchpad).

    python scripts/eval_v2/apply_v3.py
    python scripts/eval_v2/split_clusters.py && python scripts/eval_v2/verify_split.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / "tools"))
from manifest import read_manifest, validate_manifest, write_manifest  # noqa: E402

FINAL = BASE / "questions" / "v3_work" / "final"
MASTER = BASE / "questions" / "eval_v2" / "master.json"
MANIFEST = BASE / "corpus" / "manifest.csv"
REF_DATE = "2025-06-01"
NEW_FILES = ["W1_final.json", "W3_final.json", "F1_moved_to_partial.json",
             "W2_partial_final.json", "W2_exception_final.json"]
FAMILY_LAWS = {"52/2014/QH13", "22/2000/QH10", "52/2010/QH12", "60/2014/QH13", "126/2014/NĐ-CP"}
CIVIL_LAWS = {"91/2015/QH13", "33/2005/QH11"}


def load(name: str):
    p = FINAL / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def domain_of(q: dict, law_domain: dict) -> str:
    laws = {e.get("law_id") for e in q.get("evidence", [])}
    for p in q.get("parts", []) or []:
        laws |= {e.get("law_id") for e in p.get("evidence", [])}
    if laws & FAMILY_LAWS:
        return "hon_nhan_gia_dinh"
    if laws & CIVIL_LAWS:
        return "dan_su"
    other = sorted({law_domain[x] for x in laws if law_domain.get(x)})
    if other:  # e.g. the two labour / residence past_date items of W3
        return other[0]
    return q.get("domain") or "dan_su"  # unanswerable drafts with no evidence were written for Civil–Family


def main() -> int:
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    law_domain = {r["law_id"]: r.get("domain", "") for r in read_manifest(MANIFEST)}
    patch = load("master_patch.json")
    out, dropped = [], []
    for q in master:
        p = patch.get(q["id"], {})
        if p.get("drop"):
            dropped.append(q["id"])
            continue
        q.update(p.get("set", {}))
        q.setdefault("question_date", REF_DATE)
        out.append(q)
    ids = {q["id"] for q in out}
    added = 0
    for name in NEW_FILES:
        for q in load(name):
            if q["id"] in ids:
                sys.exit(f"duplicate id {q['id']} in {name}")
            q.setdefault("question_date", REF_DATE)
            q.setdefault("notes", "")
            q.setdefault("split", "dev")  # recomputed by split_clusters.py
            q["domain"] = q.get("domain") or domain_of(q, law_domain)
            q.setdefault("provenance", {})["v3_source"] = name
            out.append(q)
            ids.add(q["id"])
            added += 1
    MASTER.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    rows = read_manifest(MANIFEST)
    by_law = {r["law_id"]: r for r in rows}
    for law, fields in load("manifest_patch.json").items():
        r = by_law.get(law)
        if r is None:
            print(f"manifest: no row for {law}, skipped")
            continue
        for k in ("effective_date", "expiry_date", "replaced_by", "amended_by"):
            if k in fields:
                r[k] = fields[k]
        if fields.get("note_append") and fields["note_append"] not in r["notes"]:
            r["notes"] = (r["notes"] + " | " if r["notes"] else "") + fields["note_append"]
    write_manifest(rows, MANIFEST)
    errs = validate_manifest(read_manifest(MANIFEST), BASE / "raw" / "pdfs")
    for e in errs:
        print("manifest:", e)
    print(f"master: {len(master)} -> {len(out)} (dropped {len(dropped)}: {dropped}, added {added})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
