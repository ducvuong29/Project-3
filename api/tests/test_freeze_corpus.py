"""Story 2.9a: ``scripts/freeze_corpus.py`` and ``rag.freeze``.

Fingerprint tests are pure and run everywhere. Database tests need ``DATABASE_URL``; they
use a recording index so no Qdrant is required, use unique names, refuse to run against a
database that already holds Documents or ``live`` rows, and clean up their rows.
"""

from __future__ import annotations

import contextlib
import csv
import gzip
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import unicodedata
import uuid
from dataclasses import dataclass, replace
from datetime import date, datetime, timezone
from pathlib import Path

import psycopg
import pytest

from adapters.object_store.fake import FakeObjectStore
from config.models import load_models_config
from rag import freeze
from rag.ingest.chunk import load_chunk_config
from rag.ingest.stages import SEED_LAYOUTS
from rag.ports import (
    ObjectStoreUnavailable,
    SearchIndexUnavailable,
    SnapshotRef,
    collection_name,
)

from test_migrations import DATABASE_URL, MIGRATIONS_DIR, _STUB_SQL, _run_migrate

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "freeze_corpus.py"
REAL_MANIFEST = ROOT / "corpus" / "manifest.csv"
REQUIRED = freeze.required_collections()
_CI_IS_TRUE = os.environ.get("CI", "").strip().lower() not in ("", "0", "false")

GOLDEN_CHUNK_HASH = "82d7eefe36b86be4e83df6d64e76a4ee934c29633cbc002db2e6af308ea9c97e"
GOLDEN_FINGERPRINT = "1cabb43c3be0e0b4ee4005be532d6c2831a04bd45ad90e896a2575589aff8875"

LIVE_VALUES = {
    ("fixed", "word"): (1.1, 0.71, 101.5),
    ("article_bc", "word"): (1.3, 0.73, 303.5),
}


# --------------------------------------------------------------------------- #
# The script under test
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def cli():
    name = "freeze_corpus_under_test"
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _env() -> dict[str, str]:
    return {
        "APP_ENV": "prod",
        "SUPABASE_URL": "https://freeze.supabase.co",
        "DATABASE_URL": DATABASE_URL or "postgresql://freeze@127.0.0.1:1/freeze",
        "QDRANT_URL": "http://qdrant.invalid:6333",
    }


def _must_not_be_called(*args, **kwargs):
    pytest.fail("this seam must not be called for this rejection")


def _assert_no_sse(*streams: str) -> None:
    for stream in streams:
        assert not any(
            line.startswith(("event:", "data:")) for line in stream.splitlines()
        ), stream


# --------------------------------------------------------------------------- #
# Pure fingerprint tests
# --------------------------------------------------------------------------- #
def _golden_member() -> dict:
    return freeze.member_payload(
        doc_id="11111111-1111-4111-8111-111111111111",
        content_hash="0123456789ABCDEF" * 4,
        law_id="91/2015/QH13",
        title_vi="Bộ luật Dân sự",
        domain="dan_su",
        doc_type="luat",
        issued_date=date(2015, 11, 24),
        effective_date=date(2017, 1, 1),
    )


def test_required_collections_are_the_seed_pairs() -> None:
    assert freeze.required_collections() == tuple(
        collection_name("live", layout, tokenizer) for layout, tokenizer in SEED_LAYOUTS
    )


def test_chunking_config_hash_is_pinned() -> None:
    assert freeze.chunking_config_hash(load_chunk_config()) == GOLDEN_CHUNK_HASH


def test_golden_fingerprint_is_pinned() -> None:
    assert (
        freeze.compute_fingerprint([_golden_member()], load_chunk_config())
        == GOLDEN_FINGERPRINT
    )


def test_fingerprint_changes_with_one_metadata_field_or_threshold() -> None:
    member = _golden_member()
    config = load_chunk_config()
    baseline = freeze.compute_fingerprint([member], config)

    changed = json.loads(json.dumps(member))
    changed["metadata"]["title_vi"] = changed["metadata"]["title_vi"] + " (sửa đổi)"
    assert freeze.compute_fingerprint([changed], config) != baseline

    nulled = json.loads(json.dumps(member))
    nulled["metadata"]["expiry_date"] = "2030-01-01"
    assert freeze.compute_fingerprint([nulled], config) != baseline

    assert freeze.compute_fingerprint([member], replace(config, fixed_window_tokens=513)) != baseline


def test_member_order_and_unicode_form_do_not_change_fingerprint() -> None:
    config = load_chunk_config()
    first = _golden_member()
    second = freeze.member_payload(
        doc_id="22222222-2222-4222-8222-222222222222",
        content_hash="F" * 64,
        law_id="45/2019/QH14",
        title_vi="Bộ luật Lao động",
        domain="lao_dong",
        doc_type="luat",
        issued_date=date(2019, 11, 20),
        effective_date=date(2021, 1, 1),
        expiry_date=date(2030, 1, 1),
        replaced_by="Luật số 99/2030/QH15",
        succeeds_law_id="10/2012/QH13",
    )
    assert freeze.compute_fingerprint([first, second], config) == freeze.compute_fingerprint(
        [second, first], config
    )

    decomposed = freeze.member_payload(
        doc_id="11111111-1111-4111-8111-111111111111",
        content_hash="0123456789ABCDEF" * 4,
        law_id="91/2015/QH13",
        title_vi=unicodedata.normalize("NFD", "Bộ luật Dân sự"),
        domain="dan_su",
        doc_type="luat",
        issued_date="2015-11-24",
        effective_date="2017-01-01",
    )
    assert freeze.compute_fingerprint([decomposed], config) == GOLDEN_FINGERPRINT


def test_replaced_by_is_normalized_as_a_law_id() -> None:
    config = load_chunk_config()
    member = freeze.member_payload(
        doc_id="11111111-1111-4111-8111-111111111111",
        content_hash="0123456789ABCDEF" * 4,
        law_id="91/2015/QH13",
        title_vi="Bộ luật Dân sự",
        domain="dan_su",
        doc_type="luat",
        issued_date=date(2015, 11, 24),
        effective_date=date(2017, 1, 1),
        replaced_by="Luật số 99/2030/QH15",
    )
    variant = json.loads(json.dumps(member))
    variant["metadata"]["replaced_by"] = "  luật số 99/2030/qh15 "
    assert freeze.compute_fingerprint([member], config) == freeze.compute_fingerprint(
        [variant], config
    )

    other = json.loads(json.dumps(member))
    other["metadata"]["replaced_by"] = "Luật số 98/2030/QH15"
    assert freeze.compute_fingerprint([other], config) != freeze.compute_fingerprint(
        [member], config
    )


class _StaticCursor:
    def __init__(self, rows: list[tuple]) -> None:
        self._rows = rows

    def fetchall(self) -> list[tuple]:
        return self._rows


class _StaticConnection:
    def __init__(self, rows: list[tuple]) -> None:
        self._rows = rows

    def execute(self, sql: str, params: object = None) -> _StaticCursor:
        return _StaticCursor(self._rows)


def test_read_members_maps_row_fields_positionally() -> None:
    doc_id = uuid.UUID("33333333-3333-4333-8333-333333333333")
    row = (
        doc_id,
        "91/2015/QH13",
        "Bộ luật Dân sự",
        "dan_su",
        "luat",
        date(2015, 11, 24),
        date(2017, 1, 1),
        None,
        "Luật số 99/2030/QH15",
        "10/2012/QH13",
        "ABC123",
        "ready",
        None,
    )
    assert freeze._read_members(_StaticConnection([row]), {"91/2015/QH13"}) == [
        {
            "doc_id": str(doc_id),
            "content_hash": "abc123",
            "metadata": {
                "law_id": "91/2015/QH13",
                "title_vi": "Bộ luật Dân sự",
                "domain": "dan_su",
                "doc_type": "luat",
                "issued_date": "2015-11-24",
                "effective_date": "2017-01-01",
                "expiry_date": None,
                "replaced_by": "LUẬTSỐ99/2030/QH15",
                "succeeds_law_id": "10/2012/QH13",
            },
        }
    ]


def test_canonical_json_is_sorted_compact_utf8() -> None:
    data = freeze.canonical_json({"b": "Bộ", "a": [1, None]})
    assert data == '{"a":[1,null],"b":"Bộ"}'.encode("utf-8")


def test_name_validation_accepts_valid_names() -> None:
    for name in ("v10", "corpus-2026.10", "a" * 3, "a" * 64, "9" + "x" * 12):
        assert freeze.validate_name(name) == name


@pytest.mark.parametrize("name", ["live", "dev", "test"])
def test_reserved_names_are_rejected(name: str) -> None:
    with pytest.raises(freeze.FreezeError) as info:
        freeze.validate_name(name)
    assert info.value.exit_code == 1
    assert "reserved" in info.value.message


@pytest.mark.parametrize("name", ["ab", "Aaa", "-abc", "a" * 65, "có dấu", ""])
def test_bad_names_name_the_regex(name: str) -> None:
    with pytest.raises(freeze.FreezeError) as info:
        freeze.validate_name(name)
    assert info.value.exit_code == 1
    assert freeze.VERSION_RE.pattern in info.value.message


@pytest.mark.parametrize("name", ["a__b", "v10__x", "abc_"])
def test_names_that_cannot_form_a_collection_are_rejected(name: str) -> None:
    with pytest.raises(freeze.FreezeError) as info:
        freeze.validate_name(name)
    assert info.value.exit_code == 1
    assert "cannot form a collection name" in info.value.message


def test_manifest_loader_normalizes_and_rejects_duplicates(tmp_path: Path) -> None:
    manifest = tmp_path / "manifest.csv"
    manifest.write_text("file,law_id\n01.pdf,91/2015/qh13\n02.pdf, 45/2019/QH14 \n", encoding="utf-8")
    assert freeze.load_manifest_law_ids(manifest) == ["91/2015/QH13", "45/2019/QH14"]

    manifest.write_text("file,law_id\n01.pdf,91/2015/QH13\n02.pdf,91/2015/qh13\n", encoding="utf-8")
    with pytest.raises(freeze.FreezeError) as info:
        freeze.load_manifest_law_ids(manifest)
    assert info.value.code == "manifest_invalid"
    assert "repeat" in info.value.message


def test_real_manifest_has_49_law_ids() -> None:
    assert len(freeze.load_manifest_law_ids(REAL_MANIFEST)) == 49


def test_classify_maps_codes_and_keeps_messages_one_line() -> None:
    assert freeze.classify(freeze.FreezeError("quiet_window", "a\nb", 2)) == (
        2,
        "quiet_window",
        "a b",
    )
    assert freeze.classify(psycopg.IntegrityError("duplicate key"))[:2] == (
        1,
        "constraint_violation",
    )
    assert freeze.classify(SearchIndexUnavailable("down"))[:2] == (4, "unavailable")
    assert freeze.classify(psycopg.OperationalError("refused"))[:2] == (4, "unavailable")
    assert freeze.classify(FileNotFoundError("missing"))[:2] == (4, "unavailable")
    assert freeze.classify(ValueError("bad config"))[:2] == (1, "invalid_input")


# --------------------------------------------------------------------------- #
# Test doubles
# --------------------------------------------------------------------------- #
class RecordingIndex:
    """Every index port freeze needs; records calls and can simulate failures."""

    def __init__(
        self,
        *,
        existing: set[str] | None = None,
        unsupported: bool = False,
        unavailable: bool = False,
        metadata_failure: BaseException | None = None,
        checksum: bool = True,
        snapshot_failure: BaseException | None = None,
        download_failure: BaseException | None = None,
        download_override: bytes | None = None,
        payloads: dict[str, dict[uuid.UUID, dict]] | None = None,
    ) -> None:
        self.existing = set(REQUIRED) if existing is None else set(existing)
        self.unsupported = unsupported
        self.unavailable = unavailable
        self.metadata_failure = metadata_failure
        self.checksum = checksum
        self.snapshot_failure = snapshot_failure
        self.download_failure = download_failure
        self.download_override = download_override
        self.payloads = payloads or {}
        self.metadata: dict[str, dict] = {}
        self.metadata_writes = 0
        self.exists_calls: list[str] = []
        self.snapshot_calls: list[str] = []
        self.download_calls: list[tuple[str, str]] = []

    def collection_exists(self, collection: str) -> bool:
        self.exists_calls.append(collection)
        if self.unavailable:
            raise SearchIndexUnavailable("Qdrant is unreachable")
        return collection in self.existing

    def set_collection_metadata(self, collection: str, metadata: dict) -> None:
        self.metadata_writes += 1
        if self.metadata_failure is not None:
            raise self.metadata_failure
        if self.unsupported:
            raise NotImplementedError
        self.metadata[collection] = dict(metadata)

    def scan_payloads(self, collection: str, doc_id: uuid.UUID | None = None):
        return dict(self.payloads.get(collection, {}))

    @staticmethod
    def snapshot_bytes(collection: str) -> bytes:
        return f"snapshot-of-{collection}".encode()

    def create_snapshot(self, collection: str) -> SnapshotRef:
        if self.snapshot_failure is not None:
            raise self.snapshot_failure
        self.snapshot_calls.append(collection)
        data = self.snapshot_bytes(collection)
        return SnapshotRef(
            name=f"snap-{collection}.snapshot",
            size=len(data),
            checksum=hashlib.sha256(data).hexdigest() if self.checksum else None,
        )

    def download_snapshot(self, collection: str, snapshot_name: str) -> bytes:
        self.download_calls.append((collection, snapshot_name))
        if self.download_failure is not None:
            raise self.download_failure
        if self.download_override is not None:
            return self.download_override
        return self.snapshot_bytes(collection)


@dataclass
class Ctx:
    root: Path
    names: list[str]
    docs: list[uuid.UUID]
    jobs: list[uuid.UUID]


EVIDENCE_BYTES = b'{"frozen": "evidence"}\n'
SCRIPT_BYTES = b"# the script under test\n"
DEFAULT_NOW = datetime(2026, 10, 28, 12, 0, tzinfo=timezone.utc)
DEFAULT_TIMESTAMP = "2026-10-28T12:00:00Z"


@pytest.fixture()
def ctx(tmp_path: Path) -> Ctx:
    """A repo root holding the six eval files, the script and the corpus manifest."""
    for relative in freeze.EVIDENCE_FILES:
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(EVIDENCE_BYTES)
    script = tmp_path / "scripts" / "freeze_corpus.py"
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_bytes(SCRIPT_BYTES)
    return Ctx(root=tmp_path, names=[], docs=[], jobs=[])


def _new_name() -> str:
    return "freeze" + uuid.uuid4().hex[:10]


def _record_name(ctx: Ctx, name: str | None = None) -> str:
    name = name or _new_name()
    if name not in ctx.names:
        ctx.names.append(name)
    return name


def _manifest(tmp_path: Path, law_ids: list[str]) -> Path:
    path = tmp_path / f"manifest-{uuid.uuid4().hex[:8]}.csv"
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["file", "law_id"])
        for line, law_id in enumerate(law_ids, start=1):
            writer.writerow([f"{line:03d}.pdf", law_id])
    return path


def _doc(
    law_id: str,
    *,
    status: str = "ready",
    deleted: bool = False,
    title_vi: str = "Luật thử nghiệm",
    domain: str = "dan_su",
    doc_type: str = "luat",
    issued_date: date = date(2020, 1, 1),
    effective_date: date = date(2020, 7, 1),
    expiry_date: date | None = None,
    replaced_by: str | None = None,
    succeeds_law_id: str | None = None,
) -> dict:
    return {
        "doc_id": uuid.uuid4(),
        "law_id": law_id,
        "title_vi": title_vi,
        "domain": domain,
        "doc_type": doc_type,
        "issued_date": issued_date,
        "effective_date": effective_date,
        "expiry_date": expiry_date,
        "replaced_by": replaced_by,
        "succeeds_law_id": succeeds_law_id,
        "content_hash": f"content-{uuid.uuid4().hex}",
        "status": status,
        "deleted_at": datetime.now(timezone.utc) if deleted else None,
    }


_DOC_SQL = (
    "INSERT INTO public.documents "
    "(doc_id, law_id, title_vi, domain, doc_type, issued_date, effective_date, expiry_date, "
    "replaced_by, succeeds_law_id, content_hash, status, deleted_at) "
    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
)


def _insert_docs(conn: psycopg.Connection, ctx: Ctx, docs: list[dict]) -> None:
    rows = [
        (
            doc["doc_id"],
            doc["law_id"],
            doc["title_vi"],
            doc["domain"],
            doc["doc_type"],
            doc["issued_date"],
            doc["effective_date"],
            doc["expiry_date"],
            doc["replaced_by"],
            doc["succeeds_law_id"],
            doc["content_hash"],
            doc["status"],
            doc["deleted_at"],
        )
        for doc in docs
    ]
    with conn.cursor() as cursor:
        cursor.executemany(_DOC_SQL, rows)
    ctx.docs.extend(doc["doc_id"] for doc in docs)


def _insert_job(conn: psycopg.Connection, ctx: Ctx, state: str) -> None:
    job_id = uuid.uuid4()
    conn.execute(
        "INSERT INTO public.ingest_jobs (job_id, doc_id, state) VALUES (%s, %s, %s)",
        (job_id, uuid.uuid4(), state),
    )
    ctx.jobs.append(job_id)


def _cleanup(ctx: Ctx, conn: psycopg.Connection) -> None:
    for name in dict.fromkeys(ctx.names):
        conn.execute("DELETE FROM public.corpus_version_docs WHERE name = %s", (name,))
        conn.execute("DELETE FROM public.corpus_versions WHERE name = %s", (name,))
    if ctx.jobs:
        conn.execute("DELETE FROM public.ingest_jobs WHERE job_id = ANY(%s)", (ctx.jobs,))
    if ctx.docs:
        conn.execute("DELETE FROM public.doc_events WHERE doc_id = ANY(%s)", (ctx.docs,))
        conn.execute("DELETE FROM public.ingest_jobs WHERE doc_id = ANY(%s)", (ctx.docs,))
        conn.execute("DELETE FROM public.documents WHERE doc_id = ANY(%s)", (ctx.docs,))


# --------------------------------------------------------------------------- #
# Database fixtures
# --------------------------------------------------------------------------- #
_LEDGER_SCHEMA = f"freeze_test_{uuid.uuid4().hex[:10]}"


@pytest.fixture(scope="session")
def _schema():
    if not DATABASE_URL:
        if _CI_IS_TRUE:
            pytest.fail("DATABASE_URL is not set in CI; the freeze tests must not skip")
        pytest.skip("DATABASE_URL is not set; skipping the freeze integration tests")
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        connection.execute(_STUB_SQL)
        connection.execute(f'CREATE SCHEMA IF NOT EXISTS "{_LEDGER_SCHEMA}"')
    result = _run_migrate(MIGRATIONS_DIR, _LEDGER_SCHEMA)
    assert result.returncode == 0, result.stderr
    yield
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        connection.execute(f'DROP SCHEMA IF EXISTS "{_LEDGER_SCHEMA}" CASCADE')


@pytest.fixture()
def admin(_schema) -> psycopg.Connection:
    """Autocommit connection; refuses to freeze a database that already has a corpus."""
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        if connection.execute("SELECT 1 FROM public.documents LIMIT 1").fetchone():
            pytest.skip("the database already holds Documents; refusing to freeze it")
        if connection.execute(
            "SELECT 1 FROM public.corpus_versions WHERE name = 'live' LIMIT 1"
        ).fetchone():
            pytest.skip("the database already holds live corpus rows; refusing to clobber them")
        yield connection


@pytest.fixture()
def db_ctx(admin: psycopg.Connection, ctx: Ctx) -> Ctx:
    yield ctx
    _cleanup(ctx, admin)


@pytest.fixture()
def live_rows(admin: psycopg.Connection):
    for (layout, tokenizer), (k1, b, avgdl) in LIVE_VALUES.items():
        admin.execute(
            "INSERT INTO public.corpus_versions (name, layout, tokenizer, k1, b, avgdl) "
            "VALUES ('live', %s, %s, %s, %s, %s)",
            (layout, tokenizer, k1, b, avgdl),
        )
    yield dict(LIVE_VALUES)
    admin.execute("DELETE FROM public.corpus_versions WHERE name = 'live'")


@contextlib.contextmanager
def _open_db(dsn: str):
    with psycopg.connect(DATABASE_URL) as connection:
        yield connection


def _unavailable_db(dsn: str):
    raise psycopg.OperationalError("database is unreachable")


def _invoke(
    cli,
    ctx: Ctx,
    capsys,
    *,
    manifest: Path,
    index: RecordingIndex,
    name: str | None = None,
    env: dict[str, str] | None = None,
    git_status=None,
    open_db=None,
    root: Path | None = None,
    store=None,
    make_store=None,
    tag=None,
    now: datetime = DEFAULT_NOW,
    rebuild_only: bool = False,
):
    name = _record_name(ctx, name)
    store = FakeObjectStore() if store is None else store
    argv = [name, "--manifest", str(manifest)]
    if rebuild_only:
        argv.append("--rebuild-only")
    code = cli.main(
        argv,
        env or _env(),
        open_db=open_db or _open_db,
        make_index=lambda url, key: index,
        make_store=make_store if make_store is not None else (lambda environment: store),
        git_status=git_status if git_status is not None else (lambda path: ""),
        git_tag=tag if tag is not None else (lambda target: f"corpus-{target}"),
        now=lambda: now,
        root=ctx.root if root is None else root,
    )
    captured = capsys.readouterr()
    return name, code, captured.out, captured.err


def _count(conn: psycopg.Connection, table: str, name: str) -> int:
    return conn.execute(
        f"SELECT count(*) FROM public.{table} WHERE name = %s", (name,)
    ).fetchone()[0]


def _assert_no_writes(
    conn: psycopg.Connection,
    index: RecordingIndex,
    ctx: Ctx,
    name: str,
    store: FakeObjectStore | None = None,
) -> None:
    assert _count(conn, "corpus_versions", name) == 0
    assert _count(conn, "corpus_version_docs", name) == 0
    assert index.metadata == {}
    assert index.metadata_writes == 0
    if store is not None:
        assert store.contents == {}
    assert not (ctx.root / "freeze_manifest.json").exists()


def _assert_no_snapshot_calls(index: RecordingIndex) -> None:
    assert index.snapshot_calls == []
    assert index.download_calls == []


def _insert_chunk(conn: psycopg.Connection, doc_id: uuid.UUID, layout: str = "article_bc") -> uuid.UUID:
    chunk_id = uuid.uuid4()
    dense = "[" + ",".join(["1"] + ["0"] * (load_models_config().dimension - 1)) + "]"
    conn.execute(
        "INSERT INTO public.chunks (chunk_id, doc_id, layout, ordinal, article_ids, text, "
        "start_page, end_page, dense) VALUES (%s, %s, %s, 0, ARRAY['1'], 'x', 1, 1, "
        "%s::extensions.halfvec)",
        (chunk_id, doc_id, layout, dense),
    )
    return chunk_id


def _assert_one_line_error(out: str, err: str, code: str) -> None:
    assert out == ""
    lines = err.splitlines()
    assert len(lines) == 1, err
    assert lines[0].startswith(f"freeze_corpus: {code}: "), err
    _assert_no_sse(out, err)


# --------------------------------------------------------------------------- #
# CLI rejections that need no database
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("name", ["live", "dev", "test"])
def test_cli_reserved_name_exits_one_before_git_or_db(cli, ctx: Ctx, capsys, name: str) -> None:
    code = cli.main(
        [name],
        _env(),
        open_db=_must_not_be_called,
        make_index=_must_not_be_called,
        git_status=_must_not_be_called,
        root=ctx.root,
    )
    captured = capsys.readouterr()
    assert code == 1
    assert "reserved" in captured.err
    _assert_one_line_error(captured.out, captured.err, "invalid_name")


def test_cli_bad_name_names_the_regex_before_git_or_db(cli, ctx: Ctx, capsys) -> None:
    code = cli.main(
        ["AB"],
        _env(),
        open_db=_must_not_be_called,
        make_index=_must_not_be_called,
        git_status=_must_not_be_called,
        root=ctx.root,
    )
    captured = capsys.readouterr()
    assert code == 1
    assert freeze.VERSION_RE.pattern in captured.err
    _assert_one_line_error(captured.out, captured.err, "invalid_name")


def test_cli_dirty_repo_exits_one_before_db(cli, ctx: Ctx, capsys) -> None:
    seen: list[Path] = []

    def dirty(root: Path) -> str:
        seen.append(root)
        return " M api/rag/freeze.py\n"

    code = cli.main(
        [_new_name()],
        _env(),
        open_db=_must_not_be_called,
        make_index=_must_not_be_called,
        git_status=dirty,
        root=ctx.root,
    )
    captured = capsys.readouterr()
    assert code == 1
    assert "dirty" in captured.err
    assert seen == [ctx.root]
    _assert_one_line_error(captured.out, captured.err, "repo_dirty")


def test_cli_non_prod_env_exits_one_before_collection_checks(cli, ctx: Ctx, capsys, tmp_path: Path) -> None:
    env = _env()
    env["APP_ENV"] = "dev"
    code = cli.main(
        [_new_name(), "--manifest", str(_manifest(tmp_path, ["X-1"]))],
        env,
        open_db=_must_not_be_called,
        make_index=_must_not_be_called,
        git_status=lambda path: "",
        root=ctx.root,
    )
    captured = capsys.readouterr()
    assert code == 1
    assert "reserved" in captured.err and "APP_ENV" in captured.err
    _assert_one_line_error(captured.out, captured.err, "invalid_input")


def test_cli_usage_error_exits_one_with_one_line(cli, capsys) -> None:
    code = cli.main(
        [],
        _env(),
        open_db=_must_not_be_called,
        make_index=_must_not_be_called,
        git_status=_must_not_be_called,
    )
    captured = capsys.readouterr()
    assert code == 1
    assert "required" in captured.err
    _assert_one_line_error(captured.out, captured.err, "invalid_input")


def test_git_status_reads_a_clean_and_dirty_repository(cli, tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True, capture_output=True)

    assert cli._git_status(root) == ""
    (root / "dirty.txt").write_text("x", encoding="utf-8")
    assert cli._git_status(root).strip() == "?? dirty.txt"


def test_git_status_reports_a_non_repository(cli, tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    with pytest.raises(freeze.FreezeError) as info:
        cli._git_status(plain)
    assert info.value.code == "repo_unavailable"
    assert info.value.exit_code == 1


def test_default_db_connection_sets_a_connect_timeout(cli, monkeypatch) -> None:
    seen: dict[str, object] = {}

    class FakeConnection:
        def __enter__(self) -> "FakeConnection":
            return self

        def __exit__(self, *exc_info: object) -> bool:
            return False

    def connect(dsn: str, **kwargs: object) -> FakeConnection:
        seen["dsn"] = dsn
        seen["kwargs"] = kwargs
        return FakeConnection()

    monkeypatch.setattr(cli.psycopg, "connect", connect)
    with cli._open_db("postgresql://example") as connection:
        assert isinstance(connection, FakeConnection)
    assert seen == {"dsn": "postgresql://example", "kwargs": {"connect_timeout": 10}}


# --------------------------------------------------------------------------- #
# Success
# --------------------------------------------------------------------------- #
def _lf_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _expected_manifest_files(root: Path, manifest: Path) -> dict[str, str]:
    files = {relative: _lf_sha(root / relative) for relative in freeze.EVIDENCE_FILES}
    files[manifest.resolve().relative_to(root.resolve()).as_posix()] = _lf_sha(manifest)
    return files


def _snapshot_path(name: str, layout: str, tokenizer: str, suffix: str = "") -> str:
    return f"corpus_versions/{name}/{layout}__{tokenizer}.snapshot{suffix}"


def test_success_freezes_49_members(cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path) -> None:
    law_ids = [f"FREEZE-{i:03d}-{uuid.uuid4().hex[:6]}" for i in range(49)]
    docs = [_doc(law_id) for law_id in law_ids]
    docs[0].update(
        expiry_date=date(2031, 1, 1),
        replaced_by="Luật số 99/2030/QH15",
        succeeds_law_id="10/2012/QH13",
        title_vi="Bộ luật Dân sự",
    )
    _insert_docs(admin, db_ctx, docs)
    manifest = _manifest(tmp_path, law_ids)
    index = RecordingIndex()
    store = FakeObjectStore()

    name, code, out, err = _invoke(
        cli, db_ctx, capsys, manifest=manifest, index=index, store=store
    )

    assert code == 0, err
    assert err == ""
    assert len(out.splitlines()) == 1
    result = json.loads(out)
    assert list(result) == [
        "name",
        "fingerprint",
        "members",
        "collections",
        "metadata_unavailable",
        "snapshot_status",
        "git_tag",
    ]
    assert result["name"] == name
    assert result["members"] == 49
    assert result["collections"] == list(REQUIRED)
    assert result["metadata_unavailable"] is False
    assert result["snapshot_status"] == "stored"
    assert result["git_tag"] == f"corpus-{name}"
    assert len(result["fingerprint"]) == 64
    _assert_no_sse(out, err)

    rows = admin.execute(
        "SELECT layout, tokenizer, fingerprint, k1, b, avgdl, frozen_at, snapshot_names, "
        "snapshot_paths, snapshot_sha256, snapshot_status, git_tag, freeze_manifest_sha256 "
        "FROM public.corpus_versions WHERE name = %s",
        (name,),
    ).fetchall()
    assert len(rows) == len(SEED_LAYOUTS)
    assert {(row[0], row[1]) for row in rows} == set(SEED_LAYOUTS)
    manifest_bytes = (db_ctx.root / "freeze_manifest.json").read_bytes()
    manifest_sha256 = hashlib.sha256(manifest_bytes).hexdigest()
    for layout, tokenizer, fingerprint, k1, b, avgdl, frozen_at, names, paths, digests, status, tag, row_manifest in rows:
        assert fingerprint == result["fingerprint"]
        assert (k1, b, avgdl) == pytest.approx(live_rows[(layout, tokenizer)])
        assert frozen_at is not None
        collection = collection_name("live", layout, tokenizer)
        pair_bytes = RecordingIndex.snapshot_bytes(collection)
        assert names == [f"snap-{collection}.snapshot"]
        assert paths == [_snapshot_path(name, layout, tokenizer)]
        assert digests == [hashlib.sha256(pair_bytes).hexdigest()]
        assert status == "stored"
        assert tag == result["git_tag"]
        assert row_manifest == manifest_sha256

    assert set(store.contents) == {
        _snapshot_path(name, layout, tokenizer) for layout, tokenizer in SEED_LAYOUTS
    }
    for (layout, tokenizer), blob in [
        (pair, store.contents[_snapshot_path(name, *pair)]) for pair in SEED_LAYOUTS
    ]:
        assert blob == RecordingIndex.snapshot_bytes(collection_name("live", layout, tokenizer))

    member_ids = {
        row[0]
        for row in admin.execute(
            "SELECT doc_id FROM public.corpus_version_docs WHERE name = %s", (name,)
        )
    }
    assert member_ids == {doc["doc_id"] for doc in docs}

    # Verification-gap row 23: the stored members re-read exactly what was fingerprinted.
    assert freeze.version_members(admin, name) == freeze._read_members(
        admin, set(freeze.load_manifest_law_ids(manifest))
    )

    assert index.metadata == {
        collection: {"fingerprint": result["fingerprint"]} for collection in REQUIRED
    }

    text = manifest_bytes.decode("utf-8")
    recorded = json.loads(text)
    assert set(recorded) == {
        "name",
        "fingerprint",
        "metadata_unavailable",
        "snapshot_status",
        "files",
        "timestamp",
        "script_sha256",
    }
    assert recorded["name"] == name
    assert recorded["fingerprint"] == result["fingerprint"]
    assert recorded["metadata_unavailable"] is False
    assert recorded["snapshot_status"] == "stored"
    assert recorded["files"] == _expected_manifest_files(db_ctx.root, manifest)
    assert recorded["timestamp"] == DEFAULT_TIMESTAMP
    assert recorded["script_sha256"] == hashlib.sha256(SCRIPT_BYTES).hexdigest()
    assert text == json.dumps(recorded, sort_keys=True, ensure_ascii=False) + "\n"


def test_success_without_metadata_support_reports_unavailable(
    cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path
) -> None:
    law_id = f"FREEZE-{uuid.uuid4().hex[:8]}"
    _insert_docs(admin, db_ctx, [_doc(law_id)])
    manifest = _manifest(tmp_path, [law_id])
    index = RecordingIndex(unsupported=True)

    name, code, out, err = _invoke(cli, db_ctx, capsys, manifest=manifest, index=index)

    assert code == 0, err
    result = json.loads(out)
    assert result["metadata_unavailable"] is True
    assert result["snapshot_status"] == "stored"
    assert _count(admin, "corpus_versions", name) == len(SEED_LAYOUTS)
    assert _count(admin, "corpus_version_docs", name) == 1
    assert index.metadata == {}
    assert index.metadata_writes == len(SEED_LAYOUTS)
    recorded = json.loads((db_ctx.root / "freeze_manifest.json").read_text(encoding="utf-8"))
    assert recorded["name"] == name
    assert recorded["fingerprint"] == result["fingerprint"]
    assert recorded["metadata_unavailable"] is True
    assert recorded["snapshot_status"] == "stored"


# --------------------------------------------------------------------------- #
# Database rejections: no writes
# --------------------------------------------------------------------------- #
def test_duplicate_name_exits_one(cli, admin, db_ctx: Ctx, capsys, tmp_path: Path) -> None:
    name = _new_name()
    db_ctx.names.append(name)
    admin.execute(
        "INSERT INTO public.corpus_versions (name, layout, tokenizer) VALUES (%s, 'fixed', 'word')",
        (name,),
    )
    index = RecordingIndex()

    _, code, out, err = _invoke(
        cli, db_ctx, capsys, manifest=_manifest(tmp_path, ["X-1"]), index=index, name=name
    )

    assert code == 1
    assert name in err and "already exists" in err
    assert _count(admin, "corpus_version_docs", name) == 0
    assert index.metadata_writes == 0
    assert not (db_ctx.root / "freeze_manifest.json").exists()
    _assert_one_line_error(out, err, "duplicate_version")


def test_quiet_window_exits_two(cli, admin, db_ctx: Ctx, capsys, tmp_path: Path) -> None:
    _insert_job(admin, db_ctx, "queued")
    _insert_job(admin, db_ctx, "running")
    index = RecordingIndex()

    name, code, out, err = _invoke(
        cli, db_ctx, capsys, manifest=_manifest(tmp_path, ["X-1"]), index=index
    )

    assert code == 2
    assert "quiet window violated" in err
    _assert_no_writes(admin, index, db_ctx, name)
    _assert_one_line_error(out, err, "quiet_window")


@pytest.mark.parametrize(
    "category, needle",
    [
        ("missing", "missing:"),
        ("not_ready", "not ready:"),
        ("tombstoned", "tombstoned:"),
        ("unexpected", "unexpected:"),
    ],
)
def test_member_mismatch_exits_one(
    category: str,
    needle: str,
    cli,
    admin,
    db_ctx: Ctx,
    capsys,
    tmp_path: Path,
) -> None:
    law_id = f"FREEZE-{uuid.uuid4().hex[:8]}".upper()
    extra_id = f"EXTRA-{uuid.uuid4().hex[:8]}".upper()
    if category == "not_ready":
        _insert_docs(admin, db_ctx, [_doc(law_id, status="processing")])
    elif category == "tombstoned":
        _insert_docs(admin, db_ctx, [_doc(law_id, deleted=True)])
    elif category == "unexpected":
        _insert_docs(admin, db_ctx, [_doc(law_id), _doc(extra_id)])
    manifest = _manifest(tmp_path, [law_id])
    index = RecordingIndex()

    name, code, out, err = _invoke(cli, db_ctx, capsys, manifest=manifest, index=index)

    assert code == 1
    assert "member_mismatch" in err and needle in err
    assert (extra_id if category == "unexpected" else law_id) in err
    _assert_no_writes(admin, index, db_ctx, name)
    _assert_one_line_error(out, err, "member_mismatch")


def test_duplicate_normalized_law_id_exits_one(
    cli, admin, db_ctx: Ctx, capsys, tmp_path: Path
) -> None:
    law_id = f"FREEZE-{uuid.uuid4().hex[:8]}"
    _insert_docs(admin, db_ctx, [_doc(law_id), _doc(law_id.lower())])
    index = RecordingIndex()

    name, code, out, err = _invoke(
        cli, db_ctx, capsys, manifest=_manifest(tmp_path, [law_id]), index=index
    )

    assert code == 1
    assert "duplicate ready law_id" in err
    _assert_no_writes(admin, index, db_ctx, name)
    _assert_one_line_error(out, err, "member_mismatch")


def test_missing_live_params_exits_one(cli, admin, db_ctx: Ctx, capsys, tmp_path: Path) -> None:
    law_id = f"FREEZE-{uuid.uuid4().hex[:8]}"
    _insert_docs(admin, db_ctx, [_doc(law_id)])
    index = RecordingIndex()

    name, code, out, err = _invoke(
        cli, db_ctx, capsys, manifest=_manifest(tmp_path, [law_id]), index=index
    )

    assert code == 1
    assert "live_params_missing" in err and "fixed/word" in err
    _assert_no_writes(admin, index, db_ctx, name)
    _assert_one_line_error(out, err, "live_params_missing")


def test_zero_avgdl_exits_one(
    cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path
) -> None:
    law_id = f"FREEZE-{uuid.uuid4().hex[:8]}"
    _insert_docs(admin, db_ctx, [_doc(law_id)])
    admin.execute(
        "UPDATE public.corpus_versions SET avgdl = 0 "
        "WHERE name = 'live' AND layout = 'article_bc' AND tokenizer = 'word'"
    )
    index = RecordingIndex()

    name, code, out, err = _invoke(
        cli, db_ctx, capsys, manifest=_manifest(tmp_path, [law_id]), index=index
    )

    assert code == 1
    assert "avgdl=0" in err and "article_bc/word" in err
    _assert_no_writes(admin, index, db_ctx, name)
    _assert_one_line_error(out, err, "live_params_missing")


def test_missing_collection_exits_three(
    cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path
) -> None:
    law_id = f"FREEZE-{uuid.uuid4().hex[:8]}"
    _insert_docs(admin, db_ctx, [_doc(law_id)])
    index = RecordingIndex(existing=set(REQUIRED) - {REQUIRED[-1]})

    name, code, out, err = _invoke(
        cli, db_ctx, capsys, manifest=_manifest(tmp_path, [law_id]), index=index
    )

    assert code == 3
    assert "layout_unavailable" in err and "article_bc/word" in err
    _assert_no_writes(admin, index, db_ctx, name)
    _assert_one_line_error(out, err, "layout_unavailable")


# --------------------------------------------------------------------------- #
# Infrastructure and post-commit failures
# --------------------------------------------------------------------------- #
def test_db_unavailable_exits_four(cli, admin, db_ctx: Ctx, capsys, tmp_path: Path) -> None:
    index = RecordingIndex()
    name, code, out, err = _invoke(
        cli,
        db_ctx,
        capsys,
        manifest=_manifest(tmp_path, ["X-1"]),
        index=index,
        open_db=_unavailable_db,
    )

    assert code == 4
    assert _count(admin, "corpus_versions", name) == 0
    assert index.metadata_writes == 0
    assert not (db_ctx.root / "freeze_manifest.json").exists()
    _assert_one_line_error(out, err, "unavailable")


def test_qdrant_unavailable_exits_four(
    cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path
) -> None:
    law_id = f"FREEZE-{uuid.uuid4().hex[:8]}"
    _insert_docs(admin, db_ctx, [_doc(law_id)])
    index = RecordingIndex(unavailable=True)

    name, code, out, err = _invoke(
        cli, db_ctx, capsys, manifest=_manifest(tmp_path, [law_id]), index=index
    )

    assert code == 4
    _assert_no_writes(admin, index, db_ctx, name)
    _assert_one_line_error(out, err, "unavailable")


def test_metadata_write_failure_exits_four_with_no_rows(
    cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path
) -> None:
    law_id = f"FREEZE-{uuid.uuid4().hex[:8]}"
    _insert_docs(admin, db_ctx, [_doc(law_id)])
    index = RecordingIndex(metadata_failure=SearchIndexUnavailable("Qdrant is unreachable"))

    name, code, out, err = _invoke(
        cli, db_ctx, capsys, manifest=_manifest(tmp_path, [law_id]), index=index
    )

    assert code == 4
    assert _count(admin, "corpus_versions", name) == 0
    assert _count(admin, "corpus_version_docs", name) == 0
    assert index.metadata_writes == 1
    assert not (db_ctx.root / "freeze_manifest.json").exists()
    _assert_one_line_error(out, err, "unavailable")


def test_manifest_write_failure_after_commit_exits_four_and_rows_stay(
    cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path
) -> None:
    law_id = f"FREEZE-{uuid.uuid4().hex[:8]}"
    _insert_docs(admin, db_ctx, [_doc(law_id)])
    index = RecordingIndex()
    blocker = db_ctx.root / "freeze_manifest.json"
    blocker.mkdir()  # a directory at the manifest path makes the atomic replace fail

    name, code, out, err = _invoke(
        cli,
        db_ctx,
        capsys,
        manifest=_manifest(tmp_path, [law_id]),
        index=index,
    )

    assert code == 4
    assert _count(admin, "corpus_versions", name) == len(SEED_LAYOUTS)
    assert _count(admin, "corpus_version_docs", name) == 1
    assert set(index.metadata) == set(REQUIRED)
    (git_tag,) = admin.execute(
        "SELECT DISTINCT git_tag FROM public.corpus_versions WHERE name = %s", (name,)
    ).fetchone()
    assert git_tag is None
    assert blocker.is_dir()
    assert not (db_ctx.root / "freeze_manifest.json.tmp").exists()
    _assert_one_line_error(out, err, "unavailable")


# --------------------------------------------------------------------------- #
# Index preflight (the live collections, one per seed pair, must equal the member set)
# --------------------------------------------------------------------------- #
def _one_member(admin, db_ctx: Ctx, tmp_path: Path):
    law_id = f"FREEZE-{uuid.uuid4().hex[:8]}"
    doc = _doc(law_id)
    _insert_docs(admin, db_ctx, [doc])
    return _manifest(tmp_path, [law_id]), doc


@pytest.mark.parametrize(
    "payload, lifecycle, needle",
    [
        ("non_member", "ready", "non-member"),
        ("member", "staging", "member has lifecycle"),
        ("member", "ready", "member point(s), expected 0"),
    ],
    ids=["non_member_not_retired", "member_not_ready", "member_count_drift"],
)
def test_index_preflight_mismatch_exits_two_without_writing(
    payload,
    lifecycle,
    needle,
    cli,
    admin,
    db_ctx: Ctx,
    live_rows,
    capsys,
    tmp_path: Path,
) -> None:
    manifest, doc = _one_member(admin, db_ctx, tmp_path)
    owner = doc["doc_id"] if payload == "member" else uuid.uuid4()
    index = RecordingIndex(
        payloads={REQUIRED[0]: {uuid.uuid4(): {"doc_id": str(owner), "lifecycle": lifecycle}}}
    )
    store = FakeObjectStore()

    name, code, out, err = _invoke(
        cli, db_ctx, capsys, manifest=manifest, index=index, store=store
    )

    assert code == 2
    assert "index_mismatch" in err and needle in err
    _assert_no_writes(admin, index, db_ctx, name, store)
    _assert_no_snapshot_calls(index)
    _assert_one_line_error(out, err, "index_mismatch")


def test_index_preflight_accepts_ready_members_and_retired_non_members(
    cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path
) -> None:
    manifest, doc = _one_member(admin, db_ctx, tmp_path)
    member_chunk = _insert_chunk(admin, doc["doc_id"], "article_bc")
    points = {
        member_chunk: {"doc_id": str(doc["doc_id"]), "lifecycle": "ready"},
        uuid.uuid4(): {"doc_id": str(uuid.uuid4()), "lifecycle": "retired"},
    }
    # Only the article_bc seed pair owns the member's chunk; fixed/word stays empty.
    index = RecordingIndex(payloads={collection_name("live", "article_bc", "word"): points})

    name, code, out, err = _invoke(cli, db_ctx, capsys, manifest=manifest, index=index)

    assert code == 0, err
    assert json.loads(out)["snapshot_status"] == "stored"


# --------------------------------------------------------------------------- #
# Snapshots, Storage and the rebuild-only fallback
# --------------------------------------------------------------------------- #
def test_snapshot_creation_failure_exits_four_before_every_write(
    cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path
) -> None:
    manifest, _ = _one_member(admin, db_ctx, tmp_path)
    index = RecordingIndex(snapshot_failure=SearchIndexUnavailable("Qdrant is unreachable"))
    store = FakeObjectStore()

    name, code, out, err = _invoke(
        cli, db_ctx, capsys, manifest=manifest, index=index, store=store
    )

    assert code == 4
    _assert_no_writes(admin, index, db_ctx, name, store)
    _assert_one_line_error(out, err, "unavailable")


def test_snapshot_download_failure_exits_four_before_uploads(
    cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path
) -> None:
    manifest, _ = _one_member(admin, db_ctx, tmp_path)
    index = RecordingIndex(download_failure=SearchIndexUnavailable("download refused"))
    store = FakeObjectStore()

    name, code, out, err = _invoke(
        cli, db_ctx, capsys, manifest=manifest, index=index, store=store
    )

    assert code == 4
    assert index.snapshot_calls == [REQUIRED[0]]
    assert index.download_calls == [(REQUIRED[0], f"snap-{REQUIRED[0]}.snapshot")]
    _assert_no_writes(admin, index, db_ctx, name, store)
    _assert_one_line_error(out, err, "unavailable")


def test_snapshot_checksum_mismatch_exits_four_before_uploads(
    cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path
) -> None:
    manifest, _ = _one_member(admin, db_ctx, tmp_path)
    index = RecordingIndex(download_override=b"tampered bytes")
    store = FakeObjectStore()

    name, code, out, err = _invoke(
        cli, db_ctx, capsys, manifest=manifest, index=index, store=store
    )

    assert code == 4
    assert "SHA-256" in err
    assert index.snapshot_calls == [REQUIRED[0]]
    assert index.download_calls == [(REQUIRED[0], f"snap-{REQUIRED[0]}.snapshot")]
    _assert_no_writes(admin, index, db_ctx, name, store)
    _assert_one_line_error(out, err, "corrupt_snapshot")


def test_a_snapshot_without_a_qdrant_checksum_is_accepted(
    cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path
) -> None:
    manifest, _ = _one_member(admin, db_ctx, tmp_path)
    index = RecordingIndex(checksum=False)

    name, code, out, err = _invoke(cli, db_ctx, capsys, manifest=manifest, index=index)

    assert code == 0, err
    assert _count(admin, "corpus_versions", name) == len(SEED_LAYOUTS)


def test_storage_upload_failure_exits_four_with_no_rows_or_manifest(
    cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path
) -> None:
    manifest, _ = _one_member(admin, db_ctx, tmp_path)

    class BrokenStore(FakeObjectStore):
        def __init__(self) -> None:
            super().__init__()
            self.puts: list[str] = []

        def put(self, path: str, data: bytes) -> None:
            self.puts.append(path)
            raise ObjectStoreUnavailable("storage answered 503")

    store = BrokenStore()
    index = RecordingIndex()

    name, code, out, err = _invoke(
        cli, db_ctx, capsys, manifest=manifest, index=index, store=store
    )

    assert code == 4
    assert store.puts == [_snapshot_path(name, "fixed", "word")]
    assert _count(admin, "corpus_versions", name) == 0
    assert _count(admin, "corpus_version_docs", name) == 0
    assert index.metadata_writes == 0
    assert not (db_ctx.root / "freeze_manifest.json").exists()
    _assert_one_line_error(out, err, "unavailable")


def test_rebuild_only_skips_storage_and_records_unavailable(
    cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path
) -> None:
    manifest, _ = _one_member(admin, db_ctx, tmp_path)
    index = RecordingIndex(
        payloads={REQUIRED[0]: {uuid.uuid4(): {"doc_id": str(uuid.uuid4()), "lifecycle": "ready"}}}
    )

    name, code, out, err = _invoke(
        cli,
        db_ctx,
        capsys,
        manifest=manifest,
        index=index,
        make_store=_must_not_be_called,
        rebuild_only=True,
    )

    assert code == 0, err
    result = json.loads(out)
    assert result["snapshot_status"] == "unavailable"
    assert result["git_tag"] == f"corpus-{name}"
    assert index.snapshot_calls == [] and index.download_calls == []
    rows = admin.execute(
        "SELECT snapshot_names, snapshot_paths, snapshot_sha256, snapshot_status "
        "FROM public.corpus_versions WHERE name = %s",
        (name,),
    ).fetchall()
    assert len(rows) == len(SEED_LAYOUTS)
    assert all(row == (None, None, None, "unavailable") for row in rows)
    (tag,) = admin.execute(
        "SELECT DISTINCT git_tag FROM public.corpus_versions WHERE name = %s", (name,)
    ).fetchone()
    assert tag == result["git_tag"]
    recorded = json.loads((db_ctx.root / "freeze_manifest.json").read_text(encoding="utf-8"))
    assert recorded["snapshot_status"] == "unavailable"
    assert recorded["files"] == _expected_manifest_files(db_ctx.root, manifest)


# --------------------------------------------------------------------------- #
# Manifest v2 evidence
# --------------------------------------------------------------------------- #
def test_evidence_hashes_use_canonical_lf(cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path) -> None:
    manifest, _ = _one_member(admin, db_ctx, tmp_path)
    crlf = b'{"a": 1}\r\nline two\r\n'
    (db_ctx.root / freeze.EVIDENCE_FILES[0]).write_bytes(crlf)
    index = RecordingIndex()

    name, code, out, err = _invoke(cli, db_ctx, capsys, manifest=manifest, index=index)

    assert code == 0, err
    recorded = json.loads((db_ctx.root / "freeze_manifest.json").read_text(encoding="utf-8"))
    assert recorded["files"][freeze.EVIDENCE_FILES[0]] == hashlib.sha256(
        crlf.replace(b"\r\n", b"\n")
    ).hexdigest()


def test_a_manifest_outside_the_repo_root_exits_one_before_any_write(
    cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path
) -> None:
    _, doc = _one_member(admin, db_ctx, tmp_path)
    outside = tmp_path.parent / f"manifest-{uuid.uuid4().hex[:8]}.csv"
    outside.write_text(f"file,law_id\n001.pdf,{doc['law_id']}\n", encoding="utf-8")
    index = RecordingIndex()
    store = FakeObjectStore()

    name, code, out, err = _invoke(
        cli, db_ctx, capsys, manifest=outside, index=index, store=store
    )

    assert code == 1
    assert "outside the repo root" in err
    _assert_no_writes(admin, index, db_ctx, name, store)
    _assert_no_snapshot_calls(index)
    _assert_one_line_error(out, err, "invalid_input")


def test_a_relative_manifest_is_resolved_against_the_repo_root(
    cli, admin, db_ctx: Ctx, live_rows, capsys
) -> None:
    law_id = f"FREEZE-{uuid.uuid4().hex[:8]}"
    _insert_docs(admin, db_ctx, [_doc(law_id)])
    relative = Path("corpus") / "manifest.csv"
    (db_ctx.root / relative).parent.mkdir(parents=True, exist_ok=True)
    with open(db_ctx.root / relative, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["file", "law_id"])
        writer.writerow(["001.pdf", law_id])
    index = RecordingIndex()

    name, code, out, err = _invoke(cli, db_ctx, capsys, manifest=relative, index=index)

    assert code == 0, err
    assert json.loads(out)["members"] == 1


def test_missing_evidence_file_exits_one_before_snapshots(
    cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path
) -> None:
    manifest, _ = _one_member(admin, db_ctx, tmp_path)
    (db_ctx.root / freeze.EVIDENCE_FILES[2]).unlink()
    index = RecordingIndex()
    store = FakeObjectStore()

    name, code, out, err = _invoke(
        cli, db_ctx, capsys, manifest=manifest, index=index, store=store
    )

    assert code == 1
    assert freeze.EVIDENCE_FILES[2] in err
    _assert_no_writes(admin, index, db_ctx, name, store)
    _assert_no_snapshot_calls(index)
    _assert_one_line_error(out, err, "invalid_input")


# --------------------------------------------------------------------------- #
# Tags
# --------------------------------------------------------------------------- #
def test_a_failed_tag_leaves_git_tag_null_and_still_succeeds(
    cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path
) -> None:
    manifest, _ = _one_member(admin, db_ctx, tmp_path)
    index = RecordingIndex()

    name, code, out, err = _invoke(
        cli, db_ctx, capsys, manifest=manifest, index=index, tag=lambda target: None
    )

    assert code == 0, err
    assert json.loads(out)["git_tag"] is None
    assert _count(admin, "corpus_versions", name) == len(SEED_LAYOUTS)
    assert _count(admin, "corpus_version_docs", name) == 1
    assert (db_ctx.root / "freeze_manifest.json").exists()
    (tag,) = admin.execute(
        "SELECT DISTINCT git_tag FROM public.corpus_versions WHERE name = %s", (name,)
    ).fetchone()
    assert tag is None


def test_a_raising_tag_is_tolerated(
    cli, admin, db_ctx: Ctx, live_rows, capsys, tmp_path: Path
) -> None:
    manifest, _ = _one_member(admin, db_ctx, tmp_path)
    index = RecordingIndex()

    def broken(target: str) -> str | None:
        raise RuntimeError("git is not installed")

    name, code, out, err = _invoke(
        cli, db_ctx, capsys, manifest=manifest, index=index, tag=broken
    )

    assert code == 0, err
    assert json.loads(out)["git_tag"] is None


def test_git_tag_creates_a_lightweight_tag_at_head(cli, tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(root), "config", "user.email", "test@example.com"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(root), "config", "user.name", "Test"],
        check=True,
        capture_output=True,
    )
    (root / "file.txt").write_text("x", encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "file.txt"], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(root), "commit", "-qm", "initial"], check=True, capture_output=True
    )

    assert cli._git_tag(root, "v1") == "corpus-v1"
    tags = subprocess.run(
        ["git", "-C", str(root), "tag", "--list"], check=True, capture_output=True, text=True
    ).stdout.split()
    assert tags == ["corpus-v1"]
    assert cli._git_tag(root / "missing", "v2") is None


# --------------------------------------------------------------------------- #
# Snapshot encoding and storage helpers
# --------------------------------------------------------------------------- #
def test_encode_snapshot_is_raw_gzip_or_ordered_parts() -> None:
    raw = b"x" * 10
    assert freeze.encode_snapshot(raw, 10) == (False, [raw])

    text = b"a" * 100_000
    gzipped, parts = freeze.encode_snapshot(text, 1_000)
    assert gzipped is True and len(parts) == 1
    assert gzip.decompress(parts[0]) == text
    assert freeze.encode_snapshot(text, 1_000)[1] == parts  # mtime=0: deterministic

    noise = os.urandom(4_096)
    gzipped, parts = freeze.encode_snapshot(noise, 256)
    assert gzipped is True and len(parts) > 1
    assert all(len(part) <= 256 for part in parts)
    assert gzip.decompress(b"".join(parts)) == noise

    with pytest.raises(ValueError):
        freeze.encode_snapshot(b"x", 0)


def test_store_snapshots_writes_aligned_gzip_parts_and_digests() -> None:
    store = FakeObjectStore()
    refs = [
        (SnapshotRef(f"snap-{collection}.snapshot", 4_096, None), os.urandom(4_096))
        for collection in REQUIRED
    ]

    stored = freeze.store_snapshots(store, "v1", REQUIRED, refs, limit=256)

    for layout, tokenizer in SEED_LAYOUTS:
        item = stored[(layout, tokenizer)]
        assert len(item.paths) > 1
        assert item.paths[0] == _snapshot_path("v1", layout, tokenizer, ".gz.part-001")
        assert item.paths[-1].endswith(f".gz.part-{len(item.paths):03d}")
        assert item.names == (f"snap-{collection_name('live', layout, tokenizer)}.snapshot",) * len(item.paths)
        assert item.sha256 == tuple(hashlib.sha256(store.contents[path]).hexdigest() for path in item.paths)
        assert all(len(store.contents[path]) <= 256 for path in item.paths)


def test_store_snapshots_rejects_a_reordered_or_partial_collection_list() -> None:
    store = FakeObjectStore()
    refs = [(SnapshotRef("s", 1, None), b"x")] * 4
    with pytest.raises(freeze.FreezeError) as info:
        freeze.store_snapshots(store, "v1", tuple(reversed(REQUIRED)), refs)
    assert info.value.code == "invalid_input"
    assert store.contents == {}


# --------------------------------------------------------------------------- #
# Seam wiring
# --------------------------------------------------------------------------- #
def test_default_index_keeps_the_rest_url_and_key_for_snapshot_download(cli, monkeypatch) -> None:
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


def test_default_store_wraps_client_errors_as_unavailable(cli, monkeypatch) -> None:
    def broken(url, key, bucket):
        raise RuntimeError("invalid URL")

    monkeypatch.setattr(cli, "connect_store", broken)
    with pytest.raises(ObjectStoreUnavailable):
        cli._default_store(
            {"SUPABASE_URL": "https://abc.supabase.co", "SUPABASE_SERVICE_ROLE_KEY": "k"}
        )


def test_cli_storage_construction_failure_exits_four_with_one_line(
    cli, db_ctx: Ctx, capsys, monkeypatch, tmp_path: Path
) -> None:
    def broken(url, key, bucket):
        raise RuntimeError("invalid URL")

    monkeypatch.setattr(cli, "connect_store", broken)
    env = {**_env(), "SUPABASE_SERVICE_ROLE_KEY": "service"}

    code = cli.main(
        [_new_name(), "--manifest", str(_manifest(tmp_path, ["X-1"]))],
        env,
        open_db=_must_not_be_called,
        make_index=lambda url, key: RecordingIndex(),
        git_status=lambda path: "",
        root=db_ctx.root,
        git_tag=lambda target: None,
        now=lambda: DEFAULT_NOW,
    )
    captured = capsys.readouterr()
    assert code == 4
    _assert_one_line_error(captured.out, captured.err, "unavailable")


def test_classify_maps_an_object_store_failure_to_four() -> None:
    assert freeze.classify(ObjectStoreUnavailable("down"))[:2] == (4, "unavailable")
