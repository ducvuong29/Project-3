"""Idempotency and abort behavior of scripts/migrate.py (needs a real Postgres)."""

from __future__ import annotations

import os
import subprocess
import sys
import time
import json
import uuid
from collections.abc import Iterator
from datetime import date, datetime, timezone
from pathlib import Path

import psycopg
import pytest
from psycopg import errors
from psycopg.types.json import Jsonb

from testing import rls_matrix

DATABASE_URL = os.environ.get("DATABASE_URL")


def _ci_is_true() -> bool:
    return os.environ.get("CI", "").strip().lower() not in ("", "0", "false")


@pytest.fixture(autouse=True)
def _require_database() -> None:
    """In CI a missing DATABASE_URL fails the job instead of silently skipping it."""
    if DATABASE_URL:
        return
    if _ci_is_true():
        pytest.fail("DATABASE_URL is not set in CI; the migrations integration tests must not skip")
    pytest.skip("DATABASE_URL is not set; skipping migrations integration tests")

ROOT = Path(__file__).resolve().parents[2]
MIGRATE = ROOT / "scripts" / "migrate.py"
MIGRATIONS_DIR = ROOT / "api" / "db" / "migrations"
BAD_FIXTURES_DIR = ROOT / "api" / "tests" / "fixtures"
ALL_MIGRATIONS = ["0001_bootstrap.sql", "0002_alter_bootstrap.sql", "0003_profiles.sql",
    "0004_hook_fail_closed_ledger_rls.sql", "0005_corpus_schema.sql",
    "0006_ingest_jobs_doc_events.sql", "0007_doc_search_checks.sql",
    "0008_domains.sql", "0009_upload_urls.sql", "0010_pipeline_log.sql",
    "0011_conversations_messages.sql", "0012_eval_runs_results.sql",
    "0013_stage_cache.sql",
    "0014_pipeline_log_shadow_verdicts.sql",
    "0015_eval_runs_frozen_files.sql",
    "0016_crawl_candidates.sql",
    "0017_crawl_bookkeeping.sql",
]


_STUB_SQL = """
CREATE SCHEMA IF NOT EXISTS auth;
CREATE TABLE IF NOT EXISTS auth.users (
    id uuid PRIMARY KEY,
    raw_user_meta_data jsonb,
    raw_app_meta_data jsonb
);
DO $$ BEGIN CREATE ROLE anon NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE ROLE authenticated NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE ROLE supabase_auth_admin NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$;
CREATE OR REPLACE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS
$$ SELECT nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
GRANT USAGE ON SCHEMA auth TO authenticated, anon;
GRANT EXECUTE ON FUNCTION auth.uid() TO authenticated, anon;
"""


@pytest.fixture(autouse=True)
def _supabase_stub(_require_database: None) -> None:
    """Plain Postgres has no Supabase auth schema or roles; create them when missing.

    Never dropped: public./auth. objects outlive the per-test schema, so they are shared.
    """
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        conn.execute(_STUB_SQL)


@pytest.fixture()
def schema() -> Iterator[str]:
    """A throwaway schema so the tests never touch the public migration ledger."""
    name = f"migrate_test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        conn.execute(f'CREATE SCHEMA "{name}"')
    try:
        yield name
    finally:
        with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
            conn.execute(f'DROP SCHEMA IF EXISTS "{name}" CASCADE')


def _run_migrate(directory: Path, schema: str) -> subprocess.CompletedProcess[str]:
    env = {
        **os.environ,
        "DATABASE_URL": DATABASE_URL,
        "PGOPTIONS": f"-csearch_path={schema}",
    }
    return subprocess.run(
        [sys.executable, str(MIGRATE), "--dir", str(directory)],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )


def _ledger_rows(schema: str) -> list[str]:
    with psycopg.connect(DATABASE_URL, options=f"-csearch_path={schema}") as conn:
        rows = conn.execute(
            "SELECT filename FROM schema_migrations ORDER BY filename"
        ).fetchall()
    return [row[0] for row in rows]


def test_migrations_apply_once_and_second_run_is_a_noop(schema: str) -> None:
    first = _run_migrate(MIGRATIONS_DIR, schema)
    assert first.returncode == 0, first.stderr
    assert "applied 0001_bootstrap.sql" in first.stdout
    assert "applied 0002_alter_bootstrap.sql" in first.stdout
    assert "applied 0003_profiles.sql" in first.stdout
    assert "applied 0004_hook_fail_closed_ledger_rls.sql" in first.stdout
    assert "applied 0005_corpus_schema.sql" in first.stdout
    assert "applied 0006_ingest_jobs_doc_events.sql" in first.stdout
    assert "applied 0007_doc_search_checks.sql" in first.stdout
    assert "applied 0008_domains.sql" in first.stdout
    assert "applied 0009_upload_urls.sql" in first.stdout
    assert "applied 0010_pipeline_log.sql" in first.stdout
    assert "applied 0011_conversations_messages.sql" in first.stdout
    assert "applied 0012_eval_runs_results.sql" in first.stdout
    assert "applied 0013_stage_cache.sql" in first.stdout
    assert "applied 0014_pipeline_log_shadow_verdicts.sql" in first.stdout
    assert "applied 0015_eval_runs_frozen_files.sql" in first.stdout
    assert "applied 0016_crawl_candidates.sql" in first.stdout
    assert "applied 0017_crawl_bookkeeping.sql" in first.stdout
    assert "applied 17 migration(s)" in first.stdout
    assert _ledger_rows(schema) == ALL_MIGRATIONS

    second = _run_migrate(MIGRATIONS_DIR, schema)
    assert second.returncode == 0, second.stderr
    assert "applied 0 migration(s)" in second.stdout
    assert _ledger_rows(schema) == ALL_MIGRATIONS


def test_broken_migration_aborts_with_filename_and_no_ledger_row(
    schema: str,
) -> None:
    applied = _run_migrate(MIGRATIONS_DIR, schema)
    assert applied.returncode == 0, applied.stderr

    failed = _run_migrate(BAD_FIXTURES_DIR, schema)
    assert failed.returncode != 0
    assert "9999_bad.sql" in failed.stderr

    assert _ledger_rows(schema) == ALL_MIGRATIONS
    with psycopg.connect(DATABASE_URL, options=f"-csearch_path={schema}") as conn:
        exists = conn.execute(
            "SELECT to_regclass('migrate_should_not_exist')"
        ).fetchone()
    assert exists is not None and exists[0] is None


# --- 0003_profiles: profiles, signup trigger, access-token hook, privileges -------------


@pytest.fixture()
def migrated(schema: str) -> str:
    result = _run_migrate(MIGRATIONS_DIR, schema)
    assert result.returncode == 0, result.stderr
    return schema


@pytest.fixture()
def conn() -> Iterator[psycopg.Connection]:
    with psycopg.connect(DATABASE_URL, autocommit=True) as c:
        yield c


@pytest.fixture()
def user_ids(conn: psycopg.Connection) -> Iterator[list[uuid.UUID]]:
    """Ids of auth.users rows a test created; deleted afterwards (cascades to profiles)."""
    ids: list[uuid.UUID] = []
    yield ids
    if ids:
        conn.execute("DELETE FROM auth.users WHERE id = ANY(%s)", (ids,))


def _new_user(
    conn: psycopg.Connection, ids: list[uuid.UUID], meta: dict | None = None
) -> uuid.UUID:
    uid = uuid.uuid4()
    ids.append(uid)
    conn.execute(
        "INSERT INTO auth.users (id, raw_user_meta_data) VALUES (%s, %s)",
        (uid, json.dumps(meta) if meta is not None else None),
    )
    return uid


def _profile_roles(conn: psycopg.Connection, uid: uuid.UUID) -> list[str]:
    return [
        r[0] for r in conn.execute("SELECT role FROM public.profiles WHERE id = %s", (uid,))
    ]


def _reset_0003_ledger(schema: str) -> None:
    with psycopg.connect(DATABASE_URL, options=f"-csearch_path={schema}", autocommit=True) as c:
        cur = c.execute("DELETE FROM schema_migrations WHERE filename = '0003_profiles.sql'")
        assert cur.rowcount == 1, "0003 ledger row was not present to reset"


def _call_hook(conn: psycopg.Connection, event: dict) -> dict:
    conn.execute("SET ROLE supabase_auth_admin")
    try:
        row = conn.execute(
            "SELECT public.custom_access_token_hook(%s::jsonb)", (json.dumps(event),)
        ).fetchone()
    finally:
        conn.execute("RESET ROLE")
    assert row is not None
    return row[0]


def test_new_user_gets_user_profile_even_if_metadata_claims_admin(
    migrated: str, conn: psycopg.Connection, user_ids: list[uuid.UUID]
) -> None:
    uid = _new_user(conn, user_ids, {"role": "admin"})
    assert _profile_roles(conn, uid) == ["user"]


def test_reapplying_after_ledger_reset_is_idempotent(
    migrated: str, conn: psycopg.Connection, user_ids: list[uuid.UUID]
) -> None:
    uid = _new_user(conn, user_ids)
    _reset_0003_ledger(migrated)
    again = _run_migrate(MIGRATIONS_DIR, migrated)
    assert again.returncode == 0, again.stderr
    assert "applied 0003_profiles.sql" in again.stdout
    assert _profile_roles(conn, uid) == ["user"]
    triggers = conn.execute(
        "SELECT count(*) FROM pg_trigger WHERE tgname = 'on_auth_user_created' AND NOT tgisinternal"
    ).fetchone()
    policies = conn.execute(
        "SELECT count(*) FROM pg_policies WHERE schemaname = 'public' AND tablename = 'profiles'"
    ).fetchone()
    assert triggers is not None and triggers[0] == 1
    assert policies is not None and policies[0] == 1


def test_backfill_gives_preexisting_users_a_profile(
    migrated: str, conn: psycopg.Connection, user_ids: list[uuid.UUID]
) -> None:
    uid = _new_user(conn, user_ids)
    conn.execute("DELETE FROM public.profiles WHERE id = %s", (uid,))
    _reset_0003_ledger(migrated)
    again = _run_migrate(MIGRATIONS_DIR, migrated)
    assert again.returncode == 0, again.stderr
    assert _profile_roles(conn, uid) == ["user"]


def test_hook_writes_stored_role_and_keeps_other_claims(
    migrated: str, conn: psycopg.Connection, user_ids: list[uuid.UUID]
) -> None:
    uid = _new_user(conn, user_ids)
    conn.execute("UPDATE public.profiles SET role = 'editor' WHERE id = %s", (uid,))
    claims = {"sub": str(uid), "role": "authenticated", "app_metadata": {"provider": "email"}}
    out = _call_hook(conn, {"user_id": str(uid), "claims": claims})
    assert out["claims"]["app_metadata"] == {"provider": "email", "user_role": "editor"}
    assert out["claims"]["sub"] == str(uid)
    assert out["claims"]["role"] == "authenticated"


def test_hook_defaults_to_user_when_profile_row_is_missing(
    migrated: str, conn: psycopg.Connection
) -> None:
    out = _call_hook(conn, {"user_id": str(uuid.uuid4()), "claims": {"app_metadata": {}}})
    assert out["claims"]["app_metadata"]["user_role"] == "user"


def test_hook_creates_app_metadata_when_absent(
    migrated: str, conn: psycopg.Connection, user_ids: list[uuid.UUID]
) -> None:
    uid = _new_user(conn, user_ids)
    out = _call_hook(conn, {"user_id": str(uid), "claims": {"sub": str(uid)}})
    assert out["claims"]["app_metadata"] == {"user_role": "user"}


@pytest.mark.parametrize("role", ["anon", "authenticated"])
def test_client_roles_cannot_read_profiles_or_run_the_functions(
    migrated: str, conn: psycopg.Connection, role: str
) -> None:
    event = json.dumps({"user_id": str(uuid.uuid4()), "claims": {}})
    conn.execute(f"SET ROLE {role}")
    try:
        with pytest.raises(errors.InsufficientPrivilege):
            conn.execute("SELECT * FROM public.profiles")
        with pytest.raises(errors.InsufficientPrivilege):
            conn.execute("SELECT public.custom_access_token_hook(%s::jsonb)", (event,))
        with pytest.raises(errors.InsufficientPrivilege):
            conn.execute("SELECT public.handle_new_user()")
        for dml in (
            "INSERT INTO public.profiles (id) VALUES (gen_random_uuid())",
            "UPDATE public.profiles SET role = 'admin'",
            "DELETE FROM public.profiles",
        ):
            with pytest.raises(errors.InsufficientPrivilege):
                conn.execute(dml)
    finally:
        conn.execute("RESET ROLE")


# --- 0004: hook fails closed, ledger locked -------------------------------------------------


def _call_hook_collecting_notices(conn: psycopg.Connection, event: dict) -> tuple[dict, list[str]]:
    notices: list[str] = []

    def handler(diag: psycopg.errors.Diagnostic) -> None:
        if diag.severity_nonlocalized == "WARNING":
            notices.append(diag.message_primary or "")

    conn.add_notice_handler(handler)
    try:
        return _call_hook(conn, event), notices
    finally:
        conn.remove_notice_handler(handler)


def test_hook_falls_back_to_user_with_one_warning_when_lookup_errors(
    migrated: str, conn: psycopg.Connection, user_ids: list[uuid.UUID]
) -> None:
    uid = _new_user(conn, user_ids)
    conn.execute("UPDATE public.profiles SET role = 'admin' WHERE id = %s", (uid,))
    event = {"user_id": str(uid), "claims": {"sub": str(uid), "app_metadata": {"provider": "email"}}}
    conn.execute("BEGIN")
    try:
        conn.execute("REVOKE SELECT ON public.profiles FROM supabase_auth_admin")
        out, notices = _call_hook_collecting_notices(conn, event)
    finally:
        conn.execute("ROLLBACK")
    assert out["claims"]["app_metadata"] == {"provider": "email", "user_role": "user"}
    assert out["claims"]["sub"] == str(uid)
    assert len(notices) == 1
    assert "42501" in notices[0] and str(uid) in notices[0]
    # The rollback restored the grant, so the stored role flows again.
    assert _call_hook(conn, event)["claims"]["app_metadata"]["user_role"] == "admin"


def test_hook_with_malformed_user_id_returns_user_and_warns(
    migrated: str, conn: psycopg.Connection
) -> None:
    out, notices = _call_hook_collecting_notices(
        conn, {"user_id": "not-a-uuid", "claims": {"app_metadata": {}}}
    )
    assert out["claims"]["app_metadata"]["user_role"] == "user"
    assert len(notices) == 1
    assert "22P02" in notices[0] and "not-a-uuid" in notices[0]


def test_hook_without_claims_yields_a_user_claim_set(
    migrated: str, conn: psycopg.Connection
) -> None:
    out = _call_hook(conn, {"user_id": str(uuid.uuid4())})
    assert out["claims"] == {"app_metadata": {"user_role": "user"}}


@pytest.mark.parametrize("claims", [None, "text", [1]])
def test_hook_with_non_object_claims_still_returns_user(
    migrated: str, conn: psycopg.Connection, claims: object
) -> None:
    out = _call_hook(conn, {"user_id": str(uuid.uuid4()), "claims": claims})
    assert out["claims"] == {"app_metadata": {"user_role": "user"}}


def test_hook_keeps_its_grants_after_0004(migrated: str, conn: psycopg.Connection) -> None:
    sig = "public.custom_access_token_hook(jsonb)"
    rows = {
        role: conn.execute("SELECT has_function_privilege(%s, %s, 'EXECUTE')", (role, sig)).fetchone()
        for role in ("supabase_auth_admin", "anon", "authenticated")
    }
    assert rows["supabase_auth_admin"] == (True,)
    assert rows["anon"] == (False,) and rows["authenticated"] == (False,)


def test_ledger_has_rls_and_clients_cannot_read_it(migrated: str, conn: psycopg.Connection) -> None:
    row = conn.execute(
        "SELECT c.relrowsecurity FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = %s AND c.relname = 'schema_migrations'",
        (migrated,),
    ).fetchone()
    assert row == (True,)
    for role in ("anon", "authenticated"):
        conn.execute(f'GRANT USAGE ON SCHEMA "{migrated}" TO {role}')
        conn.execute(f"SET ROLE {role}")
        try:
            with pytest.raises(errors.InsufficientPrivilege):
                conn.execute(f'SELECT * FROM "{migrated}".schema_migrations')
        finally:
            conn.execute("RESET ROLE")


def test_signup_trigger_still_creates_a_user_profile_after_0004(
    migrated: str, conn: psycopg.Connection, user_ids: list[uuid.UUID]
) -> None:
    uid = _new_user(conn, user_ids, {"role": "admin", "user_role": "admin"})
    assert _profile_roles(conn, uid) == ["user"]


# --- RLS matrix predicates (api/testing/rls_matrix.py) ----------------------------------------


def test_rls_matrix_predicates_are_clean_on_a_migrated_schema(
    migrated: str, conn: psycopg.Connection
) -> None:
    assert rls_matrix.tables_without_rls(conn, migrated) == []
    assert rls_matrix.client_policies_outside(conn, migrated) == []
    assert rls_matrix.views(conn, migrated) == []
    assert rls_matrix.client_executable_definer_functions(conn, migrated) == []


def test_rls_matrix_predicates_name_planted_offenders(migrated: str, conn: psycopg.Connection) -> None:
    s = f'"{migrated}"'
    conn.execute("BEGIN")
    try:
        conn.execute(f"CREATE TABLE {s}.no_rls (id int)")
        conn.execute(f"CREATE TABLE {s}.with_rls (id int)")
        conn.execute(f"ALTER TABLE {s}.with_rls ENABLE ROW LEVEL SECURITY")
        conn.execute(f"CREATE POLICY open_read ON {s}.with_rls FOR SELECT TO authenticated USING (true)")
        conn.execute(f"CREATE VIEW {s}.plain_view AS SELECT 1 AS x")
        conn.execute(f"CREATE MATERIALIZED VIEW {s}.mat_view AS SELECT 1 AS x")
        conn.execute(
            f"CREATE FUNCTION {s}.leaky() RETURNS int LANGUAGE sql SECURITY DEFINER AS 'SELECT 1'"
        )
        assert rls_matrix.tables_without_rls(conn, migrated) == ["no_rls"]
        assert rls_matrix.client_policies_outside(conn, migrated) == ["with_rls.open_read"]
        assert rls_matrix.client_policies_outside(conn, migrated, frozenset({"with_rls"})) == []
        assert rls_matrix.views(conn, migrated) == ["mat_view", "plain_view"]
        leaks = rls_matrix.client_executable_definer_functions(conn, migrated)
        assert len(leaks) == 2 and all("leaky" in leak for leak in leaks)
    finally:
        conn.execute("ROLLBACK")


# --- 0010_pipeline_log: durable ask log ----------------------------------------------------


PIPELINE_LOG_COLUMNS = [
    ("request_id", "uuid", "NO", None),
    ("user_id", "uuid", "YES", None),
    ("conversation_id", "uuid", "NO", None),
    ("message_id", "uuid", "YES", None),
    ("question", "text", "YES", None),
    ("rung", "text", "NO", None),
    ("config_hash", "text", "NO", None),
    ("git_commit", "text", "NO", None),
    ("corpus_version", "text", "NO", None),
    ("corpus_as_of", "timestamp with time zone", "NO", None),
    ("question_date", "date", "NO", None),
    ("question_date_source", "text", "NO", None),
    ("domain", "text", "YES", None),
    ("parts", "jsonb", "YES", None),
    ("claims", "jsonb", "YES", None),
    ("gaps", "jsonb", "YES", None),
    ("answer_status", "text", "YES", None),
    ("degraded", "boolean", "NO", None),
    ("observe_only", "boolean", "NO", None),
    ("split_fallback", "boolean", "NO", None),
    ("retrieval", "jsonb", "YES", None),
    ("usage", "jsonb", "NO", "'{}'::jsonb"),
    ("error_code", "text", "YES", None),
    ("stopped_after", "text", "YES", None),
    ("schema_version", "integer", "NO", None),
    ("ignored_fields", "ARRAY", "NO", "'{}'::text[]"),
    ("support_out_of_context", "integer", "NO", "0"),
    ("dropped_exceptions", "integer", "NO", "0"),
    ("gate_outcome", "text", "YES", None),
    ("cited_effective_status", "jsonb", "NO", "'{}'::jsonb"),
    ("created_at", "timestamp with time zone", "NO", "now()"),
    # 0014 appends, so it follows created_at in ordinal order.
    ("shadow_verdicts", "jsonb", "YES", None),
]


def test_pipeline_log_has_the_frozen_columns_types_and_defaults(
    migrated: str, conn: psycopg.Connection
) -> None:
    rows = conn.execute(
        "SELECT column_name, data_type, is_nullable, column_default "
        "FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = 'pipeline_log' "
        "ORDER BY ordinal_position"
    ).fetchall()
    # Exact list equality also proves BH-9: question_date_ignored is absent.
    assert rows == PIPELINE_LOG_COLUMNS
    assert len(rows) == 32


def test_pipeline_log_request_id_is_the_primary_key_and_created_at_is_indexed(
    migrated: str, conn: psycopg.Connection
) -> None:
    primary = conn.execute(
        "SELECT a.attname FROM pg_index i "
        "JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey) "
        "WHERE i.indrelid = 'public.pipeline_log'::regclass AND i.indisprimary"
    ).fetchall()
    assert [row[0] for row in primary] == ["request_id"]
    index = conn.execute(
        "SELECT indexdef FROM pg_indexes "
        "WHERE schemaname = 'public' AND tablename = 'pipeline_log' "
        "AND indexname = 'pipeline_log_created_at_idx'"
    ).fetchone()
    assert index is not None and "(created_at)" in index[0]
    # Still no FK in 0011: a log row outlives its message and is anonymized, not deleted.
    foreign_keys = conn.execute(
        "SELECT count(*) FROM pg_constraint "
        "WHERE conrelid = 'public.pipeline_log'::regclass AND contype = 'f'"
    ).fetchone()
    assert foreign_keys == (0,)


def test_pipeline_log_has_rls_and_client_roles_are_revoked(
    migrated: str, conn: psycopg.Connection
) -> None:
    row = conn.execute(
        "SELECT relrowsecurity FROM pg_class WHERE oid = 'public.pipeline_log'::regclass"
    ).fetchone()
    assert row == (True,)
    for role in ("anon", "authenticated"):
        conn.execute(f"SET ROLE {role}")
        try:
            with pytest.raises(errors.InsufficientPrivilege):
                conn.execute("SELECT * FROM public.pipeline_log")
            with pytest.raises(errors.InsufficientPrivilege):
                conn.execute(
                    "INSERT INTO public.pipeline_log (request_id, conversation_id) "
                    "VALUES (gen_random_uuid(), gen_random_uuid())"
                )
        finally:
            conn.execute("RESET ROLE")


def test_insert_sql_round_trips_against_postgres(
    migrated: str, conn: psycopg.Connection
) -> None:
    from app.ask_log import _INSERT_SQL
    from rag.contracts import SCHEMA_VERSION

    request_id, user_id, conversation_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    corpus_as_of = datetime(2026, 11, 1, tzinfo=timezone.utc)
    usage = {"timings_ms": {"total": 1}, "tokens": {"generate_prompt": 2},
             "parse_failures": {}, "cache_hits": {}}
    parts = {"type": "parts", "parts": [{"part_id": "p1"}]}
    retrieval = {"type": "retrieved", "articles": []}
    shadow = [{"claim_id": "c1", "verdict": "grounded", "support_ids": []}]
    params = (
        request_id, user_id, conversation_id, None, "Thời hiệu khởi kiện là bao lâu?",
        "V0", "cfg0", "abc1234", "live", corpus_as_of, date(2025, 6, 1), "today",
        None, Jsonb(parts), Jsonb([]), Jsonb([]), "fully", False, False, False,
        Jsonb(retrieval), Jsonb(usage), None, None, SCHEMA_VERSION,
        ["debug", "rung"], 0, 0, None, Jsonb({}), Jsonb(shadow),
    )
    assert len(params) == 31
    try:
        conn.execute(_INSERT_SQL, params)
        row = conn.execute(
            "SELECT user_id, conversation_id, message_id, question, rung, config_hash, "
            "git_commit, corpus_version, corpus_as_of, question_date, "
            "question_date_source, domain, parts, claims, gaps, answer_status, degraded, "
            "observe_only, split_fallback, retrieval, usage, error_code, stopped_after, "
            "schema_version, ignored_fields, support_out_of_context, dropped_exceptions, "
            "gate_outcome, cited_effective_status, shadow_verdicts, created_at IS NOT NULL "
            "FROM public.pipeline_log WHERE request_id = %s",
            (request_id,),
        ).fetchone()
        assert row is not None
        assert row[0] == user_id and row[1] == conversation_id and row[2] is None
        assert row[3] == "Thời hiệu khởi kiện là bao lâu?" and row[4] == "V0"
        assert row[5] == "cfg0" and row[6] == "abc1234" and row[7] == "live"
        assert row[8] == corpus_as_of and row[9] == date(2025, 6, 1)
        assert row[10] == "today" and row[11] is None
        assert row[12] == parts and row[13] == [] and row[14] == []
        assert row[15] == "fully" and row[16:] == (
            False, False, False, retrieval, usage, None, None, SCHEMA_VERSION,
            ["debug", "rung"], 0, 0, None, {}, shadow, True,
        )
    finally:
        conn.execute("DELETE FROM public.pipeline_log WHERE request_id = %s", (request_id,))


def test_the_conversation_lock_round_trips_on_two_connections(
    migrated: str, conn: psycopg.Connection
) -> None:
    from app.routes.ask import _LOCK_SQL

    conversation_id = uuid.uuid4()
    other_id = uuid.uuid4()
    first = psycopg.connect(DATABASE_URL, autocommit=True)
    second = psycopg.connect(DATABASE_URL, autocommit=True)
    try:
        assert first.execute(_LOCK_SQL, (conversation_id,)).fetchone() == (True,)
        # BH-7/VG-1: a second connection for the same conversation is refused...
        assert second.execute(_LOCK_SQL, (conversation_id,)).fetchone() == (False,)
        # ...while another conversation is independent.
        assert second.execute(_LOCK_SQL, (other_id,)).fetchone() == (True,)
        # BH-12: closing the holder releases the session advisory lock. Postgres
        # releases it when the backend exits, so poll briefly instead of assuming
        # the release is synchronous.
        first.close()
        deadline = time.monotonic() + 5
        while second.execute(_LOCK_SQL, (conversation_id,)).fetchone() != (True,):
            assert time.monotonic() < deadline, "lock was not released after close()"
            time.sleep(0.05)
        second.close()
        with pytest.raises(psycopg.OperationalError):
            second.execute(_LOCK_SQL, (conversation_id,))
    finally:
        if not first.closed:
            first.close()
        if not second.closed:
            second.close()


# --- 0011_conversations_messages: history persistence + RLS ----------------------------------


def _new_conversation(
    conn: psycopg.Connection, user_id: uuid.UUID, *, messages: int = 0
) -> uuid.UUID:
    conversation_id = uuid.uuid4()
    conn.execute(
        "INSERT INTO public.conversations (conversation_id, user_id, title) VALUES (%s, %s, 't')",
        (conversation_id, user_id),
    )
    for _ in range(messages):
        conn.execute(
            "INSERT INTO public.messages (message_id, conversation_id, user_id, role, content) "
            "VALUES (%s, %s, %s, 'user', 'q')",
            (uuid.uuid4(), conversation_id, user_id),
        )
    return conversation_id


def _frozen_columns(conn: psycopg.Connection, table: str) -> list[tuple]:
    """(name, type, nullable) only; _columns also returns the default."""
    return [row[:3] for row in _columns(conn, table)]


def test_history_tables_have_the_frozen_columns(migrated: str, conn: psycopg.Connection) -> None:
    assert _frozen_columns(conn, "conversations") == [
        ("conversation_id", "uuid", "NO"),
        ("user_id", "uuid", "NO"),
        ("title", "text", "NO"),
        ("created_at", "timestamp with time zone", "NO"),
        ("updated_at", "timestamp with time zone", "NO"),
    ]
    assert _frozen_columns(conn, "messages") == [
        ("message_id", "uuid", "NO"),
        ("conversation_id", "uuid", "NO"),
        ("user_id", "uuid", "NO"),
        ("role", "text", "NO"),
        ("content", "text", "NO"),
        ("answer_status", "text", "YES"),
        ("error_code", "text", "YES"),
        ("citations", "jsonb", "NO"),
        ("answer_payload", "jsonb", "YES"),
        ("corpus_as_of", "date", "YES"),
        ("created_at", "timestamp with time zone", "NO"),
    ]


def test_history_indexes_exist(migrated: str, conn: psycopg.Connection) -> None:
    rows = dict(
        conn.execute(
            "SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = 'public' "
            "AND indexname IN ('conversations_user_updated_idx', 'messages_conversation_order_idx', "
            "'pipeline_log_conversation_idx', 'pipeline_log_user_idx')"
        ).fetchall()
    )
    assert "(user_id, updated_at DESC)" in rows["conversations_user_updated_idx"]
    assert "(conversation_id, created_at, message_id)" in rows["messages_conversation_order_idx"]
    assert "(conversation_id)" in rows["pipeline_log_conversation_idx"]
    assert "(user_id)" in rows["pipeline_log_user_idx"]


def test_deleting_a_conversation_or_user_cascades_to_messages(
    migrated: str, conn: psycopg.Connection, user_ids: list[uuid.UUID]
) -> None:
    uid = _new_user(conn, user_ids)
    first = _new_conversation(conn, uid, messages=2)
    _new_conversation(conn, uid, messages=1)
    conn.execute("DELETE FROM public.conversations WHERE conversation_id = %s", (first,))
    assert conn.execute(
        "SELECT count(*) FROM public.messages WHERE user_id = %s", (uid,)
    ).fetchone() == (1,)
    conn.execute("DELETE FROM auth.users WHERE id = %s", (uid,))
    assert conn.execute(
        "SELECT count(*) FROM public.messages WHERE user_id = %s", (uid,)
    ).fetchone() == (0,)


def test_message_role_and_answer_status_are_constrained(
    migrated: str, conn: psycopg.Connection, user_ids: list[uuid.UUID]
) -> None:
    uid = _new_user(conn, user_ids)
    conversation_id = _new_conversation(conn, uid)
    for role, status in (("system", None), ("assistant", "maybe")):
        with pytest.raises(errors.CheckViolation):
            conn.execute(
                "INSERT INTO public.messages (message_id, conversation_id, user_id, role, content, "
                "answer_status) VALUES (%s, %s, %s, %s, 'x', %s)",
                (uuid.uuid4(), conversation_id, uid, role, status),
            )


def test_pipeline_log_question_and_user_id_are_nullable(
    migrated: str, conn: psycopg.Connection
) -> None:
    nullable = dict(
        conn.execute(
            "SELECT column_name, is_nullable FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = 'pipeline_log' "
            "AND column_name IN ('question', 'user_id')"
        ).fetchall()
    )
    assert nullable == {"question": "YES", "user_id": "YES"}


def test_history_rls_isolates_users_and_locks_out_anon(
    migrated: str, conn: psycopg.Connection, user_ids: list[uuid.UUID]
) -> None:
    alice, bob = _new_user(conn, user_ids), _new_user(conn, user_ids)
    alice_conversation = _new_conversation(conn, alice, messages=1)
    bob_conversation = _new_conversation(conn, bob, messages=1)

    def as_user(uid: uuid.UUID) -> None:
        conn.execute("SELECT set_config('request.jwt.claim.sub', %s, false)", (str(uid),))
        conn.execute("SET ROLE authenticated")

    try:
        as_user(alice)
        seen = conn.execute("SELECT conversation_id FROM public.conversations").fetchall()
        assert seen == [(alice_conversation,)]
        assert conn.execute("SELECT count(*) FROM public.messages").fetchone() == (1,)
        # The API is the only writer and deleter (deletes must anonymize pipeline_log).
        with pytest.raises(errors.InsufficientPrivilege):
            conn.execute(
                "DELETE FROM public.conversations WHERE conversation_id = %s", (alice_conversation,)
            )
        with pytest.raises(errors.InsufficientPrivilege):
            conn.execute(
                "INSERT INTO public.conversations (conversation_id, user_id, title) "
                "VALUES (%s, %s, 't')",
                (uuid.uuid4(), alice),
            )
        conn.execute("RESET ROLE")
        conn.execute("SET ROLE anon")
        for table in ("conversations", "messages"):
            with pytest.raises(errors.InsufficientPrivilege):
                conn.execute(f"SELECT * FROM public.{table}")
    finally:
        conn.execute("RESET ROLE")
    assert conn.execute(
        "SELECT count(*) FROM public.conversations WHERE conversation_id = %s",
        (bob_conversation,),
    ).fetchone() == (1,)


def test_history_tables_are_the_only_client_policy_tables(
    migrated: str, conn: psycopg.Connection
) -> None:
    assert rls_matrix.tables_without_rls(conn, "public") == []
    assert rls_matrix.client_policies_outside(
        conn, "public", frozenset({"conversations", "messages"})
    ) == []
    for table in ("conversations", "messages"):
        policies = conn.execute(
            "SELECT roles FROM pg_policies WHERE schemaname = 'public' AND tablename = %s", (table,)
        ).fetchall()
        assert len(policies) == 1 and set(policies[0][0]) == {"authenticated"}


# --- 0012_eval_runs_results: evaluation run records ----------------------------------------


EVAL_RUNS_COLUMNS = [
    ("run_id", "text", "NO", None),
    ("tier", "text", "NO", None),
    ("rung", "text", "NO", None),
    ("config_hash", "text", "NO", None),
    ("git_commit", "text", "NO", None),
    ("corpus_version", "text", "NO", None),
    ("corpus_fingerprint", "text", "NO", None),
    ("question_set_sha256", "text", "NO", None),
    ("freeze_tag", "text", "YES", None),
    ("freeze_manifest_sha256", "text", "YES", None),
    ("run_date", "timestamp with time zone", "NO", "now()"),
    ("scope", "text", "NO", None),
    ("sm2_override", "boolean", "NO", "false"),
    ("cost_usd", "numeric", "NO", "0"),
    ("cache_hits", "jsonb", "NO", "'{}'::jsonb"),
    ("status", "text", "NO", None),
    ("frozen_files_sha256", "jsonb", "YES", None),  # 0015
    ("price_tier", "text", "YES", None),  # 0015
]
EVAL_RESULTS_COLUMNS = [
    ("run_id", "text", "NO", None),
    ("question_id", "text", "NO", None),
    ("request_id", "uuid", "NO", None),
    ("answer_status", "text", "YES", None),
    ("degraded", "boolean", "NO", None),
    ("parse_failures", "jsonb", "NO", "'{}'::jsonb"),
    ("error_code", "text", "YES", None),
    ("stop_after", "text", "YES", None),
    ("record", "jsonb", "NO", None),
]


def _columns(conn: psycopg.Connection, table: str) -> list[tuple]:
    return conn.execute(
        "SELECT column_name, data_type, is_nullable, column_default "
        "FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = %s ORDER BY ordinal_position",
        (table,),
    ).fetchall()


def test_eval_tables_have_the_frozen_columns_types_and_defaults(
    migrated: str, conn: psycopg.Connection
) -> None:
    assert _columns(conn, "eval_runs") == EVAL_RUNS_COLUMNS
    assert _columns(conn, "eval_results") == EVAL_RESULTS_COLUMNS
    precision = conn.execute(
        "SELECT numeric_precision, numeric_scale FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = 'eval_runs' AND column_name = 'cost_usd'"
    ).fetchone()
    assert precision == (12, 6)


def test_eval_results_is_unique_per_run_question_and_indexed_by_run_and_request(
    migrated: str, conn: psycopg.Connection
) -> None:
    definitions = [
        row[0] for row in conn.execute(
            "SELECT indexdef FROM pg_indexes WHERE schemaname = 'public' AND tablename = 'eval_results'"
        ).fetchall()
    ]
    assert any("UNIQUE" in d and "(run_id, question_id)" in d for d in definitions)
    assert any("(request_id)" in d for d in definitions)
    # No second run_id index: the unique index already leads with run_id.
    assert not any(d.endswith("(run_id)") for d in definitions)
    foreign_keys = conn.execute(
        "SELECT confrelid::regclass::text FROM pg_constraint "
        "WHERE conrelid = 'public.eval_results'::regclass AND contype = 'f'"
    ).fetchall()
    # Only run_id references eval_runs; request_id has no FK to pipeline_log.
    assert foreign_keys == [("eval_runs",)]


def test_eval_tables_check_constraints_reject_bad_enum_values(
    migrated: str, conn: psycopg.Connection
) -> None:
    run_id = f"unit-{uuid.uuid4().hex[:8]}"
    sql = (
        "INSERT INTO public.eval_runs (run_id, tier, rung, config_hash, git_commit, corpus_version, "
        "corpus_fingerprint, question_set_sha256, scope, status) "
        "VALUES (%s, %s, 'V3', '', 'abc', 'c1', 'fp', 'q', %s, %s)"
    )
    try:
        for tier, scope, status in (("bad", "all", "running"), ("dev", "bad", "running"), ("dev", "all", "bad")):
            with pytest.raises(errors.CheckViolation):
                conn.execute(sql, (run_id, tier, scope, status))
        conn.execute(sql, (run_id, "dev", "civil_family", "running"))
        conn.execute(
            "INSERT INTO public.eval_results (run_id, question_id, request_id, degraded, record) "
            "VALUES (%s, 'q1', gen_random_uuid(), false, '{}')",
            (run_id,),
        )
        with pytest.raises(errors.UniqueViolation):
            conn.execute(
                "INSERT INTO public.eval_results (run_id, question_id, request_id, degraded, record) "
                "VALUES (%s, 'q1', gen_random_uuid(), false, '{}')",
                (run_id,),
            )
    finally:
        conn.execute("DELETE FROM public.eval_runs WHERE run_id = %s", (run_id,))  # cascades


def test_only_one_test_tier_run_per_rung_and_corpus_version(migrated: str, conn: psycopg.Connection) -> None:
    ids = [f"unit-{uuid.uuid4().hex[:8]}" for _ in range(4)]
    sql = (
        "INSERT INTO public.eval_runs (run_id, tier, rung, config_hash, git_commit, corpus_version, "
        "corpus_fingerprint, question_set_sha256, scope, status) "
        "VALUES (%s, %s, %s, '', 'abc', 'c1', 'fp', 'q', 'all', 'failed')"
    )
    try:
        conn.execute(sql, (ids[0], "test", "V3"))
        conn.execute(sql, (ids[1], "test", "V6"))  # another rung is fine
        conn.execute(sql, (ids[2], "dev", "V3"))  # other tiers are not limited
        conn.execute(sql, (ids[3], "dev", "V3"))
        with pytest.raises(errors.UniqueViolation):
            conn.execute(sql, (f"unit-{uuid.uuid4().hex[:8]}", "test", "V3"))  # even after a failed run
    finally:
        conn.execute("DELETE FROM public.eval_runs WHERE run_id = ANY(%s)", (ids,))


def test_eval_tables_have_rls_and_client_roles_are_revoked(
    migrated: str, conn: psycopg.Connection
) -> None:
    for table in ("eval_runs", "eval_results"):
        row = conn.execute(
            "SELECT relrowsecurity FROM pg_class WHERE oid = %s::regclass", (f"public.{table}",)
        ).fetchone()
        assert row == (True,)
        for role in ("anon", "authenticated"):
            conn.execute(f"SET ROLE {role}")
            try:
                with pytest.raises(errors.InsufficientPrivilege):
                    conn.execute(f"SELECT * FROM public.{table}")
            finally:
                conn.execute("RESET ROLE")


# --- 0013_stage_cache: eval-only stage cache -------------------------------------------------


def test_stage_cache_table_has_the_frozen_columns_pk_check_and_rls(
    migrated: str, conn: psycopg.Connection
) -> None:
    assert _columns(conn, "stage_cache") == [
        ("key", "text", "NO", None),
        ("stage", "text", "NO", None),
        ("payload", "jsonb", "NO", None),
        ("created_at", "timestamp with time zone", "NO", "now()"),
    ]
    primary = conn.execute(
        "SELECT a.attname FROM pg_index i JOIN pg_attribute a "
        "ON a.attrelid = i.indrelid AND a.attnum = ANY (i.indkey) "
        "WHERE i.indrelid = 'public.stage_cache'::regclass AND i.indisprimary"
    ).fetchall()
    assert primary == [("key",)]
    # The primary key is the only index.
    assert conn.execute(
        "SELECT count(*) FROM pg_indexes WHERE schemaname = 'public' AND tablename = 'stage_cache'"
    ).fetchone() == (1,)
    assert conn.execute(
        "SELECT relrowsecurity FROM pg_class WHERE oid = 'public.stage_cache'::regclass"
    ).fetchone() == (True,)
    assert conn.execute(
        "SELECT count(*) FROM pg_policies WHERE schemaname = 'public' AND tablename = 'stage_cache'"
    ).fetchone() == (0,)
    for role in ("anon", "authenticated"):
        conn.execute(f"SET ROLE {role}")
        try:
            with pytest.raises(errors.InsufficientPrivilege):
                conn.execute("SELECT * FROM public.stage_cache")
        finally:
            conn.execute("RESET ROLE")


def test_stage_cache_key_must_be_64_lowercase_hex(migrated: str, conn: psycopg.Connection) -> None:
    sql = "INSERT INTO public.stage_cache (key, stage, payload) VALUES (%s, 'split', '{}')"
    for bad in ("abc", "A" * 64, "g" * 64):
        with pytest.raises(errors.CheckViolation):
            conn.execute(sql, (bad,))


# --- 0016_crawl_candidates: crawler review queue + HTML source columns -------------------------


CRAWL_CANDIDATES_COLUMNS = [
    ("candidate_id", "uuid", "NO"),
    ("portal_id", "text", "NO"),
    ("law_id", "text", "NO"),
    ("title", "text", "NO"),
    ("doc_type_name", "text", "YES"),
    ("agency_name", "text", "YES"),
    ("issue_date", "date", "YES"),
    ("effective_date", "date", "YES"),
    ("expiry_date", "date", "YES"),
    ("eff_status", "text", "YES"),
    ("portal_fields", "jsonb", "NO"),
    ("suggested_domain", "text", "NO"),
    ("relations", "jsonb", "NO"),
    ("portal_updated_at", "timestamp with time zone", "YES"),
    ("content_storage_path", "text", "YES"),
    ("content_sha256", "text", "YES"),
    ("n_articles", "integer", "YES"),
    ("expected_source", "text", "YES"),
    ("status", "text", "NO"),
    ("already_in_corpus", "boolean", "NO"),
    ("doc_id", "uuid", "YES"),
    ("reviewed_by", "text", "YES"),
    ("reviewed_at", "timestamp with time zone", "YES"),
    ("created_at", "timestamp with time zone", "NO"),
    ("updated_at", "timestamp with time zone", "NO"),
    ("last_checked_at", "timestamp with time zone", "YES"),  # 0017
    ("reject_reason", "text", "YES"),  # 0017
    ("failure_code", "text", "YES"),  # 0017
]


def test_crawl_candidates_columns_and_defaults(migrated: str, conn: psycopg.Connection) -> None:
    rows = [row[:3] for row in _columns(conn, "crawl_candidates")]
    assert rows == CRAWL_CANDIDATES_COLUMNS
    defaults = {row[0]: row[3] for row in _columns(conn, "crawl_candidates")}
    assert defaults["status"] == "'pending'::text"
    assert defaults["already_in_corpus"] == "false"


def test_crawl_candidates_status_check_and_unique_portal_id(
    migrated: str, conn: psycopg.Connection
) -> None:
    insert = "INSERT INTO public.crawl_candidates (portal_id, law_id, title, status) VALUES (%s, 'x', 't', %s)"
    conn.execute(insert, ("p1", "pending"))
    with pytest.raises(psycopg.errors.CheckViolation):
        with conn.transaction():
            conn.execute(insert, ("p2", "bogus"))
    with pytest.raises(psycopg.errors.UniqueViolation):
        with conn.transaction():
            conn.execute(insert, ("p1", "pending"))


def test_documents_source_kind_defaults_to_pdf_and_rejects_other_values(
    migrated: str, conn: psycopg.Connection
) -> None:
    columns = {row[0]: row for row in _columns(conn, "documents")}
    assert columns["source_kind"][1:3] == ("text", "NO")
    assert columns["source_kind"][3] == "'pdf'::text"
    assert columns["source_url"][1:3] == ("text", "YES")
    with pytest.raises(psycopg.errors.CheckViolation):
        with conn.transaction():
            conn.execute(
                "INSERT INTO public.documents (law_id, title_vi, domain, doc_type, issued_date, "
                "effective_date, content_hash, source_kind) VALUES "
                "('k', 't', 'dan_su', 'luat', '2020-01-01', '2020-01-01', 'h', 'docx')"
            )


def test_giao_thong_domain_is_seeded(migrated: str, conn: psycopg.Connection) -> None:
    assert conn.execute("SELECT 1 FROM public.domains WHERE name = 'giao_thong'").fetchone() == (1,)


# --- 0017_crawl_bookkeeping: crawl_seen + crawl_candidates.last_checked_at -----------------------


def test_crawl_seen_columns_outcome_check_and_pk(migrated: str, conn: psycopg.Connection) -> None:
    rows = [row[:3] for row in _columns(conn, "crawl_seen")]
    assert rows == [
        ("portal_id", "text", "NO"),
        ("outcome", "text", "NO"),
        ("sitemap_lastmod", "date", "YES"),
        ("detail", "jsonb", "NO"),
        ("first_seen_at", "timestamp with time zone", "NO"),
        ("last_seen_at", "timestamp with time zone", "NO"),
    ]
    tag = uuid.uuid4().hex[:8]
    insert = "INSERT INTO public.crawl_seen (portal_id, outcome) VALUES (%s, %s)"
    for outcome in ("candidate", "skipped_local", "skipped_type", "error"):
        conn.execute(insert, (f"{tag}-{outcome}", outcome))
    with pytest.raises(errors.CheckViolation):
        with conn.transaction():
            conn.execute(insert, (f"{tag}-bad", "bogus"))
    with pytest.raises(errors.UniqueViolation):
        with conn.transaction():
            conn.execute(insert, (f"{tag}-candidate", "candidate"))
    conn.execute("DELETE FROM public.crawl_seen WHERE portal_id LIKE %s", (f"{tag}-%",))
