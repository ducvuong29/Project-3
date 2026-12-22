#!/usr/bin/env python3
"""Crawl phapluat.gov.vn into the ``crawl_candidates`` review queue.

    uv run --locked --project api python scripts/crawl.py [--max-new N] [--max-fetch N]
        [--lookback-days N] [--recheck N] [--ids ID ...] [--dry-run]

Discovery reads the sitemap, keeps ids whose lastmod is within ``--lookback-days`` and that
are not yet in ``crawl_seen`` / ``crawl_candidates`` (newest first), fetches up to ``--max-fetch``
pages, keeps central-level documents of the allowed types and creates up to ``--max-new``
candidates (HTML uploaded to Storage at ``crawl/<portal id>/<sha256>.html``). Then up to
``--recheck`` pending/rejected candidates are re-checked for portal updates. ``--ids`` fetches
exactly those portal ids (no sitemap, no re-check unless ``--recheck`` is given). ``--dry-run``
reads the database but writes nothing (no rows, no Storage objects) and reports what it would do.
Defaults come from ``api/config/crawl.yaml``. One request per second, generic User-Agent.

Environment: ``DATABASE_URL``; unless ``--dry-run``: ``SUPABASE_URL``, ``SUPABASE_SERVICE_ROLE_KEY``
and ``STORAGE_BUCKET`` (default rag-corpus-store). Prints one JSON summary of counts (no secrets).
Exit codes: 0 success, 2 invalid input/missing environment, 4 database or Storage unavailable,
5 the portal looks broken: pages were fetched but every one failed (fetch failures + errors >=
fetched) or every sitemap shard failed. The summary is still printed; the workflow turns 5 red.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

import psycopg  # noqa: E402

from adapters.object_store.supabase import connect as connect_store  # noqa: E402
from adapters.portal.client import HttpxPortalClient  # noqa: E402
from config.crawl import load_crawl_config  # noqa: E402
from rag.crawl.repository import CrawlRepository  # noqa: E402
from rag.crawl.run import run_crawl  # noqa: E402
from rag.effective import today_ict  # noqa: E402
from rag.ports import ObjectStoreUnavailable  # noqa: E402

SCRIPT = "crawl"
EXIT_PORTAL_UNHEALTHY = 5
DEFAULT_BUCKET = "rag-corpus-store"
CAPS = ("max_new", "max_fetch", "lookback_days", "recheck")


class _NoStore:
    """Dry-run store: ``run_crawl`` never writes in a dry run, so any call is a bug."""

    def put(self, path: str, data: bytes) -> None:
        raise AssertionError("dry run must not write to Storage")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in CAPS:
        parser.add_argument(f"--{name.replace('_', '-')}", type=int, default=None, metavar="N")
    parser.add_argument("--ids", nargs="+", metavar="ID", help="fetch exactly these portal ids")
    parser.add_argument("--dry-run", action="store_true", help="write nothing; print the summary")
    return parser


def _invalid(message: str) -> int:
    print(f"{SCRIPT}: invalid_input: {message}", file=sys.stderr)
    return 2


def portal_unhealthy(summary: Mapping[str, Any]) -> bool:
    """A night where nothing could be read is a failure, not "no news"."""
    if summary.get("sitemap_failed"):
        return True
    fetched = summary.get("fetched", 0)
    return fetched > 0 and summary.get("fetch_failures", 0) + summary.get("errors", 0) >= fetched


def main(
    argv: list[str] | None = None,
    environ: Mapping[str, str] | None = None,
    *,
    open_db: Callable[[str], AbstractContextManager[Any]] | None = None,
    make_store: Callable[[Mapping[str, str]], Any] | None = None,
    make_client: Callable[[Any], Any] | None = None,
) -> int:
    args = _parser().parse_args(argv)
    for name in CAPS:
        value = getattr(args, name)
        if value is not None and value < 0:
            return _invalid(f"--{name.replace('_', '-')} must be >= 0")
    source = os.environ if environ is None else environ
    database_url = (source.get("DATABASE_URL") or "").strip()
    if not database_url:
        return _invalid("DATABASE_URL is not set")
    if not args.dry_run:
        missing = [n for n in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY") if not (source.get(n) or "").strip()]
        if missing:
            return _invalid(f"{', '.join(missing)} not set")
    logging.basicConfig(level=logging.INFO, format=f"{SCRIPT}: %(levelname)s %(message)s", stream=sys.stderr)
    config = load_crawl_config()
    open_db = open_db or (lambda dsn: psycopg.connect(dsn, autocommit=True))
    make_client = make_client or HttpxPortalClient
    try:
        if args.dry_run:
            store: Any = _NoStore()
        elif make_store is not None:
            store = make_store(source)
        else:
            store = connect_store(
                source["SUPABASE_URL"].strip(),
                source["SUPABASE_SERVICE_ROLE_KEY"].strip(),
                (source.get("STORAGE_BUCKET") or "").strip() or DEFAULT_BUCKET,
            )
        with open_db(database_url) as conn, make_client(config) as client:
            summary = run_crawl(
                client=client, repo=CrawlRepository(conn), store=store, config=config, today=today_ict(),
                max_new=args.max_new, max_fetch=args.max_fetch, lookback_days=args.lookback_days,
                recheck=args.recheck, ids=args.ids, dry_run=args.dry_run,
            )
    except (psycopg.Error, ObjectStoreUnavailable) as exc:
        print(f"{SCRIPT}: unavailable: {type(exc).__name__}", file=sys.stderr)
        return 4
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    if portal_unhealthy(summary):
        print(f"{SCRIPT}: portal_unhealthy: no page could be read", file=sys.stderr)
        return EXIT_PORTAL_UNHEALTHY
    return 0


if __name__ == "__main__":
    sys.exit(main())
