"""Story 2.2a corpus schema against a real Postgres with pgvector (needs DATABASE_URL).

The tables are public-qualified, so they land in the shared ``public`` schema (migrations are
idempotent); RLS predicates are therefore called with ``schema="public"``.
"""

from __future__ import annotations

import json
import threading
import time
import uuid
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import psycopg
import pytest
from psycopg import errors

from config.models import load_models_config
from rag.ingest.vocab import term_ids
from testing import rls_matrix

# Reused fixtures: DATABASE_URL guard, Supabase stub roles, throwaway schema, migrations runner.
from test_migrations import (  # noqa: F401
    DATABASE_URL,
    MIGRATIONS_DIR,
    _require_database,
    _run_migrate,
    _supabase_stub,
    schema,
)

TABLES = (
    "documents", "chunks", "vocab", "chunk_terms", "corpus_versions",
    "corpus_version_docs", "upload_urls",
)
FIXTURE = Path(__file__).parent / "fixtures" / "corpus_schema_columns.json"


@pytest.fixture()
def dimension() -> int:
    """Loaded first: a models.yaml without ``dimension`` fails here, before any migration runs."""
    return load_models_config().dimension


@pytest.fixture()
def migrated(dimension: int, schema: str) -> str:  # noqa: F811
    result = _run_migrate(MIGRATIONS_DIR, schema)
    assert result.returncode == 0, result.stderr
    return schema


@pytest.fixture()
def conn(migrated: str) -> Iterator[psycopg.Connection]:
    """One transaction per test, rolled back; failing statements run in savepoints."""
    with psycopg.connect(DATABASE_URL) as c:
        yield c
        c.rollback()


def _fails(conn: psycopg.Connection, exc: type[Exception], sql: str, params=()) -> None:
    with pytest.raises(exc):
        with conn.transaction():
            conn.execute(sql, params)


def _doc(conn: psycopg.Connection, **over) -> uuid.UUID:
    row = {
        "law_id": f"L-{uuid.uuid4().hex[:8]}", "title_vi": "t", "domain": "dan_su", "doc_type": "luat",
        "issued_date": date(2014, 11, 24), "effective_date": date(2015, 7, 1),
        "content_hash": uuid.uuid4().hex, **over,
    }
    cols = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    return conn.execute(f"INSERT INTO public.documents ({cols}) VALUES ({marks}) RETURNING doc_id", tuple(row.values())).fetchone()[0]


def _vec(dim: int, hot: int = 0) -> str:
    return "[" + ",".join("1" if i == hot else "0" for i in range(dim)) + "]"


def _chunk(conn, doc_id, dim, *, layout="article_bc", ordinal=0, article_ids=("5",)):
    return conn.execute(
        "INSERT INTO public.chunks (chunk_id, doc_id, layout, ordinal, article_ids, text, start_page, end_page, dense) "
        "VALUES (%s, %s, %s, %s, %s, 'x', 1, 1, %s::extensions.halfvec) RETURNING chunk_id",
        (uuid.uuid4(), doc_id, layout, ordinal, list(article_ids), _vec(dim)),
    ).fetchone()[0]


# --------------------------------------------------------------------------- #
# Shape
# --------------------------------------------------------------------------- #
def test_column_sets_equal_the_fixture(conn: psycopg.Connection) -> None:
    rows = conn.execute(
        "SELECT table_name, column_name FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = ANY(%s)",
        (list(TABLES),),
    ).fetchall()
    actual: dict[str, list[str]] = {}
    for table, column in rows:
        actual.setdefault(table, []).append(column)
    assert {t: sorted(c) for t, c in actual.items()} == json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_dense_column_is_halfvec_of_the_configured_dimension(conn: psycopg.Connection, dimension: int) -> None:
    (rendered,) = conn.execute(
        "SELECT format_type(atttypid, atttypmod) FROM pg_attribute "
        "WHERE attrelid = 'public.chunks'::regclass AND attname = 'dense'"
    ).fetchone()
    assert rendered.removeprefix("extensions.") == f"halfvec({dimension})"


# --------------------------------------------------------------------------- #
# documents
# --------------------------------------------------------------------------- #
def test_document_status_accepts_the_three_values_and_rejects_failed(conn: psycopg.Connection) -> None:
    for status in ("processing", "ready", "replaced"):
        _doc(conn, status=status)
    _fails(conn, errors.CheckViolation,
           "INSERT INTO public.documents (law_id, title_vi, domain, doc_type, issued_date, effective_date, content_hash, status) "
           "VALUES ('x', 't', 'd', 'luat', '2020-01-01', '2020-01-01', 'h-failed', 'failed')")


def test_one_ready_live_document_per_law_id(conn: psycopg.Connection) -> None:
    _doc(conn, law_id="DUP/1", status="ready")
    _fails(conn, errors.UniqueViolation,
           "INSERT INTO public.documents (law_id, title_vi, domain, doc_type, issued_date, effective_date, content_hash, status) "
           "VALUES ('DUP/1', 't', 'd', 'luat', '2020-01-01', '2020-01-01', 'h-dup-law', 'ready')")
    # processing/replaced rows and a tombstoned ready row do not collide
    _doc(conn, law_id="DUP/1", status="processing")
    _doc(conn, law_id="DUP/1", status="replaced")
    conn.execute("UPDATE public.documents SET deleted_at = now() WHERE law_id = 'DUP/1' AND status = 'ready'")
    _doc(conn, law_id="DUP/1", status="ready")


def test_content_hash_is_unique_among_live_rows_only(conn: psycopg.Connection) -> None:
    first = _doc(conn, content_hash="same-bytes")
    _fails(conn, errors.UniqueViolation,
           "INSERT INTO public.documents (law_id, title_vi, domain, doc_type, issued_date, effective_date, content_hash) "
           "VALUES ('y', 't', 'd', 'luat', '2020-01-01', '2020-01-01', 'same-bytes')")
    conn.execute("UPDATE public.documents SET deleted_at = now() WHERE doc_id = %s", (first,))
    _doc(conn, content_hash="same-bytes")


def test_effective_date_is_required(conn: psycopg.Connection) -> None:
    # 0005 declares documents.effective_date NOT NULL; a null silently invalidates a document.
    _fails(conn, errors.NotNullViolation,
           "INSERT INTO public.documents (law_id, title_vi, domain, doc_type, issued_date, content_hash) "
           "VALUES ('n', 't', 'd', 'luat', '2020-01-01', 'h-null-effective')")


def test_documents_has_no_effective_status_column(conn: psycopg.Connection) -> None:
    assert conn.execute(
        "SELECT count(*) FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = 'documents' AND column_name = 'effective_status'"
    ).fetchone() == (0,)


def test_expiry_cannot_precede_effective_date(conn: psycopg.Connection) -> None:
    _doc(conn, effective_date=date(2020, 1, 1), expiry_date=date(2020, 1, 1))  # last day in force
    _doc(conn, expiry_date=None)
    _fails(conn, errors.CheckViolation,
           "INSERT INTO public.documents (law_id, title_vi, domain, doc_type, issued_date, effective_date, expiry_date, content_hash) "
           "VALUES ('z', 't', 'd', 'luat', '2020-01-01', '2020-01-02', '2020-01-01', 'h-exp')")


def test_pages_unindexed_must_match_the_page_list(conn: psycopg.Connection) -> None:
    _doc(conn, pages_unindexed=2, pages_unindexed_pages=[3, 9])
    _fails(conn, errors.CheckViolation,
           "INSERT INTO public.documents (law_id, title_vi, domain, doc_type, issued_date, effective_date, content_hash, "
           "pages_unindexed, pages_unindexed_pages) VALUES ('p', 't', 'd', 'luat', '2020-01-01', '2020-01-01', 'h-p', 1, '{}')")


def test_replaced_by_alone_does_not_need_an_expiry(conn: psycopg.Connection) -> None:
    _doc(conn, replaced_by="99/2020/QH14", expiry_date=None)


# --------------------------------------------------------------------------- #
# upload_urls (Story 2.6a)
# --------------------------------------------------------------------------- #
def test_upload_urls_pin_the_declaration_and_are_single_use(conn: psycopg.Connection) -> None:
    doc = uuid.uuid4()
    insert = (
        "INSERT INTO public.upload_urls "
        "(doc_id, file_name, file_size, content_hash, expires_at, created_by) "
        "VALUES (%s, 'a.pdf', 10, %s, now() + interval '2 hours', 'admin@example.com')"
    )
    conn.execute(insert, (doc, "ab" * 32))
    conn.execute("UPDATE public.upload_urls SET consumed_at = now() WHERE doc_id = %s", (doc,))
    assert conn.execute(
        "SELECT consumed_at IS NOT NULL FROM public.upload_urls WHERE doc_id = %s", (doc,)
    ).fetchone() == (True,)
    _fails(conn, errors.UniqueViolation, insert, (doc, "cd" * 32))
    _fails(conn, errors.NotNullViolation,
           "INSERT INTO public.upload_urls (doc_id, file_size, content_hash, expires_at, created_by) "
           "VALUES (%s, 10, %s, now(), 'x')", (uuid.uuid4(), "ef" * 32))
    _fails(conn, errors.NotNullViolation,
           "INSERT INTO public.upload_urls (doc_id, file_name, file_size, content_hash, created_by) "
           "VALUES (%s, 'a.pdf', 10, %s, 'x')", (uuid.uuid4(), "ef" * 32))


def test_documents_file_metadata_is_nullable_for_seeded_rows(conn: psycopg.Connection) -> None:
    doc = _doc(conn)
    assert conn.execute(
        "SELECT file_name, file_size FROM public.documents WHERE doc_id = %s", (doc,)
    ).fetchone() == (None, None)
    conn.execute(
        "UPDATE public.documents SET file_name = 'a.pdf', file_size = 42 WHERE doc_id = %s",
        (doc,),
    )


# --------------------------------------------------------------------------- #
# chunks / chunk_terms
# --------------------------------------------------------------------------- #
def test_chunk_constraints(conn: psycopg.Connection, dimension: int) -> None:
    doc = _doc(conn)
    chunk_id = _chunk(conn, doc, dimension)
    insert = ("INSERT INTO public.chunks (chunk_id, doc_id, layout, ordinal, article_ids, text, start_page, end_page, dense) "
              "VALUES (gen_random_uuid(), %s, %s, %s, %s, 'x', 1, 1, %s::extensions.halfvec)")
    vec = _vec(dimension)
    _fails(conn, errors.UniqueViolation, insert, (doc, "article_bc", 0, ["5"], vec))
    _fails(conn, errors.CheckViolation, insert, (doc, "weird", 1, ["5"], vec))
    _fails(conn, errors.CheckViolation, insert, (doc, "article_bc", -1, ["5"], vec))
    _fails(conn, errors.CheckViolation, insert, (doc, "article_bc", 2, [], vec))
    _fails(conn, errors.DataException, insert, (doc, "article_bc", 3, ["5"], _vec(dimension + 1)))
    page_insert = insert.replace("'x', 1, 1,", "'x', %s, %s,")
    _fails(conn, errors.CheckViolation, page_insert, (doc, "article_bc", 4, ["5"], 0, 1, vec))  # pages are 1-based
    _fails(conn, errors.CheckViolation, page_insert, (doc, "article_bc", 5, ["5"], 3, 2, vec))  # end before start
    conn.execute(page_insert, (doc, "article_bc", 6, ["5"], 2, 2, vec))
    _chunk(conn, doc, dimension, layout="article", ordinal=0)  # other layout, same ordinal
    assert conn.execute("SELECT count(*) FROM public.chunks WHERE chunk_id = %s", (chunk_id,)).fetchone() == (1,)


def test_chunks_and_terms_cascade_with_the_document(conn: psycopg.Connection, dimension: int) -> None:
    doc = _doc(conn)
    chunk_id = _chunk(conn, doc, dimension)
    conn.execute("INSERT INTO public.chunk_terms (chunk_id, tokenizer, dl, counts) VALUES (%s, 'word', 3, '{\"1\": 2}')", (chunk_id,))
    _fails(conn, errors.CheckViolation,
           "INSERT INTO public.chunk_terms (chunk_id, tokenizer, dl, counts) VALUES (%s, 'syllable', 3, '[1]')", (chunk_id,))
    conn.execute("DELETE FROM public.documents WHERE doc_id = %s", (doc,))
    assert conn.execute("SELECT count(*) FROM public.chunks WHERE chunk_id = %s", (chunk_id,)).fetchone() == (0,)
    assert conn.execute("SELECT count(*) FROM public.chunk_terms WHERE chunk_id = %s", (chunk_id,)).fetchone() == (0,)


# --------------------------------------------------------------------------- #
# corpus_versions / members
# --------------------------------------------------------------------------- #
def test_corpus_version_defaults_and_composite_key(conn: psycopg.Connection) -> None:
    conn.execute("INSERT INTO public.corpus_versions (name, layout, tokenizer) VALUES ('dev', 'article_bc', 'word')")
    assert conn.execute("SELECT k1, b, avgdl FROM public.corpus_versions WHERE name = 'dev'").fetchone() == (1.2, 0.75, 0.0)
    _fails(conn, errors.UniqueViolation,
           "INSERT INTO public.corpus_versions (name, layout, tokenizer) VALUES ('dev', 'article_bc', 'word')")
    conn.execute("INSERT INTO public.corpus_versions (name, layout, tokenizer) VALUES ('dev', 'article_bc', 'syllable')")


def test_version_members_restrict_document_deletion(conn: psycopg.Connection) -> None:
    member, free = _doc(conn), _doc(conn)
    conn.execute("INSERT INTO public.corpus_version_docs (name, doc_id) VALUES ('v1', %s)", (member,))
    _fails(conn, errors.ForeignKeyViolation, "DELETE FROM public.documents WHERE doc_id = %s", (member,))
    conn.execute("DELETE FROM public.documents WHERE doc_id = %s", (free,))


# --------------------------------------------------------------------------- #
# vocab ids
# --------------------------------------------------------------------------- #
def test_term_ids_are_stable_and_deduplicated(migrated: str) -> None:
    prefix = f"zz{uuid.uuid4().hex[:10]}"
    with psycopg.connect(DATABASE_URL, autocommit=True) as c:
        first = term_ids(c, "word", [f"{prefix}a", f"{prefix}b", f"{prefix}a"])
        assert set(first) == {f"{prefix}a", f"{prefix}b"} and len(set(first.values())) == 2
        again = term_ids(c, "word", [f"{prefix}b", f"{prefix}c"])
        assert again[f"{prefix}b"] == first[f"{prefix}b"]
        assert term_ids(c, "syllable", [f"{prefix}a"])[f"{prefix}a"] not in first.values()
        assert term_ids(c, "word", []) == {}
        c.execute("DELETE FROM public.vocab WHERE term LIKE %s", (prefix + "%",))


def test_rerunning_known_terms_does_not_advance_the_identity(migrated: str) -> None:
    prefix = f"zz{uuid.uuid4().hex[:10]}"
    terms = [f"{prefix}{i}" for i in range(5)]
    with psycopg.connect(DATABASE_URL, autocommit=True) as c:
        try:
            first = term_ids(c, "word", terms)
            before = c.execute("SELECT last_value FROM public.vocab_term_id_seq").fetchone()
            assert term_ids(c, "word", terms) == first
            assert c.execute("SELECT last_value FROM public.vocab_term_id_seq").fetchone() == before
        finally:
            c.execute("DELETE FROM public.vocab WHERE term LIKE %s", (prefix + "%",))


def test_term_ids_refuse_a_repeatable_read_transaction(migrated: str) -> None:
    with psycopg.connect(DATABASE_URL) as c:
        c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        with pytest.raises(RuntimeError, match="READ COMMITTED"):
            term_ids(c, "word", ["x"])


def test_concurrent_callers_with_overlapping_new_terms_agree_on_one_id(migrated: str) -> None:
    prefix = f"zz{uuid.uuid4().hex[:10]}"
    shared = [f"{prefix}{i}" for i in range(20)]
    results: dict[str, dict[str, int]] = {}
    barrier = threading.Barrier(2)

    def worker(name: str, terms: list[str]) -> None:
        with psycopg.connect(DATABASE_URL) as c:
            barrier.wait()
            results[name] = term_ids(c, "word", terms)
            c.commit()

    own_a, own_b = [f"{prefix}a{i}" for i in range(5)], [f"{prefix}b{i}" for i in range(5)]
    threads = [
        threading.Thread(target=worker, args=("a", shared + own_a)),
        threading.Thread(target=worker, args=("b", list(reversed(shared)) + own_b)),
    ]
    try:
        for t in threads:
            t.start()
        for t in threads:
            t.join(30)
        assert set(results) == {"a", "b"}
        assert {t: results["a"][t] for t in shared} == {t: results["b"][t] for t in shared}
        with psycopg.connect(DATABASE_URL, autocommit=True) as c:
            rows = c.execute("SELECT term, count(*), count(DISTINCT term_id) FROM public.vocab WHERE term LIKE %s GROUP BY term", (prefix + "%",)).fetchall()
        assert len(rows) == 30 and all(n == 1 and d == 1 for _, n, d in rows)
    finally:
        with psycopg.connect(DATABASE_URL, autocommit=True) as c:
            c.execute("DELETE FROM public.vocab WHERE term LIKE %s", (prefix + "%",))


def test_a_caller_waiting_on_an_uncommitted_insert_sees_the_committed_id(migrated: str) -> None:
    term = f"zz{uuid.uuid4().hex[:10]}"
    outcome: dict[str, int] = {}
    holder = psycopg.connect(DATABASE_URL)
    try:
        held = term_ids(holder, "word", [term])  # inserted, not yet committed

        def waiter() -> None:
            with psycopg.connect(DATABASE_URL) as c:
                outcome.update(term_ids(c, "word", [term]))
                c.commit()

        t = threading.Thread(target=waiter)
        t.start()
        time.sleep(0.5)
        assert t.is_alive(), "waiter should block on the uncommitted row"
        holder.commit()
        t.join(30)
        assert outcome == held
    finally:
        holder.close()
        with psycopg.connect(DATABASE_URL, autocommit=True) as c:
            c.execute("DELETE FROM public.vocab WHERE term = %s", (term,))


# --------------------------------------------------------------------------- #
# RLS and client privileges
# --------------------------------------------------------------------------- #
def test_new_tables_have_rls_and_no_policies(conn: psycopg.Connection) -> None:
    assert set(rls_matrix.tables_without_rls(conn, "public")) & set(TABLES) == set()
    assert not [p for p in rls_matrix.client_policies_outside(conn, "public") if p.split(".")[0] in TABLES]
    count = conn.execute("SELECT count(*) FROM pg_policies WHERE schemaname = 'public' AND tablename = ANY(%s)", (list(TABLES),)).fetchone()
    assert count == (0,)


@pytest.mark.parametrize("role", ["anon", "authenticated"])
def test_client_roles_are_denied_on_tables_and_the_sequence(conn: psycopg.Connection, role: str) -> None:
    for table in TABLES:
        for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE"):
            assert conn.execute("SELECT has_table_privilege(%s, %s, %s)", (role, f"public.{table}", privilege)).fetchone() == (False,)
    assert conn.execute("SELECT has_sequence_privilege(%s, 'public.vocab_term_id_seq', 'USAGE')", (role,)).fetchone() == (False,)
    conn.execute(f"SET LOCAL ROLE {role}")
    for table in TABLES:
        _fails(conn, errors.InsufficientPrivilege, f"SELECT * FROM public.{table}")
    _fails(conn, errors.InsufficientPrivilege, "SELECT nextval('public.vocab_term_id_seq')")
