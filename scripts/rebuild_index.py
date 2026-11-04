#!/usr/bin/env python3
"""Rebuild a Qdrant collection from Supabase (no embedding calls), then run the full sync check.

    uv run --project api python scripts/rebuild_index.py --version test [--layout article_bc]
        [--tokenizer word] [--recreate]

Creates the collection if missing (never drops it unless --recreate, which drops the one
collection named by --version/--layout/--tokenizer after the DB-side checks pass, then rebuilds
it; use it to move a collection to a new sparse config), upserts every expected point (`ready` and
tombstone `retired`; in-flight `processing` documents are left alone) and deletes the points
that should not exist. Dense vectors come from `chunks.dense`, sparse vectors from
`chunk_terms` + the version's BM25 parameters. The sync diff JSON is printed to stdout.

A frozen version is rebuilt behind a fingerprint gate: a row with `frozen_at` and a
fingerprint is recomputed from its `corpus_version_docs` members first; a mismatch exits 5
before the collection is touched. A matching frozen rebuild is member-scoped, forces every
member point `ready` (tombstones included) and prints
`{"collection", "upserted", "deleted", "fingerprint_verified": true}` instead of the diff.
Exit codes: 0 ok, 1 drift remains, 2 invalid input or precondition, 4 unavailable,
5 fingerprint mismatch. Errors: one stderr line `rebuild_index: <code>: <message>`.

Environment: DATABASE_URL, QDRANT_URL, QDRANT_API_KEY, APP_ENV.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable, Mapping
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

from adapters.search_index.qdrant import QdrantIndex, connect  # noqa: E402
from config.models import load_models_config  # noqa: E402
from config.settings import load_settings  # noqa: E402
from rag import index_sync  # noqa: E402
from rag.ports import LAYOUTS, TOKENIZERS  # noqa: E402

SCRIPT = "rebuild_index"


def main(
    argv: list[str] | None = None,
    environ: Mapping[str, str] | None = None,
    make_index: Callable[[str, str | None], QdrantIndex] | None = None,
    open_db: Callable[[str], object] | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", required=True)
    parser.add_argument("--layout", default="article_bc", choices=LAYOUTS)
    parser.add_argument("--tokenizer", default="word", choices=TOKENIZERS)
    parser.add_argument("--recreate", action="store_true", help="drop the named collection first")
    args = parser.parse_args(argv)
    env = os.environ if environ is None else environ

    frozen = None
    try:
        target = index_sync.resolve_target(
            load_settings(env), args.version, args.layout, args.tokenizer, allow_frozen=True
        )
        frozen = target.version not in index_sync.ALLOWED_VERSIONS
        dimension = load_models_config().dimension
        url = index_sync.require_env(env, "QDRANT_URL")
        dsn = index_sync.require_env(env, "DATABASE_URL")
        index = (make_index or (lambda u, k: QdrantIndex(connect(u, k))))(url, env.get("QDRANT_API_KEY"))
        with (open_db or index_sync.open_readonly)(dsn) as conn:
            result = index_sync.rebuild(conn, index, target, dimension, recreate=args.recreate)
            print(
                f"{SCRIPT}: rebuilt {target.collection}: upserted {result.upserted}, deleted {result.deleted}",
                file=sys.stderr,
            )
            if not frozen:
                drift = index_sync.diff(conn, index, target.collection, target.layout)
    except Exception as exc:  # noqa: BLE001 - every failure becomes one line and an exit code
        exit_code, code, message = index_sync.classify(exc)
        print(f"{SCRIPT}: {code}: {message}", file=sys.stderr)
        return exit_code
    if frozen:
        print(
            json.dumps(
                {
                    "collection": target.collection,
                    "upserted": result.upserted,
                    "deleted": result.deleted,
                    "fingerprint_verified": True,
                },
                ensure_ascii=False,
            )
        )
        return index_sync.EXIT_OK
    print(json.dumps(drift.to_json(), ensure_ascii=False, indent=2))
    return index_sync.EXIT_OK if drift.is_clean() else index_sync.EXIT_DIFF


if __name__ == "__main__":
    sys.exit(main())
