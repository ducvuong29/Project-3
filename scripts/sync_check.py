#!/usr/bin/env python3
"""Compare a Qdrant collection with Supabase (ids, payloads, counts); optionally purge orphans.

    uv run --project api python scripts/sync_check.py --version test [--layout article_bc]
        [--tokenizer word] [--doc-id UUID] [--purge-orphans]

The diff JSON (`missing_in_index`, `missing_in_supabase`, `payload_mismatches`, `count_delta`)
is always printed to stdout. Exit 0 = in sync; 1 = drift remains; 2 = invalid input or
precondition; 4 = Qdrant / database / Storage unavailable or another remote error; 5 is reserved
for Story 2.9b (`fingerprint_mismatch`). Errors are one stderr line `sync_check: <code>: <message>`.

`--purge-orphans` deletes only points whose chunk id has no `chunks` row (and, in full mode,
abandoned `documents/{doc_id}.pdf` Storage objects older than 24 h), then re-diffs.

Environment: DATABASE_URL, QDRANT_URL, QDRANT_API_KEY, APP_ENV; Storage purge also
SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, STORAGE_BUCKET (default rag-corpus-store).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

from adapters.object_store.supabase import connect as connect_store  # noqa: E402
from adapters.search_index.qdrant import QdrantIndex, connect  # noqa: E402
from config.settings import load_settings  # noqa: E402
from rag import index_sync  # noqa: E402
from rag.ports import LAYOUTS, TOKENIZERS  # noqa: E402

SCRIPT = "sync_check"
DEFAULT_BUCKET = "rag-corpus-store"


def _info(message: str) -> None:
    print(f"{SCRIPT}: {message}", file=sys.stderr)


def main(
    argv: list[str] | None = None,
    environ: Mapping[str, str] | None = None,
    make_index: Callable[[str, str | None], QdrantIndex] | None = None,
    open_db: Callable[[str], object] | None = None,
    make_store: Callable[[Mapping[str, str]], object] | None = None,
    now: Callable[[], datetime] | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", required=True)
    parser.add_argument("--layout", default="article_bc", choices=LAYOUTS)
    parser.add_argument("--tokenizer", default="word", choices=TOKENIZERS)
    parser.add_argument("--doc-id")
    parser.add_argument("--purge-orphans", action="store_true")
    args = parser.parse_args(argv)
    env = os.environ if environ is None else environ

    try:
        target = index_sync.resolve_target(load_settings(env), args.version, args.layout, args.tokenizer)
        try:
            doc_id = UUID(args.doc_id) if args.doc_id else None
        except ValueError as exc:
            raise index_sync.SyncError("invalid_input", f"--doc-id is not a UUID: {args.doc_id!r}") from exc
        url = index_sync.require_env(env, "QDRANT_URL")
        dsn = index_sync.require_env(env, "DATABASE_URL")
        storage_purge = args.purge_orphans and doc_id is None
        if storage_purge:
            for name in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY"):
                index_sync.require_env(env, name)
        index = (make_index or (lambda u, k: QdrantIndex(connect(u, k))))(url, env.get("QDRANT_API_KEY"))
        with (open_db or index_sync.open_readonly)(dsn) as conn:
            if args.purge_orphans:
                purged = index_sync.purge_orphan_points(conn, index, target.collection, doc_id)
                _info(f"purged {len(purged)} orphan point(s)")
            if storage_purge:
                store = (make_store or _default_store)(env)
                result = index_sync.purge_storage_orphans(conn, store, (now or _utcnow)())
                for name, reason in result.skipped:
                    _info(f"skipped storage object {name!r}: {reason}")
                _info(f"purged {len(result.deleted)} orphan storage object(s)")
            drift = index_sync.diff(conn, index, target.collection, target.layout, doc_id)
    except Exception as exc:  # noqa: BLE001 - every failure becomes one line and an exit code
        exit_code, code, message = index_sync.classify(exc)
        print(f"{SCRIPT}: {code}: {message}", file=sys.stderr)
        return exit_code
    print(json.dumps(drift.to_json(), ensure_ascii=False, indent=2))
    return index_sync.EXIT_OK if drift.is_clean() else index_sync.EXIT_DIFF


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _default_store(env: Mapping[str, str]):
    return connect_store(env["SUPABASE_URL"], env["SUPABASE_SERVICE_ROLE_KEY"], env.get("STORAGE_BUCKET") or DEFAULT_BUCKET)


if __name__ == "__main__":
    sys.exit(main())
