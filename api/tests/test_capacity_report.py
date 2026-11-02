"""Story 2.10: ``scripts/capacity_report.py``.

The CLI is loaded by path (like ``test_freeze_corpus.py``); every metadata test injects the
DB cursor, the index, the Qdrant listing, the capture and the clock. One pinned-SQL test
runs against a real ``DATABASE_URL`` so the read-only queries cannot rot.
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import os
import sys
import urllib.error
import urllib.request
import uuid
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import psycopg
import pytest

from rag import index_sync
from rag.ingest.stages import SEED_LAYOUTS
from rag.ports import SearchIndexUnavailable, collection_name, parse_collection_name

from test_migrations import DATABASE_URL, MIGRATIONS_DIR, _STUB_SQL, _run_migrate

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "capacity_report.py"

NOW = datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc)
CAPTURE = {
    "captured_at": "2026-11-01T09:00:00Z",
    "ram_used_bytes": 100 * 1024 * 1024,
    "disk_used_bytes": 500 * 1024 * 1024,
    "source": "Qdrant Cloud console",
}
DOC_ID = uuid.UUID("11111111-1111-4111-8111-111111111111")
_ZERO_HALFVEC = "[" + ",".join(["0"] * 1024) + "]"


# --------------------------------------------------------------------------- #
# The script under test
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def cli():
    name = "capacity_report_under_test"
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# --------------------------------------------------------------------------- #
# Test doubles
# --------------------------------------------------------------------------- #
def _chunk_rows(chunks_per_layout: int = 2) -> dict[str, list[tuple]]:
    rows: dict[str, list[tuple]] = {}
    for layout, _tokenizer in SEED_LAYOUTS:
        rows[layout] = [
            (
                uuid.uuid5(uuid.NAMESPACE_URL, f"{layout}-{number}"),
                DOC_ID,
                "91/2015/QH13",
                ["1"],
                "dan_su",
                date(2017, 1, 1),
                None,
                "ready",
                None,
            )
            for number in range(chunks_per_layout)
        ]
    return rows


def _size_row(relation: str, total: int) -> tuple:
    heap = total // 2
    indexes = total // 4
    toast_fsm_vm = total - heap - indexes
    return (relation, total, heap, indexes, toast_fsm_vm, toast_fsm_vm // 2)


def _table_sizes(total: int = 3_000_000) -> list[tuple]:
    third = total // 3
    parts = (third, third, total - 2 * third)
    return [
        _size_row(relation, part)
        for relation, part in zip(("chunks", "chunk_terms", "vocab"), parts, strict=True)
    ]


def _version_rows(
    name: str = "week6",
    *,
    frozen: bool = True,
    fingerprint: str | None = "a" * 64,
    age_days: int = 1,
    pairs=SEED_LAYOUTS,
) -> list[tuple]:
    frozen_at = NOW - timedelta(days=age_days) if frozen else None
    return [
        (name, layout, tokenizer, fingerprint, frozen_at)
        for layout, tokenizer in pairs
    ]


def test_a_frozen_version_with_retired_rows_still_qualifies(cli) -> None:
    retired = _version_rows("week6", pairs=(("article", "word"), ("article_bc", "syllable")))
    versions = cli._frozen_versions(_version_rows("week6") + retired)
    assert set(versions) == {"week6"}


def _partial_version_rows(name: str = "partial") -> list[tuple]:
    layout, tokenizer = SEED_LAYOUTS[0]
    return [(name, layout, tokenizer, "a" * 64, NOW - timedelta(days=2))]


class _Rows:
    def __init__(self, rows: list[tuple]) -> None:
        self._rows = list(rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self) -> list[tuple]:
        return list(self._rows)

    def __iter__(self):
        return iter(self._rows)


class StubDB:
    """Routes the capacity report's pinned SQL to scripted rows."""

    def __init__(
        self,
        *,
        chunks: dict[str, list[tuple]] | None = None,
        processing: tuple[uuid.UUID, ...] = (),
        jobs: tuple[tuple[uuid.UUID, str], ...] = (),
        versions: list[tuple] | None = None,
        database_bytes: int = 120 * 1024 * 1024,
        table_sizes: list[tuple] | None = None,
        text_bytes: int = 1_000_000,
        dense_bytes: int = 2_000_000,
        counts_bytes: int = 500_000,
        vocab_bytes: int = 50_000,
        frozen_counts=None,
    ) -> None:
        self.chunks = _chunk_rows() if chunks is None else chunks
        self.processing = tuple(processing)
        self.jobs = tuple(jobs)
        self.versions = _version_rows() if versions is None else versions
        self.database_bytes = database_bytes
        self.table_sizes = _table_sizes() if table_sizes is None else table_sizes
        self.text_bytes = text_bytes
        self.dense_bytes = dense_bytes
        self.counts_bytes = counts_bytes
        self.vocab_bytes = vocab_bytes
        self.frozen_counts = frozen_counts
        self.executed: list[str] = []

    def execute(self, sql: str, params=None) -> _Rows:
        text = " ".join(sql.split())
        self.executed.append(text)
        if "pg_database_size" in text:
            return _Rows([(self.database_bytes,)])
        if "pg_total_relation_size(c.oid)" in text:
            return _Rows(self.table_sizes)
        if "pg_column_size(text)" in text:
            return _Rows([(self.text_bytes,)])
        if "pg_column_size(dense)" in text:
            return _Rows([(self.dense_bytes,)])
        if "pg_column_size(counts)" in text:
            return _Rows([(self.counts_bytes,)])
        if "pg_column_size(term)" in text:
            return _Rows([(self.vocab_bytes,)])
        if "corpus_version_docs" in text and "count(*)" in text:
            name, layout = params
            if callable(self.frozen_counts):
                return _Rows([(self.frozen_counts(name, layout),)])
            if isinstance(self.frozen_counts, dict):
                return _Rows([(self.frozen_counts[(name, layout)],)])
            return _Rows([(len(self.chunks.get(layout, [])),)])
        if "FROM public.corpus_versions" in text:
            return _Rows(self.versions)
        if "FROM public.ingest_jobs" in text:
            return _Rows(self.jobs)
        if "FROM public.documents" in text and "status = 'processing'" in text:
            return _Rows([(doc_id,) for doc_id in self.processing])
        if "FROM public.chunks c JOIN public.documents d" in text:
            return _Rows(self.chunks.get(params[0], []))
        raise AssertionError(f"unexpected SQL: {text}")


class FakeIndex:
    def __init__(
        self, *, payloads: dict[str, dict] | None = None, counts: dict[str, int] | None = None
    ) -> None:
        self.payloads = payloads or {}
        self.counts = counts or {}
        self.counted: list[str] = []

    def count(self, collection: str, filter=None) -> int:
        self.counted.append(collection)
        return self.counts.get(collection, len(self.payloads.get(collection, {})))

    def scan_payloads(self, collection: str, doc_id=None) -> dict:
        return dict(self.payloads.get(collection, {}))


class _Response:
    def __init__(self, body: bytes) -> None:
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self) -> bytes:
        return self.body


def _payloads(stub: StubDB, names: list[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for name in names:
        try:
            parsed = parse_collection_name(name, "prod")
        except ValueError:
            continue
        out[name] = index_sync.expected_points(stub, parsed.layout)
    return out


def _happy_names(include_dev_test: bool = True) -> list[str]:
    names = [collection_name("live", layout, tokenizer) for layout, tokenizer in SEED_LAYOUTS]
    names += [collection_name("week6", layout, tokenizer) for layout, tokenizer in SEED_LAYOUTS]
    if include_dev_test:
        names += [
            collection_name("dev", "article_bc", "word"),
            collection_name("test", "article_bc", "word"),
        ]
    return names


def _happy_index(stub: StubDB, names: list[str]) -> FakeIndex:
    return FakeIndex(payloads=_payloads(stub, names))


def _env(**overrides: str) -> dict[str, str]:
    env = {
        "APP_ENV": "prod",
        "DATABASE_URL": "postgresql://prod",
        "DEV_DATABASE_URL": "dev-dsn",
        "QDRANT_URL": "http://qdrant.invalid:6333",
        "QDRANT_API_KEY": "key",
    }
    env.update(overrides)
    return env


def _run(
    cli,
    tmp_path: Path,
    *,
    names: list[str],
    index: FakeIndex,
    prod_db: StubDB | None = None,
    dev_db: StubDB | None = None,
    env: dict[str, str] | None = None,
    capture: dict | None = None,
    now: datetime = NOW,
    argv_extra: tuple[str, ...] = (),
    open_db=None,
    list_collections=None,
    capture_reader=None,
) -> tuple[int, Path]:
    prod_db = StubDB() if prod_db is None else prod_db
    dev_db = prod_db if dev_db is None else dev_db
    output = tmp_path / "capacity-week6.md"

    def _default_open(dsn: str):
        return contextlib.nullcontext(dev_db if dsn == "dev-dsn" else prod_db)

    code = cli.main(
        ["--capture", str(tmp_path / "capture.json"), "--output", str(output), *argv_extra],
        _env() if env is None else env,
        make_index=lambda url, key: index,
        open_db=open_db or _default_open,
        list_collections=list_collections or (lambda url, key: list(names)),
        capture_reader=capture_reader or (lambda path: dict(CAPTURE if capture is None else capture)),
        now=lambda: now,
    )
    return code, output


def _one_line_error(out: str, err: str, code: str) -> None:
    assert out == ""
    lines = err.splitlines()
    assert len(lines) == 1, err
    assert lines[0].startswith(f"capacity_report: {code}: "), err


@contextlib.contextmanager
def _broken_db(dsn: str):
    raise psycopg.OperationalError("database is unreachable")
    yield


def _unavailable_listing(url: str, key) -> list[str]:
    raise SearchIndexUnavailable("Qdrant is unreachable")


# --------------------------------------------------------------------------- #
# HAPPY_PATH
# --------------------------------------------------------------------------- #
def test_happy_path_writes_the_report_and_prints_passed(cli, tmp_path, capsys) -> None:
    stub = StubDB()
    names = _happy_names()
    index = _happy_index(stub, names)

    code, output = _run(cli, tmp_path, names=names, index=index, prod_db=stub)

    captured = capsys.readouterr()
    assert code == 0, captured.err
    assert captured.err == ""
    result = json.loads(captured.out)
    assert result["passed"] is True
    assert "owner_decision" not in result
    assert result["articles"] == {
        "documents": 49,
        "expected": 4887,
        "actual": 4885,
        "exceptions": [
            {
                "law_id": "283/2026/NĐ-CP",
                "expected": 66,
                "actual": 66,
                "exception_reason": "Điều 17 and Điều 67 missing",
            },
            {
                "law_id": "33/2005/QH11",
                "expected": 777,
                "actual": 775,
                "exception_reason": "source-PDF defect",
            },
        ],
    }
    assert [row["status"] for row in result["db"]["rows"]] == ["PASS", "PASS"]
    assert [row["status"] for row in result["qdrant"]["rows"]] == ["PASS", "PASS"]
    assert result["db"]["projected_3072_dense_bytes"] == 3 * result["db"]["logical"]["chunks_dense_bytes"]
    assert result["provenance"]["corpus_version"] == "week6"
    assert result["provenance"]["fingerprint"] == "a" * 64
    assert result["provenance"]["fingerprint_note"] == "recorded, not re-verified"
    assert result["provenance"]["frozen_at"] == "2026-10-31T12:00:00Z"
    assert result["provenance"]["qdrant_url"] == "http://qdrant.invalid:6333"
    assert result["provenance"]["capture_age_seconds"] == 3 * 3600
    assert result["provenance"]["capture_source"] == "Qdrant Cloud console"
    assert len(result["provenance"]["git_head"]) == 40

    live = [row for row in result["collections"] if row["kind"] == "live"]
    frozen = [row for row in result["collections"] if row["kind"] == "frozen"]
    absent = [row for row in result["collections"] if row["status"] == "ABSENT"]
    assert len(live) == len(SEED_LAYOUTS) == len(frozen)
    assert all(row["expected"] == row["actual"] == 2 for row in live + frozen)
    assert len(absent) == 2 * len(SEED_LAYOUTS) - 2  # dev/test each present once

    text = output.read_text(encoding="utf-8")
    assert text.startswith("# Capacity report — week 6")
    for heading in (
        "## Article counts",
        "## Supabase database",
        "## Qdrant cluster",
        "## Collections",
        "## Parity",
        "## Provenance",
        "## Mốc dữ liệu",
    ):
        assert heading in text
    assert "4,887" in text and "4,885" in text and "49 tài liệu" in text
    assert "`33/2005/QH11`" in text and "`283/2026/NĐ-CP`" in text
    assert "3 × chunks.dense" in text
    assert "Owner decision" not in text
    assert "- Result: **PASS**" in text
    assert "Pinned counts: 49 Documents, 4,887 expected, 4,885 actual" in text
    assert "Fingerprint (recorded, not re-verified)" in text
    assert "Qdrant endpoint: `http://qdrant.invalid:6333`" in text
    assert "frozen at `2026-10-31T12:00:00Z`" in text
    assert "(age 3.0 h at generation)" in text
    assert (
        "Frozen expected counts are the current `chunks` joined to "
        "`corpus_version_docs`"
    ) in text


# --------------------------------------------------------------------------- #
# DB_OVER / QDRANT_OVER
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("over", ["three-table", "database"])
def test_db_overage_fails_with_limit_and_used(cli, tmp_path, capsys, over: str) -> None:
    limit = cli.DB_LIMIT_BYTES
    overage = limit + limit // 5
    stub = StubDB(
        table_sizes=_table_sizes(overage) if over == "three-table" else _table_sizes(),
        database_bytes=overage if over == "database" else 120 * 1024 * 1024,
    )
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)

    code, output = _run(
        cli,
        tmp_path,
        names=names,
        index=index,
        prod_db=stub,
        argv_extra=("--owner-decision", "cut the fixed layout"),
    )

    captured = capsys.readouterr()
    assert code == 1
    result = json.loads(captured.out)
    assert result["passed"] is False
    assert result["db"]["passed"] is False
    assert result["owner_decision"] == "cut the fixed layout"
    row = result["db"]["rows"][0 if over == "three-table" else 1]
    assert row["status"] == "FAIL"
    assert row["used_bytes"] == overage
    assert row["limit_bytes"] == limit
    assert row["headroom_pct"] == round((limit - overage) / limit * 100, 1)
    assert row["headroom_pct"] < 0
    text = output.read_text(encoding="utf-8")
    assert "FAIL" in text
    assert "Owner decision: `cut the fixed layout`" in text


def test_fail_without_owner_decision_records_pending(cli, tmp_path, capsys) -> None:
    limit = cli.DB_LIMIT_BYTES
    stub = StubDB(database_bytes=limit + 1, table_sizes=_table_sizes())
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)

    code, _output = _run(cli, tmp_path, names=names, index=index, prod_db=stub)

    captured = capsys.readouterr()
    assert code == 1
    assert json.loads(captured.out)["owner_decision"] == "pending"


@pytest.mark.parametrize(
    ("field", "row_name", "limit_name"),
    [("ram_used_bytes", "RAM", "RAM_LIMIT_BYTES"), ("disk_used_bytes", "disk", "DISK_LIMIT_BYTES")],
)
def test_qdrant_overage_fails(cli, tmp_path, capsys, field: str, row_name: str, limit_name: str) -> None:
    limit = getattr(cli, limit_name)
    overage = limit + limit // 5
    capture = {**CAPTURE, field: overage}
    stub = StubDB()
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)

    code, output = _run(
        cli, tmp_path, names=names, index=index, prod_db=stub, capture=capture
    )

    captured = capsys.readouterr()
    assert code == 1
    result = json.loads(captured.out)
    assert result["qdrant"]["passed"] is False
    row = next(row for row in result["qdrant"]["rows"] if row["name"] == row_name)
    assert row["status"] == "FAIL"
    assert row["used_bytes"] == overage
    assert row["headroom_pct"] == round((limit - overage) / limit * 100, 1)
    assert row["headroom_pct"] < 0
    assert "FAIL" in output.read_text(encoding="utf-8")


# --------------------------------------------------------------------------- #
# COUNT_MISMATCH
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("kind", "version", "pair"),
    [
        ("live", "live", ("fixed", "word")),
        ("frozen", "week6", ("fixed", "word")),
        ("dev", "dev", ("article_bc", "word")),
        ("test", "test", ("article_bc", "word")),
    ],
)
def test_count_mismatch_fails_with_expected_and_actual(
    cli, tmp_path, capsys, kind: str, version: str, pair: tuple[str, str]
) -> None:
    stub = StubDB()
    names = _happy_names()
    index = _happy_index(stub, names)
    target = collection_name(version, *pair)
    expected = len(index_sync.expected_points(stub, pair[0]))
    index.counts[target] = expected + 1

    code, output = _run(cli, tmp_path, names=names, index=index, prod_db=stub)

    captured = capsys.readouterr()
    assert code == 1
    result = json.loads(captured.out)
    row = next(row for row in result["collections"] if row["collection"] == target)
    assert row["kind"] == kind
    assert row["status"] == "FAIL"
    assert row["expected"] == expected
    assert row["actual"] == expected + 1
    assert f"expected {expected}, actual {expected + 1}" in row["detail"]
    text = output.read_text(encoding="utf-8")
    assert target in text
    assert f"expected {expected}, actual {expected + 1}" in text


def test_live_diff_drift_fails_the_collection(cli, tmp_path, capsys) -> None:
    stub = StubDB()
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)
    target = collection_name("live", "fixed", "word")
    index.payloads[target] = dict(list(index.payloads[target].items())[1:])

    code, _output = _run(cli, tmp_path, names=names, index=index, prod_db=stub)

    captured = capsys.readouterr()
    assert code == 1
    result = json.loads(captured.out)
    row = next(row for row in result["collections"] if row["collection"] == target)
    assert row["status"] == "FAIL"
    assert row["expected"] == 2
    assert row["actual"] == 1
    assert row["diff"]["missing_in_index"] == 1


def test_payload_drift_fails_the_collection_without_a_count_change(cli, tmp_path, capsys) -> None:
    stub = StubDB()
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)
    target = collection_name("live", "article_bc", "word")
    payloads = dict(index.payloads[target])
    first = next(iter(payloads))
    payloads[first] = {**payloads[first], "domain": "khac"}
    index.payloads[target] = payloads

    code, _output = _run(cli, tmp_path, names=names, index=index, prod_db=stub)

    captured = capsys.readouterr()
    assert code == 1
    row = next(
        row for row in json.loads(captured.out)["collections"] if row["collection"] == target
    )
    assert row["status"] == "FAIL"
    assert row["expected"] == row["actual"] == 2
    assert row["diff"]["payload_mismatches"] == 1
    assert "1 payload mismatch(es)" in row["detail"]


# --------------------------------------------------------------------------- #
# DEV_TEST
# --------------------------------------------------------------------------- #
def test_absent_dev_test_is_reported_without_changing_the_exit(cli, tmp_path, capsys) -> None:
    stub = StubDB()
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)
    env = _env()
    del env["DEV_DATABASE_URL"]

    code, output = _run(cli, tmp_path, names=names, index=index, prod_db=stub, env=env)

    captured = capsys.readouterr()
    assert code == 0, captured.err
    result = json.loads(captured.out)
    absent = [row for row in result["collections"] if row["status"] == "ABSENT"]
    assert len(absent) == 2 * len(SEED_LAYOUTS)
    assert all(row["kind"] in ("dev", "test") for row in absent)
    assert all(row["expected"] is None and row["actual"] is None for row in absent)
    assert "vắng mặt" in output.read_text(encoding="utf-8")


def test_present_dev_test_without_a_dsn_exits_two(cli, tmp_path, capsys) -> None:
    stub = StubDB()
    names = _happy_names()
    index = _happy_index(stub, names)
    env = _env()
    del env["DEV_DATABASE_URL"]

    code, output = _run(cli, tmp_path, names=names, index=index, prod_db=stub, env=env)

    captured = capsys.readouterr()
    assert code == 2
    _one_line_error(captured.out, captured.err, "invalid_input")
    assert "DEV_DATABASE_URL is not set" in captured.err
    assert not output.exists()


def test_dev_test_collections_are_gated_against_the_dev_database(cli, tmp_path, capsys) -> None:
    prod = StubDB()
    dev = StubDB(chunks=_chunk_rows(chunks_per_layout=1))
    names = _happy_names()
    index = _happy_index(prod, names)

    code, _output = _run(cli, tmp_path, names=names, index=index, prod_db=prod, dev_db=dev)

    captured = capsys.readouterr()
    assert code == 1
    result = json.loads(captured.out)
    for version in ("dev", "test"):
        row = next(
            row
            for row in result["collections"]
            if row["collection"] == collection_name(version, "article_bc", "word")
        )
        assert row["expected"] == 1
        assert row["actual"] == 2
        assert row["status"] == "FAIL"


@pytest.mark.parametrize("version", ["dev", "test"])
def test_dev_test_payload_drift_fails_the_collection(
    cli, tmp_path, capsys, version: str
) -> None:
    stub = StubDB()
    names = _happy_names()
    index = _happy_index(stub, names)
    target = collection_name(version, "article_bc", "word")
    payloads = dict(index.payloads[target])
    first = next(iter(payloads))
    payloads[first] = {**payloads[first], "domain": "khac"}
    index.payloads[target] = payloads

    code, _output = _run(cli, tmp_path, names=names, index=index, prod_db=stub)

    captured = capsys.readouterr()
    assert code == 1
    row = next(
        row for row in json.loads(captured.out)["collections"] if row["collection"] == target
    )
    assert row["status"] == "FAIL"
    assert row["expected"] == row["actual"] == 2
    assert row["diff"]["payload_mismatches"] == 1
    assert "1 payload mismatch(es)" in row["detail"]


# --------------------------------------------------------------------------- #
# OUT_OF_SET
# --------------------------------------------------------------------------- #
def test_out_of_set_collections_fail_and_are_named(cli, tmp_path, capsys) -> None:
    stub = StubDB()
    names = _happy_names(include_dev_test=False) + [
        "tmp__article_bc__word",
        "live__article__syllable",
        "weird__article_bc__word",
        "unparseable",
    ]
    index = _happy_index(stub, names)

    code, output = _run(cli, tmp_path, names=names, index=index, prod_db=stub)

    captured = capsys.readouterr()
    assert code == 1
    result = json.loads(captured.out)
    rows = {
        row["collection"]: row
        for row in result["collections"]
        if row["kind"] == "out_of_set"
    }
    assert set(rows) == {
        "tmp__article_bc__word",
        "live__article__syllable",
        "weird__article_bc__word",
        "unparseable",
    }
    assert all(row["status"] == "FAIL" and row["detail"] for row in rows.values())
    assert "not a SEED_LAYOUTS pair" in rows["live__article__syllable"]["detail"]
    assert "neither live/dev/test nor a fully frozen" in rows["tmp__article_bc__word"]["detail"]
    assert not set(rows) & set(index.counted)
    text = output.read_text(encoding="utf-8")
    for name in rows:
        assert name in text


# --------------------------------------------------------------------------- #
# MISSING_PRECONDITION
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("case", "expected_code"),
    [
        ("non_prod", "invalid_input"),
        ("no_database_url", "invalid_input"),
        ("no_qdrant_url", "invalid_input"),
        ("stale_capture", "capture_stale"),
        ("future_capture", "invalid_capture"),
        ("malformed_capture", "invalid_capture"),
        ("no_frozen_version", "frozen_version_missing"),
        ("processing_docs", "processing_docs"),
        ("queued_job", "quiet_window"),
    ],
)
def test_preconditions_exit_two_without_a_report(
    cli, tmp_path, capsys, case: str, expected_code: str
) -> None:
    stub = StubDB()
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)
    env = _env()
    capture = dict(CAPTURE)
    now = NOW

    if case == "non_prod":
        env["APP_ENV"] = "dev"
    elif case == "no_database_url":
        del env["DATABASE_URL"]
    elif case == "no_qdrant_url":
        del env["QDRANT_URL"]
    elif case == "stale_capture":
        capture["captured_at"] = (NOW - timedelta(hours=25)).isoformat().replace("+00:00", "Z")
    elif case == "future_capture":
        capture["captured_at"] = (NOW + timedelta(hours=1)).isoformat().replace("+00:00", "Z")
    elif case == "malformed_capture":
        capture = {key: value for key, value in CAPTURE.items() if key != "ram_used_bytes"}
    elif case == "no_frozen_version":
        stub.versions = []
    elif case == "processing_docs":
        stub.processing = (uuid.uuid4(),)
    elif case == "queued_job":
        stub.jobs = ((uuid.uuid4(), "queued"),)

    code, output = _run(
        cli,
        tmp_path,
        names=names,
        index=index,
        prod_db=stub,
        env=env,
        capture=capture,
        now=now,
    )

    captured = capsys.readouterr()
    assert code == 2
    _one_line_error(captured.out, captured.err, expected_code)
    assert not output.exists()


def test_a_missing_required_collection_exits_two(cli, tmp_path, capsys) -> None:
    stub = StubDB()
    missing = collection_name("live", *SEED_LAYOUTS[-1])
    names = [name for name in _happy_names(include_dev_test=False) if name != missing]
    index = _happy_index(stub, names)

    code, output = _run(cli, tmp_path, names=names, index=index, prod_db=stub)

    captured = capsys.readouterr()
    assert code == 2
    _one_line_error(captured.out, captured.err, "missing_collection")
    assert missing in captured.err
    assert not output.exists()


def test_a_missing_required_frozen_collection_exits_two(cli, tmp_path, capsys) -> None:
    stub = StubDB()
    missing = collection_name("week6", *SEED_LAYOUTS[-1])
    names = [name for name in _happy_names(include_dev_test=False) if name != missing]
    index = _happy_index(stub, names)

    code, output = _run(cli, tmp_path, names=names, index=index, prod_db=stub)

    captured = capsys.readouterr()
    assert code == 2
    _one_line_error(captured.out, captured.err, "missing_collection")
    assert missing in captured.err
    assert not output.exists()


def test_a_required_frozen_collection_with_zero_members_exits_two(cli, tmp_path, capsys) -> None:
    stub = StubDB(frozen_counts=lambda name, layout: 0 if layout == "fixed" else 2)
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)

    code, output = _run(cli, tmp_path, names=names, index=index, prod_db=stub)

    captured = capsys.readouterr()
    assert code == 2
    _one_line_error(captured.out, captured.err, "empty_expected")
    assert collection_name("week6", "fixed", "word") in captured.err
    assert not output.exists()


def test_a_required_collection_with_zero_expected_points_exits_two(cli, tmp_path, capsys) -> None:
    stub = StubDB(chunks={layout: [] for layout, _tokenizer in SEED_LAYOUTS})
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)

    code, output = _run(cli, tmp_path, names=names, index=index, prod_db=stub)

    captured = capsys.readouterr()
    assert code == 2
    _one_line_error(captured.out, captured.err, "empty_expected")
    assert "live__fixed__word" in captured.err
    assert not output.exists()


def test_a_missing_ac2_table_exits_two(cli, tmp_path, capsys) -> None:
    stub = StubDB(table_sizes=_table_sizes()[:2])  # vocab is missing
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)

    code, output = _run(cli, tmp_path, names=names, index=index, prod_db=stub)

    captured = capsys.readouterr()
    assert code == 2
    _one_line_error(captured.out, captured.err, "table_set_mismatch")
    assert "vocab" in captured.err
    assert not output.exists()


def test_an_unknown_corpus_version_exits_two(cli, tmp_path, capsys) -> None:
    stub = StubDB()
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)

    code, output = _run(
        cli,
        tmp_path,
        names=names,
        index=index,
        prod_db=stub,
        argv_extra=("--corpus-version", "nope"),
    )

    captured = capsys.readouterr()
    assert code == 2
    _one_line_error(captured.out, captured.err, "invalid_version")
    assert "not fully frozen" in captured.err
    assert not output.exists()


def test_a_corpus_version_without_a_fingerprint_exits_two(cli, tmp_path, capsys) -> None:
    stub = StubDB(versions=_version_rows("week6", fingerprint=None))
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)

    code, output = _run(
        cli,
        tmp_path,
        names=names,
        index=index,
        prod_db=stub,
        argv_extra=("--corpus-version", "week6"),
    )

    captured = capsys.readouterr()
    assert code == 2
    _one_line_error(captured.out, captured.err, "invalid_version")
    assert not output.exists()


def test_csv_pin_mismatch_exits_two(cli, tmp_path, capsys, monkeypatch) -> None:
    stub = StubDB()
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)
    counts = dict(cli.load_expectations())
    counts.pop("33/2005/QH11")
    monkeypatch.setattr(cli, "load_expectations", lambda: counts)

    code, output = _run(cli, tmp_path, names=names, index=index, prod_db=stub)

    captured = capsys.readouterr()
    assert code == 2
    _one_line_error(captured.out, captured.err, "csv_mismatch")
    assert not output.exists()


def test_csv_rows_with_an_unexplained_difference_exit_two(
    cli, tmp_path, capsys, monkeypatch
) -> None:
    stub = StubDB()
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)
    counts = dict(cli.load_expectations())
    first, second = "91/2015/QH13", "01/VBHN-VPQH"
    assert counts[first].exception_reason is None
    assert counts[second].exception_reason is None
    counts[first] = replace(counts[first], actual=counts[first].actual + 1)
    counts[second] = replace(counts[second], actual=counts[second].actual - 1)
    monkeypatch.setattr(cli, "load_expectations", lambda: counts)

    code, output = _run(cli, tmp_path, names=names, index=index, prod_db=stub)

    captured = capsys.readouterr()
    assert code == 2
    _one_line_error(captured.out, captured.err, "csv_mismatch")
    assert "without an exception_reason" in captured.err
    assert not output.exists()


def test_a_missing_capture_file_is_an_invalid_capture(cli, tmp_path) -> None:
    with pytest.raises(index_sync.SyncError) as info:
        cli._read_capture(str(tmp_path / "absent.json"))
    assert info.value.code == "invalid_capture"
    assert info.value.exit_code == 2


def test_read_capture_rejects_malformed_json_and_non_objects(cli, tmp_path) -> None:
    malformed = tmp_path / "malformed.json"
    malformed.write_text("{not json", encoding="utf-8")
    with pytest.raises(index_sync.SyncError) as info:
        cli._read_capture(str(malformed))
    assert info.value.code == "invalid_capture"

    listed = tmp_path / "list.json"
    listed.write_text("[1, 2]", encoding="utf-8")
    with pytest.raises(index_sync.SyncError) as info:
        cli._read_capture(str(listed))
    assert info.value.code == "invalid_capture"


# --------------------------------------------------------------------------- #
# UNAVAILABLE
# --------------------------------------------------------------------------- #
def test_database_unavailable_exits_four(cli, tmp_path, capsys) -> None:
    stub = StubDB()
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)

    code, output = _run(
        cli, tmp_path, names=names, index=index, prod_db=stub, open_db=_broken_db
    )

    captured = capsys.readouterr()
    assert code == 4
    _one_line_error(captured.out, captured.err, "database_unavailable")
    assert not output.exists()


def test_qdrant_unavailable_exits_four(cli, tmp_path, capsys) -> None:
    stub = StubDB()
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)

    code, output = _run(
        cli,
        tmp_path,
        names=names,
        index=index,
        prod_db=stub,
        list_collections=_unavailable_listing,
    )

    captured = capsys.readouterr()
    assert code == 4
    _one_line_error(captured.out, captured.err, "search_index_unavailable")
    assert not output.exists()


# --------------------------------------------------------------------------- #
# Raw Qdrant listing
# --------------------------------------------------------------------------- #
def test_list_collections_uses_the_rest_path_and_dedupes(cli, monkeypatch) -> None:
    seen = {}

    def fake_urlopen(request, timeout=None):
        seen["url"] = request.full_url
        seen["headers"] = {key.lower(): value for key, value in request.header_items()}
        body = {"result": {"collections": [{"name": "z"}, {"name": "a"}, {"name": "a"}]}}
        return _Response(json.dumps(body).encode("utf-8"))

    monkeypatch.setattr(cli.urllib.request, "urlopen", fake_urlopen)

    assert cli._list_collections("http://qdrant.example:6333/", "secret") == ["a", "z"]
    assert seen["url"] == "http://qdrant.example:6333/collections"
    assert seen["headers"]["api-key"] == "secret"


@pytest.mark.parametrize("failure", ["http", "url", "non_json", "no_collections"])
def test_list_collections_maps_transport_errors_to_unavailable(
    cli, monkeypatch, failure: str
) -> None:
    def fake_urlopen(request, timeout=None):
        if failure == "http":
            raise urllib.error.HTTPError(request.full_url, 503, "boom", None, None)
        if failure == "url":
            raise urllib.error.URLError("refused")
        if failure == "non_json":
            return _Response(b"<html>not json</html>")
        return _Response(json.dumps({"result": {}}).encode("utf-8"))

    monkeypatch.setattr(cli.urllib.request, "urlopen", fake_urlopen)

    with pytest.raises(SearchIndexUnavailable):
        cli._list_collections("http://qdrant.example:6333", None)


# --------------------------------------------------------------------------- #
# Frozen-version selection and provenance
# --------------------------------------------------------------------------- #
def test_the_latest_frozen_version_is_selected_by_default(cli, tmp_path, capsys) -> None:
    stub = StubDB(
        versions=_version_rows("old", age_days=10) + _version_rows("week6", age_days=1)
    )
    names = _happy_names(include_dev_test=False)
    names += [collection_name("old", layout, tokenizer) for layout, tokenizer in SEED_LAYOUTS]
    index = _happy_index(stub, names)

    code, _output = _run(cli, tmp_path, names=names, index=index, prod_db=stub)

    captured = capsys.readouterr()
    assert code == 0, captured.err
    assert json.loads(captured.out)["provenance"]["corpus_version"] == "week6"


def test_an_explicit_corpus_version_selects_it(cli, tmp_path, capsys) -> None:
    stub = StubDB(
        versions=_version_rows("old", age_days=10) + _version_rows("week6", age_days=1)
    )
    names = _happy_names(include_dev_test=False)
    names += [collection_name("old", layout, tokenizer) for layout, tokenizer in SEED_LAYOUTS]
    index = _happy_index(stub, names)

    code, _output = _run(
        cli,
        tmp_path,
        names=names,
        index=index,
        prod_db=stub,
        argv_extra=("--corpus-version", "old"),
    )

    captured = capsys.readouterr()
    assert code == 0, captured.err
    result = json.loads(captured.out)
    assert result["provenance"]["corpus_version"] == "old"
    frozen_old = [
        row
        for row in result["collections"]
        if row["kind"] == "frozen" and row["version"] == "old"
    ]
    frozen_week6 = [
        row
        for row in result["collections"]
        if row["kind"] == "frozen" and row["version"] == "week6"
    ]
    assert len(frozen_old) == len(SEED_LAYOUTS)
    assert len(frozen_week6) == len(SEED_LAYOUTS)
    assert all(row["status"] == "PASS" for row in frozen_old + frozen_week6)


def test_a_partial_pairs_version_is_not_selected(cli, tmp_path, capsys) -> None:
    stub = StubDB(versions=_version_rows("week6") + _partial_version_rows())
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)

    code, _output = _run(cli, tmp_path, names=names, index=index, prod_db=stub)

    captured = capsys.readouterr()
    assert code == 0, captured.err
    assert json.loads(captured.out)["provenance"]["corpus_version"] == "week6"


def test_a_partial_pairs_version_cannot_be_requested(cli, tmp_path, capsys) -> None:
    stub = StubDB(versions=_version_rows("week6") + _partial_version_rows())
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)

    code, output = _run(
        cli,
        tmp_path,
        names=names,
        index=index,
        prod_db=stub,
        argv_extra=("--corpus-version", "partial"),
    )

    captured = capsys.readouterr()
    assert code == 2
    _one_line_error(captured.out, captured.err, "invalid_version")
    assert not output.exists()


def test_an_unfrozen_version_is_not_selected(cli, tmp_path, capsys) -> None:
    stub = StubDB(versions=_version_rows("week6") + _version_rows("unfrozen", frozen=False))
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)

    code, _output = _run(cli, tmp_path, names=names, index=index, prod_db=stub)

    captured = capsys.readouterr()
    assert code == 0, captured.err
    assert json.loads(captured.out)["provenance"]["corpus_version"] == "week6"


def test_a_version_with_mixed_fingerprints_is_out_of_set(cli, tmp_path, capsys) -> None:
    mixed_name = "mixed"
    mixed = [
        (
            mixed_name,
            layout,
            tokenizer,
            "a" * 64 if number % 2 == 0 else "b" * 64,
            NOW - timedelta(days=1),
        )
        for number, (layout, tokenizer) in enumerate(SEED_LAYOUTS)
    ]
    stub = StubDB(versions=_version_rows("week6") + mixed)
    names = _happy_names(include_dev_test=False) + [
        collection_name(mixed_name, layout, tokenizer) for layout, tokenizer in SEED_LAYOUTS
    ]
    index = _happy_index(stub, names)

    code, _output = _run(cli, tmp_path, names=names, index=index, prod_db=stub)

    captured = capsys.readouterr()
    assert code == 1
    result = json.loads(captured.out)
    assert result["provenance"]["corpus_version"] == "week6"
    rows = [row for row in result["collections"] if row["kind"] == "out_of_set"]
    assert len(rows) == len(SEED_LAYOUTS)
    assert all(row["status"] == "FAIL" for row in rows)
    assert all(
        "neither live/dev/test nor a fully frozen" in row["detail"] for row in rows
    )


# --------------------------------------------------------------------------- #
# Determinism and output
# --------------------------------------------------------------------------- #
def test_structural_measurements_are_identical_across_runs(cli, tmp_path, capsys) -> None:
    stub = StubDB()
    names = _happy_names(include_dev_test=False)
    runs = []
    for ram, moment in ((100 * 1024 * 1024, NOW), (200 * 1024 * 1024, NOW + timedelta(minutes=5))):
        index = _happy_index(stub, names)
        capture = {**CAPTURE, "ram_used_bytes": ram}
        code, _output = _run(
            cli, tmp_path, names=names, index=index, prod_db=stub, capture=capture, now=moment
        )
        captured = capsys.readouterr()
        assert code == 0, captured.err
        runs.append(json.loads(captured.out))

    for key in ("db", "articles"):
        assert runs[0][key] == runs[1][key]
    assert [
        (row["collection"], row["expected"], row["actual"], row["status"])
        for row in runs[0]["collections"]
    ] == [
        (row["collection"], row["expected"], row["actual"], row["status"])
        for row in runs[1]["collections"]
    ]
    assert runs[0]["qdrant"]["rows"][0]["used_bytes"] != runs[1]["qdrant"]["rows"][0]["used_bytes"]


def test_the_report_is_utf8_lf_and_creates_parent_directories(cli, tmp_path, capsys) -> None:
    stub = StubDB()
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)
    output = tmp_path / "tmp" / "new" / "dir" / "report.md"

    code = cli.main(
        ["--capture", str(tmp_path / "capture.json"), "--output", str(output)],
        _env(),
        make_index=lambda url, key: index,
        open_db=lambda dsn: contextlib.nullcontext(stub),
        list_collections=lambda url, key: list(names),
        capture_reader=lambda path: dict(CAPTURE),
        now=lambda: NOW,
    )

    capsys.readouterr()
    assert code == 0
    assert output.is_file()
    data = output.read_bytes()
    assert b"\r" not in data
    assert data.endswith(b"\n")
    assert "Mốc dữ liệu" in data.decode("utf-8")


def test_main_reads_the_capture_file_and_passes_qdrant_credentials(
    cli, tmp_path, capsys
) -> None:
    stub = StubDB()
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)
    capture_path = tmp_path / "capture.json"
    capture_path.write_text(json.dumps(CAPTURE), encoding="utf-8")
    output = tmp_path / "report.md"
    recorded = {}

    def make_index(url, key):
        recorded["url"] = url
        recorded["key"] = key
        return index

    code = cli.main(
        ["--capture", str(capture_path), "--output", str(output)],
        _env(),
        make_index=make_index,
        open_db=lambda dsn: contextlib.nullcontext(stub),
        list_collections=lambda url, key: list(names),
        now=lambda: NOW,
    )

    captured = capsys.readouterr()
    assert code == 0, captured.err
    result = json.loads(captured.out)
    assert result["qdrant"]["capture"] == {
        "captured_at": "2026-11-01T09:00:00Z",
        "ram_used_bytes": CAPTURE["ram_used_bytes"],
        "disk_used_bytes": CAPTURE["disk_used_bytes"],
        "source": CAPTURE["source"],
    }
    assert result["provenance"]["capture_timestamp"] == "2026-11-01T09:00:00Z"
    assert result["provenance"]["capture_age_seconds"] == 3 * 3600
    assert recorded == {"url": "http://qdrant.invalid:6333", "key": "key"}


def test_an_invalid_utf8_capture_exits_two_without_a_report(cli, tmp_path, capsys) -> None:
    stub = StubDB()
    names = _happy_names(include_dev_test=False)
    index = _happy_index(stub, names)
    capture_path = tmp_path / "capture.json"
    capture_path.write_bytes(b"\xff\xfe\xfa{")
    output = tmp_path / "report.md"

    code = cli.main(
        ["--capture", str(capture_path), "--output", str(output)],
        _env(),
        make_index=lambda url, key: index,
        open_db=lambda dsn: contextlib.nullcontext(stub),
        list_collections=lambda url, key: list(names),
        now=lambda: NOW,
    )

    captured = capsys.readouterr()
    assert code == 2
    _one_line_error(captured.out, captured.err, "invalid_capture")
    assert not output.exists()


# --------------------------------------------------------------------------- #
# Pinned SQL against a real Postgres
# --------------------------------------------------------------------------- #
_LEDGER_SCHEMA = f"capacity_test_{uuid.uuid4().hex[:10]}"


@pytest.fixture(scope="module")
def migrated() -> None:
    if not DATABASE_URL:
        if os.environ.get("CI", "").strip().lower() not in ("", "0", "false"):
            pytest.fail("DATABASE_URL is not set in CI; the pinned SQL must run")
        pytest.skip("DATABASE_URL is not set; skipping the pinned-SQL test")
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        connection.execute(_STUB_SQL)
        connection.execute(f'CREATE SCHEMA IF NOT EXISTS "{_LEDGER_SCHEMA}"')
    result = _run_migrate(MIGRATIONS_DIR, _LEDGER_SCHEMA)
    assert result.returncode == 0, result.stderr
    yield
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        connection.execute(f'DROP SCHEMA IF EXISTS "{_LEDGER_SCHEMA}" CASCADE')


def test_pinned_sql_runs_on_postgres(cli, migrated) -> None:
    with psycopg.connect(DATABASE_URL) as connection:
        database_bytes = connection.execute(cli.SQL_DATABASE_SIZE).fetchone()[0]
        assert isinstance(database_bytes, int) and database_bytes > 0

        tables = connection.execute(cli.SQL_TABLE_SIZES).fetchall()
        assert len(tables) == 3
        for _relation, total, heap, indexes, toast_fsm_vm, toast in tables:
            assert total == heap + indexes + toast_fsm_vm
            assert 0 <= toast <= toast_fsm_vm

        for sql in (
            cli.SQL_CHUNK_TEXT_BYTES,
            cli.SQL_CHUNK_DENSE_BYTES,
            cli.SQL_CHUNK_TERM_BYTES,
            cli.SQL_VOCAB_TERM_BYTES,
        ):
            value = connection.execute(sql).fetchone()[0]
            assert isinstance(value, int) and value >= 0

        assert connection.execute(cli.SQL_FROZEN_CHUNKS, ("no-such-version", "article_bc")).fetchone()[0] == 0
        assert isinstance(connection.execute(cli.SQL_FROZEN_VERSIONS).fetchall(), list)
        assert isinstance(connection.execute(cli.SQL_QUIET_WINDOW).fetchall(), list)


def test_pinned_sql_predicates_on_seeded_rows(cli, migrated) -> None:
    version_a = f"cap_a_{uuid.uuid4().hex[:8]}"
    version_b = f"cap_b_{uuid.uuid4().hex[:8]}"
    doc_a, doc_b = uuid.uuid4(), uuid.uuid4()
    with psycopg.connect(DATABASE_URL) as connection:
        for doc_id in (doc_a, doc_b):
            connection.execute(
                "INSERT INTO public.documents "
                "(doc_id, law_id, title_vi, domain, doc_type, issued_date, effective_date, "
                "content_hash) VALUES (%s, %s, 'test', 'dan_su', 'luat', "
                "DATE '2020-01-01', DATE '2020-01-01', %s)",
                (doc_id, f"CAP/{doc_id.hex}", doc_id.hex),
            )
        chunk_rows = (
            (uuid.uuid4(), doc_a, "article_bc", 0),
            (uuid.uuid4(), doc_a, "article_bc", 1),
            (uuid.uuid4(), doc_a, "fixed", 0),
            (uuid.uuid4(), doc_b, "article_bc", 0),
            (uuid.uuid4(), doc_b, "article_bc", 1),
            (uuid.uuid4(), doc_b, "article_bc", 2),
        )
        for chunk_id, doc_id, layout, ordinal in chunk_rows:
            connection.execute(
                "INSERT INTO public.chunks "
                "(chunk_id, doc_id, layout, ordinal, article_ids, text, start_page, end_page, "
                "dense) VALUES (%s, %s, %s, %s, ARRAY['1'], 'text', 1, 1, "
                "%s::extensions.halfvec(1024))",
                (chunk_id, doc_id, layout, ordinal, _ZERO_HALFVEC),
            )
        for version, doc_id in ((version_a, doc_a), (version_b, doc_b)):
            connection.execute(
                "INSERT INTO public.corpus_version_docs (name, doc_id) VALUES (%s, %s)",
                (version, doc_id),
            )
        jobs = {}
        for state in ("queued", "running", "done", "failed"):
            jobs[state] = connection.execute(
                "INSERT INTO public.ingest_jobs (doc_id, state) VALUES (%s, %s) "
                "RETURNING job_id",
                (doc_a if state == "queued" else doc_b if state == "running" else uuid.uuid4(), state),
            ).fetchone()[0]

        quiet = connection.execute(cli.SQL_QUIET_WINDOW).fetchall()
        quiet_ids = {job_id for job_id, _state in quiet}
        assert jobs["queued"] in quiet_ids
        assert jobs["running"] in quiet_ids
        assert jobs["done"] not in quiet_ids
        assert jobs["failed"] not in quiet_ids
        assert {state for _job_id, state in quiet} <= {"queued", "running"}

        assert (
            connection.execute(cli.SQL_FROZEN_CHUNKS, (version_a, "article_bc")).fetchone()[0]
            == 2
        )
        assert (
            connection.execute(cli.SQL_FROZEN_CHUNKS, (version_b, "article_bc")).fetchone()[0]
            == 3
        )
        assert (
            connection.execute(cli.SQL_FROZEN_CHUNKS, (version_a, "fixed")).fetchone()[0]
            == 1
        )
        connection.rollback()
