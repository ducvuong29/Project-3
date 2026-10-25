"""Tokenize stage: ``rag.text.tokenize``, append-only vocab, chunk_terms rows (AC 9)."""

from __future__ import annotations

import uuid
from collections import Counter

import psycopg

from rag.ingest import stages, worker
from rag.ingest.chunk import Chunk
from rag.ingest.parse import IngestFailure
from rag.ingest.stages import TOKENIZE_FAILED, run_tokenize
from rag.text import tokenize as real_tokenize

from test_worker_smoke import (  # noqa: F401 - fixtures
    DATABASE_URL,
    chunk_terms,
    chunks,
    conn,
    index,
    job_row,
    make_pdf_bytes,
    public_schema,
    run_worker,
    world,
)


def embedded_text(row: dict) -> str:
    return f"{row['breadcrumb']}\n{row['text']}" if row["breadcrumb"] else row["text"]


def vocab(tokenizer: str) -> dict[str, int]:
    with psycopg.connect(DATABASE_URL) as conn:
        return dict(
            conn.execute(
                "SELECT term, term_id FROM public.vocab WHERE tokenizer = %s", (tokenizer,)
            ).fetchall()
        )


def test_it_calls_rag_text_tokenize_on_every_chunks_embedded_text(index, world, monkeypatch) -> None:
    calls: list[tuple[str, str]] = []

    def spy(text: str, tokenizer: str) -> list[str]:
        calls.append((text, tokenizer))
        return real_tokenize(text, tokenizer)

    monkeypatch.setattr(stages, "tokenize", spy)
    pdf = make_pdf_bytes("tokenize-spy")
    doc_id = world.document(pdf=pdf)
    world.job(doc_id)

    assert run_worker(doc_id, pdf, index=index) == 0

    expected = [(embedded_text(row), "word") for row in chunks(doc_id)]
    assert len(expected) == 2
    assert Counter(calls) == Counter(expected)


def test_the_vocab_is_append_only_across_a_rerun(index, world) -> None:
    pdf = make_pdf_bytes("tokenize-vocab")
    doc_id = world.document(pdf=pdf)
    world.job(doc_id)
    assert run_worker(doc_id, pdf, index=index) == 0
    before = vocab("word")
    assert before

    world.job(doc_id)
    assert run_worker(doc_id, pdf, index=index) == 0

    assert vocab("word") == before


def test_chunk_terms_rows_carry_tokenizer_dl_and_term_counts(index, world) -> None:
    pdf = make_pdf_bytes("tokenize-terms")
    doc_id = world.document(pdf=pdf)
    world.job(doc_id)
    assert run_worker(doc_id, pdf, index=index) == 0

    terms = vocab("word")
    rows = {row["chunk_id"]: row for row in chunks(doc_id)}
    term_rows = chunk_terms(doc_id)
    assert len(term_rows) == 2
    for term_row in term_rows:
        assert term_row["tokenizer"] == "word"
        tokens = real_tokenize(embedded_text(rows[term_row["chunk_id"]]), "word")
        assert term_row["dl"] == len(tokens)
        expected = Counter(str(terms[token]) for token in tokens)
        assert term_row["counts"] == dict(expected)


def test_a_worker_level_tokenize_failure_records_the_tokenize_stage(index, world, monkeypatch) -> None:
    def boom(*args, **kwargs):
        raise IngestFailure(TOKENIZE_FAILED, "tokenize injected", {"injected": True})

    monkeypatch.setattr(worker, "run_tokenize", boom)
    pdf = make_pdf_bytes("tokenize-fail")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)

    assert run_worker(doc_id, pdf, index=index) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == (
        "failed", "tokenize", TOKENIZE_FAILED,
    )
    assert row["detail"] == {"reason": "tokenize injected", "injected": True}
    assert chunks(doc_id) == []
    assert chunk_terms(doc_id) == []


def test_the_syllable_tokenizer_builds_its_own_vocab(conn) -> None:
    doc_id = uuid.uuid4()
    piece = Chunk(
        chunk_id=uuid.uuid5(doc_id, "article_bc:0"),
        doc_id=doc_id,
        layout="article_bc",
        ordinal=0,
        article_ids=["1"],
        chapter_ids=[],
        breadcrumb="Luật thử nghiệm",
        article_title="Phạm vi",
        text="Điều này quy định về phạm vi điều chỉnh.",
        start_page=1,
        end_page=1,
    )

    [row] = run_tokenize(conn, {"article_bc": [piece]}, [("article_bc", "syllable")])

    tokens = real_tokenize(piece.embedded_text, "syllable")
    assert row.chunk_id == piece.chunk_id
    assert row.tokenizer == "syllable"
    assert row.dl == len(tokens)
    ids = vocab("syllable")
    assert row.counts == dict(Counter(str(ids[token]) for token in tokens))
