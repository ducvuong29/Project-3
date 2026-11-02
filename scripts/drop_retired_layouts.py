#!/usr/bin/env python3
"""Delete the data of the retired ladder layouts (dry-run by default).

    uv run --project api python scripts/drop_retired_layouts.py [--apply]

The retired pairs are ``article/word`` and ``article_bc/syllable``. A dry run prints the
exact plan (existing retired collections, retired snapshot objects, row counts per table)
and writes nothing. ``--apply`` deletes in this order: Qdrant collections, Storage snapshot
objects, then one Postgres transaction (``chunk_terms`` syllable -> ``vocab`` syllable ->
``chunks`` article -> retired ``corpus_versions`` rows). Every delete is idempotent, so a
rerun after a partial failure finishes the job.

Only the explicit ``RETIRED_LAYOUTS`` pairs are removed: collections are parsed with the
prod grammar, and ``tmp__*`` or unparseable names are warnings, never deleted. Snapshot
objects are found by listing ``corpus_versions/<version>/`` for every version prefix, so a
failed freeze's leftovers are caught too.

Environment: ``DATABASE_URL``, ``QDRANT_URL`` (+ optional ``QDRANT_API_KEY``),
``SUPABASE_URL``, ``SUPABASE_SERVICE_ROLE_KEY`` (+ optional ``STORAGE_BUCKET``, default
rag-corpus-store). ``APP_ENV`` is irrelevant: names are parsed as ``prod``.

A dry run prints one JSON object with ``apply`` (false), ``plan``, ``warnings`` and
``remaining_collections``; ``--apply`` prints ``apply`` (true), ``dropped_collections``,
``removed_snapshot_objects``, ``deleted_rows``, ``warnings`` and ``remaining_collections``.
Exit codes: 0 success, 2 invalid input/precondition, 4 unavailable. Errors are one stderr
line ``drop_retired_layouts: <code>: <message>``.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

import psycopg  # noqa: E402

from adapters.object_store.supabase import connect as connect_store  # noqa: E402
from adapters.search_index.qdrant import QdrantIndex, connect as connect_qdrant  # noqa: E402
from rag import index_sync  # noqa: E402
from rag.ingest.stages import SEED_LAYOUTS  # noqa: E402
from rag.ports import (  # noqa: E402
    ObjectStore,
    ObjectStoreUnavailable,
    SearchIndex,
    parse_collection_name,
)

SCRIPT = "drop_retired_layouts"
DEFAULT_BUCKET = "rag-corpus-store"
SNAPSHOT_PREFIX = "corpus_versions"

RETIRED_LAYOUTS: tuple[tuple[str, str], ...] = (
    ("article", "word"),
    ("article_bc", "syllable"),
)
_RETIRED = frozenset(RETIRED_LAYOUTS)
_SEED = frozenset(SEED_LAYOUTS)
_PREFIX = SNAPSHOT_PREFIX + "/"

_SQL_WHERE, _SQL_PARAMS = " OR ".join(
    "(layout = %s AND tokenizer = %s)" for _ in RETIRED_LAYOUTS
), tuple(value for pair in RETIRED_LAYOUTS for value in pair)

_COUNT_ROWS = {
    # The chunks DELETE cascades the article/word term rows, so count them here too:
    # the plan must equal what --apply removes.
    "chunk_terms": (
        "SELECT count(*) FROM public.chunk_terms t "
        "WHERE t.tokenizer = 'syllable' OR t.chunk_id IN "
        "(SELECT c.chunk_id FROM public.chunks c WHERE c.layout = 'article')"
    ),
    "vocab": "SELECT count(*) FROM public.vocab WHERE tokenizer = 'syllable'",
    "chunks": "SELECT count(*) FROM public.chunks WHERE layout = 'article'",
    "corpus_versions": f"SELECT count(*) FROM public.corpus_versions WHERE {_SQL_WHERE}",
}
_DELETE_SQL = (
    "DELETE FROM public.chunk_terms WHERE tokenizer = 'syllable'",
    "DELETE FROM public.vocab WHERE tokenizer = 'syllable'",
    "DELETE FROM public.chunks WHERE layout = 'article'",
    f"DELETE FROM public.corpus_versions WHERE {_SQL_WHERE}",
)
_VERSION_NAMES_SQL = "SELECT DISTINCT name FROM public.corpus_versions"
_RETIRED_SNAPSHOT_PATHS_SQL = (
    f"SELECT snapshot_paths FROM public.corpus_versions WHERE {_SQL_WHERE}"
)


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
    return QdrantIndex(connect_qdrant(url, api_key), url=url, api_key=api_key)


def _default_store(env: Mapping[str, str]):
    url = _require_env(env, "SUPABASE_URL")
    key = _require_env(env, "SUPABASE_SERVICE_ROLE_KEY")
    try:
        return connect_store(url, key, env.get("STORAGE_BUCKET") or DEFAULT_BUCKET)
    except Exception as exc:  # SupabaseException is not ValueError/OSError
        raise ObjectStoreUnavailable(
            f"{type(exc).__name__}: {' '.join(str(exc).split())}"
        ) from exc


@dataclass(frozen=True)
class DbPlan:
    counts: dict[str, int]
    names: tuple[str, ...]
    snapshot_paths: tuple[str, ...]


@dataclass(frozen=True)
class CollectionPlan:
    retired: tuple[str, ...]
    versions: tuple[str, ...]
    warnings: tuple[str, ...]


def _db_plan(conn: psycopg.Connection) -> DbPlan:
    counts = {
        table: int(conn.execute(sql, _SQL_PARAMS if table == "corpus_versions" else ()).fetchone()[0])
        for table, sql in _COUNT_ROWS.items()
    }
    names = tuple(sorted(row[0] for row in conn.execute(_VERSION_NAMES_SQL).fetchall()))
    paths: list[str] = []
    for (snapshot_paths,) in conn.execute(
        _RETIRED_SNAPSHOT_PATHS_SQL, _SQL_PARAMS
    ).fetchall():
        paths.extend(snapshot_paths or ())
    return DbPlan(counts=counts, names=names, snapshot_paths=tuple(paths))


def _collection_plan(listed: Sequence[str]) -> CollectionPlan:
    """Split a Qdrant listing into retired collections, version prefixes and warnings."""
    retired: list[str] = []
    versions: set[str] = set()
    warnings: list[str] = []
    for name in listed:
        if name.startswith("tmp__"):
            # A well-formed ``tmp__article__word`` parses as version ``tmp``; never touch it.
            warnings.append(f"{name}: tmp__ collection; never dropped")
            continue
        try:
            parsed = parse_collection_name(name, "prod")
        except ValueError as exc:
            warnings.append(f"{name}: unparseable collection name: {exc}")
            continue
        versions.add(parsed.version)
        pair = (parsed.layout, parsed.tokenizer)
        if pair in _RETIRED:
            retired.append(name)
        elif pair not in _SEED:
            warnings.append(f"{name}: pair {parsed.layout}/{parsed.tokenizer} is out of set; never dropped")
    return CollectionPlan(
        retired=tuple(sorted(retired)),
        versions=tuple(sorted(versions)),
        warnings=tuple(warnings),
    )


def _snapshot_versions(
    names: Sequence[str],
    collection_versions: Sequence[str],
    row_paths: Sequence[str],
) -> tuple[str, ...]:
    """Every ``corpus_versions/`` folder whose snapshots must be inspected, never doubled."""
    versions = set(names) | set(collection_versions)
    for path in row_paths:
        parent = path.rsplit("/", 1)[0] if "/" in path else ""
        if parent.startswith(_PREFIX):
            parent = parent[len(_PREFIX) :]
        if parent and parent != SNAPSHOT_PREFIX:
            versions.add(parent)
    return tuple(sorted(versions))


def _snapshot_plan(store: ObjectStore, versions: Sequence[str]) -> tuple[str, ...]:
    """Retired snapshot objects found by listing every version folder, not by DB paths."""
    found: set[str] = set()
    for version in versions:
        for obj in store.list(f"{SNAPSHOT_PREFIX}/{version}"):
            base = obj.name.rsplit("/", 1)[-1]
            if any(
                base.startswith(f"{layout}__{tokenizer}.snapshot")
                for layout, tokenizer in RETIRED_LAYOUTS
            ):
                found.add(obj.name)
    return tuple(sorted(found))


def _remove_snapshots(
    store: ObjectStore, versions: Sequence[str], planned: Sequence[str]
) -> list[str]:
    """Re-list before removing so an already-gone object (and a rerun) is a no-op."""
    present = set(_snapshot_plan(store, versions)) & set(planned)
    if present:
        store.remove(sorted(present))
    return sorted(present)


def _delete_rows(conn: psycopg.Connection, counts: Mapping[str, int]) -> dict[str, int]:
    for sql in _DELETE_SQL[:-1]:
        conn.execute(sql)
    conn.execute(_DELETE_SQL[-1], _SQL_PARAMS)
    # The chunk_terms count includes the rows the chunks DELETE cascades; report the plan.
    return dict(counts)


def _run(
    conn: psycopg.Connection,
    index: SearchIndex,
    store: ObjectStore,
    *,
    apply: bool,
) -> dict:
    db = _db_plan(conn)
    if apply:
        # End the planning transaction: the destructive transaction must not stay open
        # across the Qdrant and Storage calls below.
        conn.rollback()
    listed = tuple(index.list_collections())
    collections = _collection_plan(listed)
    versions = _snapshot_versions(db.names, collections.versions, db.snapshot_paths)
    snapshots = _snapshot_plan(store, versions)
    warnings = list(collections.warnings)

    if not apply:
        return {
            "apply": False,
            "plan": {
                "collections": list(collections.retired),
                "snapshot_objects": list(snapshots),
                "rows": db.counts,
            },
            "warnings": warnings,
            "remaining_collections": sorted(set(listed) - set(collections.retired)),
        }

    # Qdrant first: a failure here must leave Storage and the database untouched.
    dropped: list[str] = []
    for name in collections.retired:
        index.drop_collection(name)
        dropped.append(name)
    # Then Storage: a failure here still leaves the database untouched.
    removed = _remove_snapshots(store, versions, snapshots)
    # Finally the one short database transaction; the connection's with-exit commits.
    deleted = _delete_rows(conn, db.counts)
    return {
        "apply": True,
        "dropped_collections": dropped,
        "removed_snapshot_objects": removed,
        "deleted_rows": deleted,
        "warnings": warnings,
        "remaining_collections": sorted(set(listed) - set(dropped)),
    }


def main(
    argv: list[str] | None = None,
    environ: Mapping[str, str] | None = None,
    *,
    make_index: Callable[[str, str | None], object] | None = None,
    make_store: Callable[[Mapping[str, str]], object] | None = None,
) -> int:
    parser = _ArgumentParser(prog=SCRIPT, description=__doc__.splitlines()[0])
    parser.add_argument(
        "--apply", action="store_true", help="delete the plan (default: print it and write nothing)"
    )
    try:
        args = parser.parse_args(argv)
    except index_sync.SyncError as exc:
        return _fail(exc)
    env = os.environ if environ is None else environ

    try:
        dsn = _require_env(env, "DATABASE_URL")
        qdrant_url = _require_env(env, "QDRANT_URL")
        _require_env(env, "SUPABASE_URL")
        _require_env(env, "SUPABASE_SERVICE_ROLE_KEY")
        index = (make_index or _default_index)(qdrant_url, env.get("QDRANT_API_KEY") or None)
        store = (make_store or _default_store)(env)
        connection = psycopg.connect(dsn) if args.apply else index_sync.open_readonly(dsn)
        with connection as conn:
            summary = _run(conn, index, store, apply=args.apply)
    except Exception as exc:  # noqa: BLE001 - every failure becomes one line and an exit code
        exit_code, code, message = index_sync.classify(exc)
        print(f"{SCRIPT}: {code}: {message}", file=sys.stderr)
        return exit_code

    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
