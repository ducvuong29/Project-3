"""SearchIndex port: QdrantIndex over Qdrant's in-process mode (every I/O-matrix row),
error mapping via a stub client, the CLI, and server-only checks when QDRANT_URL is set."""

from __future__ import annotations

import importlib.util
import json
import os
import time
import uuid
from datetime import date
from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock

import httpx
import pytest
from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from adapters.search_index.fake import FakeSearchIndex
from adapters.search_index.qdrant import QdrantIndex, connect
from rag import freeze
from rag.config import load_rungs
from rag.effective import EffectiveStatus, effective_status_at
from rag.ports import (
    CollectionConfigMismatch,
    CollectionSpec,
    IndexPoint,
    PointPayload,
    SearchFilter,
    SearchIndexUnavailable,
    SearchQuery,
    SparseVector,
)
from rag.retrieval_filter import build_filter as build_retrieval_filter

DIM = 4
SPEC = CollectionSpec(name="dev__article_bc__word", dimension=DIM)
PAYLOAD_KEYS = {"doc_id", "law_id", "article_ids", "domain", "lifecycle", "effective_date", "expiry_date"}
DOC_A, DOC_B, DOC_C = (uuid.uuid4() for _ in range(3))
ROOT = Path(__file__).resolve().parents[2]


def payload(doc_id: uuid.UUID, lifecycle: str = "ready", domain: str = "dan_su", expiry: date | None = None):
    return PointPayload(
        doc_id=doc_id, law_id="52/2014/QH13", article_ids=("5",), domain=domain, lifecycle=lifecycle,
        effective_date=date(2015, 1, 1), expiry_date=expiry,
    )


def point(doc_id, dense, sparse=None, **kw) -> IndexPoint:
    if sparse is not None and not isinstance(sparse, dict):
        sparse = {term: 1.0 for term in sparse}
    sv = SparseVector(tuple(sparse), tuple(sparse.values())) if sparse is not None else None
    return IndexPoint(uuid.uuid4(), tuple(dense), sv, payload(doc_id, **kw))


@pytest.fixture()
def index() -> FakeSearchIndex:
    idx = FakeSearchIndex()
    idx.ensure_collection(SPEC)
    return idx


def ids_of(hits) -> list[uuid.UUID]:
    return [h.chunk_id for h in hits]


def fused_order(index: QdrantIndex, name: str, dense, sparse, k: int = 60) -> tuple[list[uuid.UUID], list[float]]:
    """Expected RRF order from the single-leg rankings: sum 1/(k + rank0)."""
    scores: dict[uuid.UUID, float] = {}
    for query in (SearchQuery(name, dense_vec=dense, fusion="none"), SearchQuery(name, sparse_vec=sparse, fusion="none")):
        for rank0, hit in enumerate(index.search(query)):
            scores[hit.chunk_id] = scores.get(hit.chunk_id, 0.0) + 1.0 / (k + rank0)
    ordered = sorted(scores, key=lambda i: -scores[i])
    return ordered, [scores[i] for i in ordered]


def hybrid_fixture() -> list[IndexPoint]:
    # For the dense query [1,0,0,0] the dense ranks are p0..p4 (0-based 0..4); the sparse
    # ranks (query terms 1, 2) are p1, p2, p3, p0 (p4 does not match). Fused scores
    # 1/(60+r) summed are all distinct: p1 > p0 > p2 > p3 > p4.
    return [
        point(DOC_A, [1.0, 0.0, 0.0, 0.0], {1: 2.0}),
        point(DOC_A, [0.9, 0.4, 0.0, 0.0], {1: 5.0}),
        point(DOC_A, [0.5, 0.9, 0.0, 0.0], {1: 4.0}),
        point(DOC_A, [0.1, 0.9, 0.3, 0.0], {1: 3.0}),
        point(DOC_A, [0.0, 0.1, 0.9, 0.0], {9: 1.0}),
    ]


def sparse_query() -> SparseVector:
    return SparseVector((1, 2), (1.0, 1.0))


# --------------------------------------------------------------------------- #
# HYBRID / SINGLE_LEG
# --------------------------------------------------------------------------- #
def test_hybrid_order_equals_reciprocal_rank_sum(index: FakeSearchIndex) -> None:
    index.upsert(SPEC.name, hybrid_fixture())
    dense = [1.0, 0.0, 0.0, 0.0]
    expected, scores = fused_order(index, SPEC.name, dense, sparse_query())
    assert len(set(round(s, 12) for s in scores)) == len(scores), "fixture must give distinct fused scores"
    hits = index.search(SearchQuery(SPEC.name, dense_vec=dense, sparse_vec=sparse_query(), fusion="rrf", rrf_k=60))
    assert ids_of(hits) == expected


def test_hybrid_is_one_query_call_with_two_prefetch_legs_and_rrf() -> None:
    client = MagicMock(wraps=QdrantClient(":memory:"))
    idx = QdrantIndex(client)
    idx.ensure_collection(SPEC)
    idx.upsert(SPEC.name, hybrid_fixture())
    client.reset_mock()
    idx.search(SearchQuery(SPEC.name, dense_vec=[1, 0, 0, 0], sparse_vec=sparse_query(), rrf_k=17))
    assert client.query_points.call_count == 1
    kwargs = client.query_points.call_args.kwargs
    assert [p.using for p in kwargs["prefetch"]] == ["dense", "sparse_bm25"]
    assert kwargs["query"] == models.RrfQuery(rrf=models.Rrf(k=17))
    assert all(p.filter is not None for p in kwargs["prefetch"])


@pytest.mark.parametrize("leg", ["dense", "sparse"])
def test_single_leg_is_a_plain_query_without_prefetch(leg: str) -> None:
    client = MagicMock(wraps=QdrantClient(":memory:"))
    idx = QdrantIndex(client)
    idx.ensure_collection(SPEC)
    pts = hybrid_fixture()
    idx.upsert(SPEC.name, pts)
    client.reset_mock()
    query = (
        SearchQuery(SPEC.name, dense_vec=[1, 0, 0, 0], fusion="none")
        if leg == "dense"
        else SearchQuery(SPEC.name, sparse_vec=sparse_query(), fusion="none")
    )
    hits = idx.search(query)
    assert client.query_points.call_count == 1
    assert client.query_points.call_args.kwargs.get("prefetch") is None
    assert hits and hits[0].chunk_id in {p.chunk_id for p in pts}


def test_query_validation() -> None:
    with pytest.raises(ValueError):
        SearchQuery(SPEC.name)
    with pytest.raises(ValueError):
        SearchQuery(SPEC.name, dense_vec=[1.0], sparse_vec=sparse_query(), fusion="none")
    with pytest.raises(ValueError):
        SearchQuery(SPEC.name, dense_vec=[1.0], fusion="weighted")


# --------------------------------------------------------------------------- #
# VERIFY_FILTER / LIFECYCLE / filters
# --------------------------------------------------------------------------- #
def test_default_search_sees_only_ready_and_verify_form_adds_one_staging_doc(index: FakeSearchIndex) -> None:
    a = point(DOC_A, [1, 0, 0, 0], [1])
    b = point(DOC_B, [0.9, 0.1, 0, 0], [1], lifecycle="staging")
    c = point(DOC_C, [0.8, 0.2, 0, 0], [1], lifecycle="staging")
    index.upsert(SPEC.name, [a, b, c])
    q = dict(dense_vec=[1, 0, 0, 0], sparse_vec=SparseVector((1,), (1.0,)))
    assert set(ids_of(index.search(SearchQuery(SPEC.name, **q)))) == {a.chunk_id}
    verify = index.search(SearchQuery(SPEC.name, filter=SearchFilter(staging_doc_id=DOC_B), **q))
    assert set(ids_of(verify)) == {a.chunk_id, b.chunk_id}


def test_domain_and_doc_filters_narrow_but_keep_the_lifecycle_condition(index: FakeSearchIndex) -> None:
    a = point(DOC_A, [1, 0, 0, 0], domain="dan_su")
    b = point(DOC_B, [0.9, 0.1, 0, 0], domain="hinh_su")
    s = point(DOC_B, [0.8, 0.2, 0, 0], domain="hinh_su", lifecycle="staging")
    index.upsert(SPEC.name, [a, b, s])

    def run(flt):
        return set(ids_of(index.search(SearchQuery(SPEC.name, dense_vec=[1, 0, 0, 0], fusion="none", filter=flt))))

    assert run(SearchFilter(domain="hinh_su")) == {b.chunk_id}
    assert run(SearchFilter(doc_id=DOC_A)) == {a.chunk_id}
    assert run(SearchFilter(doc_id=DOC_B, staging_doc_id=DOC_B)) == {b.chunk_id, s.chunk_id}


def test_set_lifecycle_makes_staging_points_searchable_without_touching_vectors(index: FakeSearchIndex) -> None:
    b = point(DOC_B, [0.3, 0.7, 0, 0], [4], lifecycle="staging")
    index.upsert(SPEC.name, [b])
    q = SearchQuery(SPEC.name, dense_vec=[0.3, 0.7, 0, 0], fusion="none")
    assert index.search(q) == []

    def vectors():
        record = index._client.retrieve(SPEC.name, [str(b.chunk_id)], with_vectors=True)[0]
        return record.vector

    before = vectors()
    index.set_lifecycle(SPEC.name, "ready", doc_id=DOC_B)
    assert ids_of(index.search(q)) == [b.chunk_id]
    assert vectors() == before
    index.set_lifecycle(SPEC.name, "staging", ids=[b.chunk_id])
    assert index.search(q) == []
    index.set_lifecycle(SPEC.name, "retired", doc_id=DOC_B)
    assert index.search(q) == []
    assert index.search(SearchQuery(SPEC.name, dense_vec=[0.3, 0.7, 0, 0], fusion="none",
                                    filter=SearchFilter(staging_doc_id=DOC_B))) == []


def test_set_lifecycle_and_delete_need_exactly_one_selector_and_a_known_value(index: FakeSearchIndex) -> None:
    with pytest.raises(ValueError):
        index.set_lifecycle(SPEC.name, "ready")
    with pytest.raises(ValueError):
        index.set_lifecycle(SPEC.name, "ready", doc_id=DOC_A, ids=[uuid.uuid4()])
    with pytest.raises(ValueError):
        index.set_lifecycle(SPEC.name, "failed", doc_id=DOC_A)
    with pytest.raises(ValueError):
        index.delete(SPEC.name)


def test_delete_by_ids_and_by_doc_and_payload_readback(index: FakeSearchIndex) -> None:
    a1, a2 = point(DOC_A, [1, 0, 0, 0]), point(DOC_A, [0, 1, 0, 0], expiry=date(2030, 12, 31))
    b1 = point(DOC_B, [0, 0, 1, 0], lifecycle="staging")
    index.upsert(SPEC.name, [a1, a2, b1])
    assert index.count(SPEC.name) == 3
    assert index.count(SPEC.name, SearchFilter()) == 2  # a search with this filter sees ready only
    everything = index.payloads(SPEC.name)
    assert everything == {a1.chunk_id: a1.payload, a2.chunk_id: a2.payload, b1.chunk_id: b1.payload}
    assert index.payloads(SPEC.name, doc_id=DOC_B) == {b1.chunk_id: b1.payload}
    index.delete(SPEC.name, ids=[a1.chunk_id])
    assert set(index.payloads(SPEC.name)) == {a2.chunk_id, b1.chunk_id}
    index.delete(SPEC.name, doc_id=DOC_B)
    assert set(index.payloads(SPEC.name)) == {a2.chunk_id}


def test_scan_payloads_returns_raw_dicts_even_when_a_payload_is_malformed(index: FakeSearchIndex) -> None:
    good = point(DOC_A, [1, 0, 0, 0])
    index.upsert(SPEC.name, [good])
    bad_id = uuid.uuid4()
    index._client.upsert(SPEC.name, points=[models.PointStruct(
        id=str(bad_id), vector={"dense": [0, 1, 0, 0]}, payload={"doc_id": str(DOC_B), "lifecycle": "ready"})])
    with pytest.raises(KeyError):
        index.payloads(SPEC.name)
    raw = index.scan_payloads(SPEC.name)
    assert raw[good.chunk_id] == good.payload.to_dict()
    assert raw[bad_id] == {"doc_id": str(DOC_B), "lifecycle": "ready"}
    assert set(index.scan_payloads(SPEC.name, doc_id=DOC_B)) == {bad_id}


def test_delete_by_ids_is_batched_by_500() -> None:
    client = MagicMock(wraps=QdrantClient(":memory:"))
    idx = QdrantIndex(client)
    idx.ensure_collection(SPEC)
    client.reset_mock()
    idx.delete(SPEC.name, ids=[uuid.uuid4() for _ in range(1201)])
    sizes = [len(c.kwargs["points_selector"].points) for c in client.delete.call_args_list]
    assert sizes == [500, 500, 201]
    client.reset_mock()
    idx.delete(SPEC.name, ids=[])
    client.delete.assert_not_called()


# --------------------------------------------------------------------------- #
# Payload shape, RETRY
# --------------------------------------------------------------------------- #
def test_point_id_is_the_chunk_id_and_payload_is_exactly_the_seven_keys(index: FakeSearchIndex) -> None:
    p = point(DOC_A, [1, 0, 0, 0], [1], expiry=None)
    index.upsert(SPEC.name, [p])
    record = index._client.retrieve(SPEC.name, [str(p.chunk_id)])[0]
    assert str(record.id) == str(p.chunk_id)
    assert set(record.payload) == PAYLOAD_KEYS
    assert record.payload["expiry_date"] is None
    assert record.payload["effective_date"] == "2015-01-01"
    assert record.payload["doc_id"] == str(DOC_A)
    assert "effective_status" not in record.payload
    assert not {"article_title", "text", "status"} & set(record.payload)


def test_payload_dict_has_iso_dates_and_roundtrips() -> None:
    pl = payload(DOC_A, expiry=date(2020, 2, 29))
    assert set(pl.to_dict()) == PAYLOAD_KEYS
    assert pl.to_dict()["expiry_date"] == "2020-02-29"
    assert PointPayload.from_dict(pl.to_dict()) == pl
    with pytest.raises(ValueError):
        payload(DOC_A, lifecycle="failed")


def test_reupserting_the_same_points_never_duplicates(index: FakeSearchIndex) -> None:
    pts = hybrid_fixture()
    index.upsert(SPEC.name, pts)
    index.upsert(SPEC.name, pts)
    assert index.count(SPEC.name) == len(pts)


# --------------------------------------------------------------------------- #
# MISMATCH / ensure_collection
# --------------------------------------------------------------------------- #
def test_ensure_collection_creates_once_then_is_a_noop(index: FakeSearchIndex) -> None:
    assert index.ensure_collection(SPEC) is False
    fresh = FakeSearchIndex()
    assert fresh.ensure_collection(SPEC) is True
    assert fresh.ensure_collection(SPEC) is False


def test_ensure_collection_requests_the_five_payload_indexes() -> None:
    client = MagicMock(wraps=QdrantClient(":memory:"))
    QdrantIndex(client).ensure_collection(SPEC)
    requested = {
        c.kwargs["field_name"]: c.kwargs["field_schema"] for c in client.create_payload_index.call_args_list
    }
    assert requested == {
        "domain": models.PayloadSchemaType.KEYWORD,
        "doc_id": models.PayloadSchemaType.KEYWORD,
        "lifecycle": models.PayloadSchemaType.KEYWORD,
        "effective_date": models.PayloadSchemaType.DATETIME,
        "expiry_date": models.PayloadSchemaType.DATETIME,
    }
    # A second call must not recreate an existing collection.
    client.reset_mock()
    QdrantIndex(client).ensure_collection(SPEC)
    client.create_collection.assert_not_called()


def test_existing_matching_collection_without_indexes_gets_them_requested() -> None:
    raw = QdrantClient(":memory:")
    _collection(raw, SPEC.name)
    client = MagicMock(wraps=raw)
    assert QdrantIndex(client).ensure_collection(SPEC) is False
    assert {c.kwargs["field_name"] for c in client.create_payload_index.call_args_list} == {
        "domain", "doc_id", "lifecycle", "effective_date", "expiry_date"}


def _with_schema(raw, name, schema):
    """get_collection result with a faked payload_schema (the vector config stays real)."""
    return raw.get_collection(name).model_copy(update={"payload_schema": schema})


def test_only_missing_payload_indexes_are_requested() -> None:
    raw = QdrantClient(":memory:")
    _collection(raw, SPEC.name)
    client = MagicMock(wraps=raw)
    present = {"domain": object(), "doc_id": object(), "lifecycle": object()}
    client.get_collection.side_effect = lambda name: _with_schema(raw, name, present)
    QdrantIndex(client).ensure_collection(SPEC)
    assert {c.kwargs["field_name"] for c in client.create_payload_index.call_args_list} == {
        "effective_date", "expiry_date"}


def test_search_limits_are_forwarded_and_enforced() -> None:
    client = MagicMock(wraps=QdrantClient(":memory:"))
    idx = QdrantIndex(client)
    idx.ensure_collection(SPEC)
    idx.upsert(SPEC.name, hybrid_fixture())
    client.reset_mock()
    hits = idx.search(SearchQuery(SPEC.name, dense_vec=[1, 0, 0, 0], sparse_vec=sparse_query(), limit=2, limit_per_leg=3))
    assert len(hits) == 2
    kwargs = client.query_points.call_args.kwargs
    assert kwargs["limit"] == 2
    assert [p.limit for p in kwargs["prefetch"]] == [3, 3]
    assert len(idx.search(SearchQuery(SPEC.name, dense_vec=[1, 0, 0, 0], fusion="none", limit=4))) == 4


def test_upsert_and_payloads_cross_batch_boundaries(monkeypatch, index: FakeSearchIndex) -> None:
    from adapters.search_index import qdrant as mod

    monkeypatch.setattr(mod, "UPSERT_BATCH", 2)
    monkeypatch.setattr(mod, "SCROLL_BATCH", 2)
    pts = [point(DOC_A, [1, 0, 0, 0]) for _ in range(5)]
    index.upsert(SPEC.name, pts)
    assert index.count(SPEC.name) == 5
    assert set(index.payloads(SPEC.name)) == {p.chunk_id for p in pts}


class _RaceClient:
    """collection_exists says no and create_collection raises ``error``; the rest is ``raw``."""

    def __init__(self, raw: QdrantClient, error: Exception) -> None:
        self.raw, self.error = raw, error

    def collection_exists(self, name):
        return False

    def create_collection(self, *args, **kwargs):
        raise self.error

    def __getattr__(self, name):
        return getattr(self.raw, name)


def test_creation_race_409_with_matching_config_returns_false() -> None:
    raw = QdrantClient(":memory:")
    _collection(raw, SPEC.name)
    assert QdrantIndex(_RaceClient(raw, _unexpected(409))).ensure_collection(SPEC) is False  # type: ignore[arg-type]


def test_creation_race_409_with_mismatching_config_raises() -> None:
    raw = QdrantClient(":memory:")
    _collection(raw, SPEC.name, **MISMATCHES["dimension"])
    with pytest.raises(CollectionConfigMismatch):
        QdrantIndex(_RaceClient(raw, _unexpected(409))).ensure_collection(SPEC)  # type: ignore[arg-type]


def test_creation_400_propagates() -> None:
    error = _unexpected(400)
    with pytest.raises(UnexpectedResponse) as info:
        QdrantIndex(_RaceClient(QdrantClient(":memory:"), error)).ensure_collection(SPEC)  # type: ignore[arg-type]
    assert info.value is error


def _collection(client: QdrantClient, name: str, *, dense=None, sparse=None) -> None:
    dense = dense if dense is not None else {"dense": models.VectorParams(size=DIM, distance=models.Distance.COSINE)}
    sparse = sparse if sparse is not None else {"sparse_bm25": models.SparseVectorParams()}
    client.create_collection(name, vectors_config=dense, sparse_vectors_config=sparse)


MISMATCHES = {
    "dimension": dict(dense={"dense": models.VectorParams(size=DIM + 1, distance=models.Distance.COSINE)}),
    "distance": dict(dense={"dense": models.VectorParams(size=DIM, distance=models.Distance.DOT)}),
    "dense_name": dict(dense={"vec": models.VectorParams(size=DIM, distance=models.Distance.COSINE)}),
    "extra_vector": dict(dense={
        "dense": models.VectorParams(size=DIM, distance=models.Distance.COSINE),
        "other": models.VectorParams(size=DIM, distance=models.Distance.COSINE),
    }),
    "sparse_name": dict(sparse={"bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)}),
    "sparse_modifier": dict(sparse={"sparse_bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)}),
    "extra_sparse": dict(sparse={
        "sparse_bm25": models.SparseVectorParams(modifier=models.Modifier.IDF),
        "extra": models.SparseVectorParams(modifier=models.Modifier.IDF),
    }),
}


@pytest.mark.parametrize("case", MISMATCHES)
def test_mismatched_existing_collection_raises_and_is_left_untouched(case: str) -> None:
    client = QdrantClient(":memory:")
    _collection(client, SPEC.name, **MISMATCHES[case])
    before = client.get_collection(SPEC.name).config.params
    with pytest.raises(CollectionConfigMismatch) as info:
        QdrantIndex(client).ensure_collection(SPEC)
    assert info.value.code == "collection_config_mismatch"
    assert client.get_collection(SPEC.name).config.params == before


def test_missing_sparse_vectors_is_a_mismatch() -> None:
    client = QdrantClient(":memory:")
    client.create_collection(
        SPEC.name, vectors_config={"dense": models.VectorParams(size=DIM, distance=models.Distance.COSINE)}
    )
    with pytest.raises(CollectionConfigMismatch):
        QdrantIndex(client).ensure_collection(SPEC)


def test_unnamed_dense_vector_is_a_mismatch() -> None:
    client = QdrantClient(":memory:")
    client.create_collection(SPEC.name, vectors_config=models.VectorParams(size=DIM, distance=models.Distance.COSINE))
    with pytest.raises(CollectionConfigMismatch):
        QdrantIndex(client).ensure_collection(SPEC)


# --------------------------------------------------------------------------- #
# Metadata, snapshot (fake)
# --------------------------------------------------------------------------- #
def test_collection_metadata_round_trips(index: FakeSearchIndex) -> None:
    assert index.collection_metadata(SPEC.name) == {}
    index.set_collection_metadata(SPEC.name, {"fingerprint": "abc123", "version": "dev"})
    assert index.collection_metadata(SPEC.name) == {"fingerprint": "abc123", "version": "dev"}


def test_collection_exists_is_false_before_create_and_true_after() -> None:
    index = FakeSearchIndex()
    assert index.collection_exists(SPEC.name) is False
    index.ensure_collection(SPEC)
    assert index.collection_exists(SPEC.name) is True


def test_list_collections_is_sorted_and_drop_collection_is_idempotent() -> None:
    index = FakeSearchIndex()
    for name in ("test__article_bc__word", "dev__fixed__word"):
        index.ensure_collection(CollectionSpec(name, DIM))
    assert index.list_collections() == ["dev__fixed__word", "test__article_bc__word"]
    index.drop_collection("dev__fixed__word")
    assert index.list_collections() == ["test__article_bc__word"]
    index.drop_collection("dev__fixed__word")  # already gone: a no-op
    assert index.list_collections() == ["test__article_bc__word"]


def test_drop_collection_swallows_a_lost_race_404() -> None:
    class _Vanishing:
        def collection_exists(self, name: str) -> bool:
            return True

        def delete_collection(self, name: str) -> None:
            raise _unexpected(404)

    QdrantIndex(_Vanishing()).drop_collection(SPEC.name)  # type: ignore[arg-type]


def test_fake_snapshot_is_deterministic_with_a_name(index: FakeSearchIndex) -> None:
    index.upsert(SPEC.name, hybrid_fixture())
    ref = index.create_snapshot(SPEC.name)
    assert ref.name and ref.size == 5 and ref.checksum
    assert index.create_snapshot(SPEC.name) == ref


def test_download_snapshot_uses_the_rest_endpoint_and_api_key(monkeypatch) -> None:
    seen: dict = {}

    def fake_get(url, *, headers=None, timeout=None):
        seen.update(url=url, headers=headers, timeout=timeout)
        return httpx.Response(200, content=b"snapshot-bytes")

    monkeypatch.setattr(httpx, "get", fake_get)
    index = QdrantIndex(MagicMock(), url="http://qdrant:6333/", api_key="secret")
    assert index.download_snapshot(SPEC.name, "x.snapshot") == b"snapshot-bytes"
    assert seen == {
        "url": f"http://qdrant:6333/collections/{SPEC.name}/snapshots/x.snapshot",
        "headers": {"api-key": "secret"},
        "timeout": 30,
    }


def test_download_snapshot_without_a_url_or_key(monkeypatch) -> None:
    with pytest.raises(SearchIndexUnavailable):
        QdrantIndex(MagicMock()).download_snapshot(SPEC.name, "x.snapshot")

    seen = []

    def fake_get(url, *, headers=None, timeout=None):
        seen.append(headers)
        return httpx.Response(200, content=b"x")

    monkeypatch.setattr(httpx, "get", fake_get)
    index = QdrantIndex(MagicMock(), url="http://qdrant:6333")
    assert index.download_snapshot(SPEC.name, "x.snapshot") == b"x"
    assert seen == [None]


@pytest.mark.parametrize("failure", ["connect", 404, 503])
def test_download_snapshot_failures_are_unavailable(monkeypatch, failure) -> None:
    def fake_get(url, *, headers=None, timeout=None):
        if failure == "connect":
            raise httpx.ConnectError("refused")
        return httpx.Response(failure)

    monkeypatch.setattr(httpx, "get", fake_get)
    with pytest.raises(SearchIndexUnavailable):
        QdrantIndex(MagicMock(), url="http://qdrant:6333").download_snapshot(SPEC.name, "x.snapshot")


def test_restore_snapshot_uploads_the_bytes_and_waits() -> None:
    client = MagicMock()
    QdrantIndex(client).restore_snapshot(SPEC.name, b"snapshot-bytes")
    call = client.http.snapshots_api.recover_from_uploaded_snapshot.call_args
    assert call.kwargs["collection_name"] == SPEC.name
    assert call.kwargs["wait"] is True
    uploaded = call.kwargs["snapshot"]
    assert isinstance(uploaded, BytesIO) and uploaded.read() == b"snapshot-bytes"


# --------------------------------------------------------------------------- #
# UNAVAILABLE: error mapping through a stub client
# --------------------------------------------------------------------------- #
def _unexpected(status: int) -> UnexpectedResponse:
    return UnexpectedResponse(status, "reason", b"", httpx.Headers())


class _Boom:
    """Every client method raises ``error``."""

    def __init__(self, error: Exception) -> None:
        self.error = error

    def __getattr__(self, name: str):
        def fail(*args, **kwargs):
            raise self.error

        return fail


CALLS = {
    "ensure": lambda i: i.ensure_collection(SPEC),
    "list": lambda i: i.list_collections(),
    "drop": lambda i: i.drop_collection(SPEC.name),
    "search": lambda i: i.search(SearchQuery(SPEC.name, dense_vec=[1, 0, 0, 0], fusion="none")),
    "upsert": lambda i: i.upsert(SPEC.name, [point(DOC_A, [1, 0, 0, 0])]),
    "lifecycle": lambda i: i.set_lifecycle(SPEC.name, "ready", doc_id=DOC_A),
    "delete": lambda i: i.delete(SPEC.name, doc_id=DOC_A),
    "count": lambda i: i.count(SPEC.name),
    "payloads": lambda i: i.payloads(SPEC.name),
    "scan_payloads": lambda i: i.scan_payloads(SPEC.name),
    "snapshot": lambda i: i.create_snapshot(SPEC.name),
    "collection_exists": lambda i: i.collection_exists(SPEC.name),
    "metadata": lambda i: i.collection_metadata(SPEC.name),
    "set_metadata": lambda i: i.set_collection_metadata(SPEC.name, {"a": 1}),
}


@pytest.mark.parametrize("call", CALLS)
@pytest.mark.parametrize(
    "error",
    [ResponseHandlingException(httpx.ConnectError("refused")), ResponseHandlingException(httpx.ReadTimeout("slow")),
     _unexpected(503), _unexpected(500)],
    ids=["connect", "timeout", "503", "500"],
)
def test_unavailable_errors_are_mapped(call: str, error: Exception) -> None:
    with pytest.raises(SearchIndexUnavailable) as info:
        CALLS[call](QdrantIndex(_Boom(error)))  # type: ignore[arg-type]
    assert info.value.code == "search_index_unavailable"


@pytest.mark.parametrize("status", [400, 429])
def test_client_errors_propagate_unchanged(status: int) -> None:
    error = _unexpected(status)
    with pytest.raises(UnexpectedResponse) as info:
        CALLS["search"](QdrantIndex(_Boom(error)))  # type: ignore[arg-type]
    assert info.value is error


@pytest.mark.parametrize(
    "error, unavailable",
    [
        (ResponseHandlingException(httpx.ConnectError("refused")), True),
        (_unexpected(503), True),
        (_unexpected(500), True),
        (_unexpected(400), False),
        (_unexpected(404), False),
    ],
    ids=["connect", "503", "500", "400", "404"],
)
def test_restore_snapshot_error_mapping(error, unavailable) -> None:
    client = MagicMock()
    client.http.snapshots_api.recover_from_uploaded_snapshot.side_effect = error
    index = QdrantIndex(client)
    if unavailable:
        with pytest.raises(SearchIndexUnavailable):
            index.restore_snapshot(SPEC.name, b"x")
    else:
        with pytest.raises(UnexpectedResponse) as info:
            index.restore_snapshot(SPEC.name, b"x")
        assert info.value is error


def test_connect_failure_on_a_dead_port_maps_to_unavailable() -> None:
    idx = QdrantIndex(connect("http://127.0.0.1:1", None))
    with pytest.raises(SearchIndexUnavailable):
        idx.count(SPEC.name)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def _cli():
    spec = importlib.util.spec_from_file_location("ensure_collection_cli", ROOT / "scripts" / "ensure_collection.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ARGS = ["--version", "dev", "--layout", "article_bc", "--tokenizer", "word"]
ENV = {"QDRANT_URL": "http://qdrant.invalid", "APP_ENV": "dev"}


def test_cli_creates_then_is_a_noop(capsys) -> None:
    fake = FakeSearchIndex()
    cli = _cli()
    assert cli.main(ARGS, ENV, lambda url, key: fake) == 0
    assert capsys.readouterr().out.strip() == "created dev__article_bc__word"
    assert cli.main(ARGS, ENV, lambda url, key: fake) == 0
    assert capsys.readouterr().out.strip() == "ok dev__article_bc__word"
    info = fake._client.get_collection("dev__article_bc__word")
    assert info.config.params.vectors["dense"].size == 1024  # models.yaml dimension


def test_cli_exit_1_when_unavailable(capsys) -> None:
    index = QdrantIndex(_Boom(_unexpected(503)))  # type: ignore[arg-type]
    assert _cli().main(ARGS, ENV, lambda url, key: index) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "search_index_unavailable" in captured.err
    assert len(captured.err.strip().splitlines()) == 1


def test_cli_exit_1_on_a_qdrant_client_error_without_traceback(capsys) -> None:
    index = QdrantIndex(_Boom(_unexpected(401)))  # type: ignore[arg-type]
    assert _cli().main(ARGS, ENV, lambda url, key: index) == 1
    err = capsys.readouterr().err.strip()
    assert err.startswith("ensure_collection: error: UnexpectedResponse:") and len(err.splitlines()) == 1


def test_cli_exit_1_on_config_mismatch(capsys) -> None:
    fake = FakeSearchIndex()
    _collection(fake._client, "dev__article_bc__word")  # dimension 4, models.yaml says 1024
    assert _cli().main(ARGS, ENV, lambda url, key: fake) == 1
    assert "collection_config_mismatch" in capsys.readouterr().err


@pytest.mark.parametrize(
    "args, env",
    [
        (["--version", "live", "--layout", "article_bc", "--tokenizer", "word"], ENV),  # live__ outside prod
        (["--version", "v2026-10", "--layout", "article_bc", "--tokenizer", "word"], ENV),
        (ARGS, {"APP_ENV": "dev"}),  # no QDRANT_URL
        (ARGS, {"QDRANT_URL": "http://x", "APP_ENV": "staging"}),
    ],
)
def test_cli_exit_1_on_bad_name_or_environment(args, env, capsys) -> None:
    called = []
    assert _cli().main(args, env, lambda url, key: called.append(url)) == 1
    assert "invalid input" in capsys.readouterr().err
    assert called == []


def test_cli_allows_frozen_version_names_in_prod(capsys) -> None:
    fake = FakeSearchIndex()
    env = {**ENV, "APP_ENV": "prod", "SUPABASE_URL": "https://abc.supabase.co"}
    args = ["--version", "v2026-10", "--layout", "fixed", "--tokenizer", "syllable"]
    assert _cli().main(args, env, lambda url, key: fake) == 0
    assert "v2026-10__fixed__syllable" in capsys.readouterr().out


# --------------------------------------------------------------------------- #
# Server Qdrant (QDRANT_URL): payload indexes, snapshot, metadata, RRF order
# --------------------------------------------------------------------------- #
QDRANT_URL = os.environ.get("QDRANT_URL")


def _ci_is_true() -> bool:
    return os.environ.get("CI", "").strip().lower() not in ("", "0", "false")


@pytest.fixture()
def server() -> QdrantIndex:
    if not QDRANT_URL:
        if _ci_is_true():
            pytest.fail("QDRANT_URL is not set in CI; the server-Qdrant tests must not skip")
        pytest.skip("QDRANT_URL is not set; skipping server-Qdrant tests")
    deadline = time.monotonic() + 60
    while True:
        try:
            if httpx.get(f"{QDRANT_URL.rstrip('/')}/readyz", timeout=2).status_code == 200:
                break
        except httpx.HTTPError:
            pass
        if time.monotonic() > deadline:
            pytest.fail(f"Qdrant at {QDRANT_URL} not ready after 60 s")
        time.sleep(1)
    client = connect(QDRANT_URL, os.environ.get("QDRANT_API_KEY"))
    name = f"test__article_bc__word-{uuid.uuid4().hex[:8]}"  # throwaway name; adapter is name-agnostic
    idx = QdrantIndex(client, url=QDRANT_URL, api_key=os.environ.get("QDRANT_API_KEY"))
    idx.name = name  # type: ignore[attr-defined]
    try:
        yield idx
    finally:
        client.delete_collection(name)


def test_server_payload_indexes_snapshot_metadata_and_rrf_order(server: QdrantIndex) -> None:
    name = server.name  # type: ignore[attr-defined]
    spec = CollectionSpec(name, DIM)
    assert server.collection_exists(name) is False
    assert server.ensure_collection(spec) is True
    assert server.collection_exists(name) is True
    assert server.ensure_collection(spec) is False

    schema = server._client.get_collection(name).payload_schema
    kinds = {field: info.data_type for field, info in schema.items()}
    assert kinds == {
        "domain": models.PayloadSchemaType.KEYWORD,
        "doc_id": models.PayloadSchemaType.KEYWORD,
        "lifecycle": models.PayloadSchemaType.KEYWORD,
        "effective_date": models.PayloadSchemaType.DATETIME,
        "expiry_date": models.PayloadSchemaType.DATETIME,
    }

    server.upsert(name, hybrid_fixture())
    dense = [1.0, 0.0, 0.0, 0.0]
    expected, scores = fused_order(server, name, dense, sparse_query())
    assert len(set(round(s, 12) for s in scores)) == len(scores)
    hits = server.search(SearchQuery(name, dense_vec=dense, sparse_vec=sparse_query()))
    assert ids_of(hits) == expected

    server.set_collection_metadata(name, {"fingerprint": "abc123"})
    assert server.collection_metadata(name) == {"fingerprint": "abc123"}

    ref = server.create_snapshot(name)
    assert ref.name
    server._client.delete_snapshot(name, ref.name)


def test_server_snapshot_download_and_restore_round_trip(server: QdrantIndex) -> None:
    name = server.name  # type: ignore[attr-defined]
    server.ensure_collection(CollectionSpec(name, DIM))
    server.upsert(name, hybrid_fixture())
    ref = server.create_snapshot(name)
    data = server.download_snapshot(name, ref.name)
    assert data
    assert ref.checksum is not None  # the real checksum is what freeze.verify_snapshot compares
    assert freeze.verify_snapshot(ref, data) == data
    server._client.delete_snapshot(name, ref.name)
    server._client.delete_collection(name)

    server.restore_snapshot(name, data)

    assert server.count(name) == 5


def test_server_mismatch_leaves_the_collection_untouched(server: QdrantIndex) -> None:
    name = server.name  # type: ignore[attr-defined]
    _collection(server._client, name, dense={"dense": models.VectorParams(size=DIM + 1, distance=models.Distance.COSINE)})
    before = server._client.get_collection(name).config.params
    with pytest.raises(CollectionConfigMismatch):
        server.ensure_collection(CollectionSpec(name, DIM))
    assert server._client.get_collection(name).config.params == before


def test_server_missing_collection_raises_collection_not_found(server: QdrantIndex) -> None:
    from rag.ports import CollectionNotFound
    with pytest.raises(CollectionNotFound):
        server.search(SearchQuery("test__article_bc__word-missing", dense_vec=[1, 0, 0, 0], fusion="none"))


_DATE_WINDOW_ROWS = json.loads(
    (Path(__file__).parent / "fixtures" / "date-window-boundary.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("row", _DATE_WINDOW_ROWS,
                         ids=lambda row: row["document"] + "-" + row["question_date"])
def test_server_date_window_agrees_with_effective_status(server: QdrantIndex, row) -> None:
    effective = date.fromisoformat(row["effective_date"])
    expiry = date.fromisoformat(row["expiry_date"]) if row["expiry_date"] else None
    day = date.fromisoformat(row["question_date"])
    name = server.name
    server.ensure_collection(CollectionSpec(name, DIM))
    candidate = IndexPoint(uuid.uuid4(), (1.0, 0.0, 0.0, 0.0), None, PointPayload(
        uuid.uuid4(), row["document"], ("1",), "dan_su", "ready", effective, expiry
    ))
    server.upsert(name, [candidate])
    hits = server.search(SearchQuery(
        name, dense_vec=[1.0, 0.0, 0.0, 0.0], fusion="none",
        filter=build_retrieval_filter(load_rungs()["V3"], day, None),
    ))
    assert bool(hits) is row["in_force"]
    assert (effective_status_at(effective, expiry, day) is EffectiveStatus.in_force) is row["in_force"]


@pytest.mark.parametrize("rung", ["V0", "V3"])
@pytest.mark.parametrize("domain", [None, "dan_su"])
def test_server_rung_date_domain_and_lifecycle_filters(server: QdrantIndex, rung, domain) -> None:
    name = server.name
    server.ensure_collection(CollectionSpec(name, DIM))
    expired = point(DOC_A, [1.0, 0.0, 0.0, 0.0], expiry=date(2020, 12, 31))
    current = point(DOC_B, [0.9, 0.1, 0.0, 0.0])
    other_domain = point(DOC_C, [0.8, 0.2, 0.0, 0.0], domain="hinh_su")
    staging = point(DOC_C, [1.0, 0.0, 0.0, 0.0], lifecycle="staging")
    server.upsert(name, [expired, current, other_domain, staging])
    hits = server.search(SearchQuery(
        name, dense_vec=[1.0, 0.0, 0.0, 0.0], fusion="none",
        filter=build_retrieval_filter(load_rungs()[rung], date(2025, 6, 1), domain),
        limit=10,
    ))
    expected = {current.chunk_id}
    if rung == "V0":
        expected.add(expired.chunk_id)
    if domain is None:
        expected.add(other_domain.chunk_id)
    assert set(ids_of(hits)) == expected

# Story 3.4: only an actual missing collection has the typed missing-layout path.
def test_search_404_maps_to_collection_not_found():
    from rag.ports import CollectionNotFound
    client = MagicMock()
    client.query_points.side_effect = _unexpected(404)
    with pytest.raises(CollectionNotFound):
        QdrantIndex(client).search(SearchQuery(SPEC.name, dense_vec=[1, 0, 0, 0]))
    client.collection_exists.assert_not_called()


@pytest.mark.parametrize('status', [400, 403])
def test_search_other_client_errors_propagate(status):
    client = MagicMock()
    error = _unexpected(status)
    client.query_points.side_effect = error
    with pytest.raises(UnexpectedResponse) as info:
        QdrantIndex(client).search(SearchQuery(SPEC.name, dense_vec=[1, 0, 0, 0]))
    assert info.value is error


def test_local_search_missing_collection_is_typed():
    from rag.ports import CollectionNotFound
    idx = FakeSearchIndex()
    try:
        with pytest.raises(CollectionNotFound):
            idx.search(SearchQuery(SPEC.name, dense_vec=[1, 0, 0, 0]))
    finally:
        idx._client.close()


def test_local_search_other_value_error_propagates(index, monkeypatch):
    def fail(*args, **kwargs):
        raise ValueError('bad query')
    monkeypatch.setattr(index._client, 'query_points', fail)
    with pytest.raises(ValueError, match='bad query'):
        index.search(SearchQuery(SPEC.name, dense_vec=[1, 0, 0, 0]))


# --------------------------------------------------------------------------- #
# Query-side IDF (Story 3.5a): collections carry no sparse modifier
# --------------------------------------------------------------------------- #
def test_created_collection_has_no_sparse_modifier(index: FakeSearchIndex) -> None:
    sparse = index._client.get_collection(SPEC.name).config.params.sparse_vectors
    assert sparse["sparse_bm25"].modifier in (None, models.Modifier.NONE)


def _idf_collection(client: QdrantClient, name: str) -> None:
    _collection(client, name, sparse={"sparse_bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)})


def test_sparse_search_on_a_collection_still_using_qdrant_idf_is_refused_before_any_query() -> None:
    client = QdrantClient(":memory:")
    _idf_collection(client, SPEC.name)
    client.query_points = MagicMock(wraps=client.query_points)
    idx = QdrantIndex(client)
    with pytest.raises(CollectionConfigMismatch, match="expected none"):
        idx.search(SearchQuery(SPEC.name, sparse_vec=sparse_query(), fusion="none"))
    with pytest.raises(CollectionConfigMismatch):  # a failed check is not cached
        idx.search(SearchQuery(SPEC.name, dense_vec=[1, 0, 0, 0], sparse_vec=sparse_query(), fusion="rrf"))
    client.query_points.assert_not_called()
    idx.search(SearchQuery(SPEC.name, dense_vec=[1, 0, 0, 0], fusion="none"))  # dense-only is unaffected
    client.query_points.assert_called_once()


def test_modifier_check_runs_once_per_collection_and_resets_on_drop(index: FakeSearchIndex) -> None:
    index._client.get_collection = MagicMock(wraps=index._client.get_collection)
    for _ in range(3):
        index.search(SearchQuery(SPEC.name, sparse_vec=sparse_query(), fusion="none"))
    assert index._client.get_collection.call_count == 1
    index.drop_collection(SPEC.name)
    assert SPEC.name not in index._sparse_checked


def test_server_stale_point_versions_do_not_change_sparse_scores(server: QdrantIndex) -> None:
    import math

    import bm25s
    from bm25s.tokenization import Tokenized

    from rag.ingest.sparse import Bm25Params, document_vector, query_vector

    name = server.name  # type: ignore[attr-defined]
    server.ensure_collection(CollectionSpec(name, DIM))
    rows = []  # (chunk_id, counts, dl)
    for n in range(14):
        counts = {1: n % 5 + 1, 2: (n * 3) % 7 + 1, 3: n + 1, 4 + n % 3: 2}
        rows.append((uuid.uuid4(), counts, sum(counts.values())))
    # avgdl over the two-fewer live rows, so the bm25s reference (which recomputes it) agrees
    params = Bm25Params(k1=1.2, b=0.75, avgdl=sum(dl for _, _, dl in rows[2:]) / len(rows[2:]))
    points = [
        IndexPoint(cid, (1.0, 0.0, 0.0, 0.0),
                   SparseVector(tuple(sorted(w := document_vector(c, dl, params))), tuple(w[t] for t in sorted(w))),
                   payload(DOC_A))
        for cid, c, dl in rows
    ]
    for _ in range(3):  # every re-upsert leaves a soft-deleted segment version behind
        server.upsert(name, points)
    gone = {rows[0][0], rows[1][0]}
    server.delete(name, ids=sorted(gone, key=str))

    live = [row for row in rows if row[0] not in gone]
    n_live = len(live)
    df = {t: sum(t in c for _, c, _ in live) for t in (1, 2, 3, 4, 5, 6)}
    query = query_vector([1, 2, 3, 5], n_live, df)
    weights = {cid: document_vector(c, dl, params) for cid, c, dl in live}
    expected = {cid: sum(q * w.get(t, 0.0) for t, q in query.items()) for cid, w in weights.items()}
    for t, q in query.items():
        assert q == pytest.approx(math.log(1 + (n_live - df[t] + 0.5) / (df[t] + 0.5)))

    hits = server.search(SearchQuery(
        name, sparse_vec=SparseVector(tuple(query), tuple(query.values())), fusion="none", limit=10))
    assert len(hits) == 10
    for hit in hits:
        assert hit.score == pytest.approx(expected[hit.chunk_id], rel=1e-5)

    reference = bm25s.BM25(k1=params.k1, b=params.b, method="lucene")
    corpus = [[t for t, tf in c.items() for _ in range(tf)] for _, c, _ in live]
    vocab = {str(t): t for t in range(7)}
    reference.index(Tokenized(corpus, vocab), create_empty_token=False, show_progress=False)
    ranked, _ = reference.retrieve(Tokenized([list(query)], vocab), k=10, show_progress=False)
    assert [hit.chunk_id for hit in hits] == [live[int(pos)][0] for pos in ranked[0]]
