"""Freeze the live corpus as an immutable, fingerprinted, portable version (Stories 2.9a/2.9b).

A freeze binds the current ``ready`` Document set to a name: a SHA-256 fingerprint over the
members plus the chunking-config hash, copied into every required collection's metadata,
one ``corpus_versions`` row per ``(layout, tokenizer)``, one ``corpus_version_docs`` row
per member, Qdrant snapshots of the live collections (one per seed pair) stored in Supabase
Storage as gzip/split parts with per-part SHA-256, a seven-key ``freeze_manifest.json``
pinned to the evaluated files, and a lightweight ``corpus-<name>`` tag.

Every business check runs before every write, in this order: name -> duplicate -> quiet
window -> members -> live parameters -> required collections -> index preflight -> evidence
files -> fingerprint -> snapshot create/download/verify all snapshots -> encode/upload ->
collection metadata -> version/member rows (one transaction) -> manifest -> tag. Downloads
precede uploads so a Qdrant outage leaves no Storage object. The rows are committed before
the manifest is written: a committed freeze without a manifest is recoverable, a manifest
naming a freeze that never committed is not.

``rebuild_only`` is the fallback when Storage is unavailable: no snapshot, no object store,
NULL arrays, ``snapshot_status='unavailable'``, but the same members, manifest and tag.

Errors carry a stable ``code`` and the CLI exit code, like :class:`rag.index_sync.SyncError`.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import os
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, fields
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

import psycopg

from rag.ingest.chunk import ChunkConfig
from rag.ingest.stages import SEED_LAYOUTS
from rag.ports import (
    LIVE_VERSION,
    NON_PROD_VERSIONS,
    VERSION_RE,
    ObjectStore,
    ObjectStoreUnavailable,
    SearchIndex,
    SearchIndexUnavailable,
    SnapshotRef,
    collection_name,
)
from rag.text import nfc, norm_law_id

EXIT_PRECONDITION, EXIT_QUIET_WINDOW, EXIT_LAYOUT_UNAVAILABLE, EXIT_UNAVAILABLE = (1, 2, 3, 4)
EXIT_INDEX_MISMATCH = 2  # frozen contract: a live index that drifts from the member set exits 2

SNAPSHOT_LIMIT = 50 * 1024 * 1024
SNAPSHOT_PREFIX = "corpus_versions"
EVIDENCE_FILES = (
    "work/questions/eval_v2/master.json",
    "work/questions/eval_v2/dev.json",
    "work/questions/eval_v2/test.json",
    "work/questions/eval_v2/smoke.json",
    "work/questions/eval_v2/split_manifest.json",
    "work/questions/eval_v2/FREEZE.sha256",
)
_SCRIPT_PATH = "scripts/freeze_corpus.py"

RESERVED_NAMES = (LIVE_VERSION, *NON_PROD_VERSIONS)

_VERSION_INSERT = (
    "INSERT INTO public.corpus_versions "
    "(name, layout, tokenizer, fingerprint, k1, b, avgdl, frozen_at, "
    "snapshot_names, snapshot_paths, snapshot_sha256, snapshot_status, git_tag, "
    "freeze_manifest_sha256) "
    "VALUES (%s, %s, %s, %s, %s, %s, %s, now(), %s, %s, %s, %s, NULL, %s)"
)
_MEMBER_INSERT = "INSERT INTO public.corpus_version_docs (name, doc_id) VALUES (%s, %s)"


# --------------------------------------------------------------------------- #
# Errors
# --------------------------------------------------------------------------- #
class FreezeError(Exception):
    """A rejected freeze with a stable ``code`` and the CLI exit code."""

    def __init__(self, code: str, message: str, exit_code: int = EXIT_PRECONDITION) -> None:
        super().__init__(message)
        self.code = code
        self.message = " ".join(str(message).split())
        self.exit_code = exit_code


def _describe(exc: BaseException) -> str:
    message = " ".join(str(exc).split())
    return f"{type(exc).__name__}: {message}" if message else type(exc).__name__


def classify(exc: BaseException) -> tuple[int, str, str]:
    """``(exit_code, code, one-line message)`` for any exception the CLI can see."""
    if isinstance(exc, FreezeError):
        return exc.exit_code, exc.code, exc.message
    if isinstance(exc, psycopg.IntegrityError):
        return EXIT_PRECONDITION, "constraint_violation", _describe(exc)
    if isinstance(exc, (SearchIndexUnavailable, ObjectStoreUnavailable, psycopg.Error, OSError)):
        return EXIT_UNAVAILABLE, "unavailable", _describe(exc)
    if isinstance(exc, ValueError):
        return EXIT_PRECONDITION, "invalid_input", " ".join(str(exc).split())
    return EXIT_UNAVAILABLE, "unavailable", _describe(exc)


def validate_name(name: str) -> str:
    """Reject a reserved slot, a name outside ``rag.ports.VERSION_RE``, or one that cannot
    form a ``{version}__{layout}__{tokenizer}`` collection name (e.g. containing ``__`` or
    ending with ``_``)."""
    if not isinstance(name, str):
        raise FreezeError("invalid_name", f"name must be a string, got {type(name).__name__}")
    if name in RESERVED_NAMES:
        raise FreezeError(
            "invalid_name",
            f"name {name!r} is reserved; reserved slots are {', '.join(RESERVED_NAMES)}",
        )
    if VERSION_RE.fullmatch(name) is None:
        raise FreezeError(
            "invalid_name", f"name {name!r} does not match {VERSION_RE.pattern}"
        )
    try:
        collection_name(name, *SEED_LAYOUTS[0])
    except ValueError as exc:
        raise FreezeError(
            "invalid_name", f"name {name!r} cannot form a collection name: {exc}"
        ) from exc
    return name


def required_collections() -> tuple[str, ...]:
    """The ``live__{layout}__{tokenizer}`` collections a freeze requires, one per seed pair."""
    return tuple(
        collection_name(LIVE_VERSION, layout, tokenizer) for layout, tokenizer in SEED_LAYOUTS
    )


# --------------------------------------------------------------------------- #
# Canonical JSON and fingerprint
# --------------------------------------------------------------------------- #
def _canonical_value(value: Any) -> Any:
    if isinstance(value, str):
        return nfc(value)
    if isinstance(value, Mapping):
        return {nfc(str(key)): _canonical_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_canonical_value(item) for item in value]
    return value


def canonical_json(payload: Any) -> bytes:
    """Canonical UTF-8 JSON bytes: NFC strings, sorted keys, compact separators."""
    text = json.dumps(
        _canonical_value(payload),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return text.encode("utf-8")


def _iso(value: Any) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return nfc(str(value))


def _iso_optional(value: Any) -> str | None:
    return None if value is None else _iso(value)


def _law_id_optional(value: Any) -> str | None:
    return None if value is None else norm_law_id(value)


def _thresholds(config: ChunkConfig | Mapping[str, Any]) -> dict[str, Any]:
    names = [field.name for field in fields(ChunkConfig)]
    if isinstance(config, Mapping):
        return {name: config[name] for name in names}
    if hasattr(config, "__dataclass_fields__"):
        return {name: getattr(config, name) for name in names}
    raise TypeError(f"chunk config must be a ChunkConfig or a mapping, got {type(config).__name__}")


def chunking_config_hash(config: ChunkConfig | Mapping[str, Any]) -> str:
    """SHA-256 over canonical JSON of the six ``ChunkConfig`` thresholds."""
    return hashlib.sha256(canonical_json(_thresholds(config))).hexdigest()


def member_payload(
    doc_id: UUID | str,
    content_hash: str,
    law_id: str,
    title_vi: str,
    domain: str,
    doc_type: str,
    issued_date: date | str,
    effective_date: date | str,
    expiry_date: date | str | None = None,
    replaced_by: str | None = None,
    succeeds_law_id: str | None = None,
) -> dict:
    """One fingerprint member: canonical ids, lowercase hash and the nine metadata fields."""
    return {
        "doc_id": str(doc_id),
        "content_hash": nfc(str(content_hash).strip().lower()),
        "metadata": {
            "law_id": norm_law_id(law_id),
            "title_vi": nfc(title_vi),
            "domain": nfc(domain),
            "doc_type": nfc(doc_type),
            "issued_date": _iso(issued_date),
            "effective_date": _iso(effective_date),
            "expiry_date": _iso_optional(expiry_date),
            "replaced_by": _law_id_optional(replaced_by),
            "succeeds_law_id": _law_id_optional(succeeds_law_id),
        },
    }


def _normalized_member(member: Mapping[str, Any]) -> dict:
    metadata = member["metadata"]
    return {
        "doc_id": nfc(str(member["doc_id"])),
        "content_hash": nfc(str(member["content_hash"]).strip().lower()),
        "metadata": {
            "law_id": norm_law_id(metadata["law_id"]),
            "title_vi": nfc(str(metadata["title_vi"])),
            "domain": nfc(str(metadata["domain"])),
            "doc_type": nfc(str(metadata["doc_type"])),
            "issued_date": _iso(metadata["issued_date"]),
            "effective_date": _iso(metadata["effective_date"]),
            "expiry_date": _iso_optional(metadata.get("expiry_date")),
            "replaced_by": _law_id_optional(metadata.get("replaced_by")),
            "succeeds_law_id": _law_id_optional(metadata.get("succeeds_law_id")),
        },
    }


def compute_fingerprint(
    members: Sequence[Mapping[str, Any]], config: ChunkConfig | Mapping[str, Any]
) -> str:
    """SHA-256 over ``{chunking_config_hash, members}``; members sorted by ``doc_id``.

    The version name is deliberately absent: one corpus keeps one identity under any name.
    """
    ordered = sorted((_normalized_member(member) for member in members), key=lambda m: m["doc_id"])
    payload = {"chunking_config_hash": chunking_config_hash(config), "members": ordered}
    return hashlib.sha256(canonical_json(payload)).hexdigest()


# --------------------------------------------------------------------------- #
# Business checks (all before the first write)
# --------------------------------------------------------------------------- #
def load_manifest_law_ids(path: str | Path) -> list[str]:
    """The normalized, unique ``law_id`` values of the corpus manifest."""
    manifest = Path(path)
    try:
        with open(manifest, newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None or "law_id" not in reader.fieldnames:
                raise FreezeError(
                    "manifest_invalid",
                    f"manifest {str(manifest)!r} needs a 'law_id' column",
                )
            law_ids: list[str] = []
            seen: dict[str, int] = {}
            for line, row in enumerate(reader, start=2):
                raw = (row.get("law_id") or "").strip()
                if not raw:
                    raise FreezeError("manifest_invalid", f"manifest row {line}: empty law_id")
                law_id = norm_law_id(raw)
                if law_id in seen:
                    raise FreezeError(
                        "manifest_invalid",
                        f"manifest rows {seen[law_id]} and {line} repeat law_id {law_id!r}",
                    )
                seen[law_id] = line
                law_ids.append(law_id)
    except FreezeError:
        raise
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise FreezeError(
            "manifest_invalid", f"cannot read manifest {str(manifest)!r}: {exc}"
        ) from exc
    if not law_ids:
        raise FreezeError("manifest_invalid", f"manifest {str(manifest)!r} has no data rows")
    return law_ids


def _check_duplicate(conn: psycopg.Connection, name: str) -> None:
    row = conn.execute(
        "SELECT layout, tokenizer FROM public.corpus_versions WHERE name = %s LIMIT 1", (name,)
    ).fetchone()
    if row is not None:
        raise FreezeError(
            "duplicate_version",
            f"corpus version {name!r} already exists ({row[0]}/{row[1]})",
        )


def _check_quiet_window(conn: psycopg.Connection) -> None:
    rows = conn.execute(
        "SELECT job_id, state FROM public.ingest_jobs "
        "WHERE state IN ('queued', 'running') ORDER BY created_at, job_id"
    ).fetchall()
    if not rows:
        return
    sample = ", ".join(f"{state} job {job_id}" for job_id, state in rows[:5])
    more = "" if len(rows) <= 5 else f", and {len(rows) - 5} more"
    raise FreezeError(
        "quiet_window",
        f"quiet window violated: {len(rows)} ingest job(s) queued or running ({sample}{more})",
        EXIT_QUIET_WINDOW,
    )


def _member_from_row(row: tuple) -> dict:
    (
        doc_id,
        law_id,
        title_vi,
        domain,
        doc_type,
        issued_date,
        effective_date,
        expiry_date,
        replaced_by,
        succeeds_law_id,
        content_hash,
        _status,
        _deleted_at,
    ) = row
    return member_payload(
        doc_id=doc_id,
        content_hash=content_hash,
        law_id=law_id,
        title_vi=title_vi,
        domain=domain,
        doc_type=doc_type,
        issued_date=issued_date,
        effective_date=effective_date,
        expiry_date=expiry_date,
        replaced_by=replaced_by,
        succeeds_law_id=succeeds_law_id,
    )


def _read_members(conn: psycopg.Connection, manifest_ids: set[str]) -> list[dict]:
    """Exactly one ready, non-deleted Document per manifest law id; otherwise a mismatch."""
    rows = conn.execute(
        "SELECT doc_id, law_id, title_vi, domain, doc_type, issued_date, effective_date, "
        "expiry_date, replaced_by, succeeds_law_id, content_hash, status, deleted_at "
        "FROM public.documents"
    ).fetchall()

    ready: dict[str, dict] = {}
    seen: dict[str, list[tuple]] = {}
    duplicate: set[str] = set()
    for row in rows:
        law_id = norm_law_id(row[1])
        seen.setdefault(law_id, []).append(row)
        if row[11] == "ready" and row[12] is None:
            if law_id in ready:
                duplicate.add(law_id)
            else:
                ready[law_id] = _member_from_row(row)

    missing: list[str] = []
    not_ready: list[str] = []
    tombstoned: list[str] = []
    for law_id in sorted(manifest_ids):
        if law_id in ready:
            continue
        candidates = seen.get(law_id, [])
        if not candidates:
            missing.append(law_id)
        elif all(candidate[12] is not None for candidate in candidates):
            tombstoned.append(law_id)
        else:
            not_ready.append(law_id)

    unexpected = sorted(set(ready) - manifest_ids)
    duplicate_ids = sorted(duplicate)
    if missing or not_ready or tombstoned or unexpected or duplicate_ids:
        details = []
        if missing:
            details.append("missing: " + ", ".join(missing))
        if not_ready:
            details.append("not ready: " + ", ".join(not_ready))
        if tombstoned:
            details.append("tombstoned: " + ", ".join(tombstoned))
        if unexpected:
            details.append("unexpected: " + ", ".join(unexpected))
        if duplicate_ids:
            details.append("duplicate ready law_id: " + ", ".join(duplicate_ids))
        raise FreezeError(
            "member_mismatch",
            "ready corpus does not match the manifest (" + "; ".join(details) + ")",
        )
    return sorted(ready.values(), key=lambda member: member["doc_id"])


def live_params(conn: psycopg.Connection) -> dict[tuple[str, str], tuple[float, float, float]]:
    """``{(layout, tokenizer): (k1, b, avgdl)}`` from the ``name='live'`` rows, one per seed pair."""
    params: dict[tuple[str, str], tuple[float, float, float]] = {}
    for layout, tokenizer in SEED_LAYOUTS:
        row = conn.execute(
            "SELECT k1, b, avgdl FROM public.corpus_versions "
            "WHERE name = %s AND layout = %s AND tokenizer = %s",
            (LIVE_VERSION, layout, tokenizer),
        ).fetchone()
        if row is None or row[2] == 0:
            problem = "missing" if row is None else "avgdl=0"
            raise FreezeError(
                "live_params_missing",
                f"live corpus params {problem} for {layout}/{tokenizer}",
            )
        params[(layout, tokenizer)] = (float(row[0]), float(row[1]), float(row[2]))
    return params


def check_collections(index: SearchIndex, collections: Sequence[str]) -> None:
    for collection, (layout, tokenizer) in zip(collections, SEED_LAYOUTS, strict=True):
        if not index.collection_exists(collection):
            raise FreezeError(
                "layout_unavailable",
                f"required collection for {layout}/{tokenizer} is missing: {collection!r}",
                EXIT_LAYOUT_UNAVAILABLE,
            )


def _payload_doc_id(payload: Mapping[str, Any]) -> UUID | None:
    """A missing or non-UUID payload ``doc_id`` is a non-member (``index_sync._doc_of`` rule)."""
    try:
        return UUID(payload["doc_id"])
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def check_index_matches_members(
    conn: psycopg.Connection,
    index: SearchIndex,
    collections: Sequence[str],
    members: Sequence[Mapping[str, Any]],
) -> None:
    """The snapshotted live collections must hold exactly the frozen state.

    Per collection: every non-member point is ``retired``, every member point is ``ready``,
    and the member-owned point count equals the members' ``chunks`` rows for that layout.
    Runs after the existence check and before the first snapshot."""
    member_ids = {UUID(str(member["doc_id"])) for member in members}
    for collection, (layout, _tokenizer) in zip(collections, SEED_LAYOUTS, strict=True):
        (expected,) = conn.execute(
            "SELECT count(*) FROM public.chunks WHERE layout = %s AND doc_id = ANY(%s::uuid[])",
            (layout, sorted(member_ids)),
        ).fetchone()
        owned = 0
        for chunk_id, payload in index.scan_payloads(collection).items():
            if _payload_doc_id(payload) in member_ids:
                owned += 1
                if payload.get("lifecycle") != "ready":
                    raise FreezeError(
                        "index_mismatch",
                        f"{collection!r} point {chunk_id} of a member has lifecycle "
                        f"{payload.get('lifecycle')!r}, expected 'ready'",
                        EXIT_INDEX_MISMATCH,
                    )
            elif payload.get("lifecycle") != "retired":
                raise FreezeError(
                    "index_mismatch",
                    f"{collection!r} point {chunk_id} of a non-member has lifecycle "
                    f"{payload.get('lifecycle')!r}, expected 'retired'",
                    EXIT_INDEX_MISMATCH,
                )
        if owned != expected:
            raise FreezeError(
                "index_mismatch",
                f"{collection!r} holds {owned} member point(s), expected {expected} "
                f"{layout} chunk row(s)",
                EXIT_INDEX_MISMATCH,
            )


# --------------------------------------------------------------------------- #
# Snapshots: create, download, verify, encode, upload
# --------------------------------------------------------------------------- #
def verify_snapshot(ref: SnapshotRef, data: bytes) -> bytes:
    """Compare the download with the Qdrant checksum when it supplies one."""
    if ref.checksum is None:
        return data
    digest = hashlib.sha256(data).hexdigest()
    if digest.lower() != ref.checksum.strip().lower():
        raise FreezeError(
            "corrupt_snapshot",
            f"snapshot {ref.name!r} SHA-256 {digest} does not match the Qdrant checksum",
            EXIT_UNAVAILABLE,
        )
    return data


def collect_snapshots(
    index: SearchIndex, collections: Sequence[str]
) -> list[tuple[SnapshotRef, bytes]]:
    """Create, download and verify all snapshots before the first Storage upload."""
    collected: list[tuple[SnapshotRef, bytes]] = []
    for collection in collections:
        ref = index.create_snapshot(collection)
        data = index.download_snapshot(collection, ref.name)
        collected.append((ref, verify_snapshot(ref, data)))
    return collected


def encode_snapshot(data: bytes, limit: int = SNAPSHOT_LIMIT) -> tuple[bool, list[bytes]]:
    """Raw when it fits, else deterministic gzip, else ordered gzip parts ``<= limit``."""
    if limit <= 0:
        raise ValueError("snapshot limit must be positive")
    if len(data) <= limit:
        return False, [data]
    compressed = gzip.compress(data, mtime=0)
    if len(compressed) <= limit:
        return True, [compressed]
    return True, [compressed[start : start + limit] for start in range(0, len(compressed), limit)]


def store_snapshots(
    store: ObjectStore,
    name: str,
    collections: Sequence[str],
    snapshots: Sequence[tuple[SnapshotRef, bytes]],
    *,
    limit: int = SNAPSHOT_LIMIT,
) -> dict[tuple[str, str], "StoredSnapshot"]:
    """Upload each snapshot pair and return its per-part arrays; indexes are part order."""
    if tuple(collections) != required_collections():
        raise FreezeError(
            "invalid_input",
            "snapshot collections must be the live collections (one per seed pair) in "
            f"{', '.join(required_collections())} order",
        )
    stored: dict[tuple[str, str], StoredSnapshot] = {}
    for (layout, tokenizer), (ref, data) in zip(SEED_LAYOUTS, snapshots, strict=True):
        gzipped, parts = encode_snapshot(data, limit)
        if not gzipped:
            suffixes = [""]
        elif len(parts) == 1:
            suffixes = [".gz"]
        else:
            suffixes = [f".gz.part-{index:03d}" for index in range(1, len(parts) + 1)]
        names: list[str] = []
        paths: list[str] = []
        digests: list[str] = []
        for part, suffix in zip(parts, suffixes, strict=True):
            path = f"{SNAPSHOT_PREFIX}/{name}/{layout}__{tokenizer}.snapshot{suffix}"
            store.put(path, part)
            names.append(ref.name)
            paths.append(path)
            digests.append(hashlib.sha256(part).hexdigest())
        stored[(layout, tokenizer)] = StoredSnapshot(tuple(names), tuple(paths), tuple(digests))
    return stored


@dataclass(frozen=True)
class StoredSnapshot:
    """One pair's parts, aligned by index; the Qdrant snapshot name repeats per part."""

    names: tuple[str, ...] = ()
    paths: tuple[str, ...] = ()
    sha256: tuple[str, ...] = ()


# --------------------------------------------------------------------------- #
# Manifest v2 evidence
# --------------------------------------------------------------------------- #
def _canonical_lf_sha256(data: bytes) -> str:
    """SHA-256 over the canonical LF (git-blob) bytes, so a CRLF checkout matches the blob."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def _read_evidence(root: Path, relative: str) -> str:
    try:
        data = (root / relative).read_bytes()
    except OSError as exc:
        raise FreezeError(
            "invalid_input", f"cannot read evidence file {relative!r}: {exc}", EXIT_PRECONDITION
        ) from exc
    return _canonical_lf_sha256(data)


def evidence_files(root: str | Path, manifest_path: str | Path) -> dict[str, str]:
    """``{repo-relative path: canonical-LF SHA-256}`` for the eval files and corpus manifest."""
    root_path = Path(root).resolve()
    manifest = Path(manifest_path).resolve()
    try:
        manifest_relative = manifest.relative_to(root_path).as_posix()
    except ValueError as exc:
        raise FreezeError(
            "invalid_input",
            f"corpus manifest {str(manifest)!r} is outside the repo root {str(root_path)!r}",
            EXIT_PRECONDITION,
        ) from exc
    files = {relative: _read_evidence(root_path, relative) for relative in EVIDENCE_FILES}
    files[manifest_relative] = _read_evidence(root_path, manifest_relative)
    return files


def script_sha256(root: str | Path) -> str:
    return _read_evidence(Path(root).resolve(), _SCRIPT_PATH)


# --------------------------------------------------------------------------- #
# Writes
# --------------------------------------------------------------------------- #
def write_metadata(index: SearchIndex, collections: Sequence[str], fingerprint: str) -> bool:
    """Write ``{"fingerprint": ...}`` to each collection; ``True`` when unsupported."""
    metadata_unavailable = False
    for collection in collections:
        try:
            index.set_collection_metadata(collection, {"fingerprint": fingerprint})
        except NotImplementedError:
            metadata_unavailable = True
    return metadata_unavailable


def version_members(conn: psycopg.Connection, name: str) -> list[dict]:
    """The fingerprinted member payloads of a frozen version, from ``corpus_version_docs``.

    Same dict shape and order as :func:`_read_members`, so the stored fingerprint describes
    exactly what a frozen rebuild re-reads."""
    rows = conn.execute(
        "SELECT d.doc_id, d.law_id, d.title_vi, d.domain, d.doc_type, d.issued_date, "
        "d.effective_date, d.expiry_date, d.replaced_by, d.succeeds_law_id, d.content_hash, "
        "d.status, d.deleted_at "
        "FROM public.documents d JOIN public.corpus_version_docs m ON m.doc_id = d.doc_id "
        "WHERE m.name = %s",
        (name,),
    ).fetchall()
    return sorted((_member_from_row(row) for row in rows), key=lambda member: member["doc_id"])


def _write_rows(
    conn: psycopg.Connection,
    name: str,
    fingerprint: str,
    params: Mapping[tuple[str, str], tuple[float, float, float]],
    members: Sequence[Mapping[str, Any]],
    *,
    stored: Mapping[tuple[str, str], StoredSnapshot],
    snapshot_status: str,
    freeze_manifest_sha256: str,
) -> None:
    """One version row per seed pair and one member row per Document, in one transaction.

    Each pair's row carries only its own parts; ``git_tag`` is NULL until the tag step."""
    versions = []
    for layout, tokenizer in SEED_LAYOUTS:
        pair = stored[(layout, tokenizer)]
        versions.append(
            (
                name,
                layout,
                tokenizer,
                fingerprint,
                *params[(layout, tokenizer)],
                list(pair.names) or None,
                list(pair.paths) or None,
                list(pair.sha256) or None,
                snapshot_status,
                freeze_manifest_sha256,
            )
        )
    member_rows = [(name, UUID(str(member["doc_id"]))) for member in members]
    try:
        with conn.cursor() as cursor:
            cursor.executemany(_VERSION_INSERT, versions)
            cursor.executemany(_MEMBER_INSERT, member_rows)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


def render_freeze_manifest(
    *,
    name: str,
    fingerprint: str,
    metadata_unavailable: bool,
    snapshot_status: str,
    files: Mapping[str, str],
    timestamp: str,
    script_sha256: str,
) -> bytes:
    """The seven-key manifest bytes (``freeze_manifest_sha256`` is their SHA-256)."""
    payload = {
        "name": name,
        "fingerprint": fingerprint,
        "metadata_unavailable": metadata_unavailable,
        "snapshot_status": snapshot_status,
        "files": dict(files),
        "timestamp": timestamp,
        "script_sha256": script_sha256,
    }
    return (json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")


def write_freeze_manifest(path: str | Path, data: bytes) -> None:
    """Atomically write the rendered manifest; the ``.tmp`` sibling never survives a failure."""
    target = Path(path)
    temporary = target.with_name(target.name + ".tmp")
    try:
        temporary.write_bytes(data)
        os.replace(temporary, target)
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


# --------------------------------------------------------------------------- #
# The one testable seam
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class FreezeResult:
    name: str
    fingerprint: str
    members: int
    collections: tuple[str, ...]
    metadata_unavailable: bool
    snapshot_status: str
    git_tag: str | None

    def to_json(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "fingerprint": self.fingerprint,
            "members": self.members,
            "collections": list(self.collections),
            "metadata_unavailable": self.metadata_unavailable,
            "snapshot_status": self.snapshot_status,
            "git_tag": self.git_tag,
        }


def _timestamp(now: datetime | None) -> str:
    moment = datetime.now(timezone.utc) if now is None else now
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def freeze(
    conn: psycopg.Connection,
    index: SearchIndex,
    *,
    name: str,
    manifest_path: str | Path,
    chunk_config: ChunkConfig | Mapping[str, Any],
    freeze_manifest_path: str | Path,
    root: str | Path,
    collections: Sequence[str] | None = None,
    store: ObjectStore | None = None,
    rebuild_only: bool = False,
    now: datetime | None = None,
    tag: Callable[[str], str | None] | None = None,
    snapshot_limit: int = SNAPSHOT_LIMIT,
) -> FreezeResult:
    """Run every check, then snapshots/uploads, metadata, rows, manifest and tag.

    ``collections`` defaults to :func:`required_collections`; the CLI passes the same names
    after ``Settings.validate_collection`` (which rejects a non-prod ``APP_ENV``)."""
    name = validate_name(name)
    manifest = Path(manifest_path)
    if not manifest.is_absolute():
        manifest = Path(root) / manifest
    required = tuple(required_collections() if collections is None else collections)
    if required != required_collections():
        raise FreezeError(
            "invalid_input",
            f"expected the live collections (one per seed pair) in {', '.join(required_collections())} order, "
            f"got {', '.join(required) or '<none>'}",
        )

    _check_duplicate(conn, name)
    _check_quiet_window(conn)
    manifest_ids = set(load_manifest_law_ids(manifest))
    members = _read_members(conn, manifest_ids)
    params = live_params(conn)
    check_collections(index, required)
    if not rebuild_only:
        check_index_matches_members(conn, index, required, members)
    files = evidence_files(root, manifest)
    script_hash = script_sha256(root)

    fingerprint = compute_fingerprint(members, chunk_config)
    timestamp = _timestamp(now)
    if rebuild_only:
        snapshot_status = "unavailable"
        stored = {pair: StoredSnapshot() for pair in SEED_LAYOUTS}
    else:
        if store is None:
            raise FreezeError("invalid_input", "a snapshot freeze needs an object store")
        snapshots = collect_snapshots(index, required)
        stored = store_snapshots(store, name, required, snapshots, limit=snapshot_limit)
        snapshot_status = "stored"

    metadata_unavailable = write_metadata(index, required, fingerprint)
    manifest = render_freeze_manifest(
        name=name,
        fingerprint=fingerprint,
        metadata_unavailable=metadata_unavailable,
        snapshot_status=snapshot_status,
        files=files,
        timestamp=timestamp,
        script_sha256=script_hash,
    )
    manifest_sha256 = hashlib.sha256(manifest).hexdigest()
    _write_rows(
        conn,
        name,
        fingerprint,
        params,
        members,
        stored=stored,
        snapshot_status=snapshot_status,
        freeze_manifest_sha256=manifest_sha256,
    )
    write_freeze_manifest(freeze_manifest_path, manifest)

    git_tag: str | None = None
    if tag is not None:
        try:
            tag_value = tag(name)
        except Exception:  # a git failure is tolerated: the manifest SHA is the evidence
            tag_value = None
        if tag_value is not None:
            conn.execute(
                "UPDATE public.corpus_versions SET git_tag = %s WHERE name = %s",
                (tag_value, name),
            )
            conn.commit()
            git_tag = tag_value

    return FreezeResult(
        name=name,
        fingerprint=fingerprint,
        members=len(members),
        collections=required,
        metadata_unavailable=metadata_unavailable,
        snapshot_status=snapshot_status,
        git_tag=git_tag,
    )
