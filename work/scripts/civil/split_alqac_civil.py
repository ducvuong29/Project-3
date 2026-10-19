#!/usr/bin/env python3
"""Split ALQAC civil-law questions (BLDS + HNGD) into smoke/dev/test (seed 42)."""
import collections
import hashlib
import json
import random
from pathlib import Path

WORK = Path(__file__).resolve().parents[2]
SRC = WORK / "questions" / "pdf_set.json"
OUT = WORK / "questions" / "civil"
ALLOWED = {
    "core_91-2015-QH13_bo-luat-dan-su.pdf",
    "core_52-2014-QH13_luat-hon-nhan-va-gia-dinh.pdf",
}
SEED = 42
N_SMOKE = 30
N_DEV = 120
FILE_SHORT = {
    "core_91-2015-QH13_bo-luat-dan-su.pdf": "BLDS",
    "core_52-2014-QH13_luat-hon-nhan-va-gia-dinh.pdf": "HNGD",
}


def largest_remainder(counts, k):
    total = sum(counts.values())
    quota = {s: k * c / total for s, c in counts.items()}
    alloc = {s: int(q) for s, q in quota.items()}
    left = k - sum(alloc.values())
    for s in sorted(counts, key=lambda s: (-(quota[s] - alloc[s]), s))[:left]:
        alloc[s] += 1
    assert sum(alloc.values()) == k
    assert all(alloc[s] <= counts[s] for s in counts)
    return alloc


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    sha_before = sha(SRC)
    data = json.loads(SRC.read_text(encoding="utf-8"))
    sel = [
        q for q in data
        if q.get("question_type") == "alqac"
        and q.get("evidence")
        and all(e.get("file") in ALLOWED for e in q["evidence"])
    ]
    ids = [q["id"] for q in sel]
    assert len(ids) == len(set(ids)), "duplicate ids in selection"
    print("total records:", len(data), "selected:", len(sel))
    multi = sum(1 for q in sel if len({e["file"] for e in q["evidence"]}) > 1)
    print("multi-file evidence items:", multi)

    groups = collections.defaultdict(list)
    for q in sel:
        groups[(q["evidence"][0]["file"], q["answer_type"])].append(q)
    keys = sorted(groups)
    for k in keys:
        groups[k].sort(key=lambda q: q["id"])
    counts = {k: len(groups[k]) for k in keys}

    rng = random.Random(SEED)
    for k in keys:
        rng.shuffle(groups[k])

    smoke_alloc = largest_remainder(counts, N_SMOKE)
    pool = {k: counts[k] - smoke_alloc[k] for k in keys}
    dev_alloc = largest_remainder(pool, N_DEV)

    sets = {"smoke": [], "dev": [], "test": []}
    for k in keys:
        g = groups[k]
        a, d = smoke_alloc[k], dev_alloc[k]
        sets["smoke"] += g[:a]
        sets["dev"] += g[a:a + d]
        sets["test"] += g[a + d:]

    # self-check
    per_set_ids = {n: [q["id"] for q in v] for n, v in sets.items()}
    all_ids = [i for n in sets for i in per_set_ids[n]]
    assert len(all_ids) == len(set(all_ids)), "id appears in two sets"
    assert set(all_ids) == set(ids), "union != selection"
    assert len(sets["smoke"]) == N_SMOKE and len(sets["dev"]) == N_DEV
    bad_pages = []
    empty_ev = []
    for n, v in sets.items():
        for q in v:
            if not q.get("evidence"):
                empty_ev.append(q["id"])
            for e in q.get("evidence") or []:
                if e.get("start_page") is None or e.get("end_page") is None:
                    bad_pages.append(q["id"])
    print("self-check: disjoint OK, union OK; empty evidence:", len(empty_ev),
          "missing pages:", len(bad_pages))

    OUT.mkdir(parents=True, exist_ok=True)
    for n, v in sets.items():
        out = []
        for q in sorted(v, key=lambda q: q["id"]):
            c = dict(q)
            c["split"] = n
            out.append(c)
        (OUT / f"alqac_civil_{n}.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(n, len(out))

    def cnt(n):
        return collections.Counter((q["evidence"][0]["file"], q["answer_type"]) for q in sets[n])
    c_s, c_d, c_t = cnt("smoke"), cnt("dev"), cnt("test")

    lines = [
        "# ALQAC civil splits (BLDS + HNGD)",
        "",
        f"- Source: `questions/pdf_set.json` (not modified; sha256 {sha_before[:12]}...)",
        "- Selection rule: `question_type == \"alqac\"` and every `evidence[].file` in "
        "{`core_91-2015-QH13_bo-luat-dan-su.pdf`, `core_52-2014-QH13_luat-hon-nhan-va-gia-dinh.pdf`}.",
        f"- Selected: {len(sel)} questions.",
        f"- Seed: {SEED} (`random.Random({SEED})`), shuffle within each stratum.",
        "- Stratum: (primary evidence file = `evidence[0].file`, `answer_type`).",
        "- Allocation: proportional with largest-remainder rounding. Smoke = 30 from the full "
        "selection; dev = 120 from the remainder; test = all remaining items.",
        "- Each copy keeps all fields unchanged except `split` (set to smoke/dev/test).",
        "",
        "## Counts per file x answer_type",
        "",
        "| Primary file | answer_type | Stratum size | smoke | dev | test |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for k in keys:
        f, at = k
        lines.append(f"| {FILE_SHORT.get(f, f)} | {at} | {counts[k]} | {c_s[k]} | {c_d[k]} | {c_t[k]} |")
    lines.append(f"| **Total** | | **{len(sel)}** | **{len(sets['smoke'])}** | "
                 f"**{len(sets['dev'])}** | **{len(sets['test'])}** |")
    lines += [
        "",
        "## Counts per file",
        "",
        "| Primary file | smoke | dev | test | total |",
        "|---|---:|---:|---:|---:|",
    ]
    files = sorted({k[0] for k in keys})
    for f in files:
        s = sum(v for k, v in c_s.items() if k[0] == f)
        d = sum(v for k, v in c_d.items() if k[0] == f)
        t = sum(v for k, v in c_t.items() if k[0] == f)
        lines.append(f"| {FILE_SHORT.get(f, f)} | {s} | {d} | {t} | {s + d + t} |")
    lines += [
        "",
        "## Self-check",
        "",
        "- No id appears in two sets; union of the three sets equals the selection.",
        f"- Empty evidence: {len(empty_ev)}; evidence items missing start_page/end_page: {len(bad_pages)}.",
        "",
        "Script: `scripts/civil/split_alqac_civil.py`.",
        "",
    ]
    (OUT / "README_splits.md").write_text("\n".join(lines), encoding="utf-8")

    sha_after = sha(SRC)
    print("pdf_set.json unchanged:", sha_before == sha_after)


if __name__ == "__main__":
    main()
