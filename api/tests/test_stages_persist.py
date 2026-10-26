"""Persist stage: one transaction, rollback, rerun refresh, commit-before-index (AC 12-13)."""

from __future__ import annotations

import uuid

import psycopg
import pytest

from config.models import load_models_config
from rag.ingest import worker
from rag.ingest.chunk import Chunk
from rag.ingest.parse import IngestFailure
from rag.ingest.stages import (
    PERSIST_FAILED,
    ChunkTerms,
    EmbedCache,
    run_persist,
)

from test_worker_smoke import (  # noqa: F401 - fixtures
    APP_ENV,
    DATABASE_URL,
    chunks,
    conn,
    index,
    job_row,
    make_deps,
    make_pdf_bytes,
    point_count,
    public_schema,
    run_worker,
    world,
)

DIMENSION = load_models_config().dimension
ENV = {"APP_ENV": APP_ENV, "DATABASE_URL": DATABASE_URL}


def make_chunk(doc_id: uuid.UUID, ordinal: int = 0) -> Chunk:
    return Chunk(
        chunk_id=uuid.uuid5(doc_id, f"article_bc:{ordinal}"),
        doc_id=doc_id,
        layout="article_bc",
        ordinal=ordinal,
        article_ids=["1"],
        chapter_ids=[],
        breadcrumb="",
        article_title="",
        text=f"Đoạn văn bản số {ordinal} của tài liệu thử nghiệm.",
        start_page=1,
        end_page=1,
    )


def stored_chunk_count(chunk_id: uuid.UUID) -> tuple[int, int]:
    with psycopg.connect(DATABASE_URL) as conn:
        chunk_rows = conn.execute(
            "SELECT count(*) FROM public.chunks WHERE chunk_id = %s", (chunk_id,)
        ).fetchone()[0]
        term_rows = conn.execute(
            "SELECT count(*) FROM public.chunk_terms WHERE chunk_id = %s", (chunk_id,)
        ).fetchone()[0]
    return chunk_rows, term_rows


def snapshot(doc_id: uuid.UUID) -> tuple[dict, list]:
    with psycopg.connect(DATABASE_URL) as conn:
        dense = dict(
            conn.execute("SELECT chunk_id, dense::text FROM public.chunks WHERE doc_id = %s", (doc_id,)).fetchall()
        )
        terms = conn.execute(
            "SELECT t.chunk_id, t.tokenizer, t.dl, t.counts::text FROM public.chunk_terms t "
            "JOIN public.chunks c ON c.chunk_id = t.chunk_id WHERE c.doc_id = %s "
            "ORDER BY t.chunk_id, t.tokenizer",
            (doc_id,),
        ).fetchall()
    return dense, terms


class ChunkPresenceSpy:
    """Reads Supabase through a second connection inside ``upsert`` (deferred-work #143)."""

    def __init__(self, inner) -> None:
        self.inner = inner
        self.seen: tuple[int, int] | None = None

    def ensure_collection(self, spec):
        return self.inner.ensure_collection(spec)

    def upsert(self, collection, points) -> None:
        doc_id = points[0].payload.doc_id
        with psycopg.connect(DATABASE_URL) as conn:
            chunk_rows = conn.execute(
                "SELECT count(*) FROM public.chunks WHERE doc_id = %s", (doc_id,)
            ).fetchone()[0]
            term_rows = conn.execute(
                "SELECT count(*) FROM public.chunk_terms t "
                "JOIN public.chunks c ON c.chunk_id = t.chunk_id WHERE c.doc_id = %s",
                (doc_id,),
            ).fetchone()[0]
        self.seen = (chunk_rows, term_rows)
        self.inner.upsert(collection, points)

    def set_lifecycle(self, collection, lifecycle, *, doc_id=None, ids=None) -> None:
        self.inner.set_lifecycle(collection, lifecycle, doc_id=doc_id, ids=ids)

    def delete(self, collection, *, ids=None, doc_id=None) -> None:
        self.inner.delete(collection, ids=ids, doc_id=doc_id)


def test_a_missing_dense_vector_is_persist_failed(conn) -> None:
    piece = make_chunk(uuid.uuid4())

    with psycopg.connect(DATABASE_URL) as db:
        with pytest.raises(IngestFailure) as info:
            run_persist(db, [piece], [], {})

    assert info.value.failure_code == PERSIST_FAILED
    assert info.value.detail["chunks"] == 1
    assert stored_chunk_count(piece.chunk_id) == (0, 0)


def test_a_deterministic_persist_error_rolls_both_tables_back(conn, world) -> None:
    doc_id = world.document()
    piece = make_chunk(doc_id)
    bad_terms = [ChunkTerms(piece.chunk_id, "bogus", 1, {"1": 1})]

    with psycopg.connect(DATABASE_URL) as db:
        with pytest.raises(IngestFailure) as info:
            run_persist(db, [piece], bad_terms, {piece.chunk_id: [0.0] * DIMENSION})

    assert info.value.failure_code == PERSIST_FAILED
    assert info.value.detail["chunks"] == 1
    assert info.value.detail["terms"] == 1
    assert stored_chunk_count(piece.chunk_id) == (0, 0)


def test_a_rerun_keeps_the_ids_and_refreshes_dense_and_terms(index, world) -> None:
    pdf = make_pdf_bytes("persist-rerun")
    doc_id = world.document(pdf=pdf)
    world.job(doc_id)
    deps = make_deps(doc_id, pdf, index=index, cache=EmbedCache())
    assert worker.main([], environ=ENV, deps=deps) == 0
    before = snapshot(doc_id)
    calls = deps.embedder.calls

    zero = "[" + ",".join(["0"] * DIMENSION) + "]"
    with psycopg.connect(DATABASE_URL, autocommit=True) as db:
        db.execute(
            "UPDATE public.chunks SET dense = %s::extensions.halfvec WHERE doc_id = %s", (zero, doc_id)
        )
        db.execute(
            "UPDATE public.chunk_terms SET dl = 1, counts = '{\"1\": 1}' "
            "WHERE chunk_id IN (SELECT chunk_id FROM public.chunks WHERE doc_id = %s)",
            (doc_id,),
        )
    assert snapshot(doc_id)[0] != before[0]

    world.job(doc_id)
    assert worker.main([], environ=ENV, deps=deps) == 0

    assert deps.embedder.calls == calls  # the shared text-hash cache served every vector
    assert len(chunks(doc_id)) == 2
    assert snapshot(doc_id) == before


def test_a_second_connection_sees_the_chunks_before_the_first_point(index, world) -> None:
    spy = ChunkPresenceSpy(index)
    pdf = make_pdf_bytes("persist-before-index")
    doc_id = world.document(pdf=pdf)
    world.job(doc_id)

    assert run_worker(doc_id, pdf, index=spy) == 0

    assert spy.seen == (2, 2)


def test_a_worker_level_persist_failure_records_the_persist_stage(index, world, monkeypatch) -> None:
    def boom(*args, **kwargs):
        raise IngestFailure(PERSIST_FAILED, "persist injected", {"injected": True})

    monkeypatch.setattr(worker, "run_persist", boom)
    pdf = make_pdf_bytes("persist-fail")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)

    assert run_worker(doc_id, pdf, index=index) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == ("failed", "persist", PERSIST_FAILED)
    assert row["detail"] == {"reason": "persist injected", "injected": True}
    assert chunks(doc_id) == []
    assert point_count(index) == 0
