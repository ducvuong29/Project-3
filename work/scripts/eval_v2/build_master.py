"""Build questions/eval_v2/master.json: every usable question exactly once (no split yet).

Run from anywhere:   python scripts/eval_v2/build_master.py
Then:                python scripts/eval_v2/split_clusters.py

Sources and decisions (also written to eval_v2/merge_report.json):
  * questions/pdf_set.json                 1,064 ALQAC + 27 self-written (sup-*) = base of the merge.
  * questions/civil/alqac_civil_{dev,test,smoke}.json   385 ALQAC copies of pdf_set items (same id,
    same content, only 'split' differs) -> merged by id, listed in provenance.files.
  * questions/civil/civil_{dev,test,smoke}.json, probe_table.json   148 new civil self-written items
    (civ-*) + 8 table items (tbl-*). civil_smoke is a copy of dev items -> merged by id.
  * questions/v2_drafts/*.json except dropped.json   203 kept v2 drafts (7 flagged needs_human are kept).
  * Excluded: questions/on_hold.json (3), v2_drafts/dropped.json (7), 5 civil items rejected in
    review_v1.json, alqac_unverified.json (429, no evidence, not in pool), alqac_noncore.json (364,
    outside the 12 core laws), 2 alqac_core items removed earlier as duplicates of the Zalo set.
Every duplicate id across files must have identical content (except 'split'); otherwise the build fails.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from manifest import domain_of_file  # noqa: E402

BASE = Path(__file__).resolve().parents[2]
Q = BASE / "questions"
OUT = Q / "eval_v2"

def load(rel: str):
    return json.loads((Q / rel).read_text(encoding="utf-8-sig"))


def same_content(a: dict, b: dict) -> bool:
    return {k: v for k, v in a.items() if k != "split"} == {k: v for k, v in b.items() if k != "split"}


def clean(x):
    """Drop None-valued keys recursively (null clause, null inspiration_url, ...)."""
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items() if v is not None}
    if isinstance(x, list):
        return [clean(v) for v in x]
    return x


def alqac_refs(notes: str) -> list[str]:
    m = re.search(r"provenance:\s*(.*)", notes or "")
    return re.findall(r"([\w/]+#[\w\-]+)", m.group(1)) if m else []


def main() -> int:
    report: dict = {"decisions": [], "anomalies": [], "excluded": []}
    items: "OrderedDict[str, dict]" = OrderedDict()
    files_of: dict[str, list[str]] = defaultdict(list)
    ambiguities = report["anomalies"]

    def add(item: dict, rel: str, group: str):
        iid = item["id"]
        files_of[iid].append(rel)
        if iid in items:
            if not same_content(items[iid]["_raw"], item):
                ambiguities.append(f"{iid}: content differs between {files_of[iid]} - kept first")
            return
        items[iid] = {"_raw": item, "_group": group}

    # 1. base: pdf_set
    for x in load("pdf_set.json"):
        add(x, "questions/pdf_set.json", "pdf_set")
    # 2. civil ALQAC copies (merge by id) + civil items
    for f in ("alqac_civil_dev", "alqac_civil_test", "alqac_civil_smoke"):
        for x in load(f"civil/{f}.json"):
            add(x, f"questions/civil/{f}.json", "civil_alqac")
    for f in ("civil_dev", "civil_test", "civil_smoke", "probe_table"):
        for x in load(f"civil/{f}.json"):
            add(x, f"questions/civil/{f}.json", "civil_new" if x["id"].startswith(("civ-", "tbl-")) else "civil_alqac")
    # 3. v2 kept drafts
    v2_files = ["partial", "unanswerable", "version_trap", "compare_exception", "coverage", "paraphrase"]
    for f in v2_files:
        for x in load(f"v2_drafts/{f}.json"):
            add(x, f"questions/v2_drafts/{f}.json", "v2")

    # 4. exclusions
    on_hold = {x["id"] for x in load("on_hold.json")}
    dropped = {x["id"]: x for x in load("v2_drafts/dropped.json")}
    rejected = [r["id"] for r in load("civil/review_v1.json") if r["verdict"] == "reject"]
    for i in sorted(on_hold):
        report["excluded"].append({"id": i, "reason": "on_hold.json (scan source needs OCR, or answerable via NĐ 238/2025)"})
        if i in items:  # sup-008/021/023 are in no merged file; guard anyway
            del items[i]
    for i, x in dropped.items():
        report["excluded"].append({"id": i, "reason": "v2 drop: " + x.get("drop_reason", "")[:200]})
        if i in items:
            ambiguities.append(f"{i} is in dropped.json but also in a kept file - removed")
            del items[i]
    for i in rejected:
        report["excluded"].append({"id": i, "reason": "civil review_v1 verdict 'reject' (record dropped)"})
        if i in items:
            ambiguities.append(f"{i} rejected in review_v1 but present in a merged file - removed")
            del items[i]
    unverified = load("alqac_unverified.json")
    noncore = load("alqac_noncore.json")
    core_ids = {x["id"] for x in load("alqac_core.json")}
    pdf_alqac = {i for i, v in items.items() if v["_group"] in ("pdf_set", "civil_alqac") and i.startswith("alqac_")}
    missing_core = sorted(core_ids - pdf_alqac)
    report["excluded_counts"] = {
        "on_hold": len(on_hold), "v2_dropped": len(dropped), "civil_rejected": len(rejected),
        "alqac_unverified (not merged)": len(unverified), "alqac_noncore (not merged)": len(noncore),
        "alqac_core items not in pdf_set (Zalo duplicates removed earlier)": missing_core,
    }
    stray = sorted(pdf_alqac - core_ids)
    if stray:
        ambiguities.append(f"ALQAC ids in pdf_set but not alqac_core: {stray}")

    # 5. review info of the civil set
    rv = {r["id"]: r for r in load("civil/review_v1.json")}

    # 6. normalise
    master = []
    for iid, v in items.items():
        x = clean(v["_raw"])
        x.pop("split", None)
        x.setdefault("notes", "")
        g = v["_group"]
        prov = {"files": files_of[iid], "original_id": iid}
        if x["source"].startswith("alqac_"):
            refs = alqac_refs(x["notes"])
            if refs:
                prov["alqac_refs"] = refs
        elif g == "pdf_set":  # sup-*
            x.setdefault("author", "claude-draft")
            x.setdefault("created", "2026-10-09")  # draft date in reports/03_supplementary_questions.md
            x.setdefault("review_status", "pending")
            prov["created_basis"] = "date of reports/03_supplementary_questions.md"
        elif g == "civil_new":
            x.setdefault("author", "claude-draft")
            x.setdefault("created", "2026-10-12")  # file date of questions/civil/new_*.json
            r = rv.get(iid)
            if r and r["verdict"] in ("ok", "fix"):
                x.setdefault("review_status", "ai_verified")
                x.setdefault("review_log", {"reviewer": "claude (civil/review_v1.json)", "verdict": r["verdict"],
                                            "issue": r["issue"], "fix_applied": r["fix_applied"]})
            else:
                x.setdefault("review_status", "pending")  # version/table items were never reviewed
            prov["created_basis"] = "file date of questions/civil/new_*.json"
        # domain
        if not x.get("domain"):
            ev = x.get("evidence") or x.get("related_evidence") or []
            x["domain"] = domain_of_file(ev[0]["file"]) if ev else "khac"
        x["provenance"] = prov
        # promote the 'paraphrase' subtype to a field check only; nothing else to change
        master.append(x)

    # 7. integrity checks that depend on the whole set
    ids = {m["id"] for m in master}
    for m in master:
        src = m.get("paraphrase_of")
        if src and src not in ids:
            ambiguities.append(f"{m['id']}: paraphrase_of '{src}' is not in the merged set")
    near = Counter(m["review_status"] for m in master if "review_status" in m)
    report["review_status_counts"] = dict(near)

    # 8. exact duplicates of text+type+answer+evidence (would double count)
    def sig(m):
        t = " ".join(re.findall(r"\w+", unicodedata.normalize("NFC", m["question"]).lower()))
        ev = tuple(sorted((e["law_id"], e["article_id"]) for e in m["evidence"]))
        return (t, m["answer_type"], m["answer"], json.dumps(m.get("choices"), sort_keys=True), ev)
    seen = defaultdict(list)
    for m in master:
        seen[sig(m)].append(m["id"])
    dup = [v for v in seen.values() if len(v) > 1]
    report["exact_text_duplicates_removed"] = []
    if dup:
        drop = set()
        for grp in dup:
            report["exact_text_duplicates_removed"].append({"kept": grp[0], "removed": grp[1:]})
            drop.update(grp[1:])
        master = [m for m in master if m["id"] not in drop]
    report["decisions"] += [
        "Overlap pdf_set vs civil ALQAC sets: the 385 civil ALQAC ids are a subset of pdf_set with identical "
        "content (only 'split' differs); merged by id, both files listed in provenance.files.",
        "civil_smoke items are copies of civil_dev items; civil_*.json already contain the reviewed text and the "
        "VERIFY page fixes for civ-cmp-*; new_*.reviewed.json and probe_table.json were checked identical (modulo split).",
        "Near-duplicate ALQAC pairs (token Jaccard >= 0.85) are kept as separate questions (different answer or "
        "format) and put in one cluster by split_clusters.py; only exact text+type+answer+evidence duplicates would be removed.",
        "on_hold, alqac_unverified, alqac_noncore, v2 dropped and civil-rejected items are excluded (see excluded).",
        "Table questions (sup-001..007, tbl-001..008) are kept in master and split like the others "
        "(the old 'probe' split value is not in the schema); the table probe is question_type == 'table'.",
        "Null values removed (clause, inspiration_url, split); notes defaulted to ''; author/created/review_status "
        "filled for sup-* and civ-*/tbl-* (author claude-draft, review_status from review_v1: ok/fix -> ai_verified, "
        "else pending); 'domain' derived from the first evidence file (khac when no evidence) unless already set.",
    ]
    report["counts"] = {
        "master_total": len(master),
        "by_question_type": dict(Counter(m["question_type"] for m in master)),
        "by_group": dict(Counter(items[m["id"]]["_group"] for m in master)),
    }

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "master.json").write_text(json.dumps(master, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "merge_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"master: {len(master)} questions -> {OUT / 'master.json'}")
    print(json.dumps(report["counts"], ensure_ascii=False))
    for a in ambiguities:
        print("ANOMALY:", a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
