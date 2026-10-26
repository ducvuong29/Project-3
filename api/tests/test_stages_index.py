"""Index stage: corpus row before points, 7-key staging payload, idempotent upsert (AC 13)."""

from __future__ import annotations

import uuid
from datetime import date

import psycopg
import pytest
from psycopg.rows import dict_row

from adapters.search_index.fake import FakeSearchIndex
from config.models import load_models_config
from rag.ingest.parse import IngestFailure
from rag.ingest.stages import INDEX_FAILED, SEED_LAYOUTS, IngestDocument, run_index
from rag.ports import CollectionConfigMismatch, collection_name

from test_worker_smoke import (  # noqa: F401 - fixtures
    APP_ENV,
    COLLECTION,
    DATABASE_URL,
    chunk_terms,
    chunks,
    conn,
    corpus_row,
    index,
    job_row,
    make_pdf_bytes,
    point_count,
    public_schema,
    run_worker,
    world,
)

DIMENSION = load_models_config().dimension
SEVEN_KEYS = {
    "doc_id", "law_id", "article_ids", "domain",
    "lifecycle", "effective_date", "expiry_date",
}


class CorpusBeforeUpsert:
    """Reads ``corpus_versions`` through its own connection inside ``upsert`` (deferred #134)."""

    def __init__(self, inner) -> None:
        self.inner = inner
        self.corpus: dict | None = None
        self.points = 0

    def ensure_collection(self, spec):
        return self.inner.ensure_collection(spec)

    def upsert(self, collection, points) -> None:
        self.points += len(points)
        with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
            self.corpus = conn.execute(
                "SELECT k1, b, avgdl FROM public.corpus_versions "
                "WHERE name = %s AND layout = %s AND tokenizer = %s",
                ("test", "article_bc", "word"),
            ).fetchone()
        self.inner.upsert(collection, points)

    def set_lifecycle(self, collection, lifecycle, *, doc_id=None, ids=None) -> None:
        self.inner.set_lifecycle(collection, lifecycle, doc_id=doc_id, ids=ids)

    def delete(self, collection, *, ids=None, doc_id=None) -> None:
        self.inner.delete(collection, ids=ids, doc_id=doc_id)


class BrokenUpsert:
    def __init__(self, inner) -> None:
        self.inner = inner

    def ensure_collection(self, spec):
        return self.inner.ensure_collection(spec)

    def upsert(self, collection, points) -> None:
        raise ValueError("deterministic upsert failure")


class MismatchedConfig:
    def __init__(self, inner) -> None:
        self.inner = inner

    def ensure_collection(self, spec):
        raise CollectionConfigMismatch("existing collection has a mismatched vector config")

    def upsert(self, collection, points) -> None:
        raise AssertionError("upsert must not run after a config mismatch")


def test_a_collection_config_mismatch_is_index_failed(index, world) -> None:
    proxy = MismatchedConfig(index)
    pdf = make_pdf_bytes("index-mismatch")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)

    assert run_worker(doc_id, pdf, index=proxy) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == ("failed", "index", INDEX_FAILED)
    assert "mismatched vector config" in row["detail"]["error"]
    assert point_count(index) == 0


def test_the_corpus_row_is_committed_with_an_avgdl_before_the_first_point(index, world) -> None:
    proxy = CorpusBeforeUpsert(index)
    pdf = make_pdf_bytes("index-corpus")
    doc_id = world.document(pdf=pdf)
    world.job(doc_id)

    assert run_worker(doc_id, pdf, index=proxy) == 0

    assert proxy.points == 2
    assert proxy.corpus is not None
    assert (proxy.corpus["k1"], proxy.corpus["b"]) == (1.2, 0.75)
    terms = chunk_terms(doc_id)
    assert proxy.corpus["avgdl"] > 0
    assert proxy.corpus["avgdl"] == pytest.approx(sum(t["dl"] for t in terms) / len(terms))
    assert point_count(index) == 2


def test_the_indexed_points_carry_the_seven_key_payload(index, world) -> None:
    pdf = make_pdf_bytes("index-payload")
    doc_id = world.document(pdf=pdf)
    world.job(doc_id)

    assert run_worker(doc_id, pdf, index=index) == 0

    payloads = index.scan_payloads(COLLECTION, doc_id=doc_id)
    rows = chunks(doc_id)
    assert set(payloads) == {row["chunk_id"] for row in rows}
    for row in rows:
        payload = payloads[row["chunk_id"]]
        assert set(payload) == SEVEN_KEYS
        assert payload["doc_id"] == str(doc_id)
        assert payload["law_id"] == f"ING-{doc_id}"
        assert payload["article_ids"] == [str(row["ordinal"] + 1)]
        assert payload["domain"] == "dan_su"
        # run_index upserted staging points; the ready stage then flipped them.
        assert payload["lifecycle"] == "ready"
        assert payload["effective_date"] == "2015-07-01"
        assert payload["expiry_date"] is None


def test_a_rerun_upserts_the_same_points_instead_of_duplicating(index, world) -> None:
    pdf = make_pdf_bytes("index-rerun")
    doc_id = world.document(pdf=pdf)
    world.job(doc_id)
    assert run_worker(doc_id, pdf, index=index) == 0
    ids = set(index.scan_payloads(COLLECTION, doc_id=doc_id))

    world.job(doc_id)
    assert run_worker(doc_id, pdf, index=index) == 0

    assert point_count(index) == 2
    assert set(index.scan_payloads(COLLECTION, doc_id=doc_id)) == ids


def test_the_fill_if_zero_upsert_keeps_k1_and_b_and_fills_avgdl(index, world) -> None:
    pdf = make_pdf_bytes("index-fill")
    doc_id = world.document(pdf=pdf)
    world.job(doc_id)
    assert run_worker(doc_id, pdf, index=index) == 0
    with psycopg.connect(DATABASE_URL, autocommit=True) as db:
        db.execute(
            "UPDATE public.corpus_versions SET k1 = 0.9, b = 0.4, avgdl = 0 "
            "WHERE name = 'test' AND layout = 'article_bc' AND tokenizer = 'word'"
        )

    world.job(doc_id)
    assert run_worker(doc_id, pdf, index=index) == 0

    row = corpus_row("test", "article_bc", "word")
    assert (row["k1"], row["b"]) == (0.9, 0.4)
    terms = chunk_terms(doc_id)
    assert row["avgdl"] == pytest.approx(sum(t["dl"] for t in terms) / len(terms))
    assert row["avgdl"] > 0


def test_a_full_set_build_writes_points_only_to_the_target_collection(index, world) -> None:
    pdf = make_pdf_bytes("index-full-set")
    doc_id = world.document(pdf=pdf)
    world.job(doc_id)

    assert run_worker(doc_id, pdf, index=index, layouts=SEED_LAYOUTS) == 0

    assert point_count(index, COLLECTION) == 2
    for layout, tokenizer in SEED_LAYOUTS:
        name = collection_name(APP_ENV, layout, tokenizer)
        if name != COLLECTION:
            assert point_count(index, name) == 0
    with psycopg.connect(DATABASE_URL) as db:
        corpus_rows = db.execute(
            "SELECT layout, tokenizer FROM public.corpus_versions WHERE name = 'test'"
        ).fetchall()
    assert corpus_rows == [("article_bc", "word")]


def test_run_index_maps_a_bad_target_to_index_failed(conn) -> None:
    document = IngestDocument(
        doc_id=uuid.uuid4(),
        title="Luật thử nghiệm",
        law_id="ING-x",
        domain="dan_su",
        effective_date=date(2015, 7, 1),
        expiry_date=None,
        content_hash="",
    )

    with pytest.raises(IngestFailure) as info:
        run_index(
            conn, FakeSearchIndex(), "test__bogus__word", APP_ENV, document, [], [], {}, DIMENSION
        )

    assert info.value.failure_code == INDEX_FAILED
    assert info.value.detail["target"] == "test__bogus__word"
    assert "bogus" in info.value.detail["error"]


def test_a_deterministic_upsert_failure_is_index_failed(index, world) -> None:
    proxy = BrokenUpsert(index)
    pdf = make_pdf_bytes("index-fail")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)

    assert run_worker(doc_id, pdf, index=proxy) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == ("failed", "index", INDEX_FAILED)
    assert "deterministic upsert failure" in row["detail"]["error"]
    assert chunks(doc_id) == []
    assert point_count(index) == 0
    # Cleanup leaves corpus_versions untouched (2.3a fill-if-zero only).
    assert corpus_row("test", "article_bc", "word") is not None
