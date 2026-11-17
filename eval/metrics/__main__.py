"""CLI: ``python -m metrics run <run_id> [--v5a-run ID]`` and ``python -m metrics compare <a> <b>``.

Run from ``eval/``. Offline: reads ``<runs-dir>/<run_id>.json`` and the frozen question files,
writes ``<run_id>.metrics.json`` or ``<first>__<second>.compare.json``. Exit 1 prints one stderr
line holding the error code (``run_not_completed``, ``runs_not_paired``, ``pair_not_preregistered``...).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .answer import answer_rows, sm12_side_by_side
from .citations import citation_rows
from .compare import check_paired, compare_runs
from .load import QUESTIONS_DIR, RUNS_DIR, MetricsError, exclusion_lists, load_gold, load_run_data
from .retrieval import retrieval_rows


def render(payload: dict[str, Any]) -> bytes:
    """Sorted keys, LF, UTF-8, trailing newline: byte-reproducible."""
    return (json.dumps(payload, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def build_metrics(data, gold, v5a=None) -> dict[str, Any]:
    rows, lists = [], exclusion_lists(data.items)
    for part_rows, part_lists in (retrieval_rows(data, gold), answer_rows(data, gold), citation_rows(data, gold)):
        rows += part_rows
        lists.update(part_lists)
    if v5a is not None:
        if (v5a.arm, data.arm) != ("V5a", "V5b"):
            raise MetricsError("runs_not_paired", f"--v5a-run needs rungs (V5a, V5b), got ({v5a.arm}, {data.arm})")
        check_paired(data, v5a)
        rows += sm12_side_by_side(v5a, data, gold)
    return {"rows": rows, "lists": lists}


def _write(path: Path, payload: dict[str, Any]) -> None:
    path.write_bytes(render(payload))


def run_command(args: argparse.Namespace) -> Path:
    data = load_run_data(args.run_id, runs_dir=args.runs_dir)
    v5a = load_run_data(args.v5a_run, runs_dir=args.runs_dir) if args.v5a_run else None
    payload = build_metrics(data, load_gold(args.questions_dir), v5a)
    out = args.runs_dir / f"{args.run_id}.metrics.json"
    _write(out, payload)
    return out


def compare_command(args: argparse.Namespace) -> Path:
    a = load_run_data(args.run_a, runs_dir=args.runs_dir)
    b = load_run_data(args.run_b, runs_dir=args.runs_dir)
    payload = compare_runs(a, b, load_gold(args.questions_dir))
    out = args.runs_dir / f"{payload['first_run_id']}__{payload['second_run_id']}.compare.json"
    _write(out, payload)
    return out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="metrics", description=__doc__)
    parser.add_argument("--runs-dir", type=Path, default=RUNS_DIR)
    parser.add_argument("--questions-dir", type=Path, default=QUESTIONS_DIR)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="metrics for one completed run")
    run.add_argument("run_id")
    run.add_argument("--v5a-run", help="V5a run reported side by side with this V5b run (SM-12)")
    cmp = sub.add_parser("compare", help="paired comparison of two completed runs")
    cmp.add_argument("run_a")
    cmp.add_argument("run_b")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        out = run_command(args) if args.command == "run" else compare_command(args)
    except MetricsError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
