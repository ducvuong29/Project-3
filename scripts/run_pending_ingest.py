#!/usr/bin/env python3
"""Drain queued ingest jobs when the API's best-effort Cloud Run trigger failed.

    uv run --locked --project api python scripts/run_pending_ingest.py

Selects every ``ingest_jobs`` row with ``state='queued'`` (oldest first) and asks Cloud Run
to run the ingest job once per row. The worker's ``SKIP LOCKED`` claim makes the job run
safe: an extra run that finds no queued row exits 0. A failed trigger is not an error —
the row stays queued for the next drain — so the command exits 0 once the rows are
selected. Exit 2 means invalid input (missing environment) or the database is unreachable.

Environment: DATABASE_URL, GCP_PROJECT, GCP_LOCATION (default asia-southeast1),
INGEST_JOB_NAME (default ingest), and Application Default Credentials.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

import psycopg  # noqa: E402

from rag.ingest.trigger import trigger_ingest  # noqa: E402

SCRIPT = "run_pending_ingest"
DEFAULT_LOCATION = "asia-southeast1"
DEFAULT_JOB_NAME = "ingest"
QUEUED_SQL = (
    "SELECT job_id FROM public.ingest_jobs "
    "WHERE state = 'queued' ORDER BY created_at, job_id"
)


def _queued(conn: Any) -> list[UUID]:
    return [row[0] for row in conn.execute(QUEUED_SQL).fetchall()]


def main(
    argv: list[str] | None = None,
    environ: Mapping[str, str] | None = None,
    *,
    open_db: Callable[[str], AbstractContextManager[Any]] | None = None,
    trigger: Callable[..., bool] | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    source = os.environ if environ is None else environ
    database_url = (source.get("DATABASE_URL") or "").strip()
    project = (source.get("GCP_PROJECT") or "").strip()
    location = (source.get("GCP_LOCATION") or "").strip() or DEFAULT_LOCATION
    job_name = (source.get("INGEST_JOB_NAME") or "").strip() or DEFAULT_JOB_NAME
    if not database_url:
        print(f"{SCRIPT}: missing DATABASE_URL", file=sys.stderr)
        return 2
    if not project:
        print(f"{SCRIPT}: missing GCP_PROJECT", file=sys.stderr)
        return 2
    open_db = open_db or (lambda dsn: psycopg.connect(dsn))
    trigger = trigger or trigger_ingest
    try:
        with open_db(database_url) as conn:
            pending = _queued(conn)
    except Exception as exc:
        print(f"{SCRIPT}: database error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    triggered = 0
    failed = 0
    for job_id in pending:
        try:
            if trigger(project, location, job_name):
                triggered += 1
            else:
                failed += 1
                print(
                    f"{SCRIPT}: trigger returned false for {job_id} (job {job_name})",
                    file=sys.stderr,
                )
        except Exception as exc:
            failed += 1
            print(
                f"{SCRIPT}: trigger failed for {job_id} (job {job_name}): "
                f"{type(exc).__name__}: {exc}",
                file=sys.stderr,
            )
    print(f"{SCRIPT}: triggered {triggered} of {len(pending)} queued job(s), {failed} failed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
