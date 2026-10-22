#!/usr/bin/env python3
"""Apply ordered SQL migrations exactly once, tracked in ``schema_migrations``.

Run before deploy (never at container startup):

    uv run --project api python scripts/migrate.py --dir api/db/migrations

The ledger table is owned by ``0001_bootstrap.sql``; a missing ledger means an
empty ledger. Each file runs in its own transaction together with its ledger
insert, so a failed file leaves no trace and exits non-zero with its filename.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import psycopg

LEDGER = "schema_migrations"
LOCK_KEY = 0x52414731  # "RAG1", fixed cluster-wide advisory lock
MIGRATION_FILENAME = re.compile(r"\d{4}_.+\.sql")
TRANSACTION_CONTROL = frozenset({"BEGIN", "COMMIT", "ROLLBACK", "END"})
_IGNORED_SQL = re.compile(
    r"--[^\n]*"
    r"|/\*.*?\*/"
    r"|'(?:[^']|'')*'"
    r"|\$(?P<tag>[A-Za-z_][A-Za-z0-9_]*)\$.*?\$(?P=tag)\$"
    r"|\$\$.*?\$\$",
    re.DOTALL,
)


class MigrationError(Exception):
    """A migration file that cannot be applied safely."""


def _migration_files(directory: Path) -> list[Path]:
    """Return top-level, well-named ``*.sql`` files in filename order."""
    files = sorted(
        (path for path in directory.iterdir() if path.is_file() and path.suffix == ".sql"),
        key=lambda path: path.name,
    )
    for path in files:
        if MIGRATION_FILENAME.fullmatch(path.name) is None:
            raise MigrationError(
                f"invalid migration filename {path.name!r}; expected NNNN_name.sql"
            )
    return files


def _has_transaction_control(sql: str) -> bool:
    """True if a top-level statement starts with BEGIN/COMMIT/ROLLBACK/END."""
    cleaned = _IGNORED_SQL.sub(" ", sql)
    for statement in cleaned.split(";"):
        match = re.match(r"\s*([A-Za-z_]+)", statement)
        if match and match.group(1).upper() in TRANSACTION_CONTROL:
            return True
    return False


def _applied_filenames(conn: psycopg.Connection) -> set[str]:
    """Read the ledger; a missing table is an empty ledger (the first run)."""
    exists = conn.execute("SELECT to_regclass(%s)", (LEDGER,)).fetchone()
    if exists is None or exists[0] is None:
        return set()
    rows = conn.execute(f"SELECT filename FROM {LEDGER}").fetchall()
    return {row[0] for row in rows}


def migrate(directory: Path, dsn: str) -> int:
    """Apply pending migrations and return the process exit code."""
    files = _migration_files(directory)
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute("SELECT pg_advisory_lock(%s::bigint)", (LOCK_KEY,))
        try:
            applied = _applied_filenames(conn)
            pending = [path for path in files if path.name not in applied]
            for path in pending:
                try:
                    sql = path.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError) as exc:
                    print(f"migration failed: {path.name}: {exc}", file=sys.stderr)
                    return 1
                if _has_transaction_control(sql):
                    print(
                        f"migration failed: {path.name}: transaction-control statements "
                        "(BEGIN/COMMIT/ROLLBACK/END) are not allowed",
                        file=sys.stderr,
                    )
                    return 1
                try:
                    with conn.transaction():
                        if sql.strip():
                            conn.execute(sql)
                        conn.execute(
                            f"INSERT INTO {LEDGER} (filename) VALUES (%s)",
                            (path.name,),
                        )
                except psycopg.Error as exc:
                    print(f"migration failed: {path.name}: {exc}", file=sys.stderr)
                    return 1
                print(f"applied {path.name}")
            print(f"applied {len(pending)} migration(s)")
        finally:
            conn.execute("SELECT pg_advisory_unlock(%s::bigint)", (LOCK_KEY,))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dir",
        required=True,
        type=Path,
        help="directory containing ordered *.sql migration files",
    )
    parser.add_argument(
        "--dsn",
        default=None,
        help="Postgres DSN (defaults to the DATABASE_URL environment variable)",
    )
    args = parser.parse_args(argv)

    dsn = args.dsn or os.environ.get("DATABASE_URL")
    if not dsn:
        parser.error("provide --dsn or set DATABASE_URL")
    if not args.dir.is_dir():
        print(f"migrations directory not found: {args.dir}", file=sys.stderr)
        return 1

    try:
        return migrate(args.dir, dsn)
    except (MigrationError, psycopg.Error) as exc:
        print(f"migration failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
