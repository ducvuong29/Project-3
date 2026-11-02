"""Story 3.2a: ``scripts/drop_retired_layouts.py``.

The script is exercised through ``main`` with a stub database, a recording index and a fake
object store, so the whole dry-run/apply matrix runs without Postgres, Qdrant or Storage. The
``open_db`` injection is deliberately absent: both connection constructors are monkeypatched,
so an inverted dry-run/apply choice or a lost ``with``-exit commit fails here. The SQL itself
is pinned against the real schema in ``test_drop_retired_layouts_sql.py``.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pytest

from adapters.object_store.fake import FakeObjectStore
from rag.ports import ObjectStoreUnavailable, SearchIndexUnavailable

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "drop_retired_layouts.py"

ENV = {
    "DATABASE_URL": "postgresql://unused",
    "QDRANT_URL": "http://qdrant.invalid:6333",
    "QDRANT_API_KEY": "qdrant-key",
    "SUPABASE_URL": "https://drop.supabase.co",
    "SUPABASE_SERVICE_ROLE_KEY": "service-key",
}
ZERO_ROWS = {"chunk_terms": 0, "vocab": 0, "chunks": 0, "corpus_versions": 0}
DIRTY_ROWS = {"chunk_terms": 4, "vocab": 1, "chunks": 1, "corpus_versions": 2}
RETIRED = ["live__article__word", "week6__article_bc__syllable"]
SNAPSHOTS = [
    "corpus_versions/week6/article__word.snapshot",
    "corpus_versions/week6/article_bc__syllable.snapshot.gz",
]
KEPT = ["live__article_bc__word", "week6__fixed__word"]


@pytest.fixture(scope="module")
def cli():
    name = "drop_retired_layouts_under_test"
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# --------------------------------------------------------------------------- #
# Stubs
# --------------------------------------------------------------------------- #
@dataclass
class _Rows:
    rows: list[tuple]

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return list(self.rows)


class StubDB:
    """Answers the script's read queries and records the deletes it would run."""

    def __init__(
        self,
        *,
        counts: dict[str, int] | None = None,
        names: tuple[str, ...] = (),
        snapshot_paths: tuple[tuple[str, ...], ...] = (),
        fail_delete: BaseException | None = None,
    ) -> None:
        self.counts = dict(ZERO_ROWS if counts is None else counts)
        self.names = list(names)
        self.snapshot_paths = list(snapshot_paths)
        self.fail_delete = fail_delete
        self.deletes: list[str] = []
        self.rollbacks = 0

    def rollback(self) -> None:
        self.rollbacks += 1

    def execute(self, sql: str, params: tuple = ()) -> _Rows:
        normalized = " ".join(sql.split())
        if normalized.startswith("DELETE"):
            if self.fail_delete is not None:
                raise self.fail_delete
            self.deletes.append(normalized)
            return _Rows([])
        if "FROM public.chunk_terms" in normalized:
            return _Rows([(self.counts["chunk_terms"],)])
        if "FROM public.vocab" in normalized:
            return _Rows([(self.counts["vocab"],)])
        if "FROM public.chunks" in normalized:
            return _Rows([(self.counts["chunks"],)])
        if normalized.startswith("SELECT count(*) FROM public.corpus_versions"):
            return _Rows([(self.counts["corpus_versions"],)])
        if normalized.startswith("SELECT DISTINCT name FROM public.corpus_versions"):
            return _Rows([(name,) for name in self.names])
        if normalized.startswith("SELECT snapshot_paths FROM public.corpus_versions"):
            return _Rows([(list(paths),) for paths in self.snapshot_paths])
        raise AssertionError(f"unexpected SQL: {normalized}")


class RecordingIndex:
    """Serves a fixed listing; records drops and can fail on one collection."""

    def __init__(
        self,
        names: tuple[str, ...] = (),
        *,
        fail_on: str | None = None,
        error: BaseException | None = None,
    ) -> None:
        self.names = sorted(names)
        self.fail_on = fail_on
        self.error = error
        self.dropped: list[str] = []

    def list_collections(self) -> list[str]:
        return sorted(self.names)

    def drop_collection(self, name: str) -> None:
        if name == self.fail_on and self.error is not None:
            raise self.error
        self.dropped.append(name)
        if name in self.names:
            self.names.remove(name)


class RecordingStore(FakeObjectStore):
    def __init__(self, *args, fail_remove: BaseException | None = None, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.prefixes: list[str] = []
        self.fail_remove = fail_remove

    def list(self, prefix: str):
        self.prefixes.append(prefix)
        return super().list(prefix)

    def remove(self, paths) -> None:
        if self.fail_remove is not None:
            raise self.fail_remove
        super().remove(paths)


class _ConnectionContext:
    """Stand-in for ``psycopg.connect``/``open_readonly``'s context manager."""

    def __init__(self, db: StubDB) -> None:
        self.db = db
        self.exit_args: tuple | None = None

    def __enter__(self) -> StubDB:
        return self.db

    def __exit__(self, *args) -> bool:
        self.exit_args = args
        return False


def _store(*paths: str, fail_remove: BaseException | None = None) -> RecordingStore:
    when = datetime(2026, 1, 1, tzinfo=timezone.utc)
    objects = {path: when for path in paths}
    return RecordingStore(
        objects=objects,
        contents={path: b"snapshot" for path in objects},
        fail_remove=fail_remove,
    )


def _dirty_world(
    *,
    fail_index: tuple[str, BaseException] | None = None,
    fail_store: BaseException | None = None,
    fail_db: BaseException | None = None,
) -> tuple[StubDB, RecordingIndex, RecordingStore]:
    db = StubDB(
        counts=DIRTY_ROWS,
        names=("week6",),
        snapshot_paths=(("corpus_versions/week6/article__word.snapshot",),),
        fail_delete=fail_db,
    )
    index = RecordingIndex(
        names=(*KEPT, *RETIRED),
        fail_on=fail_index[0] if fail_index else None,
        error=fail_index[1] if fail_index else None,
    )
    store = _store(
        *SNAPSHOTS,
        "corpus_versions/week6/fixed__word.snapshot",
        fail_remove=fail_store,
    )
    return db, index, store


def _invoke(cli, monkeypatch, capsys, *, db, index, store, argv=()):
    """Run ``main`` with both connection constructors monkeypatched (no ``open_db`` hook)."""
    context = _ConnectionContext(db)
    calls: dict[str, str] = {}

    def readonly(dsn: str) -> _ConnectionContext:
        calls["readonly"] = dsn
        return context

    def connect(dsn: str) -> _ConnectionContext:
        calls["connect"] = dsn
        return context

    monkeypatch.setattr(cli.index_sync, "open_readonly", readonly)
    monkeypatch.setattr(cli.psycopg, "connect", connect)
    code = cli.main(
        list(argv),
        ENV,
        make_index=lambda url, key: index,
        make_store=lambda environment: store,
    )
    return code, capsys.readouterr(), context, calls


def _assert_one_line(captured, code: str) -> None:
    assert captured.out == ""
    lines = captured.err.splitlines()
    assert len(lines) == 1, captured.err
    assert lines[0].startswith(f"drop_retired_layouts: {code}: "), captured.err


# --------------------------------------------------------------------------- #
# Dry run / apply / rerun
# --------------------------------------------------------------------------- #
def test_a_dry_run_prints_the_plan_and_writes_nothing(cli, monkeypatch, capsys) -> None:
    db, index, store = _dirty_world()

    code, captured, context, calls = _invoke(cli, monkeypatch, capsys, db=db, index=index, store=store)

    assert code == 0
    assert captured.err == ""
    assert json.loads(captured.out) == {
        "apply": False,
        "plan": {"collections": RETIRED, "snapshot_objects": SNAPSHOTS, "rows": DIRTY_ROWS},
        "warnings": [],
        "remaining_collections": KEPT,
    }
    assert index.dropped == []
    assert store.removed == []
    assert db.deletes == []
    assert db.rollbacks == 0
    assert calls == {"readonly": ENV["DATABASE_URL"]}
    assert context.exit_args == (None, None, None)


def test_apply_drops_only_retired_collections_objects_and_rows(cli, monkeypatch, capsys) -> None:
    db, index, store = _dirty_world()

    code, captured, context, calls = _invoke(
        cli, monkeypatch, capsys, db=db, index=index, store=store, argv=["--apply"]
    )

    assert code == 0
    assert captured.err == ""
    assert json.loads(captured.out) == {
        "apply": True,
        "dropped_collections": RETIRED,
        "removed_snapshot_objects": SNAPSHOTS,
        "deleted_rows": DIRTY_ROWS,
        "warnings": [],
        "remaining_collections": KEPT,
    }
    # Kept data is untouched.
    assert index.names == KEPT
    assert store.removed == SNAPSHOTS
    assert set(store.objects) == {"corpus_versions/week6/fixed__word.snapshot"}
    # The four deletes run in the prescribed order.
    assert len(db.deletes) == 4
    assert "chunk_terms" in db.deletes[0] and "tokenizer = 'syllable'" in db.deletes[0]
    assert "vocab" in db.deletes[1] and "tokenizer = 'syllable'" in db.deletes[1]
    assert "chunks" in db.deletes[2] and "layout = 'article'" in db.deletes[2]
    assert "corpus_versions" in db.deletes[3]
    # Planning ends before the remote calls; the delete transaction is committed by __exit__.
    assert db.rollbacks == 1
    assert calls == {"connect": ENV["DATABASE_URL"]}
    assert context.exit_args == (None, None, None)


def test_a_second_apply_on_a_clean_state_is_a_no_op(cli, monkeypatch, capsys) -> None:
    db = StubDB()
    index = RecordingIndex(names=("live__article_bc__word",))
    store = _store("corpus_versions/week6/fixed__word.snapshot")

    code, captured, _, _ = _invoke(
        cli, monkeypatch, capsys, db=db, index=index, store=store, argv=["--apply"]
    )

    assert code == 0
    assert json.loads(captured.out) == {
        "apply": True,
        "dropped_collections": [],
        "removed_snapshot_objects": [],
        "deleted_rows": ZERO_ROWS,
        "warnings": [],
        "remaining_collections": ["live__article_bc__word"],
    }
    assert index.names == ["live__article_bc__word"]
    assert store.removed == []
    assert len(db.deletes) == 4  # idempotent statements, no rows touched


# --------------------------------------------------------------------------- #
# Partial failure: later steps stay untouched and a rerun finishes
# --------------------------------------------------------------------------- #
def test_a_qdrant_failure_stops_before_storage_and_the_database(cli, monkeypatch, capsys) -> None:
    error = SearchIndexUnavailable("connection refused")
    db, index, store = _dirty_world(fail_index=(RETIRED[1], error))

    code, captured, context, calls = _invoke(
        cli, monkeypatch, capsys, db=db, index=index, store=store, argv=["--apply"]
    )

    assert code == 4
    _assert_one_line(captured, "search_index_unavailable")
    assert index.dropped == RETIRED[:1]  # the first drop succeeded, the second failed
    assert store.removed == []
    assert db.deletes == []
    assert calls == {"connect": ENV["DATABASE_URL"]}
    assert context.exit_args is not None and context.exit_args[1] is error

    index.fail_on = None
    code, captured, _, _ = _invoke(
        cli, monkeypatch, capsys, db=db, index=index, store=store, argv=["--apply"]
    )
    assert code == 0
    result = json.loads(captured.out)
    assert result["dropped_collections"] == RETIRED[1:]
    assert result["removed_snapshot_objects"] == SNAPSHOTS
    assert db.deletes


def test_a_storage_failure_stops_before_the_database_and_the_rerun_finishes(cli, monkeypatch, capsys) -> None:
    error = ObjectStoreUnavailable("storage answered 503")
    db, index, store = _dirty_world(fail_store=error)

    code, captured, context, _ = _invoke(
        cli, monkeypatch, capsys, db=db, index=index, store=store, argv=["--apply"]
    )

    assert code == 4
    _assert_one_line(captured, "object_store_unavailable")
    assert index.dropped == RETIRED
    assert store.removed == []
    assert db.deletes == []
    assert context.exit_args is not None and context.exit_args[1] is error

    store.fail_remove = None
    code, captured, _, _ = _invoke(
        cli, monkeypatch, capsys, db=db, index=index, store=store, argv=["--apply"]
    )
    assert code == 0
    result = json.loads(captured.out)
    assert result["dropped_collections"] == []
    assert result["removed_snapshot_objects"] == SNAPSHOTS
    assert len(db.deletes) == 4


def test_a_database_failure_leaves_the_transaction_rolled_back_and_the_rerun_finishes(cli, monkeypatch, capsys) -> None:
    error = RuntimeError("deadlock detected")
    db, index, store = _dirty_world(fail_db=error)

    code, captured, context, _ = _invoke(
        cli, monkeypatch, capsys, db=db, index=index, store=store, argv=["--apply"]
    )

    assert code == 4
    _assert_one_line(captured, "error")
    assert index.dropped == RETIRED
    assert store.removed == SNAPSHOTS
    assert db.deletes == []
    assert context.exit_args is not None and context.exit_args[1] is error

    db.fail_delete = None
    code, captured, _, _ = _invoke(
        cli, monkeypatch, capsys, db=db, index=index, store=store, argv=["--apply"]
    )
    assert code == 0
    result = json.loads(captured.out)
    assert result["dropped_collections"] == []
    assert result["removed_snapshot_objects"] == []  # already gone: the re-list is empty
    assert result["deleted_rows"] == DIRTY_ROWS
    assert len(db.deletes) == 4


# --------------------------------------------------------------------------- #
# Name guard and prefix derivation
# --------------------------------------------------------------------------- #
def test_tmp_and_out_of_set_collections_are_only_warnings(cli, monkeypatch, capsys) -> None:
    names = ("tmp__x", "tmp__article__word", "junk", "live__article__syllable")
    db = StubDB()
    index = RecordingIndex(names=names)
    store = _store()

    code, captured, _, _ = _invoke(cli, monkeypatch, capsys, db=db, index=index, store=store)

    assert code == 0
    result = json.loads(captured.out)
    assert result["plan"]["collections"] == []
    assert result["remaining_collections"] == sorted(names)
    warnings = result["warnings"]
    assert len(warnings) == 4
    assert warnings[0].startswith("junk: unparseable collection name: ")
    assert warnings[1] == "live__article__syllable: pair article/syllable is out of set; never dropped"
    assert warnings[2] == "tmp__article__word: tmp__ collection; never dropped"
    assert warnings[3] == "tmp__x: tmp__ collection; never dropped"
    assert index.dropped == []

    code, captured, _, _ = _invoke(
        cli, monkeypatch, capsys, db=db, index=index, store=store, argv=["--apply"]
    )
    assert code == 0
    assert json.loads(captured.out)["dropped_collections"] == []
    assert index.dropped == []


def test_stored_snapshot_paths_do_not_double_the_corpus_versions_prefix(cli, monkeypatch, capsys) -> None:
    db = StubDB(
        names=("v2026",),
        snapshot_paths=(("corpus_versions/v2026/article__word.snapshot",),),
    )
    index = RecordingIndex()
    store = _store("corpus_versions/v2026/article__word.snapshot")

    code, captured, _, _ = _invoke(cli, monkeypatch, capsys, db=db, index=index, store=store)

    assert code == 0
    assert store.prefixes == ["corpus_versions/v2026"]
    assert json.loads(captured.out)["plan"]["snapshot_objects"] == [
        "corpus_versions/v2026/article__word.snapshot"
    ]


# --------------------------------------------------------------------------- #
# Input contract
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "missing", ["DATABASE_URL", "QDRANT_URL", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY"]
)
def test_missing_environment_exits_two_before_connecting(cli, capsys, missing: str) -> None:
    env = {key: value for key, value in ENV.items() if key != missing}

    code = cli.main(
        [],
        env,
        make_index=lambda url, key: pytest.fail("must not connect"),
        make_store=lambda environment: pytest.fail("must not connect"),
    )

    assert code == 2
    captured = capsys.readouterr()
    assert missing in captured.err
    _assert_one_line(captured, "invalid_input")


def test_an_unknown_flag_exits_two_as_one_line(cli, capsys) -> None:
    code = cli.main(["--nope"], ENV)

    assert code == 2
    _assert_one_line(capsys.readouterr(), "invalid_input")
