"""``scripts/fix_pdf_content_type.py``: hash gate, skip, dry run, verification, idempotence."""

from __future__ import annotations

import hashlib
import importlib.util
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

from adapters.object_store.fake import FakeObjectStore

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "fix_pdf_content_type.py"
_spec = importlib.util.spec_from_file_location("fix_pdf_content_type", SCRIPT)
assert _spec is not None and _spec.loader is not None
fix = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = fix
_spec.loader.exec_module(fix)

DOC_A = "11111111-1111-1111-1111-111111111111"
DOC_B = "22222222-2222-2222-2222-222222222222"


def _row(doc_id: str, name: str, data: bytes) -> "fix.DocRow":
    return fix.DocRow(doc_id, name, hashlib.sha256(data).hexdigest())


@pytest.fixture
def pdf_dir(tmp_path: Path) -> Path:
    (tmp_path / "a.pdf").write_bytes(b"%PDF-a")
    (tmp_path / "b.pdf").write_bytes(b"%PDF-b")
    return tmp_path


def _ok_probe(url: str) -> str:
    return "application/pdf"


def test_fix_documents_uploads_verified_files_to_the_document_path(pdf_dir):
    store = FakeObjectStore()
    rows = [_row(DOC_A, "a.pdf", b"%PDF-a")]

    outcomes = fix.fix_documents(rows, pdf_dir, store, dry_run=False, probe=_ok_probe)

    assert [o.status for o in outcomes] == ["fixed"]
    assert store.contents == {f"documents/{DOC_A}.pdf": b"%PDF-a"}


def test_fix_documents_never_uploads_a_hash_mismatch(pdf_dir):
    store = FakeObjectStore()
    bad = fix.DocRow(DOC_A, "a.pdf", "0" * 64)

    outcomes = fix.fix_documents([bad], pdf_dir, store, dry_run=False, probe=_ok_probe)

    assert outcomes[0].status == "mismatched"
    assert store.contents == {}


def test_fix_documents_skips_a_source_file_missing_from_pdf_dir(pdf_dir):
    store = FakeObjectStore()
    rows = [fix.DocRow(DOC_A, "admin-upload.pdf", "x"), _row(DOC_B, "b.pdf", b"%PDF-b")]

    outcomes = fix.fix_documents(rows, pdf_dir, store, dry_run=False, probe=_ok_probe)

    assert [o.status for o in outcomes] == ["skipped", "fixed"]
    assert list(store.contents) == [f"documents/{DOC_B}.pdf"]


def test_fix_documents_dry_run_writes_nothing(pdf_dir):
    store = FakeObjectStore()
    probed: list[str] = []

    outcomes = fix.fix_documents(
        [_row(DOC_A, "a.pdf", b"%PDF-a")],
        pdf_dir,
        store,
        dry_run=True,
        probe=lambda url: probed.append(url) or "application/pdf",
    )

    assert outcomes[0].status == "dry_run"
    assert store.contents == {} and probed == []


def test_fix_documents_fails_when_served_type_is_still_wrong(pdf_dir):
    outcomes = fix.fix_documents(
        [_row(DOC_A, "a.pdf", b"%PDF-a")],
        pdf_dir,
        FakeObjectStore(),
        dry_run=False,
        probe=lambda url: "text/plain",
    )

    assert outcomes[0].status == "failed"
    assert "text/plain" in outcomes[0].detail


def test_fix_documents_error_detail_never_contains_a_signed_url_token(pdf_dir):
    def leaky_probe(url: str) -> str:
        raise RuntimeError(f"boom {url}")

    outcomes = fix.fix_documents(
        [_row(DOC_A, "a.pdf", b"%PDF-a")],
        pdf_dir,
        FakeObjectStore(),
        dry_run=False,
        probe=leaky_probe,
    )

    assert outcomes[0].status == "failed"
    assert "fake-" not in outcomes[0].detail
    assert "token=<redacted>" in outcomes[0].detail


def test_fix_documents_is_idempotent(pdf_dir):
    store = FakeObjectStore()
    rows = [_row(DOC_A, "a.pdf", b"%PDF-a")]

    first = fix.fix_documents(rows, pdf_dir, store, dry_run=False, probe=_ok_probe)
    second = fix.fix_documents(rows, pdf_dir, store, dry_run=False, probe=_ok_probe)

    assert first == second
    assert store.contents == {f"documents/{DOC_A}.pdf": b"%PDF-a"}


class _FakeConn:
    def __init__(self, rows):
        self._rows = rows

    def execute(self, sql, params=None):
        self.sql = sql
        return self

    def fetchall(self):
        return self._rows

    def commit(self):
        pass


def test_main_reports_counts_and_exit_code(pdf_dir, capsys):
    data = b"%PDF-a"
    conn = _FakeConn(
        [
            (DOC_A, "a.pdf", hashlib.sha256(data).hexdigest()),
            (DOC_B, "b.pdf", "0" * 64),
            ("33333333-3333-3333-3333-333333333333", "upload.pdf", "x"),
        ]
    )

    @contextmanager
    def open_db(dsn):
        yield conn

    store = FakeObjectStore()
    code = fix.main(
        ["--pdf-dir", str(pdf_dir)],
        {"DATABASE_URL": "d", "SUPABASE_URL": "u", "SUPABASE_SERVICE_ROLE_KEY": "k"},
        open_db=open_db,
        make_store=lambda url, key, bucket: store,
        probe=_ok_probe,
    )

    out = capsys.readouterr().out
    assert code == 1
    assert "fixed=1 dry_run=0 skipped=1 mismatched=1 failed=0" in out
    assert conn.sql.lstrip().upper().startswith("SELECT")


def test_main_missing_env_exits_2(pdf_dir, capsys):
    code = fix.main(["--pdf-dir", str(pdf_dir)], {})

    assert code == 2
    assert capsys.readouterr().err.startswith("fix_pdf_content_type: missing_env:")
