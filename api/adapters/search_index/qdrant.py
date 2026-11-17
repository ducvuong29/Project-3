"""Qdrant adapter for the ``SearchIndex`` port. The only module family that imports ``qdrant_client``.

REST only. Point id is ``str(chunk_id)``; the payload is exactly the seven filter/id keys of
:class:`rag.ports.PointPayload` (no text, no status, no ``article_title``).
"""
from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from io import BytesIO
from typing import Any
from uuid import UUID

import httpx
from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from rag.ports import (
    DENSE_VECTOR,
    LIFECYCLES,
    SPARSE_VECTOR,
    CollectionConfigMismatch,
    CollectionNotFound,
    CollectionSpec,
    Hit,
    IndexPoint,
    PointPayload,
    SearchFilter,
    SearchIndexUnavailable,
    SearchQuery,
    SnapshotRef,
)

REQUEST_TIMEOUT_S = 30
UPSERT_BATCH = 256
SCROLL_BATCH = 256
DELETE_BATCH = 500

KEYWORD_INDEXES = ("domain", "doc_id", "lifecycle")
DATETIME_INDEXES = ("effective_date", "expiry_date")


def connect(url: str, api_key: str | None = None) -> QdrantClient:
    """REST client with a request timeout (no gRPC, no start-up compatibility probe)."""
    return QdrantClient(
        url=url, api_key=api_key or None, timeout=REQUEST_TIMEOUT_S, prefer_grpc=False, check_compatibility=False
    )


@contextmanager
def _mapped_errors() -> Iterator[None]:
    """Timeouts, connect errors and 5xx become ``SearchIndexUnavailable``; 4xx propagate."""
    try:
        yield
    except ResponseHandlingException as exc:
        raise SearchIndexUnavailable(str(exc)) from exc
    except UnexpectedResponse as exc:
        if exc.status_code >= 500:
            raise SearchIndexUnavailable(f"Qdrant answered {exc.status_code}") from exc
        raise


def _match(field: str, value: str) -> models.FieldCondition:
    return models.FieldCondition(key=field, match=models.MatchValue(value=value))


def _lifecycle_condition(staging_doc_id: UUID | None) -> models.Condition:
    ready = _match("lifecycle", "ready")
    if staging_doc_id is None:
        return ready
    # Verify-only (AD-5 exception): ready OR (staging AND doc_id = X).
    staging = models.Filter(must=[_match("lifecycle", "staging"), _match("doc_id", str(staging_doc_id))])
    return models.Filter(should=[ready, staging])


def build_filter(flt: SearchFilter) -> models.Filter:
    """Every search carries a lifecycle condition; ``domain``/``doc_id`` only narrow further."""
    must: list[models.Condition] = [_lifecycle_condition(flt.staging_doc_id)]
    if flt.window_date is not None:
        must.extend([
            models.FieldCondition(key="effective_date", range=models.DatetimeRange(lte=flt.window_date)),
            models.Filter(should=[
                models.IsNullCondition(is_null=models.PayloadField(key="expiry_date")),
                models.FieldCondition(key="expiry_date", range=models.DatetimeRange(gte=flt.window_date)),
            ]),
        ])
    if flt.domain is not None:
        must.append(_match("domain", flt.domain))
    if flt.doc_id is not None:
        must.append(_match("doc_id", str(flt.doc_id)))
    return models.Filter(must=must)


def _doc_filter(doc_id: UUID) -> models.Filter:
    return models.Filter(must=[_match("doc_id", str(doc_id))])


def _no_modifier(params: models.SparseVectorParams) -> bool:
    return params.modifier in (None, models.Modifier.NONE)


def _sparse(vector: Any) -> models.SparseVector:
    return models.SparseVector(indices=list(vector.indices), values=list(vector.values))


class QdrantIndex:
    def __init__(self, client: QdrantClient, *, url: str | None = None, api_key: str | None = None) -> None:
        self._client = client
        self._url = url.rstrip("/") if url else None
        self._api_key = api_key or None
        self._sparse_checked: set[str] = set()

    # -- collection ------------------------------------------------------- #
    def ensure_collection(self, spec: CollectionSpec) -> bool:
        with _mapped_errors():
            if self._client.collection_exists(spec.name):
                self._check_config(spec)
                self._ensure_payload_indexes(spec.name)
                return False
            try:
                self._client.create_collection(
                    spec.name,
                    vectors_config={
                        DENSE_VECTOR: models.VectorParams(size=spec.dimension, distance=models.Distance.COSINE)
                    },
                    sparse_vectors_config={SPARSE_VECTOR: models.SparseVectorParams()},
                )
            except UnexpectedResponse as exc:
                if exc.status_code != 409:
                    raise
                # Lost a creation race: the winner's config must still match.
                self._check_config(spec)
                self._ensure_payload_indexes(spec.name)
                return False
            self._ensure_payload_indexes(spec.name)
            return True

    def list_collections(self) -> list[str]:
        with _mapped_errors():
            return sorted(collection.name for collection in self._client.get_collections().collections)

    def drop_collection(self, name: str) -> None:
        self._sparse_checked.discard(name)
        with _mapped_errors():
            if not self._client.collection_exists(name):
                return
            try:
                self._client.delete_collection(name)
            except UnexpectedResponse as exc:
                if exc.status_code != 404:  # lost a race with another dropper
                    raise

    def _ensure_payload_indexes(self, name: str) -> None:
        """Create each of the five payload indexes missing from the collection (local mode
        reports an empty schema, so it re-requests them, which is harmless)."""
        present = set(self._client.get_collection(name).payload_schema or {})
        wanted = [(f, models.PayloadSchemaType.KEYWORD) for f in KEYWORD_INDEXES] + [
            (f, models.PayloadSchemaType.DATETIME) for f in DATETIME_INDEXES
        ]
        for field, schema in wanted:
            if field not in present:
                self._client.create_payload_index(name, field_name=field, field_schema=schema, wait=True)

    def _check_config(self, spec: CollectionSpec) -> None:
        params = self._client.get_collection(spec.name).config.params
        problems: list[str] = []
        dense = params.vectors
        if not isinstance(dense, dict) or set(dense) != {DENSE_VECTOR}:
            names = sorted(dense) if isinstance(dense, dict) else "<unnamed>"
            problems.append(f"dense vector names are {names}, expected ['{DENSE_VECTOR}']")
        else:
            current = dense[DENSE_VECTOR]
            if current.size != spec.dimension:
                problems.append(f"dense size is {current.size}, expected {spec.dimension}")
            if current.distance != models.Distance.COSINE:
                problems.append(f"dense distance is {current.distance}, expected Cosine")
        sparse = params.sparse_vectors
        if not sparse or set(sparse) != {SPARSE_VECTOR}:
            problems.append(f"sparse vector names are {sorted(sparse or [])}, expected ['{SPARSE_VECTOR}']")
        elif not _no_modifier(sparse[SPARSE_VECTOR]):
            problems.append(f"sparse modifier is {sparse[SPARSE_VECTOR].modifier}, expected none")
        if problems:
            raise CollectionConfigMismatch(f"collection {spec.name!r}: " + "; ".join(problems))

    def _check_sparse_modifier(self, collection: str) -> None:
        """Query-side IDF (AD-8): a collection that still applies Qdrant's IDF would score IDF²."""
        if collection in self._sparse_checked:
            return
        sparse = self._client.get_collection(collection).config.params.sparse_vectors or {}
        params = sparse.get(SPARSE_VECTOR)
        if params is not None and not _no_modifier(params):
            raise CollectionConfigMismatch(
                f"collection {collection!r}: sparse modifier is {params.modifier}, expected none; "
                "recreate it with scripts/rebuild_index.py --recreate"
            )
        self._sparse_checked.add(collection)

    # -- search ----------------------------------------------------------- #
    def search(self, query: SearchQuery) -> list[Hit]:
        try:
            return self._search(query)
        except UnexpectedResponse as exc:
            if exc.status_code == 404:
                raise CollectionNotFound(query.collection) from exc
            raise

    def search_leg(self, query: SearchQuery) -> list[Hit]:
        if (query.dense_vec is None) == (query.sparse_vec is None):
            raise ValueError("a single-leg search needs exactly one of dense_vec and sparse_vec")
        return self.search(query)

    def _search(self, query: SearchQuery) -> list[Hit]:
        flt = build_filter(query.filter)
        with _mapped_errors():
            if query.sparse_vec is not None:
                self._check_sparse_modifier(query.collection)
            if query.dense_vec is not None and query.sparse_vec is not None:
                response = self._client.query_points(
                    query.collection,
                    prefetch=[
                        models.Prefetch(
                            query=list(query.dense_vec), using=DENSE_VECTOR, filter=flt, limit=query.limit_per_leg
                        ),
                        models.Prefetch(
                            query=_sparse(query.sparse_vec),
                            using=query.sparse_name,
                            filter=flt,
                            limit=query.limit_per_leg,
                        ),
                    ],
                    query=models.RrfQuery(rrf=models.Rrf(k=query.rrf_k)),
                    query_filter=flt,
                    limit=query.limit,
                    with_payload=True,
                )
            else:
                if query.dense_vec is not None:
                    vector, using = list(query.dense_vec), DENSE_VECTOR
                else:
                    assert query.sparse_vec is not None
                    vector, using = _sparse(query.sparse_vec), query.sparse_name
                response = self._client.query_points(
                    query.collection,
                    query=vector,
                    using=using,
                    query_filter=flt,
                    limit=query.limit,
                    with_payload=True,
                )
        return [
            Hit(chunk_id=UUID(str(p.id)), score=p.score, payload=PointPayload.from_dict(p.payload or {}))
            for p in response.points
        ]

    # -- writes ----------------------------------------------------------- #
    def upsert(self, collection: str, points: Sequence[IndexPoint]) -> None:
        structs = []
        for point in points:
            vector: dict[str, Any] = {DENSE_VECTOR: list(point.dense)}
            if point.sparse is not None:
                vector[SPARSE_VECTOR] = _sparse(point.sparse)
            structs.append(
                models.PointStruct(id=str(point.chunk_id), vector=vector, payload=point.payload.to_dict())
            )
        with _mapped_errors():
            for start in range(0, len(structs), UPSERT_BATCH):
                self._client.upsert(collection, points=structs[start : start + UPSERT_BATCH], wait=True)

    def set_lifecycle(
        self, collection: str, lifecycle: str, *, doc_id: UUID | None = None, ids: Sequence[UUID] | None = None
    ) -> None:
        if lifecycle not in LIFECYCLES:
            raise ValueError(f"unknown lifecycle {lifecycle!r}; expected one of {', '.join(LIFECYCLES)}")
        selector = _selector(doc_id, ids)
        with _mapped_errors():
            self._client.set_payload(collection, payload={"lifecycle": lifecycle}, points=selector, wait=True)

    def delete(
        self, collection: str, *, ids: Sequence[UUID] | None = None, doc_id: UUID | None = None
    ) -> None:
        selector = _selector(doc_id, ids)
        with _mapped_errors():
            if ids is None:
                self._client.delete(collection, points_selector=selector, wait=True)
                return
            for start in range(0, len(ids), DELETE_BATCH):
                batch = models.PointIdsList(points=[str(i) for i in ids[start : start + DELETE_BATCH]])
                self._client.delete(collection, points_selector=batch, wait=True)

    # -- reads ------------------------------------------------------------ #
    def count(self, collection: str, filter: SearchFilter | None = None) -> int:
        with _mapped_errors():
            result = self._client.count(
                collection, count_filter=build_filter(filter) if filter is not None else None, exact=True
            )
        return result.count

    def payloads(self, collection: str, doc_id: UUID | None = None) -> dict[UUID, PointPayload]:
        out: dict[UUID, PointPayload] = {}
        offset = None
        with _mapped_errors():
            while True:
                records, offset = self._client.scroll(
                    collection,
                    scroll_filter=_doc_filter(doc_id) if doc_id is not None else None,
                    limit=SCROLL_BATCH,
                    offset=offset,
                    with_payload=True,
                    with_vectors=False,
                )
                for record in records:
                    out[UUID(str(record.id))] = PointPayload.from_dict(record.payload or {})
                if offset is None:
                    return out

    def scan_payloads(self, collection: str, doc_id: UUID | None = None) -> dict[UUID, dict]:
        out: dict[UUID, dict] = {}
        offset = None
        with _mapped_errors():
            while True:
                records, offset = self._client.scroll(
                    collection,
                    scroll_filter=_doc_filter(doc_id) if doc_id is not None else None,
                    limit=SCROLL_BATCH,
                    offset=offset,
                    with_payload=True,
                    with_vectors=False,
                )
                for record in records:
                    out[UUID(str(record.id))] = dict(record.payload or {})
                if offset is None:
                    return out

    # -- snapshots and metadata ------------------------------------------- #
    def create_snapshot(self, collection: str) -> SnapshotRef:
        with _mapped_errors():
            snapshot = self._client.create_snapshot(collection)
        if snapshot is None:
            raise SearchIndexUnavailable(f"Qdrant returned no snapshot for {collection!r}")
        return SnapshotRef(name=snapshot.name, size=snapshot.size, checksum=snapshot.checksum)

    def download_snapshot(self, collection: str, snapshot_name: str) -> bytes:
        """Raw HTTP download: the generated ``get_snapshot`` cannot parse binary bodies."""
        if self._url is None:
            raise SearchIndexUnavailable("snapshot download needs the Qdrant REST URL")
        url = f"{self._url}/collections/{collection}/snapshots/{snapshot_name}"
        headers = {"api-key": self._api_key} if self._api_key else None
        try:
            response = httpx.get(url, headers=headers, timeout=REQUEST_TIMEOUT_S)
        except httpx.HTTPError as exc:
            raise SearchIndexUnavailable(str(exc)) from exc
        if response.status_code != 200:
            raise SearchIndexUnavailable(f"Qdrant answered {response.status_code} for snapshot download")
        return response.content

    def restore_snapshot(self, collection: str, data: bytes) -> None:
        with _mapped_errors():
            self._client.http.snapshots_api.recover_from_uploaded_snapshot(
                collection_name=collection, wait=True, snapshot=BytesIO(data)
            )

    def collection_exists(self, collection: str) -> bool:
        with _mapped_errors():
            return bool(self._client.collection_exists(collection))

    def collection_metadata(self, collection: str) -> dict:
        with _mapped_errors():
            return dict(self._client.get_collection(collection).config.metadata or {})

    def set_collection_metadata(self, collection: str, metadata: dict) -> None:
        """Merges ``metadata`` into the collection's existing keys."""
        with _mapped_errors():
            self._client.update_collection(collection, metadata=metadata)


def _selector(doc_id: UUID | None, ids: Sequence[UUID] | None) -> Any:
    if (doc_id is None) == (ids is None):
        raise ValueError("give exactly one of doc_id or ids")
    if doc_id is not None:
        return models.FilterSelector(filter=_doc_filter(doc_id))
    return models.PointIdsList(points=[str(i) for i in ids or []])
