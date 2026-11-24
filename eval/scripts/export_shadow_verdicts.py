"""Story 4.6b: export the V6_shadow checker verdicts of one run for ``sample.py draw``.

    DATABASE_URL=<local stack> python eval/scripts/export_shadow_verdicts.py <run_id> --source TEXT [--out PATH]

Reads ``pipeline_log.shadow_verdicts`` through ``store.PgStore`` (local Supabase stack, via
``scripts/local_eval.sh``) and writes ``eval/runs/<run_id>.shadow-verdicts.json`` in the format of the
2026-11-21 Dev export: ``{run_id, source, items: [{question_id, request_id, shadow_verdicts}]}`` with
indent 1, LF and no trailing newline. The connection string comes from ``DATABASE_URL`` and is never printed.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

_EVAL = Path(__file__).resolve().parents[1]
for _p in (_EVAL, _EVAL / "tools", _EVAL.parent / "api"):
    if str(_p) not in sys.path:
        sys.path.append(str(_p))

from runner.store import PgStore  # noqa: E402

RUNS_DIR = _EVAL / "runs"


def render(run_id: str, source: str, rows: list[dict[str, Any]]) -> bytes:
    items = [{"question_id": r["question_id"], "request_id": None if r["request_id"] is None else str(r["request_id"]),
              "shadow_verdicts": r["shadow_verdicts"]} for r in rows]
    return json.dumps({"run_id": run_id, "source": source, "items": items}, indent=1,
                      ensure_ascii=False).encode("utf-8")


def export(store: Any, run_id: str, source: str, out: Path | None = None, runs_dir: Path = RUNS_DIR) -> Path:
    """Write the verdict file of ``run_id``; refuses a run that is missing, not V6_shadow or has no results."""
    run = store.get_run(run_id)
    if run is None:
        raise SystemExit(f"error: run_not_found: {run_id}")
    if run["rung"] != "V6_shadow":
        raise SystemExit(f"error: not_a_shadow_run: {run_id} is {run['rung']}")
    rows = store.shadow_verdicts(run_id)
    if not rows:
        raise SystemExit(f"error: run_has_no_results: {run_id}")
    path = Path(out) if out else Path(runs_dir) / f"{run_id}.shadow-verdicts.json"
    path.write_bytes(render(run_id, source, rows))
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="export_shadow_verdicts")
    parser.add_argument("run_id")
    parser.add_argument("--source", required=True, help="free text recorded in the file, e.g. the store and date")
    parser.add_argument("--out", type=Path, help="default: eval/runs/<run_id>.shadow-verdicts.json")
    args = parser.parse_args(argv)
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        print("error: missing environment variable(s): DATABASE_URL", file=sys.stderr)
        return 1
    store = PgStore(dsn)
    try:
        print(export(store, args.run_id, args.source, args.out))
    finally:
        store.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
