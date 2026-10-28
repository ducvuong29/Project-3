"""Freeze the live corpus as an immutable, fingerprinted version (Story 2.9a).

A freeze binds the current ``ready`` Document set to a name: a SHA-256 fingerprint over the
members plus the chunking-config hash, copied into every required collection's metadata,
one ``corpus_versions`` row per ``(layout, tokenizer)``, one ``corpus_version_docs`` row
per member, and a minimal ``freeze_manifest.json``. Snapshot, restore and the git tag are
Story 2.9b.

Every business check runs before every write, in this order: name -> duplicate -> quiet
window -> members -> live parameters -> required collections -> fingerprint -> collection
metadata -> version/member rows (one transaction) -> manifest. The rows are committed
before the manifest is written: a committed freeze without a manifest is recoverable, a
manifest naming a freeze that never committed is not.

Errors carry a stable ``code`` and the CLI exit code, like :class:`rag.index_sync.SyncError`.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, fields
from datetime import date, datetime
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
    SearchIndex,
    SearchIndexUnavailable,
    collection_name,
)
from rag.text import nfc, norm_law_id

EXIT_PRECONDITION, EXIT_QUIET_WINDOW, EXIT_LAYOUT_UNAVAILABLE, EXIT_UNAVAILABLE = (1, 2, 3, 4)

RESERVED_NAMES = (LIVE_VERSION, *NON_PROD_VERSIONS)

_VERSION_INSERT = (
    "INSERT INTO public.corpus_versions "
    "(name, layout, tokenizer, fingerprint, k1, b, avgdl, frozen_at) "
    "VALUES (%s, %s, %s, %s, %s, %s, %s, now())"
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
    if isinstance(exc, (SearchIndexUnavailable, psycopg.Error, OSError)):
        return EXIT_UNAVAILABLE, "unavailable", _describe(exc)
    if isinstance(exc, ValueError):
        return EXIT_PRECONDITION, "invalid_input", " ".join(str(exc).split())
    return EXIT_UNAVAILABLE, "unavailable", _describe(exc)


def validate_name(name: str) -> str:
    """Reject a reserved slot or a name outside ``rag.ports.VERSION_RE``."""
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
    return name


def required_collections() -> tuple[str, ...]:
    """The four ``live__{layout}__{tokenizer}`` collections a freeze requires."""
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
    """``{(layout, tokenizer): (k1, b, avgdl)}`` from the four ``name='live'`` rows."""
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


def _write_rows(
    conn: psycopg.Connection,
    name: str,
    fingerprint: str,
    params: Mapping[tuple[str, str], tuple[float, float, float]],
    members: Sequence[Mapping[str, Any]],
) -> None:
    """Four version rows and one member row per Document, in one transaction."""
    versions = [
        (name, layout, tokenizer, fingerprint, *params[(layout, tokenizer)])
        for layout, tokenizer in SEED_LAYOUTS
    ]
    member_rows = [(name, UUID(str(member["doc_id"]))) for member in members]
    try:
        with conn.cursor() as cursor:
            cursor.executemany(_VERSION_INSERT, versions)
            cursor.executemany(_MEMBER_INSERT, member_rows)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


def write_freeze_manifest(
    path: str | Path, *, name: str, fingerprint: str, metadata_unavailable: bool
) -> None:
    payload = {
        "name": name,
        "fingerprint": fingerprint,
        "metadata_unavailable": metadata_unavailable,
    }
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n"
    target = Path(path)
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    os.replace(temporary, target)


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

    def to_json(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "fingerprint": self.fingerprint,
            "members": self.members,
            "collections": list(self.collections),
            "metadata_unavailable": self.metadata_unavailable,
        }


def freeze(
    conn: psycopg.Connection,
    index: SearchIndex,
    *,
    name: str,
    manifest_path: str | Path,
    chunk_config: ChunkConfig | Mapping[str, Any],
    freeze_manifest_path: str | Path,
    collections: Sequence[str] | None = None,
) -> FreezeResult:
    """Run every check, then write metadata, rows and the manifest.

    ``collections`` defaults to :func:`required_collections`; the CLI passes the same names
    after ``Settings.validate_collection`` (which rejects a non-prod ``APP_ENV``).
    """
    name = validate_name(name)
    required = tuple(required_collections() if collections is None else collections)
    if len(required) != len(SEED_LAYOUTS):
        raise FreezeError(
            "invalid_input",
            f"expected {len(SEED_LAYOUTS)} required collections, got {len(required)}",
        )

    _check_duplicate(conn, name)
    _check_quiet_window(conn)
    manifest_ids = set(load_manifest_law_ids(manifest_path))
    members = _read_members(conn, manifest_ids)
    params = live_params(conn)
    check_collections(index, required)

    fingerprint = compute_fingerprint(members, chunk_config)
    metadata_unavailable = write_metadata(index, required, fingerprint)
    _write_rows(conn, name, fingerprint, params, members)

    result = FreezeResult(
        name=name,
        fingerprint=fingerprint,
        members=len(members),
        collections=required,
        metadata_unavailable=metadata_unavailable,
    )
    write_freeze_manifest(
        freeze_manifest_path,
        name=result.name,
        fingerprint=result.fingerprint,
        metadata_unavailable=result.metadata_unavailable,
    )
    return result
