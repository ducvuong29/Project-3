"""Sync check, orphan purge and rebuild of a Qdrant collection from Supabase (AD-5, NFR-8).

Qdrant is a derived index: this module derives the *expected* point set of one collection
(``{version}__{layout}__{tokenizer}``) from ``documents`` + ``chunks`` + ``chunk_terms``, and
diffs / purges / rebuilds through the ``SearchIndex`` port. Supabase is only ever read, and no
embedder is involved: dense vectors come from ``chunks.dense``.

Expected lifecycle per document that owns chunks of the collection's layout:
tombstone (``deleted_at``) -> ``retired``; ``ready`` -> ``ready``; ``processing`` -> ``staging``;
``replaced`` (not tombstoned) -> no points. In full mode ``processing`` documents (in-flight
ingest) are ignored on both sides; ``doc_id`` mode compares exactly one document.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID

import psycopg

from rag import freeze
from rag.ingest.chunk import load_chunk_config
from rag.ingest.sparse import Bm25Params, document_vector
from rag.ports import (
    LIVE_VERSION,
    NON_PROD_VERSIONS,
    CollectionConfigMismatch,
    CollectionSpec,
    IndexPoint,
    ObjectStore,
    ObjectStoreUnavailable,
    PointPayload,
    SearchIndex,
    SearchIndexUnavailable,
    SparseVector,
    collection_name,
)

EXIT_OK, EXIT_DIFF, EXIT_PRECONDITION, EXIT_UNAVAILABLE = 0, 1, 2, 4
EXIT_FINGERPRINT_MISMATCH = 5  # a frozen version's recomputed fingerprint no longer matches its row

ALLOWED_VERSIONS = (LIVE_VERSION, *NON_PROD_VERSIONS)  # sync_check's read-only contract; rebuild widens behind the gate
STORAGE_PREFIX = "documents"
STORAGE_TTL = timedelta(hours=24)  # far above the 2 h signed-upload validity
REBUILD_BATCH = 256
LOOKUP_BATCH = 1000

_EXPECTED_DOCS = "(d.deleted_at IS NOT NULL OR d.status = 'ready')"
_STORAGE_KEY = re.compile(rf"^{STORAGE_PREFIX}/([0-9a-f-]{{36}})\.(?:pdf|html)$")


class SyncError(Exception):
    """A precondition or input problem with a stable ``code`` and the CLI exit code."""

    def __init__(self, code: str, message: str, exit_code: int = EXIT_PRECONDITION) -> None:
        super().__init__(message)
        self.code = code
        self.exit_code = exit_code


def classify(exc: Exception) -> tuple[int, str, str]:
    """``(exit_code, code, one-line message)`` for any exception a CLI can see."""
    message = " ".join(str(exc).split())
    if isinstance(exc, SyncError):
        return exc.exit_code, exc.code, message
    if isinstance(exc, CollectionConfigMismatch):
        return EXIT_PRECONDITION, exc.code, message
    if isinstance(exc, (SearchIndexUnavailable, ObjectStoreUnavailable)):
        return EXIT_UNAVAILABLE, exc.code, message
    if isinstance(exc, psycopg.OperationalError):
        return EXIT_UNAVAILABLE, "database_unavailable", message
    if isinstance(exc, ValueError):
        return EXIT_PRECONDITION, "invalid_input", message
    return EXIT_UNAVAILABLE, "error", f"{type(exc).__name__}: {message}"


def require_env(env: Mapping[str, str], name: str) -> str:
    value = env.get(name)
    if not value:
        raise SyncError("invalid_input", f"{name} is not set")
    return value


@contextmanager
def open_readonly(dsn: str) -> Iterator[psycopg.Connection]:
    """Supabase Postgres is only read; the session says so (no startup option: poolers reject it).

    REPEATABLE READ: every read of one CLI run sees one snapshot, so a concurrent ingest cannot
    make the expected and index sides disagree mid-run."""
    with psycopg.connect(dsn) as conn:
        conn.read_only = True
        conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
        yield conn


@dataclass(frozen=True)
class Target:
    version: str
    layout: str
    tokenizer: str
    collection: str


def resolve_target(
    settings: Any, version: str, layout: str, tokenizer: str, *, allow_frozen: bool = False
) -> Target:
    if version not in ALLOWED_VERSIONS and not allow_frozen:
        raise SyncError(
            "frozen_version_unsupported",
            f"version {version!r} is a frozen version; only {', '.join(ALLOWED_VERSIONS)} are supported here",
        )
    try:
        name = settings.validate_collection(collection_name(version, layout, tokenizer))
    except ValueError as exc:
        raise SyncError("invalid_input", str(exc)) from exc
    return Target(version, layout, tokenizer, name)


# --------------------------------------------------------------------------- #
# Expected state (read from Supabase)
# --------------------------------------------------------------------------- #
def _lifecycle(status: str, deleted_at: datetime | None) -> str | None:
    if deleted_at is not None:
        return "retired"
    return {"ready": "ready", "processing": "staging"}.get(status)


def _iso(value: date | None) -> str | None:
    return value.isoformat() if value is not None else None


def processing_doc_ids(conn: psycopg.Connection) -> set[UUID]:
    """In-flight ingests: not compared, purged or rebuilt in full mode."""
    rows = conn.execute(
        "SELECT doc_id FROM public.documents WHERE status = 'processing' AND deleted_at IS NULL"
    ).fetchall()
    return {row[0] for row in rows}


def expected_points(
    conn: psycopg.Connection, layout: str, *, doc_id: UUID | None = None, skip_docs: Iterable[UUID] = ()
) -> dict[UUID, dict]:
    """``{chunk_id: expected payload dict}`` for the layout (one document with ``doc_id``)."""
    skip = set(skip_docs)
    sql = (
        "SELECT c.chunk_id, c.doc_id, d.law_id, c.article_ids, d.domain, d.effective_date, d.expiry_date, "
        "d.status, d.deleted_at FROM public.chunks c JOIN public.documents d ON d.doc_id = c.doc_id "
        "WHERE c.layout = %s"
    )
    params: list[Any] = [layout]
    if doc_id is not None:
        sql += " AND c.doc_id = %s"
        params.append(doc_id)
    out: dict[UUID, dict] = {}
    for chunk_id, did, law_id, article_ids, domain, effective, expiry, status, deleted_at in conn.execute(
        sql, params
    ):
        lifecycle = _lifecycle(status, deleted_at)
        if lifecycle is None or did in skip:
            continue
        out[chunk_id] = {
            "doc_id": str(did),
            "law_id": law_id,
            "article_ids": list(article_ids),
            "domain": domain,
            "lifecycle": lifecycle,
            "effective_date": _iso(effective),
            "expiry_date": _iso(expiry),
        }
    return out


def _doc_of(payload: Mapping[str, Any]) -> UUID | None:
    try:
        return UUID(payload["doc_id"])
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def _scan(index: SearchIndex, collection: str, doc_id: UUID | None, skip: set[UUID]) -> dict[UUID, dict]:
    return {
        cid: payload
        for cid, payload in index.scan_payloads(collection, doc_id).items()
        if _doc_of(payload) not in skip
    }


# --------------------------------------------------------------------------- #
# Diff
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class SyncDiff:
    missing_in_index: tuple[UUID, ...] = ()
    missing_in_supabase: tuple[UUID, ...] = ()
    payload_mismatches: tuple[dict, ...] = ()
    count_delta: int = 0

    def is_clean(self) -> bool:
        return not (self.missing_in_index or self.missing_in_supabase or self.payload_mismatches)

    def to_json(self) -> dict:
        return {
            "missing_in_index": sorted(str(i) for i in self.missing_in_index),
            "missing_in_supabase": sorted(str(i) for i in self.missing_in_supabase),
            "payload_mismatches": sorted(self.payload_mismatches, key=lambda m: m["chunk_id"]),
            "count_delta": self.count_delta,
        }


def diff(
    conn: psycopg.Connection, index: SearchIndex, collection: str, layout: str, doc_id: UUID | None = None
) -> SyncDiff:
    skip = set() if doc_id is not None else processing_doc_ids(conn)
    expected = expected_points(conn, layout, doc_id=doc_id, skip_docs=skip)
    actual = _scan(index, collection, doc_id, skip)
    mismatches = []
    for chunk_id in expected.keys() & actual.keys():
        fields = {}
        for key in sorted(set(expected[chunk_id]) | set(actual[chunk_id])):
            want, got = expected[chunk_id].get(key), actual[chunk_id].get(key)
            if want != got:
                fields[key] = {"expected": want, "actual": got}
        if fields:
            mismatches.append({"chunk_id": str(chunk_id), "fields": fields})
    return SyncDiff(
        missing_in_index=tuple(expected.keys() - actual.keys()),
        missing_in_supabase=tuple(actual.keys() - expected.keys()),
        payload_mismatches=tuple(mismatches),
        count_delta=len(actual) - len(expected),
    )


# --------------------------------------------------------------------------- #
# Purges
# --------------------------------------------------------------------------- #
def _existing(conn: psycopg.Connection, sql: str, ids: list[UUID]) -> set[UUID]:
    found: set[UUID] = set()
    for start in range(0, len(ids), LOOKUP_BATCH):
        found.update(row[0] for row in conn.execute(sql, (ids[start : start + LOOKUP_BATCH],)))
    return found


def purge_orphan_points(
    conn: psycopg.Connection, index: SearchIndex, collection: str, doc_id: UUID | None = None
) -> list[UUID]:
    """Delete points whose chunk id has no ``chunks`` row at all (any layout); returns them."""
    skip = set() if doc_id is not None else processing_doc_ids(conn)
    ids = list(_scan(index, collection, doc_id, skip))
    known = _existing(conn, "SELECT chunk_id FROM public.chunks WHERE chunk_id = ANY(%s)", ids)
    orphans = sorted(set(ids) - known)
    if orphans:
        index.delete(collection, ids=orphans)
    return orphans


@dataclass
class StoragePurge:
    deleted: list[str] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)  # (name, reason)


def _uuid_or_none(raw: str) -> UUID | None:
    try:
        return UUID(raw)
    except ValueError:
        return None


def purge_storage_orphans(
    conn: psycopg.Connection, store: ObjectStore, now: datetime, ttl: timedelta = STORAGE_TTL
) -> StoragePurge:
    """Delete ``documents/{doc_id}.(pdf|html)`` objects older than ``ttl`` whose doc has no row.

    Tombstones are rows, so their files stay. Unparseable names and anything outside the prefix
    are reported and never deleted."""
    result = StoragePurge()
    old: dict[UUID, str] = {}
    for obj in store.list(STORAGE_PREFIX):
        match = _STORAGE_KEY.fullmatch(obj.name)
        doc_id = _uuid_or_none(match.group(1)) if match else None
        if doc_id is None or str(doc_id) != match.group(1):  # type: ignore[union-attr]
            reason = "unparseable name" if obj.name.startswith(STORAGE_PREFIX + "/") else "outside prefix"
            result.skipped.append((obj.name, reason))
        elif now - obj.created_at > ttl:
            old[doc_id] = obj.name
    known = _existing(conn, "SELECT doc_id FROM public.documents WHERE doc_id = ANY(%s)", list(old))
    doomed = sorted(name for doc_id, name in old.items() if doc_id not in known)
    if doomed:
        store.remove(doomed)
        result.deleted = doomed
    return result


# --------------------------------------------------------------------------- #
# Rebuild
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class RebuildResult:
    upserted: int
    deleted: int


def _sparse_counts(raw: Mapping[str, Any]) -> dict[int, float]:
    out: dict[int, float] = {}
    for key, tf in raw.items():
        if not (key.isascii() and key.isdecimal()):
            raise ValueError(f"term id {key!r} is not an integer")
        out[int(key)] = tf
    return out


def _member_scope(target: Target, member_ids: set[UUID] | None) -> tuple[str, tuple[Any, ...]]:
    if member_ids is None:
        return f"c.layout = %s AND {_EXPECTED_DOCS}", (target.layout,)
    return "c.layout = %s AND c.doc_id = ANY(%s::uuid[])", (target.layout, sorted(member_ids))


def _check_preconditions(
    conn: psycopg.Connection, target: Target, member_ids: set[UUID] | None = None
) -> Bm25Params | None:
    """Everything that can be wrong on the DB side, found before the first upsert.

    A frozen target scopes every query to its ``corpus_version_docs`` members, so the
    ``total == 0`` branch means the members genuinely have no rows for this layout."""
    where, scope = _member_scope(target, member_ids)
    (total,) = conn.execute(
        "SELECT count(*) FROM public.chunks c JOIN public.documents d ON d.doc_id = c.doc_id "
        f"WHERE {where}",
        scope,
    ).fetchone()
    if total == 0:
        return None
    (missing,) = conn.execute(
        "SELECT count(*) FROM public.chunks c JOIN public.documents d ON d.doc_id = c.doc_id "
        "LEFT JOIN public.chunk_terms t ON t.chunk_id = c.chunk_id AND t.tokenizer = %s "
        f"WHERE {where} AND t.chunk_id IS NULL",
        (target.tokenizer, *scope),
    ).fetchone()
    if missing:
        raise SyncError(
            "chunk_terms_missing",
            f"{missing} of {total} {target.layout} chunks have no {target.tokenizer} chunk_terms",
        )

    row = conn.execute(
        "SELECT k1, b, avgdl FROM public.corpus_versions WHERE name = %s AND layout = %s AND tokenizer = %s",
        (target.version, target.layout, target.tokenizer),
    ).fetchone()
    if row is None:
        raise SyncError(
            "corpus_version_missing",
            f"no corpus_versions row for {target.version}/{target.layout}/{target.tokenizer} but {total} chunks exist",
        )
    params = Bm25Params(k1=row[0], b=row[1], avgdl=row[2])

    invalid, any_dl = 0, False
    with conn.cursor(name="rebuild_check_terms") as cur:
        cur.execute(
            "SELECT t.dl, t.counts FROM public.chunks c JOIN public.documents d ON d.doc_id = c.doc_id "
            "JOIN public.chunk_terms t ON t.chunk_id = c.chunk_id AND t.tokenizer = %s "
            f"WHERE {where}",
            (target.tokenizer, *scope),
        )
        while rows := cur.fetchmany(REBUILD_BATCH):
            for dl, counts in rows:
                any_dl = any_dl or dl > 0
                try:
                    document_vector(_sparse_counts(counts), dl, params)
                except ValueError:
                    invalid += 1
    if invalid:
        raise SyncError("chunk_terms_invalid", f"{invalid} chunk_terms rows have invalid term counts")
    if params.avgdl == 0 and any_dl:
        raise SyncError(
            "avgdl_not_computed", f"avgdl is 0 for {target.version}/{target.layout}/{target.tokenizer}"
        )
    return params


def _frozen_members(conn: psycopg.Connection, target: Target) -> set[UUID] | None:
    """``None`` for live/dev/test; the member ids for a frozen name, after the fingerprint gate.

    A frozen name with no ``corpus_versions`` row is a precondition failure (exit 2); the gate
    itself is conditional on the row carrying ``frozen_at`` and a fingerprint, as the frozen
    contract pins; the member set always comes from ``corpus_version_docs``."""
    if target.version in ALLOWED_VERSIONS:
        return None
    row = conn.execute(
        "SELECT fingerprint, frozen_at FROM public.corpus_versions "
        "WHERE name = %s AND layout = %s AND tokenizer = %s",
        (target.version, target.layout, target.tokenizer),
    ).fetchone()
    if row is None:
        raise SyncError(
            "corpus_version_missing",
            f"no corpus_versions row for frozen version {target.version!r} "
            f"({target.layout}/{target.tokenizer})",
        )
    members = freeze.version_members(conn, target.version)
    if row[1] is not None and row[0]:
        actual = freeze.compute_fingerprint(members, load_chunk_config())
        if actual != row[0]:
            raise SyncError(
                "fingerprint_mismatch",
                f"frozen version {target.version!r} no longer matches its stored fingerprint",
                EXIT_FINGERPRINT_MISMATCH,
            )
    return {UUID(str(member["doc_id"])) for member in members}


def rebuild(
    conn: psycopg.Connection, index: SearchIndex, target: Target, dimension: int, *, recreate: bool = False
) -> RebuildResult:
    """Make the collection hold exactly the expected points; never drops it, never embeds."""
    member_ids = _frozen_members(conn, target)
    processing = processing_doc_ids(conn) if member_ids is None else set()
    params = _check_preconditions(conn, target, member_ids)
    if recreate:  # after every DB-side gate, so a failed precondition never leaves the index dropped
        index.drop_collection(target.collection)
    index.ensure_collection(CollectionSpec(name=target.collection, dimension=dimension))

    expected_ids: set[UUID] = set()
    if params is not None:
        if member_ids is None:
            point_sql = (
                "SELECT c.chunk_id, c.doc_id, d.law_id, c.article_ids, d.domain, d.effective_date, "
                "d.expiry_date, d.status, d.deleted_at, c.dense::real[], t.dl, t.counts "
                "FROM public.chunks c JOIN public.documents d ON d.doc_id = c.doc_id "
                "JOIN public.chunk_terms t ON t.chunk_id = c.chunk_id AND t.tokenizer = %s "
                f"WHERE c.layout = %s AND {_EXPECTED_DOCS} ORDER BY c.chunk_id"
            )
            point_params: tuple[Any, ...] = (target.tokenizer, target.layout)
        else:
            point_sql = (
                "SELECT c.chunk_id, c.doc_id, d.law_id, c.article_ids, d.domain, d.effective_date, "
                "d.expiry_date, d.status, d.deleted_at, c.dense::real[], t.dl, t.counts "
                "FROM public.chunks c JOIN public.documents d ON d.doc_id = c.doc_id "
                "JOIN public.chunk_terms t ON t.chunk_id = c.chunk_id AND t.tokenizer = %s "
                "WHERE c.layout = %s AND c.doc_id = ANY(%s::uuid[]) ORDER BY c.chunk_id"
            )
            point_params = (target.tokenizer, target.layout, sorted(member_ids))
        with conn.cursor(name="rebuild_points") as cur:
            cur.execute(point_sql, point_params)
            while rows := cur.fetchmany(REBUILD_BATCH):
                points = []
                for chunk_id, did, law_id, article_ids, domain, eff, exp, status, deleted_at, dense, dl, counts in rows:
                    weights = document_vector(_sparse_counts(counts), dl, params)
                    terms = sorted(weights)
                    points.append(
                        IndexPoint(
                            chunk_id=chunk_id,
                            dense=tuple(dense),
                            sparse=SparseVector(tuple(terms), tuple(weights[t] for t in terms)),
                            payload=PointPayload(
                                doc_id=did,
                                law_id=law_id,
                                article_ids=tuple(article_ids),
                                domain=domain,
                                # A frozen version is the freeze-time state: tombstones must
                                # not erase its member points.
                                lifecycle="ready" if member_ids is not None else _lifecycle(status, deleted_at),  # type: ignore[arg-type]
                                effective_date=eff,
                                expiry_date=exp,
                            ),
                        )
                    )
                index.upsert(target.collection, points)
                expected_ids.update(p.chunk_id for p in points)

    stale = sorted(set(_scan(index, target.collection, None, processing)) - expected_ids)
    if stale:
        index.delete(target.collection, ids=stale)
    return RebuildResult(upserted=len(expected_ids), deleted=len(stale))
