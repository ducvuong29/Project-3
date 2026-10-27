"""scripts/run_pending_ingest.py: one trigger per queued row, exits 0 unless misconfigured.

Loads the script by path; the DB and the trigger are injected, so no network or database.
"""

from __future__ import annotations

import contextlib
import importlib.util
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_pending_ingest.py"

_spec = importlib.util.spec_from_file_location("run_pending_ingest", SCRIPT)
assert _spec is not None and _spec.loader is not None
drain = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = drain
_spec.loader.exec_module(drain)


class FakeConn:
    def __init__(self, rows: list[uuid.UUID] | None = None) -> None:
        self.rows = list(rows or [])
        self.statements: list[str] = []

    def execute(self, sql, params=()):
        self.statements.append(" ".join(sql.split()))
        return self

    def fetchall(self):
        return [(row,) for row in self.rows]


class FakeDb(contextlib.AbstractContextManager):
    def __init__(self, conn: FakeConn) -> None:
        self.conn = conn
        self.closed = False

    def __enter__(self) -> FakeConn:
        return self.conn

    def __exit__(self, *exc) -> bool:
        self.closed = True
        return False


def run(environ, conn=None, trigger=None):
    opened = []
    fake = FakeDb(conn or FakeConn())

    def open_db(dsn):
        opened.append(dsn)
        return fake

    code = drain.main([], environ, open_db=open_db, trigger=trigger or (lambda *a: True))
    return code, opened, fake


def recording_trigger(calls, result=True):
    def trigger(*args):
        calls.append(args)
        return result

    return trigger


ENV = {"DATABASE_URL": "postgresql://db/rag", "GCP_PROJECT": "my-project"}


def test_triggers_once_per_queued_row_with_the_defaults(capsys):
    ids = [uuid.uuid4(), uuid.uuid4()]
    calls = []
    code, opened, db = run(ENV, FakeConn(ids), recording_trigger(calls))

    assert code == 0
    assert opened == ["postgresql://db/rag"]
    assert calls == [("my-project", "asia-southeast1", "ingest")] * 2
    assert db.closed is True
    assert db.conn.statements == [drain.QUEUED_SQL]
    assert "state = 'queued'" in drain.QUEUED_SQL
    assert "triggered 2 of 2 queued job(s), 0 failed" in capsys.readouterr().out


def test_location_and_job_name_can_be_overridden():
    calls = []
    environ = {**ENV, "GCP_LOCATION": "europe-west1", "INGEST_JOB_NAME": "ingest-v2"}
    code, _, _ = run(environ, FakeConn([uuid.uuid4()]), recording_trigger(calls))
    assert code == 0
    assert calls == [("my-project", "europe-west1", "ingest-v2")]


def test_whitespace_location_and_job_name_fall_back_to_the_defaults():
    calls = []
    environ = {**ENV, "GCP_LOCATION": "  ", "INGEST_JOB_NAME": " "}
    code, _, _ = run(environ, FakeConn([uuid.uuid4()]), recording_trigger(calls))
    assert code == 0
    assert calls == [("my-project", "asia-southeast1", "ingest")]


def test_no_queued_rows_triggers_nothing_and_exits_zero(capsys):
    calls = []
    code, _, _ = run(ENV, FakeConn(), recording_trigger(calls))
    assert code == 0
    assert calls == []
    assert "triggered 0 of 0 queued job(s), 0 failed" in capsys.readouterr().out


def test_a_falsy_trigger_result_is_reported_per_row_and_counted(capsys):
    ids = [uuid.uuid4(), uuid.uuid4()]
    calls = []

    def trigger(*args):
        calls.append(args)
        return len(calls) == 2

    code, _, _ = run(ENV, FakeConn(ids), trigger)
    captured = capsys.readouterr()
    assert code == 0
    assert len(calls) == 2
    assert str(ids[0]) in captured.err and "ingest" in captured.err
    assert "triggered 1 of 2 queued job(s), 1 failed" in captured.out


def test_a_raising_trigger_does_not_stop_the_drain_or_change_the_exit_code(capsys):
    ids = [uuid.uuid4(), uuid.uuid4()]
    calls = []

    def trigger(*args):
        calls.append(args)
        if len(calls) == 1:
            raise RuntimeError("cloud run is down")
        return True

    code, _, _ = run(ENV, FakeConn(ids), trigger)
    assert code == 0
    assert len(calls) == 2
    captured = capsys.readouterr()
    assert "cloud run is down" in captured.err
    assert "triggered 1 of 2 queued job(s), 1 failed" in captured.out


def test_missing_database_url_exits_two_without_opening_a_connection():
    code, opened, _ = run({"GCP_PROJECT": "p"})
    assert code == 2
    assert opened == []


def test_missing_project_exits_two_without_opening_a_connection():
    code, opened, _ = run({"DATABASE_URL": "postgresql://db/rag", "GCP_PROJECT": "  "})
    assert code == 2
    assert opened == []


def test_blank_values_are_treated_as_missing():
    code, _, _ = run({"DATABASE_URL": "   ", "GCP_PROJECT": "p"})
    assert code == 2


def test_a_database_error_exits_two():
    class Broken(FakeDb):
        def __enter__(self):
            raise RuntimeError("unreachable")

    def open_db(dsn):
        return Broken(FakeConn())

    code = drain.main([], ENV, open_db=open_db, trigger=lambda *a: True)
    assert code == 2
