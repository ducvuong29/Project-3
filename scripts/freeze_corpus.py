"""Freeze the live corpus as an immutable, fingerprinted, portable version.

Usage: ``python scripts/freeze_corpus.py <name> [--manifest corpus/manifest.csv]
[--rebuild-only]``.

Runs every precondition (clean repo, unique name, quiet ingest window, exactly the
manifest Documents ready, live BM25 parameters present, all live collections (one per seed
pair), and a live index that matches the member set) before writing anything, then creates
and downloads the snapshots, uploads gzip/split parts to Storage with per-part SHA-256,
writes the fingerprint into collection metadata, one ``corpus_versions`` row per seed pair
plus the member rows in one transaction, ``freeze_manifest.json`` at the repo root, and the
lightweight ``corpus-<name>`` tag (failure tolerated). ``--rebuild-only`` skips Storage
entirely and records ``snapshot_status='unavailable'``.

Environment: ``APP_ENV=prod`` (``live__`` collections are prod-only), ``DATABASE_URL``,
``QDRANT_URL``, optional ``QDRANT_API_KEY``; snapshot freezes also need ``SUPABASE_URL``,
``SUPABASE_SERVICE_ROLE_KEY`` and optional ``STORAGE_BUCKET`` (default rag-corpus-store).

Exit codes: 0 success, 1 invalid input/precondition, 2 quiet window or index mismatch,
3 layout unavailable, 4 infrastructure unavailable. Errors are one stderr line; success
prints one JSON object.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from datetime import datetime, timezone
from pathlib import Path
from typing import NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

import psycopg  # noqa: E402

from adapters.object_store.supabase import connect as connect_store  # noqa: E402
from adapters.search_index.qdrant import QdrantIndex, connect as connect_qdrant  # noqa: E402
from config.settings import load_settings  # noqa: E402
from rag import freeze  # noqa: E402
from rag.ingest.chunk import load_chunk_config  # noqa: E402
from rag.ingest.stages import SEED_LAYOUTS  # noqa: E402
from rag.ports import LIVE_VERSION, ObjectStoreUnavailable, collection_name  # noqa: E402

SCRIPT = "freeze_corpus"
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "corpus" / "manifest.csv"
FREEZE_MANIFEST = "freeze_manifest.json"
DEFAULT_BUCKET = "rag-corpus-store"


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


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _default_index(url: str, api_key: str | None) -> QdrantIndex:
    """The REST client plus the URL/API key snapshot download needs."""
    return QdrantIndex(connect_qdrant(url, api_key), url=url, api_key=api_key)


def _default_store(env: Mapping[str, str]):
    """Construct the Supabase Storage adapter; any client error becomes exit 4, not a traceback."""
    url = _require_env(env, "SUPABASE_URL")
    key = _require_env(env, "SUPABASE_SERVICE_ROLE_KEY")
    try:
        return connect_store(url, key, env.get("STORAGE_BUCKET") or DEFAULT_BUCKET)
    except Exception as exc:  # SupabaseException is not ValueError/OSError
        raise ObjectStoreUnavailable(f"{type(exc).__name__}: {' '.join(str(exc).split())}") from exc


def _git_tag(root: Path, name: str) -> str | None:
    """Lightweight ``corpus-<name>`` at HEAD; any git failure leaves it NULL."""
    tag = f"corpus-{name}"
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "tag", tag],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return tag if result.returncode == 0 else None


def main(
    argv: list[str] | None = None,
    environ: Mapping[str, str] | None = None,
    *,
    open_db: Callable[[str], AbstractContextManager[psycopg.Connection]] | None = None,
    make_index: Callable[[str, str | None], object] | None = None,
    make_store: Callable[[Mapping[str, str]], object] | None = None,
    git_status: Callable[[Path], str] | None = None,
    git_tag: Callable[[str], str | None] | None = None,
    now: Callable[[], datetime] | None = None,
    root: str | Path | None = None,
) -> int:
    parser = _ArgumentParser(prog=SCRIPT, description=__doc__.splitlines()[0])
    parser.add_argument("name")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument(
        "--rebuild-only",
        action="store_true",
        help="no snapshot or Storage access; record snapshot_status='unavailable' (OQ-3 fallback)",
    )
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
    make_index = make_index or _default_index

    try:
        index = make_index(qdrant_url, env.get("QDRANT_API_KEY") or None)
        store = None if args.rebuild_only else (make_store or _default_store)(env)
        with open_db(dsn) as conn:
            result = freeze.freeze(
                conn,
                index,
                name=name,
                manifest_path=args.manifest,
                chunk_config=chunk_config,
                collections=collections,
                freeze_manifest_path=root_path / FREEZE_MANIFEST,
                root=root_path,
                store=store,
                rebuild_only=args.rebuild_only,
                now=(now or _utcnow)(),
                tag=git_tag or (lambda target: _git_tag(root_path, target)),
            )
    except Exception as exc:
        exit_code, code, message = freeze.classify(exc)
        print(f"{SCRIPT}: {code}: {message}", file=sys.stderr)
        return exit_code

    print(json.dumps(result.to_json(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
