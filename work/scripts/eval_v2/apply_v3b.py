"""v3b (2026-10-18): apply the legal patch from questions/v3_work/final/master_patch_v3b.json to master.json,
append the reviewed exception questions from final/E_exception_final.json, optionally patch manifest.csv from
final/manifest_patch_v3b.json. Every appended item gets question_date default 2025-06-01 (PRD FR-39) and
provenance.v3_source. Re-runnable against the post-v3 master (id duplicates abort).

    python scripts/eval_v2/apply_v3b.py
    python scripts/eval_v2/apply_v3b.py --patch master_patch_v3b.json --new E_exception_final.json
    python scripts/eval_v2/split_clusters.py && python scripts/eval_v2/verify_split.py
"""
from __future__ import annotations

import argparse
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
FAMILY_LAWS = {"52/2014/QH13", "22/2000/QH10", "52/2010/QH12", "60/2014/QH13", "126/2014/NĐ-CP"}
CIVIL_LAWS = {"91/2015/QH13", "33/2005/QH11"}


def load(name: str):
    p = FINAL / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def domain_of(q: dict, law_domain: dict) -> str:
    laws = {e.get("law_id") for e in q.get("evidence", [])}
    for p in q.get("parts", []) or []:
        laws |= {e.get("law_id") for e in p.get("evidence", [])}
    if laws & FAMILY_LAWS:
        return "hon_nhan_gia_dinh"
    if laws & CIVIL_LAWS:
        return "dan_su"
    other = sorted({law_domain[x] for x in laws if law_domain.get(x)})
    if other:
        return other[0]
    return q.get("domain") or "dan_su"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--patch", default="master_patch_v3b.json",
                    help="patch file in questions/v3_work/final/ (set/drop per item id)")
    ap.add_argument("--new", nargs="*", default=["E_exception_final.json"],
                    help="files in questions/v3_work/final/ whose items are appended to master")
    ap.add_argument("--manifest-patch", default="manifest_patch_v3b.json",
                    help="manifest patch file in questions/v3_work/final/ (empty for none)")
    args = ap.parse_args()

    master = json.loads(MASTER.read_text(encoding="utf-8"))
    law_domain = {r["law_id"]: r.get("domain", "") for r in read_manifest(MANIFEST)}

    patch = load(args.patch)
    if patch is None:
        print(f"patch {args.patch} not found, skipping")
        patch = {}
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
    for name in args.new:
        items = load(name)
        if items is None:
            print(f"new-items file {name} not found, skipping")
            continue
        for q in items:
            if q["id"] in ids:
                sys.exit(f"duplicate id {q['id']} in {name} (already in master)")
            q.setdefault("question_date", REF_DATE)
            q.setdefault("notes", "")
            q.setdefault("split", "dev")  # recomputed by split_clusters.py
            q["domain"] = q.get("domain") or domain_of(q, law_domain)
            q.setdefault("provenance", {})["v3_source"] = name
            out.append(q)
            ids.add(q["id"])
            added += 1
    MASTER.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    mpatch = load(args.manifest_patch)
    if mpatch:
        rows = read_manifest(MANIFEST)
        by_law = {r["law_id"]: r for r in rows}
        for law, fields in mpatch.items():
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
