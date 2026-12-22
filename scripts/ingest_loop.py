#!/usr/bin/env python3
"""Local ingest worker loop: run the ingest worker once per queued job, every N seconds.

    uv run --locked --project api python scripts/ingest_loop.py [--interval 30]

Started by ``scripts/dev.sh`` so a crawler candidate approved on localhost is ingested without
Cloud Run. The adapters are built once (same variables as the API and the seed script); each
claimable job (queued, or running with an expired lease) then gets one ``worker.main`` call.
One log line per job: ``ingest-loop: job <job_id> exit=<code>``. Variable values are never
printed. Ctrl+C stops after the current job. Exit 2: missing variable; 0: stopped.
"""

from __future__ import annotations

import argparse
import os
import signal
import sys
import threading
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

import psycopg  # noqa: E402

from app import ingest_deps  # noqa: E402
from rag.ingest import worker  # noqa: E402

SCRIPT = "ingest-loop"
DEFAULT_INTERVAL = 30.0
# Same predicate as the worker's claim, so the loop never idles on a job the worker would take.
NEXT_JOB_SQL = (
    "SELECT job_id FROM public.ingest_jobs "
    "WHERE state = 'queued' OR (state = 'running' AND lease_expires_at < now()) "
    "ORDER BY created_at, job_id LIMIT 1"
)


def next_job_id(dsn: str) -> UUID | None:
    with psycopg.connect(dsn) as conn:
        row = conn.execute(NEXT_JOB_SQL).fetchone()
        conn.commit()
    return row[0] if row else None


def run_loop(
    interval: float,
    peek: Callable[[], UUID | None],
    run_once: Callable[[], int],
    *,
    should_stop: Callable[[], bool],
    sleep: Callable[[float], None] = time.sleep,
    log: Callable[[str], None] = print,
) -> None:
    """Drain the queue one job per ``run_once``, then wait ``interval`` seconds and repeat.

    A failing peek (database blip) or a non-zero worker exit is logged and never ends the
    loop; only ``should_stop`` does. A job that keeps failing is retried on the next pass,
    after the interval, so it cannot spin.
    """
    while not should_stop():
        while not should_stop():
            try:
                job_id = peek()
            except Exception as exc:
                log(f"{SCRIPT}: queue check failed: {type(exc).__name__}")
                break
            if job_id is None:
                break
            code = run_once()
            log(f"{SCRIPT}: job {job_id} exit={code}")
            if code != 0:
                break
        if should_stop():
            return
        sleep(interval)


def main(
    argv: list[str] | None = None,
    environ: Mapping[str, str] | None = None,
    *,
    build_deps: Callable[[Mapping[str, str]], Any] | None = None,
    peek: Callable[[], UUID | None] | None = None,
    run_once: Callable[[], int] | None = None,
    should_stop: Callable[[], bool] | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--interval", type=float, default=DEFAULT_INTERVAL)
    args = parser.parse_args(argv)
    if args.interval <= 0:
        print(f"{SCRIPT}: --interval must be positive", file=sys.stderr)
        return 2
    source = os.environ if environ is None else environ
    try:
        deps = (build_deps or ingest_deps.build_default_deps)(source)
    except Exception as exc:
        # The exception type only, unless it is a ValueError: the config loaders raise those and
        # name just the missing variable. Any other message (a driver error) may carry a DSN.
        detail = f": {' '.join(str(exc).split())}" if isinstance(exc, ValueError) else ""
        print(f"{SCRIPT}: {type(exc).__name__}{detail}", file=sys.stderr)
        return 2
    dsn = (source.get("DATABASE_URL") or "").strip()
    if should_stop is None:
        stop_event = threading.Event()

        def _on_signal(signum: int, frame: object) -> None:
            stop_event.set()

        signal.signal(signal.SIGINT, _on_signal)
        if hasattr(signal, "SIGTERM"):
            signal.signal(signal.SIGTERM, _on_signal)
        should_stop = stop_event.is_set
    peek = peek or (lambda: next_job_id(dsn))
    run_once = run_once or (lambda: worker.main([], environ=source, deps=deps))
    print(f"{SCRIPT}: started, interval={args.interval:g}s", flush=True)
    run_loop(args.interval, peek, run_once, should_stop=should_stop, sleep=_interruptible(sleep, should_stop))
    print(f"{SCRIPT}: stopped", flush=True)
    return 0


def _interruptible(sleep: Callable[[float], None], should_stop: Callable[[], bool]):
    """Sleep in <=1 s slices so Ctrl+C is honoured promptly."""

    def _sleep(seconds: float) -> None:
        remaining = seconds
        while remaining > 0 and not should_stop():
            step = min(1.0, remaining)
            sleep(step)
            remaining -= step

    return _sleep


if __name__ == "__main__":
    sys.exit(main())
