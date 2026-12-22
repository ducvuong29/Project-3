"""Ports of the RAG core: ``SearchIndex`` and ``Embedder``, plus the collection-name grammar.

Pure module (stdlib only, no yaml/pymupdf/qdrant imports) so ``config.settings`` can use the
name guard. Ports are not wire contracts, so they do not live in ``rag.contracts``.

Collection names are ``{version}__{layout}__{tokenizer}``. The version slot is ``live``,
``dev``, ``test`` or a frozen version name (Story 2.9a regex, never containing ``__``).
Outside ``APP_ENV=prod`` only the versions ``dev`` and ``test`` are allowed; frozen-version
collections are built with ``APP_ENV=prod`` (one shared cluster).
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import NamedTuple, Protocol
from uuid import UUID

LAYOUTS = ("fixed", "article", "article_bc")
TOKENIZERS = ("word", "syllable")
LIFECYCLES = ("staging", "ready", "retired")  # AD-5; retired = replaced, awaiting delete (AD-13)
PRODUCTION_COLLECTION = "live__article_bc__word"

DENSE_VECTOR = "dense"
SPARSE_VECTOR = "sparse_bm25"

LIVE_VERSION = "live"
NON_PROD_VERSIONS = ("dev", "test")
# Story 2.9a reuses this regex for frozen version names.
VERSION_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,63}$")
_SEPARATOR = "__"


class CollectionName(NamedTuple):
    version: str
    layout: str
    tokenizer: str

    def __str__(self) -> str:
        return _SEPARATOR.join(self)


def parse_collection_name(name: str, app_env: str) -> CollectionName:
    """Validate ``name`` for ``app_env`` and split it; every problem is a ``ValueError``."""
    parts = name.split(_SEPARATOR)
    if len(parts) != 3:
        raise ValueError(
            f"collection {name!r} must have three segments {{version}}{_SEPARATOR}{{layout}}{_SEPARATOR}{{tokenizer}}"
        )
    version, layout, tokenizer = parts
    if VERSION_RE.fullmatch(version) is None or version.endswith("_"):
        raise ValueError(f"collection {name!r} has an invalid version {version!r}")
    if layout not in LAYOUTS:
        raise ValueError(f"collection {name!r} has unknown layout {layout!r}; expected one of {', '.join(LAYOUTS)}")
    if tokenizer not in TOKENIZERS:
        raise ValueError(
            f"collection {name!r} has unknown tokenizer {tokenizer!r}; expected one of {', '.join(TOKENIZERS)}"
        )
    if app_env != "prod" and version not in NON_PROD_VERSIONS:
        reserved = f" uses the reserved {LIVE_VERSION + _SEPARATOR!r} prefix but" if version == LIVE_VERSION else ""
        raise ValueError(
            f"collection {name!r}{reserved} APP_ENV is {app_env!r}; only versions "
            f"{', '.join(NON_PROD_VERSIONS)} are allowed outside prod"
        )
    return CollectionName(version, layout, tokenizer)


def collection_name(version: str, layout: str, tokenizer: str) -> str:
    """Build a collection name; the result always parses under ``prod`` rules."""
    name = _SEPARATOR.join((version, layout, tokenizer))
    if parse_collection_name(name, "prod") != (version, layout, tokenizer):
        raise ValueError(f"version {version!r} is not a valid collection version")
    return name


# --------------------------------------------------------------------------- #
# Errors
# --------------------------------------------------------------------------- #
class CollectionNotFound(Exception):
    """The requested search collection does not exist."""


class SearchIndexUnavailable(Exception):
    """The index could not be reached (timeout, connect error, 5xx)."""

    code = "search_index_unavailable"


class ObjectStoreUnavailable(Exception):
    """The object store could not be reached (timeout, connect error, API error)."""

    code = "object_store_unavailable"


class EmbedderUnavailable(Exception):
    """The embedder could not be reached (timeout, rate limit, server/API error)."""

    code = "embedder_unavailable"


class StorageQuotaUnavailable(Exception):
    """The platform storage-usage probe could not answer (callers fail open)."""

    code = "storage_quota_unavailable"


class CollectionConfigMismatch(Exception):
    """An existing collection's vector configuration differs from the expected one."""

    code = "collection_config_mismatch"


# --------------------------------------------------------------------------- #
# Data
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class SparseVector:
    indices: tuple[int, ...]
    values: tuple[float, ...]

    def __post_init__(self) -> None:
        if len(self.indices) != len(self.values):
            raise ValueError("sparse vector indices and values differ in length")


@dataclass(frozen=True)
class PointPayload:
    """The only payload a point carries: filter fields and ids, never text or status."""

    doc_id: UUID
    law_id: str
    article_ids: tuple[str, ...]
    domain: str
    lifecycle: str
    effective_date: date
    expiry_date: date | None

    def __post_init__(self) -> None:
        if self.lifecycle not in LIFECYCLES:
            raise ValueError(f"unknown lifecycle {self.lifecycle!r}; expected one of {', '.join(LIFECYCLES)}")

    def to_dict(self) -> dict:
        return {
            "doc_id": str(self.doc_id),
            "law_id": self.law_id,
            "article_ids": list(self.article_ids),
            "domain": self.domain,
            "lifecycle": self.lifecycle,
            "effective_date": self.effective_date.isoformat(),
            "expiry_date": self.expiry_date.isoformat() if self.expiry_date else None,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "PointPayload":
        expiry = data.get("expiry_date")
        return cls(
            doc_id=UUID(data["doc_id"]),
            law_id=data["law_id"],
            article_ids=tuple(data["article_ids"]),
            domain=data["domain"],
            lifecycle=data["lifecycle"],
            effective_date=date.fromisoformat(data["effective_date"]),
            expiry_date=date.fromisoformat(expiry) if expiry else None,
        )


@dataclass(frozen=True)
class IndexPoint:
    chunk_id: UUID
    dense: tuple[float, ...]
    sparse: SparseVector | None
    payload: PointPayload


@dataclass(frozen=True)
class SearchFilter:
    """Optional narrowing. A lifecycle condition is always applied: ``ready`` by default,
    or with ``staging_doc_id=X`` the verify-only form ``ready OR (staging AND doc_id=X)``."""

    window_date: date | None = None
    staging_doc_id: UUID | None = None
    domain: str | None = None
    doc_id: UUID | None = None


@dataclass(frozen=True)
class SearchQuery:
    collection: str
    dense_vec: Sequence[float] | None = None
    sparse_vec: SparseVector | None = None
    sparse_name: str = SPARSE_VECTOR
    fusion: str = "rrf"            # "rrf" | "none" (single leg only)
    rrf_k: int = 60
    filter: SearchFilter = field(default_factory=SearchFilter)
    limit_per_leg: int = 50
    limit: int = 10

    def __post_init__(self) -> None:
        if self.fusion not in ("rrf", "none"):
            raise ValueError(f"unknown fusion {self.fusion!r}")
        if self.dense_vec is None and self.sparse_vec is None:
            raise ValueError("a search needs a dense and/or a sparse vector")
        if self.dense_vec is not None and self.sparse_vec is not None and self.fusion != "rrf":
            raise ValueError("a hybrid search (dense + sparse) needs fusion='rrf'")
        if self.rrf_k <= 0 or self.limit <= 0 or self.limit_per_leg <= 0:
            raise ValueError("rrf_k, limit and limit_per_leg must be positive")


@dataclass(frozen=True)
class Hit:
    """One search result. ``payload`` is ``None`` for a hit rebuilt from the stage cache,
    which stores only ``(chunk_id, score)``; nothing in the ask path reads it."""

    chunk_id: UUID
    score: float
    payload: PointPayload | None


@dataclass(frozen=True)
class CollectionSpec:
    name: str
    dimension: int


@dataclass(frozen=True)
class SnapshotRef:
    name: str
    size: int
    checksum: str | None


@dataclass(frozen=True)
class StoredObject:
    """``name`` is the full path inside the bucket (``documents/<doc_id>.pdf``)."""

    name: str
    created_at: datetime  # timezone-aware


# --------------------------------------------------------------------------- #
# Ports
# --------------------------------------------------------------------------- #
class SearchIndex(Protocol):
    def ensure_collection(self, spec: CollectionSpec) -> bool:
        """Create the collection if missing (True) or verify its config (False).

        Raises :class:`CollectionConfigMismatch`; never drops or recreates."""

    def list_collections(self) -> list[str]:
        """Every collection name on the cluster, sorted."""

    def drop_collection(self, name: str) -> None:
        """Delete ``name``; a collection that is already absent is a no-op."""

    def search(self, query: SearchQuery) -> list[Hit]:
        """Search one collection; raises CollectionNotFound when it is absent."""

    def search_leg(self, query: SearchQuery) -> list[Hit]:
        """One retrieval leg alone (dense or sparse, never both), unfused.

        Eval-only observation data (Story 4.3): the product path never calls it. Raises
        ``ValueError`` unless exactly one vector is set; CollectionNotFound as ``search``."""

    def upsert(self, collection: str, points: Sequence[IndexPoint]) -> None:
        """Idempotent by chunk id."""

    def set_lifecycle(
        self, collection: str, lifecycle: str, *, doc_id: UUID | None = None, ids: Sequence[UUID] | None = None
    ) -> None: ...

    def delete(
        self, collection: str, *, ids: Sequence[UUID] | None = None, doc_id: UUID | None = None
    ) -> None: ...

    def count(self, collection: str, filter: SearchFilter | None = None) -> int:
        """All points when ``filter`` is None, else the points a search with it could see."""

    def payloads(self, collection: str, doc_id: UUID | None = None) -> dict[UUID, PointPayload]: ...

    def scan_payloads(self, collection: str, doc_id: UUID | None = None) -> dict[UUID, dict]:
        """Raw payload dicts (all points, or one document's); never parses, so a malformed
        payload cannot abort a sync check."""

    def create_snapshot(self, collection: str) -> SnapshotRef: ...

    def download_snapshot(self, collection: str, snapshot_name: str) -> bytes:
        """The snapshot's bytes; raises :class:`SearchIndexUnavailable` on a transport/HTTP error."""

    def restore_snapshot(self, collection: str, data: bytes) -> None:
        """Upload ``data`` as a snapshot for ``collection`` (creates or overwrites the target)."""

    def collection_exists(self, collection: str) -> bool:
        """True when the collection exists; never creates or changes it."""

    def collection_metadata(self, collection: str) -> dict: ...

    def set_collection_metadata(self, collection: str, metadata: dict) -> None: ...


class ObjectStore(Protocol):
    def list(self, prefix: str) -> list[StoredObject]:
        """Files directly under ``prefix`` (no folders, no duplicates), oldest first."""

    def put(self, path: str, data: bytes) -> None:
        """Create or replace the object's bytes (an upsert; raises :class:`ObjectStoreUnavailable`)."""

    def download(self, path: str) -> bytes:
        """The object's bytes; raises :class:`ObjectStoreUnavailable` when missing or on a store error."""

    def copy(self, source: str, destination: str) -> None:
        """Server-side copy inside the bucket (the destination must not exist);
        raises :class:`ObjectStoreUnavailable` when the source is missing or on a store error."""

    def remove(self, paths: Sequence[str]) -> None:
        """Delete by full path; raises :class:`ObjectStoreUnavailable` on a store error."""

    def signed_upload_url(self, path: str, *, expires_seconds: int) -> str:
        """A signed URL the browser may PUT the object to (Story 2.6a).

        ``expires_seconds`` is the API-side window: the storage platform's token TTL is
        server-configured and cannot be shortened per request, so the caller must also
        enforce the window. Raises :class:`ObjectStoreUnavailable` on a store error."""

    def signed_download_url(self, path: str, *, expires_seconds: int) -> str:
        """A signed GET URL for the object, valid for ``expires_seconds`` (Story 3.12a).

        Raises :class:`ObjectStoreUnavailable` on a store error."""


class StorageQuota(Protocol):
    def is_full(self) -> bool:
        """True when the platform reports the project's storage as full.

        Raises :class:`StorageQuotaUnavailable` when the probe cannot answer; callers
        fail open (an unavailable probe never blocks an upload)."""


class Embedder(Protocol):
    @property
    def dimension(self) -> int: ...

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...
