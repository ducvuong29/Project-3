"""Persistence (psycopg, direct connection) and the byte-reproducible run artifact."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Protocol
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

RUN_COLUMNS = (
    "run_id", "tier", "rung", "config_hash", "git_commit", "corpus_version", "corpus_fingerprint",
    "question_set_sha256", "freeze_tag", "freeze_manifest_sha256", "run_date", "scope",
    "sm2_override", "cost_usd", "cache_hits", "status",
)
# Written by insert_run but kept out of RUN_COLUMNS so artifacts of older runs still replay
# byte-identically; render_artifact adds each only when the run has it.
FROZEN_FILES_COLUMN = "frozen_files_sha256"
PRICE_TIER_COLUMN = "price_tier"
EXTRA_COLUMNS = (FROZEN_FILES_COLUMN, PRICE_TIER_COLUMN)
RESULT_COLUMNS = (
    "question_id", "request_id", "answer_status", "degraded", "parse_failures",
    "error_code", "stop_after", "record",
)


class Store(Protocol):
    def corpus_rows(self, name: str) -> list[dict[str, Any]]: ...
    def member_count(self, name: str) -> int: ...
    def test_runs(self, rung: str, corpus_version: str) -> list[dict[str, Any]]: ...
    def insert_run(self, run: dict[str, Any]) -> None: ...
    def reopen_run(self, run_id: str) -> None: ...
    def set_config_hash(self, run_id: str, config_hash: str) -> None: ...
    def insert_result(self, run_id: str, row: dict[str, Any]) -> None: ...
    def finish_run(self, run_id: str, status: str, cost_usd: Decimal, cache_hits: dict[str, int]) -> None: ...
    def get_run(self, run_id: str) -> dict[str, Any] | None: ...
    def results(self, run_id: str) -> list[dict[str, Any]]: ...


class PgStore:
    """Every statement autocommits, so each result row is durable as soon as it is written."""

    def __init__(self, dsn: str) -> None:
        self._conn = psycopg.connect(dsn, autocommit=True, row_factory=dict_row)

    def close(self) -> None:
        self._conn.close()

    def corpus_rows(self, name: str) -> list[dict[str, Any]]:
        return self._conn.execute(
            "SELECT fingerprint, frozen_at FROM public.corpus_versions WHERE name = %s", (name,)
        ).fetchall()

    def member_count(self, name: str) -> int:
        row = self._conn.execute(
            "SELECT count(*) AS n FROM public.corpus_version_docs WHERE name = %s", (name,)
        ).fetchone()
        return row["n"]

    def test_runs(self, rung: str, corpus_version: str) -> list[dict[str, Any]]:
        return self._conn.execute(
            "SELECT run_id, status, git_commit, question_set_sha256, corpus_fingerprint FROM public.eval_runs "
            "WHERE tier = 'test' AND rung = %s AND corpus_version = %s",
            (rung, corpus_version),
        ).fetchall()

    def reopen_run(self, run_id: str) -> None:
        self._conn.execute("UPDATE public.eval_runs SET status = 'running' WHERE run_id = %s", (run_id,))

    def insert_run(self, run: dict[str, Any]) -> None:
        cols = [c for c in (*RUN_COLUMNS, *EXTRA_COLUMNS) if c in run]
        values = [Jsonb(run[c]) if c in ("cache_hits", FROZEN_FILES_COLUMN) else run[c] for c in cols]
        self._conn.execute(
            f"INSERT INTO public.eval_runs ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})",
            values,
        )

    def set_config_hash(self, run_id: str, config_hash: str) -> None:
        self._conn.execute("UPDATE public.eval_runs SET config_hash = %s WHERE run_id = %s", (config_hash, run_id))

    _INSERT_RESULT_SQL = (
        f"INSERT INTO public.eval_results (run_id, {', '.join(RESULT_COLUMNS)}) "
        f"VALUES (%s, {', '.join(['%s'] * len(RESULT_COLUMNS))})"
    )

    @staticmethod
    def _result_params(run_id: str, row: dict[str, Any]) -> list[Any]:
        row = {**row, "request_id": UUID(str(row["request_id"]))}
        values = [Jsonb(row[c]) if c in ("parse_failures", "record") else row[c] for c in RESULT_COLUMNS]
        return [run_id, *values]

    def insert_result(self, run_id: str, row: dict[str, Any]) -> None:
        self._conn.execute(self._INSERT_RESULT_SQL, self._result_params(run_id, row))

    def insert_results(self, run_id: str, rows: list[dict[str, Any]]) -> None:
        """Insert many rows in one transaction and one pipelined round trip (all or none)."""
        params = [self._result_params(run_id, row) for row in rows]
        with self._conn.transaction(), self._conn.cursor() as cur:
            cur.executemany(self._INSERT_RESULT_SQL, params)

    def finish_run(self, run_id: str, status: str, cost_usd: Decimal, cache_hits: dict[str, int]) -> None:
        self._conn.execute(
            "UPDATE public.eval_runs SET status = %s, cost_usd = %s, cache_hits = %s WHERE run_id = %s",
            (status, cost_usd, Jsonb(cache_hits), run_id),
        )

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        return self._conn.execute(
            f"SELECT {', '.join((*RUN_COLUMNS, *EXTRA_COLUMNS))} FROM public.eval_runs WHERE run_id = %s", (run_id,)
        ).fetchone()

    def shadow_verdicts(self, run_id: str) -> list[dict[str, Any]]:
        """``question_id``, ``request_id`` and ``pipeline_log.shadow_verdicts`` of every result of one run."""
        return self._conn.execute(
            "SELECT r.question_id, r.request_id, p.shadow_verdicts FROM public.eval_results r "
            "LEFT JOIN public.pipeline_log p ON p.request_id = r.request_id WHERE r.run_id = %s "
            "ORDER BY r.question_id COLLATE \"C\"",
            (run_id,),
        ).fetchall()

    def results(self, run_id: str) -> list[dict[str, Any]]:
        return self._conn.execute(
            f"SELECT {', '.join(RESULT_COLUMNS)} FROM public.eval_results WHERE run_id = %s "
            "ORDER BY question_id COLLATE \"C\"",
            (run_id,),
        ).fetchall()


def _plain(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f") + "Z"
    if isinstance(value, Decimal):
        return f"{value:.6f}"
    if isinstance(value, UUID):
        return str(value)
    return value


def render_artifact(run: dict[str, Any], results: list[dict[str, Any]]) -> bytes:
    """Sorted keys, LF, ``Decimal`` as a fixed 6-decimal string, UTC ``Z`` timestamps."""
    payload = {
        "run": {k: _plain(run[k]) for k in RUN_COLUMNS},
        "results": [
            {k: _plain(row[k]) for k in RESULT_COLUMNS}
            for row in sorted(results, key=lambda r: r["question_id"])
        ],
    }
    for column in EXTRA_COLUMNS:
        if run.get(column):
            payload["run"][column] = run[column]
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False, indent=2)
    return (text + "\n").encode("utf-8")
