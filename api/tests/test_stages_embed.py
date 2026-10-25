"""Embed stage: batches of ``batch_size``, text-hash cache, 1 call + 2 retries (AC 10-11)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

import pytest

from adapters.embed.fake import FakeEmbedder
from config.models import load_models_config
from rag.ingest.chunk import Chunk
from rag.ingest.parse import IngestFailure
from rag.ingest.stages import EMBED_ATTEMPTS, EMBED_FAILED, EmbedCache, run_embed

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

DIMENSION = load_models_config().dimension


def make_chunk(ordinal: int, *, text: str | None = None, doc_id: uuid.UUID | None = None) -> Chunk:
    doc_id = doc_id or uuid.UUID(int=7)
    return Chunk(
        chunk_id=uuid.uuid5(doc_id, f"article_bc:{ordinal}"),
        doc_id=doc_id,
        layout="article_bc",
        ordinal=ordinal,
        article_ids=["1"],
        chapter_ids=[],
        breadcrumb="",
        article_title="",
        text=text if text is not None else f"Đoạn văn bản số {ordinal} cần nhúng.",
        start_page=1,
        end_page=1,
    )


class RecordingEmbedder(FakeEmbedder):
    def __init__(self) -> None:
        super().__init__(DIMENSION)
        self.batch_sizes: list[int] = []

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        self.batch_sizes.append(len(texts))
        return super().embed(texts)


class ShortEmbedder:
    """Returns one vector for any batch (a vector-count mismatch)."""

    dimension = DIMENSION

    def __init__(self) -> None:
        self.calls = 0

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls += 1
        return [[0.0] * self.dimension]


def test_ten_chunks_in_batches_of_eight_make_exactly_two_calls() -> None:
    embedder = RecordingEmbedder()
    cache = EmbedCache()
    pieces = [make_chunk(ordinal) for ordinal in range(10)]

    dense = run_embed(pieces, embedder, cache, 8)

    assert sorted(embedder.batch_sizes) == [2, 8]
    assert len(cache) == 10
    assert set(dense) == {piece.chunk_id for piece in pieces}
    assert all(len(vector) == DIMENSION for vector in dense.values())


def test_a_second_run_with_the_same_cache_makes_no_calls() -> None:
    embedder = RecordingEmbedder()
    cache = EmbedCache()
    pieces = [make_chunk(ordinal) for ordinal in range(10)]
    first = run_embed(pieces, embedder, cache, 8)
    calls = embedder.calls

    second = run_embed(pieces, embedder, cache, 8)

    assert embedder.calls == calls
    assert second == first


def test_a_failing_embedder_is_tried_three_times_then_embed_failed() -> None:
    embedder = FakeEmbedder(DIMENSION, fail=True)

    with pytest.raises(IngestFailure) as info:
        run_embed([make_chunk(0), make_chunk(1)], embedder, EmbedCache(), 8)

    assert info.value.failure_code == EMBED_FAILED
    assert embedder.calls == EMBED_ATTEMPTS
    assert info.value.detail["attempts"] == EMBED_ATTEMPTS
    assert info.value.detail["batch_size"] == 2


def test_a_wrong_vector_count_is_embed_failed_after_three_attempts() -> None:
    embedder = ShortEmbedder()

    with pytest.raises(IngestFailure) as info:
        run_embed([make_chunk(0), make_chunk(1)], embedder, EmbedCache(), 8)

    assert info.value.failure_code == EMBED_FAILED
    assert embedder.calls == EMBED_ATTEMPTS
    assert "vector" in info.value.detail["error"]


def test_a_worker_level_embed_failure_records_the_embed_stage(index, world) -> None:
    pdf = make_pdf_bytes("embed-fail")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)
    embedder = FakeEmbedder(DIMENSION, fail=True)

    assert run_worker(doc_id, pdf, index=index, embedder=embedder) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == ("failed", "embed", EMBED_FAILED)
    assert row["detail"]["attempts"] == EMBED_ATTEMPTS
    assert embedder.calls == EMBED_ATTEMPTS
    assert chunks(doc_id) == []
    assert point_count(index) == 0
