#!/usr/bin/env python3
"""Checker false-rejection proxy over completed V5a Dev runs (Story 4.4c).

    python eval/tools/checker_rejections.py <v5a_run_id> [<second_v5a_run_id>] [--date YYYY-MM-DD]

V5a (observe) keeps every claim with its verdict, so the verdicts of ``answer`` claims on answerable
items show what enforce mode would drop. A rejected ``answer`` claim that cites a gold (law_id,
article_id) is a *probable* false rejection (a proxy: it needs the owner's spot-check, it is not a
grade). With two runs (old prompt, new prompt) the claims whose verdict flipped are listed with
their texts. Writes ``eval/runs/checker-rejections-<date>.json``; exit 1 with ``wrong_run`` on stderr
when a run is not a completed V5a Dev run (no file is written).
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
for _path in (REPO / "eval", REPO / "api"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from metrics.__main__ import render  # noqa: E402
from metrics.answer import gold_answerability  # noqa: E402
from metrics.citations import _gold_set, _key  # noqa: E402
from metrics.compare import check_paired  # noqa: E402
from metrics.load import QUESTIONS_DIR, RUNS_DIR, Gold, MetricsError, RunData, load_gold, load_run_data  # noqa: E402

REJECTED = ("unsupported", "contradicted")


def _answerable_claims(data: RunData, gold: Gold):
    for item in data.items:
        if item.answer_status is None or gold_answerability(gold.item(item.question_id)) != "answerable":
            continue
        for claim in item.record.get("claims") or []:
            yield item, claim


def summarize(data: RunData, gold: Gold) -> dict[str, Any]:
    counts: Counter[str] = Counter()
    false_rejections: dict[str, list[str]] = {}
    for item, claim in _answerable_claims(data, gold):
        counts[f"{claim['kind']}.{claim['verdict']}"] += 1
        if claim["kind"] != "answer" or claim["verdict"] not in REJECTED:
            continue
        wanted = _gold_set(gold, item.question_id)
        if any(_key(c["law_id"], c["article_id"]) in wanted for c in claim.get("citations") or []):
            false_rejections.setdefault(item.question_id, []).append(claim["claim_id"])
    answer_total = sum(n for k, n in counts.items() if k.startswith("answer."))
    rejected = sum(counts[f"answer.{v}"] for v in REJECTED)
    return {
        "run_id": data.run["run_id"], "config_hash": data.run["config_hash"],
        "claim_counts": dict(sorted(counts.items())),
        "answer_claims": answer_total, "answer_claims_rejected": rejected,
        "probable_false_rejection_claims": sum(len(v) for v in false_rejections.values()),
        "probable_false_rejection_items": sorted(false_rejections),
        "probable_false_rejections": {q: sorted(c) for q, c in sorted(false_rejections.items())},
    }


def flips(old: RunData, new: RunData, gold: Gold) -> dict[str, Any]:
    """Claims present in both runs (same item, claim id, kind and text) whose verdict differs, plus coverage counts.

    ``claims_only_in_old`` / ``claims_only_in_new`` / ``claims_changed_text`` count the claims that cannot be
    compared (keyed by question id + claim id over answerable items), so the owner sees how much the flip list covers.
    """
    before = {(i.question_id, c["claim_id"]): c for i, c in _answerable_claims(old, gold)}
    after = {(i.question_id, c["claim_id"]): c for i, c in _answerable_claims(new, gold)}
    flipped, changed = [], 0
    for (qid, cid), claim in after.items():
        prior = before.get((qid, cid))
        if prior is None:
            continue
        if (prior["kind"], prior["text"]) != (claim["kind"], claim["text"]):
            changed += 1
        elif prior["verdict"] != claim["verdict"]:
            flipped.append({"question_id": qid, "claim_id": cid, "kind": claim["kind"],
                            "part_id": claim.get("part_id"), "old_verdict": prior["verdict"],
                            "new_verdict": claim["verdict"], "text": claim["text"]})
    return {"flipped_claims": sorted(flipped, key=lambda r: (r["question_id"], r["claim_id"])),
            "claims_only_in_old": len(before.keys() - after.keys()),
            "claims_only_in_new": len(after.keys() - before.keys()),
            "claims_changed_text": changed}


def _load_v5a_dev(run_id: str, runs_dir: Path) -> RunData:
    data = load_run_data(run_id, runs_dir=runs_dir)
    if data.arm != "V5a" or data.tier != "dev":
        raise MetricsError("wrong_run", f"{run_id} is {data.arm}/{data.tier}, need V5a/dev")
    return data


def build(run_ids: list[str], runs_dir: Path, questions_dir: Path) -> dict[str, Any]:
    runs = [_load_v5a_dev(r, runs_dir) for r in run_ids]
    gold = load_gold(questions_dir)
    payload: dict[str, Any] = {"tier": "dev", "rung": "V5a", "runs": [summarize(r, gold) for r in runs]}
    if len(runs) == 2:
        check_paired(runs[0], runs[1])
        payload.update(flips(runs[0], runs[1], gold))
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", help="one V5a Dev run id, or two (old prompt, new prompt)")
    parser.add_argument("--date", help="YYYY-MM-DD for the file name (default: today)")
    parser.add_argument("--runs-dir", type=Path, default=RUNS_DIR)
    parser.add_argument("--questions-dir", type=Path, default=QUESTIONS_DIR)
    args = parser.parse_args(argv)
    if len(args.runs) > 2:
        parser.error("at most two run ids")
    try:
        payload = build(args.runs, args.runs_dir, args.questions_dir)
    except MetricsError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    out = args.runs_dir / f"checker-rejections-{args.date or date.today().isoformat()}.json"
    out.write_bytes(render(payload))
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
