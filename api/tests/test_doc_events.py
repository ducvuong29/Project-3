"""The epics 2.1b L817 obligation: ``chunk_merge`` doc_events on job success."""

from __future__ import annotations

import uuid

import psycopg
from psycopg.rows import dict_row

from adapters.embed.fake import FakeEmbedder
from config.models import load_models_config

from test_worker_smoke import (  # noqa: F401 - fixtures
    DATABASE_URL,
    chunks,
    conn,
    index,
    job_row,
    make_merge_pdf_bytes,
    make_pdf_bytes,
    point_count,
    public_schema,
    run_worker,
    world,
)

DIMENSION = load_models_config().dimension


def merge_events(doc_id: uuid.UUID) -> list[dict]:
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        return conn.execute(
            "SELECT event_id, doc_id, event_type, actor, payload FROM public.doc_events "
            "WHERE doc_id = %s AND event_type = 'chunk_merge' ORDER BY event_id",
            (doc_id,),
        ).fetchall()


def upload_event_count(doc_id: uuid.UUID) -> int:
    with psycopg.connect(DATABASE_URL) as conn:
        return conn.execute(
            "SELECT count(*) FROM public.doc_events WHERE doc_id = %s AND event_type = 'upload'",
            (doc_id,),
        ).fetchone()[0]


def test_a_merged_document_gets_one_chunk_merge_event_per_merged_chunk(index, world) -> None:
    pdf = make_merge_pdf_bytes("events")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)

    assert run_worker(doc_id, pdf, index=index) == 0

    assert job_row(job_id)["state"] == "done"
    merged = [row for row in chunks(doc_id) if row["merge_record"] is not None]
    assert len(merged) == 2
    events = merge_events(doc_id)
    assert len(events) == 2
    assert {event["event_type"] for event in events} == {"chunk_merge"}
    assert {event["actor"] for event in events} == {"system"}
    by_chunk = {event["payload"]["chunk_id"]: event for event in events}
    assert set(by_chunk) == {str(row["chunk_id"]) for row in merged}
    for row in merged:
        payload = by_chunk[str(row["chunk_id"])]["payload"]
        assert set(payload) == {"doc_id", "layout", "chunk_id", "merge_record"}
        assert payload["doc_id"] == str(doc_id)
        assert payload["layout"] == row["layout"]
        assert payload["merge_record"] == row["merge_record"]


def test_a_failed_job_leaves_no_chunk_merge_events(index, world) -> None:
    pdf = make_merge_pdf_bytes("events-fail")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)

    assert run_worker(doc_id, pdf, index=index, embedder=FakeEmbedder(DIMENSION, fail=True)) == 0

    assert job_row(job_id)["state"] == "failed"
    assert chunks(doc_id) == []
    assert merge_events(doc_id) == []


def test_a_rerun_adds_no_duplicate_chunk_merge_events(index, world) -> None:
    pdf = make_merge_pdf_bytes("events-rerun")
    doc_id = world.document(pdf=pdf)
    world.job(doc_id)
    assert run_worker(doc_id, pdf, index=index) == 0
    before = merge_events(doc_id)
    assert len(before) == 2

    world.job(doc_id)
    assert run_worker(doc_id, pdf, index=index) == 0

    after = merge_events(doc_id)
    assert after == before
    # The ready stage skips its transaction on the already-ready document: no new upload.
    assert upload_event_count(doc_id) == 1
    assert point_count(index) == 3


def test_a_document_without_merges_gets_no_chunk_merge_events(index, world) -> None:
    pdf = make_pdf_bytes("events-plain")
    doc_id = world.document(pdf=pdf)
    world.job(doc_id)

    assert run_worker(doc_id, pdf, index=index) == 0

    assert all(row["merge_record"] is None for row in chunks(doc_id))
    assert merge_events(doc_id) == []
