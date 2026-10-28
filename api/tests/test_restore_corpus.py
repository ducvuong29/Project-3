"""Story 2.9b: ``scripts/restore_corpus.py``.

The script is exercised through ``main`` with a stub ``corpus_versions`` connection, a
recording index and a fake object store, so the whole exit-code contract runs without
Postgres or Qdrant. One no-network test covers each failure mode of the frozen matrix.
"""

from __future__ import annotations

import contextlib
import gzip
import hashlib
import importlib.util
import json
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path

import pytest

from adapters.object_store.fake import FakeObjectStore
from rag.ingest.stages import SEED_LAYOUTS
from rag.ports import ObjectStoreUnavailable, SearchIndexUnavailable

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "restore_corpus.py"

NAME = "v10"
ENV = {
    "APP_ENV": "prod",
    "DATABASE_URL": "postgresql://unused",
    "QDRANT_URL": "http://qdrant.invalid:6333",
    "SUPABASE_URL": "https://restore.supabase.co",
    "SUPABASE_SERVICE_ROLE_KEY": "service-key",
}
COLLECTIONS = [f"{NAME}__{layout}__{tokenizer}" for layout, tokenizer in SEED_LAYOUTS]


@pytest.fixture(scope="module")
def cli():
    name = "restore_corpus_under_test"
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

    def __iter__(self):
        return iter(self.rows)


class StubDB:
    """Answers the script's three queries from a per-pair ``corpus_versions`` map."""

    def __init__(
        self,
        rows: dict[tuple[str, str], tuple],
        members: list[uuid.UUID] | None = None,
        counts: dict[str, int] | None = None,
    ) -> None:
        self.rows = rows
        self.members = members or []
        self.counts = counts or {}
        self.queries: list[tuple[str, tuple]] = []

    def execute(self, sql: str, params: tuple = ()) -> _Rows:
        self.queries.append((" ".join(sql.split()), params))
        if "FROM public.corpus_versions" in sql:
            return _Rows([self.rows[(params[1], params[2])]] if (params[1], params[2]) in self.rows else [])
        if "FROM public.corpus_version_docs" in sql:
            return _Rows([(doc_id,) for doc_id in self.members])
        if "FROM public.chunks" in sql:
            return _Rows(sorted(self.counts.items()))
        raise AssertionError(f"unexpected SQL: {sql}")


class RestoreIndex:
    """Records uploaded snapshots and serves a fixed post-restore payload state."""

    def __init__(
        self,
        payloads: dict[str, dict[uuid.UUID, dict]] | None = None,
        failure: BaseException | None = None,
    ) -> None:
        self.payloads = payloads or {}
        self.failure = failure
        self.restored: dict[str, bytes] = {}

    def restore_snapshot(self, collection: str, data: bytes) -> None:
        if self.failure is not None:
            raise self.failure
        self.restored[collection] = data

    def scan_payloads(self, collection: str, doc_id: uuid.UUID | None = None):
        return dict(self.payloads.get(collection, {}))


def _snapshot_path(layout: str, tokenizer: str, suffix: str = "") -> str:
    return f"corpus_versions/{NAME}/{layout}__{tokenizer}.snapshot{suffix}"


def _row(
    layout: str,
    tokenizer: str,
    data: bytes,
    *,
    status: str = "stored",
    paths: list[str] | None = None,
    names: list[str] | None = None,
    digests: list[str] | None = None,
    snapshot: str | None = None,
) -> tuple:
    snapshot = snapshot or f"snap-{NAME}__{layout}__{tokenizer}.snapshot"
    paths = [_snapshot_path(layout, tokenizer)] if paths is None else paths
    names = [snapshot] * len(paths) if names is None else names
    digests = [hashlib.sha256(data).hexdigest()] if digests is None else digests
    return (names, paths, digests, status)


def _store_for(rows: dict[tuple[str, str], tuple], blobs: dict[str, bytes]) -> FakeObjectStore:
    return FakeObjectStore(contents=dict(blobs))


def _world(
    *,
    data: bytes = b"snapshot-bytes",
    members: list[uuid.UUID] | None = None,
    counts: dict[str, int] | None = None,
    payloads: dict[str, dict[uuid.UUID, dict]] | None = None,
    rows: dict[tuple[str, str], tuple] | None = None,
    blobs: dict[str, bytes] | None = None,
):
    """A valid four-pair world; callers override one dimension per test."""
    member = members[0] if members else uuid.uuid4()
    members = [member] if members is None else members
    counts = {"fixed": 1, "article_bc": 1} if counts is None else counts
    if rows is None:
        rows = {
            pair: _row(*pair, data)
            for pair in SEED_LAYOUTS
        }
    if blobs is None:
        blobs = {paths[0]: data for _names, paths, _digests, _status in rows.values()}
    if payloads is None:
        payloads = {
            COLLECTIONS[0]: {uuid.uuid4(): {"doc_id": str(member), "lifecycle": "ready"}},
            COLLECTIONS[2]: {uuid.uuid4(): {"doc_id": str(member), "lifecycle": "ready"}},
            COLLECTIONS[3]: {uuid.uuid4(): {"doc_id": str(member), "lifecycle": "ready"}},
        }
    db = StubDB(rows, members=members, counts=counts)
    index = RestoreIndex(payloads)
    store = _store_for(rows, blobs)
    return db, index, store


def _run(cli, db: StubDB, index: RestoreIndex, store, *, name: str = NAME, env=None, open_db=None):
    return cli.main(
        [name],
        env or ENV,
        open_db=open_db or (lambda dsn: contextlib.nullcontext(db)),
        make_index=lambda url, key: index,
        make_store=lambda environment: store,
    )


def _assert_one_line(captured, code: str, exit_code: int) -> None:
    assert captured.out == ""
    lines = captured.err.splitlines()
    assert len(lines) == 1, captured.err
    assert lines[0].startswith(f"restore_corpus: {code}: "), captured.err
    assert not any(line.startswith(("event:", "data:")) for line in lines)


# --------------------------------------------------------------------------- #
# Success
# --------------------------------------------------------------------------- #
def test_restore_uploads_verified_parts_and_checks_every_target(cli, capsys) -> None:
    member = uuid.uuid4()
    db, index, store = _world(members=[member])

    assert _run(cli, db, index, store) == 0

    captured = capsys.readouterr()
    assert captured.err == ""
    result = json.loads(captured.out)
    assert result == {
        "name": NAME,
        "restored": [
            {"collection": COLLECTIONS[0], "parts": 1, "points": 1},
            {"collection": COLLECTIONS[1], "parts": 1, "points": 0},
            {"collection": COLLECTIONS[2], "parts": 1, "points": 1},
            {"collection": COLLECTIONS[3], "parts": 1, "points": 1},
        ],
    }
    assert list(index.restored) == COLLECTIONS
    assert all(blob == b"snapshot-bytes" for blob in index.restored.values())


def test_retired_non_members_are_ignored_and_a_tombstoned_member_counts(cli, capsys) -> None:
    member = uuid.uuid4()
    payloads = {
        COLLECTIONS[0]: {
            uuid.uuid4(): {"doc_id": str(member), "lifecycle": "ready"},
            uuid.uuid4(): {"doc_id": str(uuid.uuid4()), "lifecycle": "retired"},
            uuid.uuid4(): {"doc_id": "not-a-uuid", "lifecycle": "ready"},
        },
        COLLECTIONS[2]: {uuid.uuid4(): {"doc_id": str(member), "lifecycle": "ready"}},
        COLLECTIONS[3]: {uuid.uuid4(): {"doc_id": str(member), "lifecycle": "ready"}},
    }
    db, index, store = _world(members=[member], payloads=payloads)

    assert _run(cli, db, index, store) == 0

    result = json.loads(capsys.readouterr().out)
    assert [entry["points"] for entry in result["restored"]] == [1, 0, 1, 1]


def test_gzip_parts_are_reassembled_before_the_restore(cli, capsys) -> None:
    member = uuid.uuid4()
    data = b"portable snapshot payload " * 100
    compressed = gzip.compress(data, mtime=0)
    first, second = compressed[: len(compressed) // 2], compressed[len(compressed) // 2 :]
    rows = {}
    blobs = {}
    for layout, tokenizer in SEED_LAYOUTS:
        paths = [
            _snapshot_path(layout, tokenizer, ".gz.part-001"),
            _snapshot_path(layout, tokenizer, ".gz.part-002"),
        ]
        rows[(layout, tokenizer)] = _row(
            layout,
            tokenizer,
            data,
            paths=paths,
            digests=[hashlib.sha256(first).hexdigest(), hashlib.sha256(second).hexdigest()],
        )
        blobs[paths[0]], blobs[paths[1]] = first, second
    db, index, store = _world(members=[member], rows=rows, blobs=blobs)

    assert _run(cli, db, index, store) == 0

    result = json.loads(capsys.readouterr().out)
    assert all(entry["parts"] == 2 for entry in result["restored"])
    assert all(blob == data for blob in index.restored.values())


# --------------------------------------------------------------------------- #
# Nothing to restore (exit 2)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "mutate",
    [
        "missing",
        "empty_names",
        "empty_paths",
        "empty_digests",
        "status_unavailable",
    ],
)
def test_a_version_without_stored_snapshots_exits_two(cli, capsys, mutate) -> None:
    db, index, store = _world()
    layout, tokenizer = SEED_LAYOUTS[1]
    if mutate == "missing":
        del db.rows[(layout, tokenizer)]
    elif mutate == "status_unavailable":
        names, paths, digests, _status = db.rows[(layout, tokenizer)]
        db.rows[(layout, tokenizer)] = (names, paths, digests, "unavailable")
    else:
        names, paths, digests, status = db.rows[(layout, tokenizer)]
        if mutate == "empty_names":
            names = []
        elif mutate == "empty_paths":
            paths = []
        else:
            digests = []
        db.rows[(layout, tokenizer)] = (names, paths, digests, status)

    assert _run(cli, db, index, store) == 2
    _assert_one_line(capsys.readouterr(), "version_unavailable", 2)
    assert index.restored == {}


# --------------------------------------------------------------------------- #
# Corrupt snapshots (exit 4, always before the first restore)
# --------------------------------------------------------------------------- #
def test_array_length_disagreement_exits_four_before_any_restore(cli, capsys) -> None:
    db, index, store = _world()
    layout, tokenizer = SEED_LAYOUTS[0]
    names, paths, digests, status = db.rows[(layout, tokenizer)]
    db.rows[(layout, tokenizer)] = (names, paths + ["extra"], digests, status)

    assert _run(cli, db, index, store) == 4
    _assert_one_line(capsys.readouterr(), "corrupt_snapshot", 4)
    assert index.restored == {}


def test_a_missing_object_exits_four_before_any_restore(cli, capsys) -> None:
    db, index, store = _world()
    store.contents.pop(db.rows[SEED_LAYOUTS[0]][1][0])

    assert _run(cli, db, index, store) == 4
    _assert_one_line(capsys.readouterr(), "corrupt_snapshot", 4)
    assert index.restored == {}


def test_a_part_checksum_mismatch_exits_four_before_any_restore(cli, capsys) -> None:
    db, index, store = _world()
    path = db.rows[SEED_LAYOUTS[2]][1][0]
    store.contents[path] = b"tampered"

    assert _run(cli, db, index, store) == 4
    _assert_one_line(capsys.readouterr(), "corrupt_snapshot", 4)
    assert index.restored == {}


def test_invalid_gzip_exits_four_before_any_restore(cli, capsys) -> None:
    db, index, store = _world()
    layout, tokenizer = SEED_LAYOUTS[3]
    blob = b"not gzip at all"
    path = _snapshot_path(layout, tokenizer, ".gz")
    db.rows[(layout, tokenizer)] = _row(layout, tokenizer, blob, paths=[path])
    store.contents[path] = blob

    assert _run(cli, db, index, store) == 4
    _assert_one_line(capsys.readouterr(), "corrupt_snapshot", 4)
    assert index.restored == {}


def test_qdrant_rejecting_the_bytes_is_a_corrupt_snapshot(cli, capsys) -> None:
    db, _, store = _world()
    index = RestoreIndex(failure=ValueError("cannot parse snapshot"))

    assert _run(cli, db, index, store) == 4
    _assert_one_line(capsys.readouterr(), "corrupt_snapshot", 4)


def test_an_unavailable_qdrant_during_restore_exits_four(cli, capsys) -> None:
    db, _, store = _world()
    index = RestoreIndex(failure=SearchIndexUnavailable("connection refused"))

    assert _run(cli, db, index, store) == 4
    _assert_one_line(capsys.readouterr(), "unavailable", 4)


# --------------------------------------------------------------------------- #
# Post-restore verification (exit 4 restore_mismatch)
# --------------------------------------------------------------------------- #
def test_a_member_point_that_is_not_ready_is_a_restore_mismatch(cli, capsys) -> None:
    member = uuid.uuid4()
    payloads = {
        COLLECTIONS[0]: {uuid.uuid4(): {"doc_id": str(member), "lifecycle": "retired"}},
        COLLECTIONS[2]: {uuid.uuid4(): {"doc_id": str(member), "lifecycle": "ready"}},
        COLLECTIONS[3]: {uuid.uuid4(): {"doc_id": str(member), "lifecycle": "ready"}},
    }
    db, index, store = _world(members=[member], payloads=payloads)

    assert _run(cli, db, index, store) == 4
    captured = capsys.readouterr()
    _assert_one_line(captured, "restore_mismatch", 4)
    assert "expected 'ready'" in captured.err
    assert list(index.restored) == COLLECTIONS  # the state is inspected after every upload


def test_a_member_count_mismatch_is_a_restore_mismatch(cli, capsys) -> None:
    member = uuid.uuid4()
    payloads = {
        COLLECTIONS[0]: {uuid.uuid4(): {"doc_id": str(member), "lifecycle": "ready"}},
        COLLECTIONS[2]: {uuid.uuid4(): {"doc_id": str(member), "lifecycle": "ready"}},
        COLLECTIONS[3]: {uuid.uuid4(): {"doc_id": str(member), "lifecycle": "ready"}},
    }
    db, index, store = _world(members=[member], counts={"fixed": 1, "article_bc": 2}, payloads=payloads)

    assert _run(cli, db, index, store) == 4
    captured = capsys.readouterr()
    _assert_one_line(captured, "restore_mismatch", 4)
    assert "expected 2" in captured.err


# --------------------------------------------------------------------------- #
# Inputs, defaults and unavailable services
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("name", ["live", "dev", "test", "AB", ""])
def test_bad_names_exit_one_before_connecting(cli, capsys, name: str) -> None:
    db, index, store = _world()
    code = cli.main(
        [name] if name else [],
        ENV,
        open_db=lambda dsn: pytest.fail("must not connect"),
        make_index=lambda url, key: pytest.fail("must not connect"),
        make_store=lambda env: pytest.fail("must not connect"),
    )
    assert code == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    lines = captured.err.strip().splitlines()
    assert len(lines) == 1
    assert lines[0].startswith(("restore_corpus: invalid_input: ", "restore_corpus: invalid_name: "))


def test_a_non_prod_env_cannot_name_live_collections(cli, capsys) -> None:
    db, index, store = _world()
    assert (
        _run(
            cli,
            db,
            index,
            store,
            env={**ENV, "APP_ENV": "dev"},
        )
        == 1
    )
    _assert_one_line(capsys.readouterr(), "invalid_input", 1)


@pytest.mark.parametrize("missing", ["DATABASE_URL", "QDRANT_URL"])
def test_missing_environment_exits_one_before_connecting(cli, capsys, missing: str) -> None:
    env = {k: v for k, v in ENV.items() if k != missing}
    code = cli.main(
        [NAME],
        env,
        open_db=lambda dsn: pytest.fail("must not connect"),
        make_index=lambda url, key: pytest.fail("must not connect"),
        make_store=lambda e: pytest.fail("must not connect"),
    )
    assert code == 1
    captured = capsys.readouterr()
    assert missing in captured.err
    _assert_one_line(captured, "invalid_input", 1)


def test_missing_storage_environment_exits_one_before_the_database(cli, capsys) -> None:
    env = {k: v for k, v in ENV.items() if k != "SUPABASE_SERVICE_ROLE_KEY"}
    code = cli.main(
        [NAME],
        env,
        open_db=lambda dsn: pytest.fail("must not connect"),
        make_index=lambda url, key: pytest.fail("must not connect"),
    )
    assert code == 1
    captured = capsys.readouterr()
    assert "SUPABASE_SERVICE_ROLE_KEY" in captured.err
    _assert_one_line(captured, "invalid_input", 1)


def test_a_store_construction_error_is_one_line_exit_four(cli, capsys, monkeypatch) -> None:
    def broken(url, key, bucket):
        raise RuntimeError("invalid URL")

    monkeypatch.setattr(cli, "connect_store", broken)
    monkeypatch.setattr(cli, "connect_qdrant", lambda url, key: pytest.fail("store fails first"))
    env = {**ENV, "SUPABASE_SERVICE_ROLE_KEY": "service-key"}
    code = cli.main([NAME], env)
    assert code == 4
    _assert_one_line(capsys.readouterr(), "unavailable", 4)


def test_an_unavailable_database_exits_four(cli, capsys) -> None:
    db, index, store = _world()

    def refuse(dsn):
        raise RuntimeError("connection refused")

    assert _run(cli, db, index, store, open_db=refuse) == 4
    _assert_one_line(capsys.readouterr(), "unavailable", 4)


def test_a_missing_object_store_at_runtime_is_a_corrupt_snapshot(cli, capsys) -> None:
    class BrokenStore(FakeObjectStore):
        def download(self, path):
            raise ObjectStoreUnavailable("storage answered 503")

    db, index, _ = _world()
    assert _run(cli, db, index, BrokenStore()) == 4
    _assert_one_line(capsys.readouterr(), "corrupt_snapshot", 4)
    assert index.restored == {}


def test_default_index_and_store_keep_the_snapshot_credentials(cli, monkeypatch) -> None:
    sentinel = object()
    seen: list[tuple[str, str | None]] = []
    monkeypatch.setattr(
        cli, "connect_qdrant", lambda url, key: seen.append((url, key)) or sentinel
    )
    index = cli._default_index("http://qdrant:6333/", "secret")
    assert seen == [("http://qdrant:6333/", "secret")]
    assert index._client is sentinel
    assert index._url == "http://qdrant:6333"
    assert index._api_key == "secret"

    calls: list[tuple[str, str, str]] = []
    monkeypatch.setattr(
        cli, "connect_store", lambda url, key, bucket: calls.append((url, key, bucket)) or "store"
    )
    assert (
        cli._default_store(
            {"SUPABASE_URL": "https://abc.supabase.co", "SUPABASE_SERVICE_ROLE_KEY": "k", "STORAGE_BUCKET": "b"}
        )
        == "store"
    )
    assert calls == [("https://abc.supabase.co", "k", "b")]


def test_is_gzipped_recognises_the_three_layouts(cli) -> None:
    assert cli._is_gzipped(["a.snapshot"]) is False
    assert cli._is_gzipped(["a.snapshot.gz"]) is True
    assert cli._is_gzipped(["a.snapshot.gz.part-001", "a.snapshot.gz.part-002"]) is True
    assert cli._is_gzipped(["a.snapshot.part-001"]) is False
