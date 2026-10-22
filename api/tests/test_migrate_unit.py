"""Fast unit checks for scripts/migrate.py (no database required)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import migrate  # noqa: E402

FAST_REFUSED_DSN = "postgresql://127.0.0.1:1/postgres?connect_timeout=1"


def test_migration_files_are_ordered_and_filtered(tmp_path: Path) -> None:
    (tmp_path / "0002_second.sql").write_text("SELECT 2;", encoding="utf-8")
    (tmp_path / "0001_first.sql").write_text("SELECT 1;", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("not a migration", encoding="utf-8")
    (tmp_path / "0003_directory.sql").mkdir()
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "0004_nested.sql").write_text("SELECT 4;", encoding="utf-8")

    assert [path.name for path in migrate._migration_files(tmp_path)] == [
        "0001_first.sql",
        "0002_second.sql",
    ]


def test_empty_directory_has_no_migrations(tmp_path: Path) -> None:
    assert migrate._migration_files(tmp_path) == []


def test_invalid_migration_filename_is_reported_without_a_database(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "10_x.sql").write_text("SELECT 1;", encoding="utf-8")
    code = migrate.main(["--dir", str(tmp_path), "--dsn", FAST_REFUSED_DSN])
    assert code == 1
    stderr = capsys.readouterr().err
    assert "migration failed" in stderr
    assert "10_x.sql" in stderr


def test_unreachable_database_exits_nonzero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = migrate.main(["--dir", str(tmp_path), "--dsn", FAST_REFUSED_DSN])
    assert code == 1
    assert "migration failed" in capsys.readouterr().err


@pytest.mark.parametrize(
    "sql",
    [
        "BEGIN;",
        "SELECT 1;\nCOMMIT;\n",
        "SELECT 1;\nROLLBACK;",
        "END;",
    ],
)
def test_transaction_control_is_detected(sql: str) -> None:
    assert migrate._has_transaction_control(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT CASE WHEN true THEN 1 ELSE 2 END;",
        "-- BEGIN\nCREATE TABLE t (id int);",
        "SELECT 'COMMIT;';",
        "DO $$ BEGIN NULL; END $$;",
    ],
)
def test_transaction_control_detection_ignores_comments_strings_and_blocks(
    sql: str,
) -> None:
    assert not migrate._has_transaction_control(sql)
