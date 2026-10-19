"""Leakage checks on questions/eval_v2/{master,dev,test,smoke}.json. Exit code 1 if any check fails.

Independent of the cluster ids: every rule is re-computed from the question content.
    python scripts/eval_v2/verify_split.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cluster_lib import conv_group, gold_articles, near_duplicate_pairs  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "questions" / "eval_v2"


def load(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def main() -> int:
    master, dev, test, smoke = (load(f"{n}.json") for n in ("master", "dev", "test", "smoke"))
    side = {q["id"]: q["split"] for q in master}
    results: list[tuple[str, bool, str]] = []

    def check(name: str, bad: list, detail: str = ""):
        results.append((name, not bad, f"{len(bad)} violations {bad[:5]}" if bad else (detail or "ok")))

    check("files: dev + test == master, disjoint",
          [] if ({q["id"] for q in dev} | {q["id"] for q in test}) == set(side)
          and not ({q["id"] for q in dev} & {q["id"] for q in test}) else ["mismatch"],
          f"dev {len(dev)} + test {len(test)} = master {len(master)}")
    check("every item has split dev|test", [i for i, s in side.items() if s not in ("dev", "test")])
    check("files match master split", [q["id"] for q in dev if side[q["id"]] != "dev"]
          + [q["id"] for q in test if side[q["id"]] != "test"])
    check("smoke subset of dev", [q["id"] for q in smoke if side[q["id"]] != "dev"],
          f"{len(smoke)} smoke questions, all in dev")

    art_sides: dict[tuple, set] = defaultdict(set)
    for q in master:
        for g in gold_articles(q):
            art_sides[g].add(q["split"])
    n_art = len(art_sides)
    check("gold Articles shared across dev/test", [g for g, s in art_sides.items() if len(s) > 1],
          f"0 of {n_art} gold Articles on both sides")

    bad = [q["id"] for q in master if q.get("paraphrase_of") and side.get(q["paraphrase_of"]) != q["split"]]
    n_para = sum(1 for q in master if q.get("paraphrase_of"))
    check("paraphrase pairs across sides", bad, f"0 of {n_para} paraphrase pairs split")

    conv: dict[str, set] = defaultdict(set)
    for q in master:
        g = conv_group(q)
        if g:
            conv[g].add(q["split"])
    check("conversations split", [g for g, s in conv.items() if len(s) > 1], f"0 of {len(conv)} conversations split")

    pairs = near_duplicate_pairs(master)
    check("near-duplicate pairs (Jaccard >= 0.85) across sides", [(a, b) for a, b, _ in pairs if side[a] != side[b]],
          f"0 of {len(pairs)} pairs split")

    refs: dict[str, set] = defaultdict(set)
    for q in master:
        for r in (q.get("provenance") or {}).get("alqac_refs", []):
            refs[r].add(q["split"])
    check("same ALQAC original id across sides", [r for r, s in refs.items() if len(s) > 1],
          f"0 of {len(refs)} original ids split")

    cl: dict[str, set] = defaultdict(set)
    for q in master:
        cl[q["cluster_id"]].add(q["split"])
    check("clusters split", [c for c, s in cl.items() if len(s) > 1], f"0 of {len(cl)} clusters split")

    check("duplicate ids", [i for i, c in Counter(q["id"] for q in master).items() if c > 1])

    width = max(len(r[0]) for r in results)
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name:<{width}}  {detail}")
    failed = [r for r in results if not r[1]]
    print("ALL CHECKS PASSED" if not failed else f"{len(failed)} CHECK(S) FAILED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
