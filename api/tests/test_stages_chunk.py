"""Chunk stage layout matrix (AC 8): upload default vs the seed set, deterministic ids."""

from __future__ import annotations

import uuid
from collections import Counter

import psycopg

from rag.ingest import worker
from rag.ingest.parse import IngestFailure
from rag.ingest.stages import CHUNK_FAILED, DEFAULT_LAYOUTS, SEED_LAYOUTS, distinct_layouts

from test_worker_smoke import (  # noqa: F401 - fixtures
    DATABASE_URL,
    TITLE,
    chunks,
    chunk_terms,
    conn,
    index,
    job_row,
    make_pdf_bytes,
    public_schema,
    run_worker,
    world,
)


def rows_by_layout(doc_id: uuid.UUID) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = {}
    for row in chunks(doc_id):
        grouped.setdefault(row["layout"], []).append(row)
    return grouped


def term_pairs(doc_id: uuid.UUID) -> set[tuple[str, str]]:
    with psycopg.connect(DATABASE_URL) as conn:
        rows = conn.execute(
            "SELECT c.layout, t.tokenizer FROM public.chunk_terms t "
            "JOIN public.chunks c ON c.chunk_id = t.chunk_id WHERE c.doc_id = %s",
            (doc_id,),
        ).fetchall()
    return set(rows)


def test_the_seed_layout_list_has_one_entry_per_distinct_layout() -> None:
    assert distinct_layouts(SEED_LAYOUTS) == ("fixed", "article", "article_bc")
    assert distinct_layouts(DEFAULT_LAYOUTS) == ("article_bc",)


def test_the_upload_default_builds_only_article_bc_word(index, world) -> None:
    pdf = make_pdf_bytes("chunk-default")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)

    assert run_worker(doc_id, pdf, index=index) == 0

    grouped = rows_by_layout(doc_id)
    assert set(grouped) == {"article_bc"}
    rows = grouped["article_bc"]
    assert [row["ordinal"] for row in rows] == [0, 1]
    assert all(row["breadcrumb"] == TITLE for row in rows)
    assert [row["chunk_id"] for row in rows] == [
        uuid.uuid5(doc_id, f"article_bc:{ordinal}") for ordinal in (0, 1)
    ]
    assert term_pairs(doc_id) == {("article_bc", "word")}
    assert job_row(job_id)["state"] == "done"


def test_the_seed_set_builds_every_layout_and_tokenizer_pair(index, world) -> None:
    pdf = make_pdf_bytes("chunk-seed")
    doc_id = world.document(pdf=pdf)
    world.job(doc_id)

    assert run_worker(doc_id, pdf, index=index, layouts=SEED_LAYOUTS) == 0

    grouped = rows_by_layout(doc_id)
    assert set(grouped) == {"fixed", "article", "article_bc"}
    assert [len(grouped[layout]) for layout in ("fixed", "article", "article_bc")] == [1, 2, 2]
    assert all(row["breadcrumb"] == "" for row in grouped["fixed"] + grouped["article"])
    assert all(row["breadcrumb"] == TITLE for row in grouped["article_bc"])

    assert term_pairs(doc_id) == {
        ("fixed", "word"),
        ("article", "word"),
        ("article_bc", "word"),
        ("article_bc", "syllable"),
    }


def test_every_layout_chunk_id_is_the_deterministic_uuid5(index, world) -> None:
    pdf = make_pdf_bytes("chunk-ids")
    doc_id = world.document(pdf=pdf)
    world.job(doc_id)
    assert run_worker(doc_id, pdf, index=index, layouts=SEED_LAYOUTS) == 0

    rows = chunks(doc_id)
    assert len(rows) == 5
    for row in rows:
        assert row["chunk_id"] == uuid.uuid5(doc_id, f"{row['layout']}:{row['ordinal']}")


def test_a_worker_level_chunk_failure_records_the_chunk_stage(index, world, monkeypatch) -> None:
    def boom(*args, **kwargs):
        raise IngestFailure(CHUNK_FAILED, "chunk injected", {"injected": True})

    monkeypatch.setattr(worker, "run_chunk", boom)
    pdf = make_pdf_bytes("chunk-fail")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)

    assert run_worker(doc_id, pdf, index=index) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == ("failed", "chunk", CHUNK_FAILED)
    assert row["detail"] == {"reason": "chunk injected", "injected": True}
    assert chunks(doc_id) == []


def test_each_chunk_has_the_term_rows_its_layout_asks_for(index, world) -> None:
    pdf = make_pdf_bytes("chunk-terms")
    doc_id = world.document(pdf=pdf)
    world.job(doc_id)
    assert run_worker(doc_id, pdf, index=index, layouts=SEED_LAYOUTS) == 0

    layout_of = {row["chunk_id"]: row["layout"] for row in chunks(doc_id)}
    per_layout = Counter(layout_of[row["chunk_id"]] for row in chunk_terms(doc_id))
    # article_bc has two chunks and two tokenizers; fixed/article only the word one.
    assert per_layout == {"fixed": 1, "article": 2, "article_bc": 4}
