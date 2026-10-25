"""Fetch stage: SHA-256 verification, missing document, store failures (AC 4)."""

from __future__ import annotations

import hashlib
import uuid

import pytest

from adapters.object_store.fake import FakeObjectStore
from rag.ingest.parse import IngestFailure
from rag.ingest.stages import (
    CONTENT_HASH_MISMATCH,
    DOCUMENT_NOT_FOUND,
    OBJECT_STORE_UNAVAILABLE,
    load_document,
    run_fetch,
)

from test_worker_smoke import (  # noqa: F401 - fixtures
    chunks,
    conn,
    index,
    job_row,
    make_pdf_bytes,
    point_count,
    public_schema,
    run_worker,
    world,
)


def store_for(doc_id, data: bytes) -> FakeObjectStore:
    return FakeObjectStore(contents={f"documents/{doc_id}.pdf": data})


def test_a_matching_sha256_returns_the_bytes(conn, world) -> None:
    pdf = make_pdf_bytes("fetch-ok")
    doc_id = world.document(pdf=pdf)
    document = load_document(conn, doc_id)

    assert document.doc_id == doc_id
    assert document.title == "Luật thử nghiệm ingest"
    assert document.law_id == f"ING-{doc_id}"
    assert document.domain == "dan_su"
    assert document.content_hash == hashlib.sha256(pdf).hexdigest()

    assert run_fetch(store_for(doc_id, pdf), document) == pdf


def test_the_stored_hash_is_compared_case_insensitively_without_whitespace(conn, world) -> None:
    pdf = make_pdf_bytes("fetch-case")
    doc_id = world.document(pdf=pdf, content_hash=f"  {hashlib.sha256(pdf).hexdigest().upper()} ")
    assert run_fetch(store_for(doc_id, pdf), load_document(conn, doc_id)) == pdf


def test_a_hash_mismatch_names_both_hashes(conn, world) -> None:
    pdf = make_pdf_bytes("fetch-mismatch")
    doc_id = world.document(pdf=pdf, content_hash="0" * 64)
    document = load_document(conn, doc_id)

    with pytest.raises(IngestFailure) as info:
        run_fetch(store_for(doc_id, pdf), document)

    failure = info.value
    assert failure.failure_code == CONTENT_HASH_MISMATCH
    assert failure.detail["path"] == f"documents/{doc_id}.pdf"
    assert failure.detail["expected"] == "0" * 64
    assert failure.detail["actual"] == hashlib.sha256(pdf).hexdigest()


def test_a_missing_documents_row_is_document_not_found(conn) -> None:
    doc_id = uuid.uuid4()
    with pytest.raises(IngestFailure) as info:
        load_document(conn, doc_id)
    assert info.value.failure_code == DOCUMENT_NOT_FOUND
    assert info.value.detail == {"doc_id": str(doc_id)}


def test_a_missing_object_is_object_store_unavailable(conn, world) -> None:
    doc_id = world.document(content_hash="a" * 64)
    document = load_document(conn, doc_id)

    with pytest.raises(IngestFailure) as info:
        run_fetch(FakeObjectStore(), document)

    assert info.value.failure_code == OBJECT_STORE_UNAVAILABLE
    assert info.value.detail["path"] == f"documents/{doc_id}.pdf"
    assert "not found" in info.value.detail["error"]


def test_a_worker_level_mismatch_leaves_no_chunks_or_points(index, world) -> None:
    pdf = make_pdf_bytes("fetch-worker")
    doc_id = world.document(pdf=pdf, content_hash="f" * 64)
    job_id = world.job(doc_id)

    assert run_worker(doc_id, pdf, index=index) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == (
        "failed", "fetch", CONTENT_HASH_MISMATCH
    )
    assert row["detail"]["actual"] == hashlib.sha256(pdf).hexdigest()
    assert chunks(doc_id) == []
    assert point_count(index) == 0
