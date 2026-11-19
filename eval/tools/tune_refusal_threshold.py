#!/usr/bin/env python3
"""Tune the B_thr refusal threshold on Dev (Story 4.4b, FR-38).

    python eval/tools/tune_refusal_threshold.py --run <run_id> [--date YYYY-MM-DD]

Input: a completed Dev run artifact ``eval/runs/<run_id>.json`` whose records carry
``rerank_top_score`` (V3, ``--stop-after rerank``). The score is the gate's own input
(max over all Parts); the gate refuses iff ``score < threshold``. Positive class is
Dev ``unanswerable``, negative is Dev answerable; ``partial`` and items with no score
(degraded) are excluded and counted. Writes ``threshold-tune-<date>.json``; the chosen
threshold is then committed by hand into ``api/config/rungs.yaml`` (B_thr).

Exit 1 with ``test_items_forbidden`` on stderr (and no file) when any Test id is present.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
RUNS_DIR = REPO / "eval" / "runs"
QUESTIONS_DIR = REPO / "work" / "questions" / "eval_v2"


class TuneError(Exception):
    pass


def lf_sha256(path: Path) -> str:
    """SHA-256 of the canonical LF content (as in the freeze manifest)."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def sweep(scored: list[tuple[float, bool]]) -> list[dict[str, Any]]:
    """One row per distinct score; ``scored`` is ``(score, is_unanswerable)``. Refuse iff score < threshold."""
    rows = []
    for threshold in sorted({score for score, _ in scored}):
        tp = sum(1 for s, pos in scored if pos and s < threshold)
        fp = sum(1 for s, pos in scored if not pos and s < threshold)
        fn = sum(1 for s, pos in scored if pos and s >= threshold)
        denom = 2 * tp + fp + fn
        rows.append({"threshold": threshold, "f1": 2 * tp / denom if denom else 0.0, "tp": tp, "fp": fp, "fn": fn})
    return rows


def choose(rows: list[dict[str, Any]]) -> float:
    """Highest F1; ties go to the lower threshold."""
    return min(rows, key=lambda r: (-r["f1"], r["threshold"]))["threshold"]


def tune(artifact: dict[str, Any], questions_dir: Path) -> dict[str, Any]:
    run = artifact["run"]
    if run.get("status") != "completed":
        raise TuneError(f"run_not_completed: {run.get('run_id')}")
    manifest_path = questions_dir / "split_manifest.json"
    splits = {k: v["split"] for k, v in json.loads(manifest_path.read_text(encoding="utf-8"))["items"].items()}
    results = artifact["results"]
    if any(splits.get(r["question_id"]) == "test" for r in results):
        raise TuneError("test_items_forbidden")
    if run.get("tier") != "dev" or run.get("rung") != "V3" or any(r.get("stop_after") != "rerank" for r in results):
        raise TuneError("wrong_run: need a dev V3 run with every item stop_after=rerank")
    dev = {i["id"]: i["question_type"]
           for i in json.loads((questions_dir / "dev.json").read_text(encoding="utf-8"))}
    unknown = sorted(r["question_id"] for r in results if r["question_id"] not in dev)
    if unknown:
        raise TuneError(f"unknown_items: {', '.join(unknown[:5])}")
    excluded = {"degraded": 0, "missing_score": 0, "partial": 0}
    scored: list[tuple[float, bool]] = []
    for row in sorted(results, key=lambda r: r["question_id"]):
        kind = dev[row["question_id"]]
        if kind == "partial":
            excluded["partial"] += 1
            continue
        score = (row.get("record") or {}).get("rerank_top_score")
        if row.get("degraded"):
            excluded["degraded"] += 1
            continue
        if score is None:
            excluded["missing_score"] += 1
            continue
        scored.append((float(score), kind == "unanswerable"))
    if not scored or not any(pos for _, pos in scored):
        raise TuneError("no_scored_positives")
    rows = sweep(scored)
    return {
        "source_run_id": run["run_id"],
        "rung": run["rung"],
        "corpus_version": run["corpus_version"],
        "split_manifest_sha256": lf_sha256(manifest_path),
        "n_positive": sum(1 for _, pos in scored if pos),
        "n_negative": sum(1 for _, pos in scored if not pos),
        "excluded": excluded,
        "candidates": rows,
        "chosen_threshold": choose(rows),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", required=True, help="run_id of the Dev rerank-sweep run")
    parser.add_argument("--runs-dir", type=Path, default=RUNS_DIR)
    parser.add_argument("--questions-dir", type=Path, default=QUESTIONS_DIR)
    parser.add_argument("--date", default=date.today().isoformat())
    args = parser.parse_args(argv)
    try:
        artifact = json.loads((args.runs_dir / f"{args.run}.json").read_text(encoding="utf-8"))
        payload = tune(artifact, args.questions_dir)
    except (TuneError, OSError, ValueError, KeyError, TypeError) as exc:
        print(str(exc) if isinstance(exc, TuneError) else f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    out = args.runs_dir / f"threshold-tune-{args.date}.json"
    out.write_bytes((json.dumps(payload, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
