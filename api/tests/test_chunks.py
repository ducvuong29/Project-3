"""Story 3.3a: chunk hydration from Supabase (in-memory, fake SQL and real DB)."""

from __future__ import annotations

import os
import uuid
from dataclasses import FrozenInstanceError
from datetime import date
from uuid import uuid4

import psycopg
import pytest

from rag.chunks import HydratedChunk, InMemoryChunkStore, PostgresChunkStore

# Reused migration helpers (no autouse import: the unit tests below never need a DB).
from test_migrations import MIGRATIONS_DIR, _run_migrate, _STUB_SQL

DATABASE_URL = os.environ.get("DATABASE_URL")


def make_chunk(**overrides) -> HydratedChunk:
    values = dict(
        chunk_id=uuid4(),
        doc_id=uuid4(),
        text="Điều 15. Nội dung.",
        article_ids=("15",),
        article_title="Thừa kế",
        start_page=1,
        end_page=2,
        law_id="91/2015/QH13",
        title_vi="Bộ luật Dân sự",
        source_file="bo-luat-dan-su.pdf",
        effective_date=date(2017, 1, 1),
        expiry_date=None,
    )
    values.update(overrides)
    return HydratedChunk(**values)


class FakeConnection:
    """Records execute() calls and returns canned rows; enough for the row mapping."""

    def __init__(self, rows=()) -> None:
        self.rows = list(rows)
        self.calls: list[tuple[str, object]] = []

    def execute(self, sql, params):
        self.calls.append((sql, params))
        return self

    def fetchall(self):
        return list(self.rows)


def test_hydrated_chunk_is_frozen() -> None:
    chunk = make_chunk()
    with pytest.raises(FrozenInstanceError):
        chunk.text = "changed"  # type: ignore[misc]


def test_in_memory_store_returns_only_the_wanted_ids() -> None:
    first, second, other = make_chunk(), make_chunk(), make_chunk()
    store = InMemoryChunkStore([first, second, other])

    fetched = store.fetch(iter([first.chunk_id, second.chunk_id, first.chunk_id]))

    assert fetched == {first.chunk_id: first, second.chunk_id: second}
    assert store.fetch([uuid4()]) == {}
    assert store.fetch([]) == {}


def test_postgres_store_short_circuits_an_empty_request() -> None:
    conn = FakeConnection()
    assert PostgresChunkStore(conn).fetch([]) == {}
    assert conn.calls == []


def test_postgres_store_dedupes_ids_and_parameterizes_the_join() -> None:
    first, second = uuid4(), uuid4()
    conn = FakeConnection()
    PostgresChunkStore(conn).fetch(iter([first, second, first]))

    assert len(conn.calls) == 1
    sql, params = conn.calls[0]
    assert "JOIN public.documents" in sql
    assert "c.chunk_id = ANY(%s)" in sql
    assert params == ([first, second],)


def test_postgres_store_maps_the_joined_row() -> None:
    chunk = make_chunk(article_ids=("15", "16"), expiry_date=date(2030, 12, 31), pages_unindexed=3)
    row = (
        chunk.chunk_id,
        chunk.doc_id,
        chunk.text,
        ["15", "16"],
        chunk.article_title,
        chunk.start_page,
        chunk.end_page,
        chunk.law_id,
        chunk.title_vi,
        chunk.source_file,
        chunk.effective_date,
        chunk.expiry_date,
        chunk.pages_unindexed,
    )
    fetched = PostgresChunkStore(FakeConnection([row])).fetch([chunk.chunk_id])

    assert fetched == {chunk.chunk_id: chunk}
    assert fetched[chunk.chunk_id].article_ids == ("15", "16")
    assert fetched[chunk.chunk_id].pages_unindexed == 3


def test_postgres_store_keeps_the_last_duplicate_row() -> None:
    chunk = make_chunk()
    first = (chunk.chunk_id, uuid.uuid4(), "old", ["1"], "", 1, 1, "L", "T", "", date(2020, 1, 1), None, 0)
    second = (
        chunk.chunk_id,
        chunk.doc_id,
        chunk.text,
        ["15"],
        chunk.article_title,
        chunk.start_page,
        chunk.end_page,
        chunk.law_id,
        chunk.title_vi,
        chunk.source_file,
        chunk.effective_date,
        chunk.expiry_date,
        chunk.pages_unindexed,
    )
    fetched = PostgresChunkStore(FakeConnection([first, second])).fetch([chunk.chunk_id])

    assert len(fetched) == 1
    assert fetched[chunk.chunk_id] == chunk


@pytest.fixture()
def migrated_database():
    """Apply the migrations once (public schema) so the real-DB test can run."""
    if not DATABASE_URL:
        pytest.skip("DATABASE_URL is not set; skipping the real-DB hydration test")
    ledger = f"chunks_test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        conn.execute(_STUB_SQL)
        conn.execute(f'CREATE SCHEMA "{ledger}"')
    try:
        result = _run_migrate(MIGRATIONS_DIR, ledger)
        assert result.returncode == 0, result.stderr
        yield
    finally:
        with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
            conn.execute(f'DROP SCHEMA IF EXISTS "{ledger}" CASCADE')


@pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL is not set")
def test_postgres_store_round_trips_against_a_real_database(migrated_database) -> None:
    doc_id, chunk_id = uuid4(), uuid4()
    null_source_doc_id, null_source_chunk_id = uuid4(), uuid4()
    dense = "[" + ",".join(["0"] * 1024) + "]"
    inserted_law = f"TEST/{uuid.uuid4().hex[:12]}"
    with psycopg.connect(DATABASE_URL) as conn:
        try:
            conn.execute(
                """
                INSERT INTO public.documents
                    (doc_id, law_id, source_file, title_vi, domain, doc_type,
                     issued_date, effective_date, expiry_date, content_hash, pages_unindexed, pages_unindexed_pages)
                VALUES (%s, %s, %s, %s, 'dan_su', 'luat', %s, %s, %s, %s, 3, '{1,2,3}')
                """,
                (
                    doc_id, inserted_law, "bo-luat-dan-su.pdf", "Bộ luật Dân sự",
                    date(2015, 11, 24), date(2017, 1, 1), date(2030, 12, 31),
                    uuid.uuid4().hex,
                ),
            )
            conn.execute(
                """
                INSERT INTO public.documents
                    (doc_id, law_id, source_file, title_vi, domain, doc_type,
                     issued_date, effective_date, content_hash)
                VALUES (%s, %s, NULL, %s, 'dan_su', 'luat', %s, %s, %s)
                """,
                (
                    null_source_doc_id, f"TEST/{uuid.uuid4().hex[:12]}",
                    "Luật không nguồn", date(2015, 11, 24), date(2017, 1, 1),
                    uuid.uuid4().hex,
                ),
            )
            for cid, did, text, article_ids, title in (
                (chunk_id, doc_id, "Điều 15. Quyền thừa kế.", ["15", "16"], "Thừa kế"),
                (null_source_chunk_id, null_source_doc_id, "Điều 1. Phạm vi.", ["1"], ""),
            ):
                conn.execute(
                    """
                    INSERT INTO public.chunks
                        (chunk_id, doc_id, layout, ordinal, article_ids, breadcrumb,
                         article_title, text, start_page, end_page, dense)
                    VALUES (%s, %s, 'fixed', 0, %s, '', %s, %s, 3, 4,
                            %s::extensions.halfvec)
                    """,
                    (cid, did, article_ids, title, text, dense),
                )

            store = PostgresChunkStore(conn)
            fetched = store.fetch([chunk_id, uuid4(), chunk_id, null_source_chunk_id])

            assert set(fetched) == {chunk_id, null_source_chunk_id}
            chunk = fetched[chunk_id]
            assert chunk.doc_id == doc_id
            assert chunk.text == "Điều 15. Quyền thừa kế."
            assert chunk.article_ids == ("15", "16")
            assert chunk.article_title == "Thừa kế"
            assert (chunk.start_page, chunk.end_page) == (3, 4)
            assert chunk.law_id == inserted_law
            assert chunk.title_vi == "Bộ luật Dân sự"
            assert chunk.source_file == "bo-luat-dan-su.pdf"
            assert chunk.effective_date == date(2017, 1, 1)
            assert chunk.expiry_date == date(2030, 12, 31)
            assert chunk.pages_unindexed == 3
            assert fetched[null_source_chunk_id].source_file == ""
            assert fetched[null_source_chunk_id].expiry_date is None
            assert store.fetch([]) == {}
        finally:
            conn.rollback()
