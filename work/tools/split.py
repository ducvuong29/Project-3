"""Deterministic dev/test split, stratified by question_type.

Within each question_type group, questions are sorted by id, shuffled with a fixed
seed, and the first round(n * dev_ratio) go to dev. Same input + seed -> same split.
Follow-up questions sharing a "group" (the id prefix before '#', e.g. 'conv3#2') stay
in the same split so a conversation is never split across dev and test.

Example:
    python split.py ../data/questions_mapped.jsonl --out ../data/questions_split.jsonl --seed 42 --dev-ratio 0.33
"""
from __future__ import annotations

import argparse
import random
import sys
from collections import Counter, defaultdict

from textutil import read_json_or_jsonl, write_json_or_jsonl


def group_key(q: dict) -> str:
    """Questions with ids like 'conv3#1', 'conv3#2' form one group."""
    return str(q["id"]).split("#", 1)[0]


def split_questions(questions: list[dict], dev_ratio: float = 1 / 3, seed: int = 42) -> list[dict]:
    """Return new question dicts with 'split' set to 'dev' or 'test'."""
    # Build groups (usually one question per group) and stratify groups by question_type.
    groups: dict[str, list[dict]] = defaultdict(list)
    for q in questions:
        groups[group_key(q)].append(q)
    strata: dict[str, list[str]] = defaultdict(list)
    for g, qs in groups.items():
        strata[qs[0].get("question_type", "")].append(g)

    rng = random.Random(seed)
    assignment: dict[str, str] = {}
    for qtype in sorted(strata):
        keys = sorted(strata[qtype])
        rng.shuffle(keys)
        n_dev = round(len(keys) * dev_ratio)
        for i, g in enumerate(keys):
            assignment[g] = "dev" if i < n_dev else "test"
    return [dict(q, split=assignment[group_key(q)]) for q in questions]


def summary(questions: list[dict]) -> str:
    c = Counter((q.get("question_type"), q["split"]) for q in questions)
    lines = []
    for qt in sorted({k[0] for k in c}):
        lines.append(f"{qt:<14} dev={c[(qt, 'dev')]:<4} test={c[(qt, 'test')]}")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic stratified dev/test split.")
    ap.add_argument("questions", help="Questions file (.json or .jsonl)")
    ap.add_argument("--out", required=True, help="Output file with 'split' field")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--dev-ratio", type=float, default=1 / 3)
    args = ap.parse_args(argv)
    qs = split_questions(read_json_or_jsonl(args.questions), args.dev_ratio, args.seed)
    write_json_or_jsonl(args.out, qs)
    print(summary(qs))
    print(f"Wrote {len(qs)} questions to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
