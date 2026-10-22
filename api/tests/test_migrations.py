"""Idempotency and abort behavior of scripts/migrate.py (needs a real Postgres)."""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest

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
    assert "applied 2 migration(s)" in first.stdout
    assert _ledger_rows(schema) == [
        "0001_bootstrap.sql",
        "0002_alter_bootstrap.sql",
    ]

    second = _run_migrate(MIGRATIONS_DIR, schema)
    assert second.returncode == 0, second.stderr
    assert "applied 0 migration(s)" in second.stdout
    assert _ledger_rows(schema) == [
        "0001_bootstrap.sql",
        "0002_alter_bootstrap.sql",
    ]


def test_broken_migration_aborts_with_filename_and_no_ledger_row(
    schema: str,
) -> None:
    applied = _run_migrate(MIGRATIONS_DIR, schema)
    assert applied.returncode == 0, applied.stderr

    failed = _run_migrate(BAD_FIXTURES_DIR, schema)
    assert failed.returncode != 0
    assert "9999_bad.sql" in failed.stderr

    assert _ledger_rows(schema) == [
        "0001_bootstrap.sql",
        "0002_alter_bootstrap.sql",
    ]
    with psycopg.connect(DATABASE_URL, options=f"-csearch_path={schema}") as conn:
        exists = conn.execute(
            "SELECT to_regclass('migrate_should_not_exist')"
        ).fetchone()
    assert exists is not None and exists[0] is None
