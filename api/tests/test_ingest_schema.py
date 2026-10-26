"""Migration 0006 pinned: ingest_jobs/doc_events shape, checks, RLS, indexes, no FKs.

Reuses ``test_corpus_schema``'s throwaway-schema migration fixture and its rolled-back
connection; every statement here is undone at test end.
"""

from __future__ import annotations

import uuid
from datetime import datetime

import psycopg
import pytest
from psycopg import errors

# Reused fixtures: DATABASE_URL guard, Supabase stub roles, throwaway schema, migrated DB,
# rolled-back connection (the ingest tables are public-qualified, like the corpus tables).
from test_corpus_schema import _doc, conn, dimension, migrated  # noqa: F401
from test_migrations import _require_database, _supabase_stub, schema  # noqa: F401

TABLE_COLUMNS = {
    "ingest_jobs": {
        "job_id", "doc_id", "state", "stage", "progress", "failure_code", "detail",
        "heartbeat_at", "lease_expires_at", "attempts", "created_at", "updated_at",
        "test_questions", "replaces_doc_id", "succeeds_law_id", "succeeds_expiry_date",
    },
    "doc_events": {"event_id", "doc_id", "event_type", "actor", "payload", "created_at"},
    "doc_search_checks": {
        "check_id", "doc_id", "question", "expected_article", "hit_before", "hit_after",
        "rank_before", "rank_after", "status", "summary_hits", "summary_total", "checked_at",
    },
}


def _fails(conn: psycopg.Connection, exc: type[Exception], sql: str, params=()) -> None:
    with pytest.raises(exc):
        with conn.transaction():
            conn.execute(sql, params)


def _job(conn: psycopg.Connection, **over) -> uuid.UUID:
    row = {"doc_id": uuid.uuid4(), **over}
    columns = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    return conn.execute(
        f"INSERT INTO public.ingest_jobs ({columns}) VALUES ({marks}) RETURNING job_id",
        tuple(row.values()),
    ).fetchone()[0]


def _event(conn: psycopg.Connection, **over) -> int:
    row = {"doc_id": uuid.uuid4(), "event_type": "chunk_merge", **over}
    columns = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    return conn.execute(
        f"INSERT INTO public.doc_events ({columns}) VALUES ({marks}) RETURNING event_id",
        tuple(row.values()),
    ).fetchone()[0]


# --------------------------------------------------------------------------- #
# Shape
# --------------------------------------------------------------------------- #
def test_column_sets_equal_the_migration(conn: psycopg.Connection) -> None:
    rows = conn.execute(
        "SELECT table_name, column_name FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = ANY(%s)",
        (list(TABLE_COLUMNS),),
    ).fetchall()
    actual: dict[str, set[str]] = {}
    for table, column in rows:
        actual.setdefault(table, set()).add(column)
    assert actual == TABLE_COLUMNS


def test_event_id_is_a_generated_always_identity(conn: psycopg.Connection) -> None:
    row = conn.execute(
        "SELECT is_identity, identity_generation FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = 'doc_events' AND column_name = 'event_id'"
    ).fetchone()
    assert row == ("YES", "ALWAYS")


def test_check_id_is_a_generated_always_identity(conn: psycopg.Connection) -> None:
    row = conn.execute(
        "SELECT is_identity, identity_generation FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = 'doc_search_checks' "
        "AND column_name = 'check_id'"
    ).fetchone()
    assert row == ("YES", "ALWAYS")


def test_column_defaults(conn: psycopg.Connection) -> None:
    job_id = _job(conn)
    row = conn.execute(
        "SELECT state, attempts, created_at, updated_at FROM public.ingest_jobs WHERE job_id = %s",
        (job_id,),
    ).fetchone()
    assert row[0] == "queued" and row[1] == 0
    assert isinstance(row[2], datetime) and isinstance(row[3], datetime)
    event = conn.execute(
        "INSERT INTO public.doc_events (doc_id, event_type) VALUES (%s, 'chunk_merge') "
        "RETURNING payload",
        (uuid.uuid4(),),
    ).fetchone()
    assert event[0] == {}


# --------------------------------------------------------------------------- #
# Checks
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("state", ["queued", "running", "done", "failed"])
def test_state_check_accepts_the_four_values(conn: psycopg.Connection, state: str) -> None:
    _job(conn, state=state)


@pytest.mark.parametrize("state", ["pending", "DONE", "running ", ""])
def test_state_check_rejects_anything_else(conn: psycopg.Connection, state: str) -> None:
    _fails(conn, errors.CheckViolation, "INSERT INTO public.ingest_jobs (doc_id, state) VALUES (%s, %s)",
           (uuid.uuid4(), state))


@pytest.mark.parametrize("progress", [0, 50, 100])
def test_progress_check_accepts_0_to_100(conn: psycopg.Connection, progress: int) -> None:
    _job(conn, progress=progress)


@pytest.mark.parametrize("progress", [-1, 101])
def test_progress_check_rejects_out_of_range(conn: psycopg.Connection, progress: int) -> None:
    _fails(conn, errors.CheckViolation,
           "INSERT INTO public.ingest_jobs (doc_id, progress) VALUES (%s, %s)",
           (uuid.uuid4(), progress))


@pytest.mark.parametrize("status", ["stable", "warn"])
def test_doc_search_checks_status_check_accepts_the_two_values(
    conn: psycopg.Connection, status: str
) -> None:
    conn.execute(
        "INSERT INTO public.doc_search_checks (doc_id, question, expected_article, "
        "hit_before, hit_after, status, summary_hits, summary_total) "
        "VALUES (%s, 'q', '1', true, true, %s, 1, 1)",
        (_doc(conn), status),
    )


@pytest.mark.parametrize("status", ["ok", "STABLE", "warn ", ""])
def test_doc_search_checks_status_check_rejects_anything_else(
    conn: psycopg.Connection, status: str
) -> None:
    _fails(
        conn,
        errors.CheckViolation,
        "INSERT INTO public.doc_search_checks (doc_id, question, expected_article, "
        "hit_before, hit_after, status, summary_hits, summary_total) "
        "VALUES (%s, 'q', '1', true, true, %s, 1, 1)",
        (_doc(conn), status),
    )


# --------------------------------------------------------------------------- #
# RLS and privileges
# --------------------------------------------------------------------------- #
def test_rls_is_enabled_with_no_client_policies(conn: psycopg.Connection) -> None:
    rows = conn.execute(
        "SELECT c.relname, c.relrowsecurity FROM pg_class c "
        "JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'public' "
        "AND c.relname IN ('ingest_jobs', 'doc_events', 'doc_search_checks')"
    ).fetchall()
    assert sorted(rows) == [
        ("doc_events", True),
        ("doc_search_checks", True),
        ("ingest_jobs", True),
    ]
    policies = conn.execute(
        "SELECT count(*) FROM pg_policies WHERE schemaname = 'public' "
        "AND tablename IN ('ingest_jobs', 'doc_events', 'doc_search_checks')"
    ).fetchone()[0]
    assert policies == 0


@pytest.mark.parametrize("role", ["anon", "authenticated"])
@pytest.mark.parametrize("table", ["ingest_jobs", "doc_events", "doc_search_checks"])
def test_client_roles_have_no_table_privilege(conn: psycopg.Connection, role: str, table: str) -> None:
    row = conn.execute("SELECT has_table_privilege(%s, %s, 'SELECT,INSERT,UPDATE,DELETE')",
                       (role, f"public.{table}")).fetchone()
    assert row == (False,)


@pytest.mark.parametrize("role", ["anon", "authenticated"])
@pytest.mark.parametrize(
    "sequence",
    ["public.doc_events_event_id_seq", "public.doc_search_checks_check_id_seq"],
)
def test_client_roles_have_no_sequence_privilege(
    conn: psycopg.Connection, role: str, sequence: str
) -> None:
    row = conn.execute(
        "SELECT has_sequence_privilege(%s, %s, 'USAGE,SELECT,UPDATE')", (role, sequence)
    ).fetchone()
    assert row == (False,)


@pytest.mark.parametrize("role", ["anon", "authenticated"])
def test_client_roles_cannot_read_the_tables(conn: psycopg.Connection, role: str) -> None:
    conn.execute(f"SET ROLE {role}")
    try:
        for table in ("ingest_jobs", "doc_events", "doc_search_checks"):
            with pytest.raises(errors.InsufficientPrivilege):
                with conn.transaction():
                    conn.execute(f"SELECT * FROM public.{table}")
    finally:
        conn.execute("RESET ROLE")


# --------------------------------------------------------------------------- #
# Indexes and FKs
# --------------------------------------------------------------------------- #
def test_claim_and_doc_id_indexes_exist(conn: psycopg.Connection) -> None:
    rows = dict(
        conn.execute(
            "SELECT indexname, indexdef FROM pg_indexes "
            "WHERE schemaname = 'public' AND tablename IN ('ingest_jobs', 'doc_events')"
        ).fetchall()
    )
    assert "ingest_jobs_queued_created_at_idx" in rows
    assert "WHERE (state = 'queued'::text)" in rows["ingest_jobs_queued_created_at_idx"]
    assert "ingest_jobs_running_lease_expires_at_idx" in rows
    assert "WHERE (state = 'running'::text)" in rows["ingest_jobs_running_lease_expires_at_idx"]
    assert "ingest_jobs_doc_id_idx" in rows
    assert "doc_events_doc_id_idx" in rows
    assert "doc_id" in rows["ingest_jobs_doc_id_idx"]
    assert "doc_id" in rows["doc_events_doc_id_idx"]


def test_the_new_tables_have_no_foreign_keys(conn: psycopg.Connection) -> None:
    count = conn.execute(
        "SELECT count(*) FROM pg_constraint WHERE contype = 'f' "
        "AND conrelid IN ('public.ingest_jobs'::regclass, 'public.doc_events'::regclass)"
    ).fetchone()[0]
    assert count == 0


def test_rows_for_an_unknown_document_are_accepted(conn: psycopg.Connection) -> None:
    doc_id = uuid.uuid4()
    assert _job(conn, doc_id=doc_id) is not None
    assert _event(conn, doc_id=doc_id) is not None


def test_timestamps_are_timezone_aware(conn: psycopg.Connection) -> None:
    job_id = _job(conn)
    row = conn.execute(
        "SELECT created_at, updated_at FROM public.ingest_jobs WHERE job_id = %s", (job_id,)
    ).fetchone()
    assert all(value.tzinfo is not None for value in row)
    assert row[0] <= row[1]
