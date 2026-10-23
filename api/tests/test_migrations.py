"""Idempotency and abort behavior of scripts/migrate.py (needs a real Postgres)."""

from __future__ import annotations

import os
import subprocess
import sys
import json
import uuid
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest
from psycopg import errors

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
ALL_MIGRATIONS = ["0001_bootstrap.sql", "0002_alter_bootstrap.sql", "0003_profiles.sql"]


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
    assert "applied 3 migration(s)" in first.stdout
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
