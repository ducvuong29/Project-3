#!/usr/bin/env python3
"""Restore a frozen corpus version from Supabase Storage into its Qdrant collections.

    uv run --project api python scripts/restore_corpus.py <name>

Reads the ``corpus_versions`` rows of ``<name>`` (one per seed pair), downloads every stored part,
verifies each part's SHA-256, reassembles gzip/split snapshots, and only then restores the
targets ``{name}__{layout}__{tokenizer}`` through Qdrant's uploaded-snapshot API (which
creates or overwrites each target). Finally it scans every restored target and checks that
the member-owned points (payload ``doc_id`` in ``corpus_version_docs``) are all ``ready``
and count exactly the members' ``chunks`` rows for that layout. Retired non-member points
left in the snapshot are neither counted nor searchable.

Success prints one JSON object ``{"name", "restored": [{"collection", "parts", "points"}]}``.
Exit codes: 0 success; 1 invalid input; 2 nothing to restore (missing row, empty arrays or
``snapshot_status != 'stored'``); 4 an unavailable remote, ``corrupt_snapshot`` (array
length disagreement, missing object, or bytes failing checksum/gzip/snapshot decoding) or
``restore_mismatch``. Errors are one stderr line ``restore_corpus: <code>: <message>``.

Environment: ``APP_ENV=prod`` (frozen collections are prod-only), ``DATABASE_URL``,
``QDRANT_URL``, optional ``QDRANT_API_KEY``, ``SUPABASE_URL``,
``SUPABASE_SERVICE_ROLE_KEY`` and optional ``STORAGE_BUCKET`` (default rag-corpus-store).
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import sys
import zlib
from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

import psycopg  # noqa: E402

from adapters.object_store.supabase import connect as connect_store  # noqa: E402
from adapters.search_index.qdrant import QdrantIndex, connect as connect_qdrant  # noqa: E402
from config.settings import load_settings  # noqa: E402
from rag import freeze, index_sync  # noqa: E402
from rag.ingest.stages import SEED_LAYOUTS  # noqa: E402
from rag.ports import (  # noqa: E402
    ObjectStore,
    ObjectStoreUnavailable,
    SearchIndex,
    SearchIndexUnavailable,
    collection_name,
)

SCRIPT = "restore_corpus"
DEFAULT_BUCKET = "rag-corpus-store"
EXIT_NOTHING_TO_RESTORE = 2  # freeze.EXIT_PRECONDITION is 1; restore's "nothing to restore" is 2

_GZIP_PART = re.compile(r"\.gz\.part-\d+$")
_ROW_SQL = (
    "SELECT snapshot_names, snapshot_paths, snapshot_sha256, snapshot_status "
    "FROM public.corpus_versions WHERE name = %s AND layout = %s AND tokenizer = %s"
)


class _ArgumentParser(argparse.ArgumentParser):
    """Argparse usage errors obey the one-line error and exit-code contract."""

    def error(self, message: str) -> NoReturn:
        raise freeze.FreezeError("invalid_input", message)


def _fail(exc: freeze.FreezeError) -> int:
    print(f"{SCRIPT}: {exc.code}: {exc.message}", file=sys.stderr)
    return exc.exit_code


def _require_env(env: Mapping[str, str], name: str) -> str:
    value = (env.get(name) or "").strip()
    if not value:
        raise freeze.FreezeError("invalid_input", f"{name} is not set")
    return value


def _default_index(url: str, api_key: str | None) -> QdrantIndex:
    return QdrantIndex(connect_qdrant(url, api_key), url=url, api_key=api_key)


def _default_store(env: Mapping[str, str]):
    url = _require_env(env, "SUPABASE_URL")
    key = _require_env(env, "SUPABASE_SERVICE_ROLE_KEY")
    try:
        return connect_store(url, key, env.get("STORAGE_BUCKET") or DEFAULT_BUCKET)
    except Exception as exc:  # SupabaseException is not ValueError/OSError
        raise ObjectStoreUnavailable(f"{type(exc).__name__}: {' '.join(str(exc).split())}") from exc


def _payload_doc_id(payload: Mapping[str, object]) -> UUID | None:
    """A missing or non-UUID payload ``doc_id`` is a non-member (``index_sync._doc_of`` rule)."""
    try:
        return UUID(payload["doc_id"])  # type: ignore[arg-type]
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


@dataclass(frozen=True)
class StoredPair:
    layout: str
    tokenizer: str
    collection: str
    names: tuple[str, ...]
    paths: tuple[str, ...]
    sha256: tuple[str, ...]


@dataclass(frozen=True)
class Restorable:
    pair: StoredPair
    data: bytes


def _read_rows(
    conn: psycopg.Connection, name: str, collections: Sequence[str]
) -> list[StoredPair]:
    """The stored seed pairs; a missing row or nothing stored is exit 2."""
    pairs: list[StoredPair] = []
    for collection, (layout, tokenizer) in zip(collections, SEED_LAYOUTS, strict=True):
        row = conn.execute(_ROW_SQL, (name, layout, tokenizer)).fetchone()
        if row is None:
            raise freeze.FreezeError(
                "version_unavailable",
                f"no corpus_versions row for {name}/{layout}/{tokenizer}",
                EXIT_NOTHING_TO_RESTORE,
            )
        names, paths, digests, status = row
        if status != "stored" or not names or not paths or not digests:
            raise freeze.FreezeError(
                "version_unavailable",
                f"{name}/{layout}/{tokenizer} has no stored snapshot (status={status!r})",
                EXIT_NOTHING_TO_RESTORE,
            )
        if len({len(names), len(paths), len(digests)}) != 1:
            raise freeze.FreezeError(
                "corrupt_snapshot",
                f"{name}/{layout}/{tokenizer} snapshot arrays disagree in length",
                freeze.EXIT_UNAVAILABLE,
            )
        pairs.append(
            StoredPair(
                layout=layout,
                tokenizer=tokenizer,
                collection=collection,
                names=tuple(names),
                paths=tuple(paths),
                sha256=tuple(digests),
            )
        )
    return pairs


def _is_gzipped(paths: Sequence[str]) -> bool:
    return any(path.endswith(".gz") or _GZIP_PART.search(path) is not None for path in paths)


def _collect(store: ObjectStore, pairs: Sequence[StoredPair]) -> list[Restorable]:
    """Download and verify every part of every pair before the first Qdrant write."""
    collected: list[Restorable] = []
    for pair in pairs:
        blobs = []
        for path, expected in zip(pair.paths, pair.sha256, strict=True):
            try:
                blob = store.download(path)
            except ObjectStoreUnavailable as exc:
                raise freeze.FreezeError(
                    "corrupt_snapshot",
                    f"snapshot part {path!r} is missing: {exc}",
                    freeze.EXIT_UNAVAILABLE,
                ) from exc
            digest = hashlib.sha256(blob).hexdigest()
            if digest != str(expected).strip().lower():
                raise freeze.FreezeError(
                    "corrupt_snapshot",
                    f"snapshot part {path!r} SHA-256 does not match the stored digest",
                    freeze.EXIT_UNAVAILABLE,
                )
            blobs.append(blob)
        data = b"".join(blobs)
        if _is_gzipped(pair.paths):
            try:
                data = gzip.decompress(data)
            except (OSError, EOFError, zlib.error) as exc:
                raise freeze.FreezeError(
                    "corrupt_snapshot",
                    f"snapshot for {pair.collection!r} is not valid gzip: {exc}",
                    freeze.EXIT_UNAVAILABLE,
                ) from exc
        collected.append(Restorable(pair, data))
    return collected


def _members(conn: psycopg.Connection, name: str) -> set[UUID]:
    return {
        row[0]
        for row in conn.execute(
            "SELECT doc_id FROM public.corpus_version_docs WHERE name = %s", (name,)
        )
    }


def _expected_counts(conn: psycopg.Connection, members: set[UUID]) -> dict[str, int]:
    if not members:
        return {}
    rows = conn.execute(
        "SELECT layout, count(*) FROM public.chunks WHERE doc_id = ANY(%s::uuid[]) GROUP BY layout",
        (sorted(members),),
    ).fetchall()
    return {layout: int(count) for layout, count in rows}


def _restore(index: SearchIndex, item: Restorable) -> None:
    try:
        index.restore_snapshot(item.pair.collection, item.data)
    except SearchIndexUnavailable:
        raise
    except Exception as exc:  # Qdrant rejecting the bytes is corruption, not an outage
        raise freeze.FreezeError(
            "corrupt_snapshot",
            f"Qdrant rejected the snapshot for {item.pair.collection!r}: {exc}",
            freeze.EXIT_UNAVAILABLE,
        ) from exc


def _check_restored(
    index: SearchIndex,
    collected: Sequence[Restorable],
    expected: Mapping[str, int],
    members: set[UUID],
) -> list[dict]:
    """Member-owned count and readiness of each restored target; exit 4 on a mismatch."""
    summary: list[dict] = []
    for item in collected:
        owned = 0
        for chunk_id, payload in index.scan_payloads(item.pair.collection).items():
            if _payload_doc_id(payload) not in members:
                continue
            if payload.get("lifecycle") != "ready":
                raise freeze.FreezeError(
                    "restore_mismatch",
                    f"{item.pair.collection!r} point {chunk_id} of a member has lifecycle "
                    f"{payload.get('lifecycle')!r}, expected 'ready'",
                    freeze.EXIT_UNAVAILABLE,
                )
            owned += 1
        want = expected.get(item.pair.layout, 0)
        if owned != want:
            raise freeze.FreezeError(
                "restore_mismatch",
                f"{item.pair.collection!r} holds {owned} member point(s), expected {want}",
                freeze.EXIT_UNAVAILABLE,
            )
        summary.append(
            {"collection": item.pair.collection, "parts": len(item.pair.paths), "points": owned}
        )
    return summary


def main(
    argv: list[str] | None = None,
    environ: Mapping[str, str] | None = None,
    *,
    open_db: Callable[[str], AbstractContextManager[psycopg.Connection]] | None = None,
    make_index: Callable[[str, str | None], object] | None = None,
    make_store: Callable[[Mapping[str, str]], object] | None = None,
) -> int:
    parser = _ArgumentParser(prog=SCRIPT, description=__doc__.splitlines()[0])
    parser.add_argument("name")
    try:
        args = parser.parse_args(argv)
    except freeze.FreezeError as exc:
        return _fail(exc)
    env = os.environ if environ is None else environ

    try:
        name = freeze.validate_name(args.name)
        settings = load_settings(env)
        collections = tuple(
            settings.validate_collection(collection_name(name, layout, tokenizer))
            for layout, tokenizer in SEED_LAYOUTS
        )
        dsn = _require_env(env, "DATABASE_URL")
        qdrant_url = _require_env(env, "QDRANT_URL")
    except freeze.FreezeError as exc:
        return _fail(exc)
    except (ValueError, OSError) as exc:
        return _fail(freeze.FreezeError("invalid_input", " ".join(str(exc).split())))

    try:
        store = (make_store or _default_store)(env)
        index = (make_index or _default_index)(qdrant_url, env.get("QDRANT_API_KEY") or None)
        with (open_db or index_sync.open_readonly)(dsn) as conn:
            pairs = _read_rows(conn, name, collections)
            members = _members(conn, name)
            expected = _expected_counts(conn, members)
            collected = _collect(store, pairs)
        for item in collected:
            _restore(index, item)
        summary = _check_restored(index, collected, expected, members)
    except Exception as exc:  # noqa: BLE001 - every failure becomes one line and an exit code
        exit_code, code, message = freeze.classify(exc)
        print(f"{SCRIPT}: {code}: {message}", file=sys.stderr)
        return exit_code

    print(json.dumps({"name": name, "restored": summary}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
