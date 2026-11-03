#!/usr/bin/env python3
"""Drop the eval-only ``{version}__fixed__{tokenizer}`` Qdrant collection.

    uv run --project api python scripts/drop_collection.py --version live [--tokenizer word]

Only the ``fixed`` layout may be dropped. Any other ``--layout`` is refused with exit 2
before the index is contacted, so the script can never remove the article layouts. A
collection that is already absent is a no-op (exit 0). Stdout is one JSON object:
``{"collection": ..., "dropped": true|false, "reason": "absent"}``.

Environment: ``QDRANT_URL`` and optional ``QDRANT_API_KEY``. ``APP_ENV`` is irrelevant:
the name is built and parsed with the prod grammar. Exit codes: 0 ok, 2 invalid
input/precondition (including a non-fixed layout), 4 unavailable. Errors are one stderr
line ``drop_collection: <code>: <message>``.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

from adapters.search_index.qdrant import QdrantIndex, connect  # noqa: E402
from rag import index_sync  # noqa: E402
from rag.ports import (  # noqa: E402
    LAYOUTS,
    TOKENIZERS,
    SearchIndex,
    collection_name,
    parse_collection_name,
)

SCRIPT = "drop_collection"
FIXED_LAYOUT = "fixed"


class _ArgumentParser(argparse.ArgumentParser):
    """Argparse usage errors obey the one-line error and exit-code contract."""

    def error(self, message: str) -> NoReturn:
        raise index_sync.SyncError("invalid_input", message)


def _fail(exc: index_sync.SyncError) -> int:
    print(f"{SCRIPT}: {exc.code}: {exc}", file=sys.stderr)
    return exc.exit_code


def _require_env(env: Mapping[str, str], name: str) -> str:
    value = (env.get(name) or "").strip()
    if not value:
        raise index_sync.SyncError("invalid_input", f"{name} is not set")
    return value


def _default_index(url: str, api_key: str | None) -> QdrantIndex:
    return QdrantIndex(connect(url, api_key), url=url, api_key=api_key)


def main(
    argv: list[str] | None = None,
    environ: Mapping[str, str] | None = None,
    make_index: Callable[[str, str | None], SearchIndex] | None = None,
) -> int:
    parser = _ArgumentParser(prog=SCRIPT, description=__doc__.splitlines()[0])
    parser.add_argument("--version", required=True)
    parser.add_argument("--layout", default=FIXED_LAYOUT, choices=LAYOUTS)
    parser.add_argument("--tokenizer", default="word", choices=TOKENIZERS)
    try:
        args = parser.parse_args(argv)
    except index_sync.SyncError as exc:
        return _fail(exc)
    env = os.environ if environ is None else environ

    try:
        if args.layout != FIXED_LAYOUT:
            raise index_sync.SyncError(
                "invalid_input",
                f"only the fixed layout may be dropped, not {args.layout!r}",
            )
        name = collection_name(args.version, args.layout, args.tokenizer)
        parse_collection_name(name, "prod")
        url = _require_env(env, "QDRANT_URL")
        index = (make_index or _default_index)(url, env.get("QDRANT_API_KEY") or None)
        if not index.collection_exists(name):
            summary = {"collection": name, "dropped": False, "reason": "absent"}
        else:
            index.drop_collection(name)
            summary = {"collection": name, "dropped": True}
    except Exception as exc:  # noqa: BLE001 - every failure becomes one line and an exit code
        exit_code, code, message = index_sync.classify(exc)
        print(f"{SCRIPT}: {code}: {message}", file=sys.stderr)
        return exit_code

    print(json.dumps(summary, ensure_ascii=False))
    return index_sync.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
