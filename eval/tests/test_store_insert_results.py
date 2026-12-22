"""PgStore.insert_results batches rows into one transaction without changing insert_result."""

from __future__ import annotations

from contextlib import contextmanager
from uuid import UUID

import pytest
from psycopg.types.json import Jsonb

from runner.store import RESULT_COLUMNS, PgStore


class _Cursor:
    def __init__(self, log: list) -> None:
        self._log = log

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> None:
        return None

    def executemany(self, sql, params) -> None:
        self._log.append(("executemany", sql, list(params)))


class _Conn:
    def __init__(self) -> None:
        self.log: list = []

    @contextmanager
    def transaction(self):
        self.log.append("begin")
        try:
            yield
        except BaseException:
            self.log.append("rollback")
            raise
        self.log.append("commit")

    def cursor(self) -> _Cursor:
        return _Cursor(self.log)

    def execute(self, sql, params) -> None:
        self.log.append(("execute", sql, list(params)))


def _store(conn: _Conn) -> PgStore:
    store = PgStore.__new__(PgStore)  # skip the real connection
    store._conn = conn
    return store


def _row(n: int) -> dict:
    return {
        "question_id": f"q{n}", "request_id": str(UUID(int=n + 1)), "answer_status": "fully",
        "degraded": False, "parse_failures": {}, "error_code": None, "stop_after": None, "record": {"n": n},
    }


def test_insert_results_runs_every_row_in_one_transaction_with_insert_result_params() -> None:
    conn = _Conn()
    store = _store(conn)
    rows = [_row(n) for n in range(3)]

    store.insert_results("run-1", rows)

    assert conn.log[0] == "begin" and conn.log[-1] == "commit"
    (_, sql, params), = [e for e in conn.log if isinstance(e, tuple)]
    assert len(params) == 3 and all(p[0] == "run-1" for p in params)
    assert params[1][1 + RESULT_COLUMNS.index("request_id")] == UUID(int=2)
    assert isinstance(params[1][1 + RESULT_COLUMNS.index("record")], Jsonb)
    store.insert_result("run-1", rows[1])
    assert conn.log[-1][1] == sql and len(conn.log[-1][2]) == len(params[1])


def test_insert_results_rolls_back_when_a_row_is_rejected() -> None:
    conn = _Conn()
    store = _store(conn)
    bad = {**_row(1), "request_id": "not-a-uuid"}

    with pytest.raises(ValueError):
        store.insert_results("run-1", [_row(0), bad])

    assert "commit" not in conn.log and not any(isinstance(e, tuple) for e in conn.log)
