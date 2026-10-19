"""Task 4: deterministic Article-cluster split of master.json into dev / test, plus a 25-question smoke set.

    python scripts/eval_v2/split_clusters.py            # seed 42
    python scripts/eval_v2/verify_split.py              # leakage checks (exit code 1 on failure)
    python scripts/eval_v2/freeze.py                    # FREEZE.sha256

Algorithm (PRD FR-30 / addendum E1):
  1. Clusters = union-find components over shared gold Article, paraphrase_of, conversation, near-duplicate
     text (token Jaccard >= 0.85), same ALQAC original id (+ alqac_* same-fact tags). See cluster_lib.py.
  2. Strata = question_type (+ subtype for unanswerable and version, + answer_type for alqac). Strata are
     processed from the smallest up; for each stratum a seeded shuffle of the still-unassigned clusters that
     contain it is walked and clusters go to dev while that stratum's dev count is below its target
     (a cluster is taken when that brings the count closer to the target). All other clusters go to test.
  3. Dev targets: SCARCE types (partial, unanswerable, version, exception) 40%; every other stratum gets the
     ratio that makes the overall dev share equal to 1/3.
     Strata also carry a Civil–Family flag (domains dan_su, hon_nhan_gia_dinh), because LLM tiers run on the
     Civil–Family slice only (PRD FR-39) and that slice needs its own dev/test balance per stratum.
  4. Smoke = 25 dev questions from the Civil–Family slice, stratified by type, one per cluster, no needs_human
     items, no paraphrases.
Whole clusters are assigned, so no gold Article, paraphrase pair, conversation or near-duplicate pair can be
split. Outputs: master.json (cluster_id, split, smoke), dev.json, test.json, smoke.json, split_manifest.json,
split_report.json.
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cluster_lib import build_clusters  # noqa: E402

BASE = Path(__file__).resolve().parents[2]
OUT = BASE / "questions" / "eval_v2"
SEED = 42
SCARCE = ("partial", "unanswerable", "version", "exception")
SCARCE_DEV = 0.40
SMOKE_ALLOC = [("alqac", "true_false", 2), ("alqac", "multiple_choice", 1), ("alqac", "free_text", 2),
               ("unanswerable", None, 4), ("partial", None, 3), ("version", None, 3), ("exception", None, 2),
               ("compare", None, 3), ("everyday", None, 3), ("follow_up", None, 2)]
CIVIL_FAMILY = {"dan_su", "hon_nhan_gia_dinh"}


SUB_PRIORITY = {"unanswerable": ["near_miss", "out_of_corpus", "false_premise", "not_legal"],
                "version": ["implicit_current", "explicit_old_law", "past_date", "replaced", "current",
                            "not_yet_in_force"]}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stratum(q: dict) -> tuple:
    cf = "cf" if q.get("domain") in CIVIL_FAMILY else "other"
    t = q["question_type"]
    if t in ("unanswerable", "version"):
        return (t, q.get("subtype", ""), cf)
    if t == "alqac":
        return (t, q["answer_type"], cf)
    return (t, "", cf)


def main() -> int:
    master = json.loads((OUT / "master.json").read_text(encoding="utf-8"))
    for q in master:  # recompute everything
        for k in ("split", "cluster_id", "smoke"):
            q.pop(k, None)
    n = len(master)
    cluster_of, merges = build_clusters(master)
    members: dict[str, list[dict]] = defaultdict(list)
    for q in master:
        q["cluster_id"] = cluster_of[q["id"]]
        members[q["cluster_id"]].append(q)

    # --- ratios
    strata_items: dict[tuple, list[dict]] = defaultdict(list)
    for q in master:
        strata_items[stratum(q)].append(q)
    scarce_n = sum(len(v) for s, v in strata_items.items() if s[0] in SCARCE)
    scarce_dev = sum(round(SCARCE_DEV * len(v)) for s, v in strata_items.items() if s[0] in SCARCE)
    rest_ratio = (round(n / 3) - scarce_dev) / (n - scarce_n)
    ratio = {s: (SCARCE_DEV if s[0] in SCARCE else rest_ratio) for s in strata_items}
    target = {s: round(ratio[s] * len(v)) for s, v in strata_items.items()}

    # --- assignment
    rng = random.Random(SEED)
    side: dict[str, str] = {}
    order = sorted(strata_items, key=lambda s: (len(strata_items[s]), s))
    for s in order:
        items = strata_items[s]
        dev_now = sum(1 for q in items if side.get(q["cluster_id"]) == "dev")
        cands = sorted({q["cluster_id"] for q in items if q["cluster_id"] not in side})
        rng.shuffle(cands)
        for c in cands:
            k = sum(1 for q in members[c] if stratum(q) == s)
            if dev_now < target[s] and abs(dev_now + k - target[s]) <= abs(dev_now - target[s]):
                side[c] = "dev"
                dev_now += k
            else:
                side[c] = "test"
    # a stratum visited later may re-use clusters decided earlier, so recount for the report
    for q in master:
        q["split"] = side[q["cluster_id"]]

    # --- smoke
    dev = [q for q in master if q["split"] == "dev"]
    smoke_ids: list[str] = []
    used_clusters: set[str] = set()
    rng = random.Random(SEED)
    for qtype, atype, k in SMOKE_ALLOC:
        pool = [q for q in dev if q["question_type"] == qtype and (atype is None or q["answer_type"] == atype)
                and q.get("domain") in CIVIL_FAMILY
                and q.get("review_status") != "needs_human" and q.get("subtype") != "paraphrase"
                and not (qtype == "follow_up" and not q.get("history"))]
        pool.sort(key=lambda x: x["id"])
        rng.shuffle(pool)
        if qtype in ("unanswerable", "version"):  # spread over subtypes: round-robin
            by_sub = defaultdict(list)
            for q in pool:
                by_sub[q.get("subtype", "")].append(q)
            pri = SUB_PRIORITY[qtype]
            ordered, subs = [], sorted(by_sub, key=lambda x: (pri.index(x) if x in pri else len(pri), x))
            while any(by_sub.values()):
                for sname in subs:
                    if by_sub[sname]:
                        ordered.append(by_sub[sname].pop(0))
            pool = ordered
        picked = 0
        for q in pool:
            if picked == k:
                break
            if q["cluster_id"] in used_clusters:
                continue
            smoke_ids.append(q["id"])
            used_clusters.add(q["cluster_id"])
            picked += 1
        if picked < k:
            print(f"WARNING: smoke stratum {qtype}/{atype} got {picked} of {k}")
    for q in master:
        q["smoke"] = q["id"] in set(smoke_ids)

    # --- write
    def dump(path: Path, data):
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    dump(OUT / "master.json", master)
    dump(OUT / "dev.json", [q for q in master if q["split"] == "dev"])
    dump(OUT / "test.json", [q for q in master if q["split"] == "test"])
    dump(OUT / "smoke.json", [q for q in master if q["smoke"]])
    scripts = {n: sha256(Path(__file__).parent / n)
               for n in ("build_master.py", "cluster_lib.py", "split_clusters.py", "verify_split.py")}
    dump(OUT / "split_manifest.json", {
        "seed": SEED, "jaccard": 0.85, "dev_ratio_scarce": SCARCE_DEV, "dev_ratio_rest": round(rest_ratio, 4),
        "script_sha256": scripts,
        "items": {q["id"]: {"split": q["split"], "cluster_id": q["cluster_id"], "smoke": q["smoke"]} for q in master},
    })
    sizes = Counter(len(v) for v in members.values())
    dump(OUT / "split_report.json", {
        "n_questions": n, "n_clusters": len(members), "cluster_size_histogram": dict(sorted(sizes.items())),
        "largest_clusters": sorted(((len(v), c) for c, v in members.items()), reverse=True)[:5],
        "merges_by_edge_kind": merges,
        "dev": sum(q["split"] == "dev" for q in master), "test": sum(q["split"] == "test" for q in master),
        "smoke": len(smoke_ids),
        "targets": {"/".join(s): [target[s], len(v)] for s, v in sorted(strata_items.items())},
    })
    print(f"{n} questions, {len(members)} clusters; dev {sum(q['split'] == 'dev' for q in master)}, "
          f"test {sum(q['split'] == 'test' for q in master)}, smoke {len(smoke_ids)}; rest_ratio {rest_ratio:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
