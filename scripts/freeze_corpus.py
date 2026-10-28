"""Freeze the live corpus as an immutable, fingerprinted version.

Usage: ``python scripts/freeze_corpus.py <name> [--manifest corpus/manifest.csv]``.

Runs every precondition (clean repo, unique name, quiet ingest window, exactly the
manifest Documents ready, live BM25 parameters present, all four live collections) before
writing anything, then writes the fingerprint into collection metadata, four
``corpus_versions`` rows and the member rows in one transaction, and finally
``freeze_manifest.json`` at the repo root. Snapshot, restore and the git tag are Story 2.9b.

Environment: ``APP_ENV=prod`` (``live__`` collections are prod-only), ``SUPABASE_URL``,
``DATABASE_URL``, ``QDRANT_URL`` and optional ``QDRANT_API_KEY``.

Exit codes: 0 success, 1 invalid input/precondition, 2 quiet window, 3 layout unavailable,
4 infrastructure unavailable. Errors are one stderr line; success prints one JSON object.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from pathlib import Path
from typing import NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

import psycopg  # noqa: E402

from adapters.search_index.qdrant import QdrantIndex, connect as connect_qdrant  # noqa: E402
from config.settings import load_settings  # noqa: E402
from rag import freeze  # noqa: E402
from rag.ingest.chunk import load_chunk_config  # noqa: E402
from rag.ingest.stages import SEED_LAYOUTS  # noqa: E402
from rag.ports import LIVE_VERSION, collection_name  # noqa: E402

SCRIPT = "freeze_corpus"
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "corpus" / "manifest.csv"
FREEZE_MANIFEST = "freeze_manifest.json"


class _ArgumentParser(argparse.ArgumentParser):
    """Argparse usage errors obey the one-line error and exit-code contract."""

    def error(self, message: str) -> NoReturn:
        raise freeze.FreezeError("invalid_input", message)


def _git_status(root: Path) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise freeze.FreezeError("repo_unavailable", f"cannot run git status: {exc}") from exc
    if result.returncode != 0:
        detail = result.stderr.strip() or f"exit {result.returncode}"
        raise freeze.FreezeError("repo_unavailable", f"git status failed: {detail}")
    return result.stdout


def _require_env(env: Mapping[str, str], name: str) -> str:
    value = (env.get(name) or "").strip()
    if not value:
        raise freeze.FreezeError("invalid_input", f"{name} is not set")
    return value


def _fail(exc: freeze.FreezeError) -> int:
    print(f"{SCRIPT}: {exc.code}: {exc.message}", file=sys.stderr)
    return exc.exit_code


def _open_db(dsn: str) -> psycopg.Connection:
    return psycopg.connect(dsn, connect_timeout=10)


def main(
    argv: list[str] | None = None,
    environ: Mapping[str, str] | None = None,
    *,
    open_db: Callable[[str], AbstractContextManager[psycopg.Connection]] | None = None,
    make_index: Callable[[str, str | None], object] | None = None,
    git_status: Callable[[Path], str] | None = None,
    root: str | Path | None = None,
) -> int:
    parser = _ArgumentParser(prog=SCRIPT, description=__doc__.splitlines()[0])
    parser.add_argument("name")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    try:
        args = parser.parse_args(argv)
    except freeze.FreezeError as exc:
        return _fail(exc)
    env = os.environ if environ is None else environ
    root_path = ROOT if root is None else Path(root)

    try:
        name = freeze.validate_name(args.name)
    except freeze.FreezeError as exc:
        return _fail(exc)

    try:
        if (git_status or _git_status)(root_path).strip():
            raise freeze.FreezeError(
                "repo_dirty", "repository is dirty; commit or remove changes before freezing"
            )
    except freeze.FreezeError as exc:
        return _fail(exc)

    try:
        settings = load_settings(env)
        collections = tuple(
            settings.validate_collection(collection_name(LIVE_VERSION, layout, tokenizer))
            for layout, tokenizer in SEED_LAYOUTS
        )
        dsn = _require_env(env, "DATABASE_URL")
        qdrant_url = _require_env(env, "QDRANT_URL")
        chunk_config = load_chunk_config()
    except freeze.FreezeError as exc:
        return _fail(exc)
    except (ValueError, OSError) as exc:
        return _fail(freeze.FreezeError("invalid_input", " ".join(str(exc).split())))

    open_db = open_db or _open_db
    make_index = make_index or (lambda url, key: QdrantIndex(connect_qdrant(url, key)))

    try:
        index = make_index(qdrant_url, env.get("QDRANT_API_KEY") or None)
        with open_db(dsn) as conn:
            result = freeze.freeze(
                conn,
                index,
                name=name,
                manifest_path=args.manifest,
                chunk_config=chunk_config,
                collections=collections,
                freeze_manifest_path=root_path / FREEZE_MANIFEST,
            )
    except Exception as exc:
        exit_code, code, message = freeze.classify(exc)
        print(f"{SCRIPT}: {code}: {message}", file=sys.stderr)
        return exit_code

    print(json.dumps(result.to_json(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
