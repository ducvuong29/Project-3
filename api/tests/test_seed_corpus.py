"""``scripts/seed_corpus.py``: preflight, end-to-end seeding, re-runs, and the report.

Database tests use a real Postgres via ``DATABASE_URL`` and the fixtures shared with
``test_worker_smoke``. They refuse to run when the database already holds a live corpus, so
an operator's seeded environment is never clobbered.
"""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import os
import sys
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import psycopg
import pytest

from adapters.embed.fake import FakeEmbedder
from adapters.embed.openai import DEFAULT_BASE_URL, OpenAIEmbedder
from adapters.embed.openai import connect as connect_embedder
from adapters.object_store.fake import FakeObjectStore
from adapters.search_index.fake import FakeSearchIndex
from config.models import EmbeddingConfig, load_models_config
from rag.ingest import stages, worker
from rag.ingest.expectations import ArticleCount
from rag.ingest.stages import EmbedCache
from rag.ports import EmbedderUnavailable, SearchIndexUnavailable

from test_migrations import MIGRATIONS_DIR, _STUB_SQL, _run_migrate
from test_worker_smoke import DATABASE_URL, make_pdf_bytes

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "seed_corpus.py"
REAL_MANIFEST = ROOT / "corpus" / "manifest.csv"
REAL_PDF_DIR = ROOT / "work" / "raw" / "pdfs"
OPERATOR_EMAIL = "operator@rag.local"
PRODUCTION_COLLECTION = "live__article_bc__word"
STAGES_IN_ORDER = (
    "run_fetch",
    "run_parse",
    "run_chunk",
    "run_tokenize",
    "run_embed",
    "run_persist",
    "run_index",
    "run_verify",
    "run_ready",
)


# --------------------------------------------------------------------------- #
# The script under test
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def seed():
    """Import the operator CLI once; registering the module is required by dataclasses."""
    name = "seed_corpus_under_test"
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# --------------------------------------------------------------------------- #
# Corpus builder
# --------------------------------------------------------------------------- #
@dataclass
class Doc:
    """One synthetic manifest row plus the expectation its PDF satisfies."""

    file: str
    law_id: str
    articles: int = 2
    body_lines: int = 10
    expected: int | None = None
    actual: int | None = None
    exception: str | None = None
    row: dict[str, str] = field(default_factory=dict)

    def count(self) -> ArticleCount:
        expected = self.articles if self.expected is None else self.expected
        actual = expected if self.actual is None else self.actual
        return ArticleCount(expected, actual, self.exception)


def _row(seed, file: str, law_id: str, overrides: dict[str, str] | None = None) -> dict[str, str]:
    """A full 22-cell manifest row; ``role``/``effective_status`` hold never-read sentinels."""
    values = {name: "" for name in seed.COLUMNS}
    values.update(
        {
            "file": file,
            "law_id": law_id,
            "title_vi": f"Luật thử nghiệm {file}",
            "doc_type": "Luật",
            "role": "admin",
            "issued_date": "2020-01-01",
            "effective_date": "2020-07-01",
            "source_url": "https://example.invalid/vb",
            "downloaded_at": "2024-01-01T00:00:00Z",
            "pages": "1",
            "has_text_layer": "true",
            "n_table_pages": "0",
            "url_kind": "official",
            "scan_risk": "low",
            "est_pages": "1",
            "domain": "dan_su",
            "effective_status": "expired",
            "expiry_date": "",
            "replaced_by": "",
        }
    )
    if overrides:
        values.update(overrides)
    return values


def _write_rows(path: Path, rows: list[list[str]], header: list[str]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def _write_manifest(path: Path, seed, rows: list[dict[str, str]]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(seed.COLUMNS))
        writer.writeheader()
        writer.writerows(rows)


@dataclass
class Corpus:
    manifest: Path
    pdf_dir: Path
    expectations: dict[str, ArticleCount]
    pdfs: dict[str, bytes]


def _corpus(tmp_path: Path, seed, docs: list[Doc]) -> Corpus:
    pdf_dir = tmp_path / "pdfs"
    pdf_dir.mkdir(exist_ok=True)
    rows: list[dict[str, str]] = []
    pdfs: dict[str, bytes] = {}
    for doc in docs:
        data = make_pdf_bytes(doc.law_id, articles=doc.articles, body_lines=doc.body_lines)
        (pdf_dir / doc.file).write_bytes(data)
        pdfs[doc.file] = data
        rows.append(_row(seed, doc.file, doc.law_id, doc.row))
    manifest = tmp_path / "manifest.csv"
    _write_manifest(manifest, seed, rows)
    expectations = {doc.law_id: doc.count() for doc in docs}
    return Corpus(manifest=manifest, pdf_dir=pdf_dir, expectations=expectations, pdfs=pdfs)


def _env() -> dict[str, str]:
    # A placeholder keeps the environment complete for tests that never reach the database.
    return {
        "APP_ENV": "prod",
        "DATABASE_URL": DATABASE_URL or "postgresql://seedtest@127.0.0.1:1/seedtest",
        "QDRANT_URL": "http://qdrant.invalid:6333",
        "SUPABASE_URL": "https://supabase.invalid",
        "SUPABASE_SERVICE_ROLE_KEY": "service-role-test",
        "STORAGE_BUCKET": "test-bucket",
        "DEEPINFRA_API_KEY": "key-test",
    }


@dataclass
class Run:
    code: int
    store: FakeObjectStore
    index: FakeSearchIndex
    embedder: FakeEmbedder
    report: Path
    cache_file: Path
    corpus: Corpus


def _invoke(
    seed,
    tmp_path: Path,
    corpus: Corpus,
    *,
    index: FakeSearchIndex | None = None,
    store: FakeObjectStore | None = None,
    embedder: FakeEmbedder | None = None,
    cache: EmbedCache | None = None,
    environ: dict[str, str] | None = None,
    tag: str = "seed",
) -> Run:
    index = FakeSearchIndex() if index is None else index
    store = FakeObjectStore() if store is None else store
    embedder = (
        FakeEmbedder(load_models_config().dimension) if embedder is None else embedder
    )
    report = tmp_path / f"{tag}.md"
    cache_file = tmp_path / f"{tag}.json"
    code = seed.main(
        [
            "--manifest", str(corpus.manifest),
            "--pdf-dir", str(corpus.pdf_dir),
            "--cache-file", str(cache_file),
            "--report", str(report),
        ],
        _env() if environ is None else environ,
        make_index=lambda url, key: index,
        make_store=lambda url, key, bucket: store,
        make_embedder=lambda env, config: embedder,
        expectations=corpus.expectations,
        cache=cache,
    )
    return Run(
        code=code,
        store=store,
        index=index,
        embedder=embedder,
        report=report,
        cache_file=cache_file,
        corpus=corpus,
    )


def _run(seed, tmp_path: Path, docs: list[Doc], **kwargs) -> Run:
    return _invoke(seed, tmp_path, _corpus(tmp_path, seed, docs), **kwargs)


# --------------------------------------------------------------------------- #
# Live-corpus guard and cleanup
# --------------------------------------------------------------------------- #
def _cleanup(conn: psycopg.Connection, started: datetime) -> None:
    seed_docs = [
        row[0]
        for row in conn.execute(
            "SELECT doc_id FROM public.documents WHERE source_file LIKE '%seedtest%'"
        )
    ]
    orphan_docs = [
        row[0]
        for row in conn.execute(
            "SELECT j.doc_id FROM public.ingest_jobs j "
            "WHERE j.created_at >= %s AND NOT EXISTS "
            "(SELECT 1 FROM public.documents d WHERE d.doc_id = j.doc_id)",
            (started,),
        )
    ]
    ids = list(dict.fromkeys([*seed_docs, *orphan_docs]))
    if ids:
        conn.execute("DELETE FROM public.doc_events WHERE doc_id = ANY(%s)", (ids,))
        conn.execute("DELETE FROM public.ingest_jobs WHERE doc_id = ANY(%s)", (ids,))
        conn.execute("DELETE FROM public.documents WHERE doc_id = ANY(%s)", (ids,))
    conn.execute("DELETE FROM public.corpus_versions WHERE name = 'live'")


_CI_IS_TRUE = os.environ.get("CI", "").strip().lower() not in ("", "0", "false")
_LEDGER_SCHEMA = f"seed_test_{uuid.uuid4().hex[:10]}"


@pytest.fixture(scope="session")
def _public_schema():
    """Apply the migrations once (throwaway ledger schema) for this module's DB tests."""
    if not DATABASE_URL:
        if _CI_IS_TRUE:
            pytest.fail("DATABASE_URL is not set in CI; the seed tests must not skip")
        pytest.skip("DATABASE_URL is not set; skipping the seed integration tests")
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        connection.execute(_STUB_SQL)
        connection.execute(f'CREATE SCHEMA IF NOT EXISTS "{_LEDGER_SCHEMA}"')
    result = _run_migrate(MIGRATIONS_DIR, _LEDGER_SCHEMA)
    assert result.returncode == 0, result.stderr
    yield
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        connection.execute(f'DROP SCHEMA IF EXISTS "{_LEDGER_SCHEMA}" CASCADE')


@pytest.fixture()
def conn(_public_schema):
    """Autocommit connection for assertions; the seed and worker open their own."""
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        yield connection


@pytest.fixture()
def live(conn: psycopg.Connection):
    """Start only from an unseeded database; remove this test's rows afterwards."""
    exists = conn.execute(
        "SELECT 1 FROM public.corpus_versions WHERE name = 'live' "
        "UNION ALL SELECT 1 FROM public.documents WHERE status = 'ready' LIMIT 1"
    ).fetchone()
    if exists is not None:
        pytest.skip("the database already holds a live corpus; refusing to clobber it")
    started = datetime.now(timezone.utc)
    yield
    _cleanup(conn, started)


# --------------------------------------------------------------------------- #
# Query helpers
# --------------------------------------------------------------------------- #
def _document(conn: psycopg.Connection, source_file: str):
    row = conn.execute(
        "SELECT doc_id, status, law_id, title_vi, doc_type, issued_date, effective_date, "
        "expiry_date, replaced_by, domain, uploaded_by, content_hash "
        "FROM public.documents WHERE source_file = %s AND deleted_at IS NULL",
        (source_file,),
    ).fetchone()
    conn.commit()
    return row


def _job(conn: psycopg.Connection, doc_id) -> tuple:
    row = conn.execute(
        "SELECT state, stage, failure_code, detail, attempts, lease_expires_at > now() "
        "FROM public.ingest_jobs WHERE doc_id = %s ORDER BY created_at DESC LIMIT 1",
        (doc_id,),
    ).fetchone()
    conn.commit()
    return row


def _chunk_counts(conn: psycopg.Connection, doc_id) -> dict[str, int]:
    rows = conn.execute(
        "SELECT layout, count(*) FROM public.chunks WHERE doc_id = %s GROUP BY layout",
        (doc_id,),
    ).fetchall()
    conn.commit()
    return dict(rows)


def _chunk_pairs(conn: psycopg.Connection, doc_id) -> set[tuple[str, str]]:
    rows = conn.execute(
        "SELECT DISTINCT c.layout, t.tokenizer FROM public.chunks c "
        "JOIN public.chunk_terms t ON t.chunk_id = c.chunk_id WHERE c.doc_id = %s",
        (doc_id,),
    ).fetchall()
    conn.commit()
    return set(rows)


def _events(conn: psycopg.Connection, doc_id, event_type: str) -> list[dict]:
    rows = [
        row[0]
        for row in conn.execute(
            "SELECT payload FROM public.doc_events "
            "WHERE doc_id = %s AND event_type = %s ORDER BY event_id",
            (doc_id, event_type),
        )
    ]
    conn.commit()
    return rows


def _collection_names(index: FakeSearchIndex) -> set[str]:
    return {collection.name for collection in index._client.get_collections().collections}


def _point_count(index: FakeSearchIndex, collection: str = PRODUCTION_COLLECTION) -> int:
    if not index._client.collection_exists(collection):
        return 0
    return index.count(collection)


# --------------------------------------------------------------------------- #
# Preflight on the promoted manifest
# --------------------------------------------------------------------------- #
def test_real_promoted_manifest_passes_preflight(seed) -> None:
    if not REAL_PDF_DIR.is_dir():
        pytest.skip("work/raw/pdfs is absent (gitignored); cannot preflight the real PDFs")
    rows, expectations = seed.preflight(REAL_MANIFEST, REAL_PDF_DIR)
    assert len(rows) == 49
    # The frozen manifest predates giao_thong (migration 0016), which has no documents yet.
    assert {row.domain for row in rows} == set(seed.DOMAINS) - {"giao_thong"}
    assert len({row.law_id for row in rows}) == 49

    pin = next(row for row in rows if row.law_id == "01/VBHN-VPQH")
    assert "Bộ luật Hình sự" in pin.title_vi
    assert pin.issued_date == date(2017, 7, 10)

    exceptions = {
        law_id: count
        for law_id, count in expectations.items()
        if count.exception_reason is not None
    }
    assert exceptions == {
        "33/2005/QH11": ArticleCount(777, 775, "source-PDF defect"),
        "283/2026/NĐ-CP": ArticleCount(66, 66, "Điều 17 and Điều 67 missing"),
    }
    assert sum(count.actual for count in expectations.values()) == 4885
    assert sum(count.expected for count in expectations.values()) == 4887


class _ZeroPagePdf:
    """A PDF handle whose lazy page count is zero (PyMuPDF cannot save a 0-page file)."""

    page_count = 0

    def close(self) -> None:
        pass


@pytest.mark.parametrize(
    ("case", "code"),
    [
        ("missing_manifest", "manifest_missing"),
        ("missing_pdf_dir", "pdf_dir_missing"),
        ("missing_pdf", "pdf_missing"),
        ("corrupt_pdf", "pdf_unreadable"),
        ("empty_pdf", "pdf_empty"),
        ("duplicate_law_id", "duplicate_law_id"),
        ("duplicate_file", "duplicate_file"),
        ("duplicate_pdf_content", "duplicate_content"),
        ("path_traversal", "manifest_file_path"),
        ("wrong_column_count", "manifest_columns"),
        ("wrong_header", "manifest_header"),
        ("empty_manifest", "manifest_empty"),
        ("unreadable_manifest", "manifest_unreadable"),
        ("malformed_csv", "manifest_invalid"),
        ("bad_date", "manifest_date"),
        ("expiry_before_effective", "manifest_date"),
        ("bad_domain", "manifest_domain"),
        ("empty_title", "manifest_field"),
        ("expectations_duplicate", "expectations_duplicate"),
        ("expectations_law_id", "expectations_law_id"),
        ("expectations_missing_law_id", "expectations_mismatch"),
        ("expectations_extra_law_id", "expectations_mismatch"),
    ],
)
def test_preflight_rejects_bad_input_before_any_write(
    seed, tmp_path: Path, capsys, monkeypatch, case: str, code: str
) -> None:
    pdf_dir = tmp_path / "pdfs"
    pdf_dir.mkdir()
    (pdf_dir / "doc-a.pdf").write_bytes(make_pdf_bytes("A"))
    rows = [_row(seed, "doc-a.pdf", "01/2020/QH14")]
    expectations = {"01/2020/QH14": ArticleCount(2, 2, None)}
    manifest = tmp_path / "manifest.csv"
    header = list(seed.COLUMNS)

    if case == "missing_manifest":
        pass
    elif case == "missing_pdf_dir":
        pdf_dir = tmp_path / "absent"
        _write_manifest(manifest, seed, rows)
    elif case == "wrong_header":
        header[0] = "filename"
        _write_rows(manifest, [[row[name] for name in seed.COLUMNS] for row in rows], header)
    elif case == "empty_manifest":
        _write_manifest(manifest, seed, [])
    elif case == "wrong_column_count":
        _write_rows(manifest, [["doc-a.pdf", "01/2020/QH14"]], header)
    elif case == "unreadable_manifest":
        _write_manifest(manifest, seed, rows)
        manifest.write_bytes(b"\xff\xfe\x00\x00")
    elif case == "malformed_csv":
        _write_manifest(manifest, seed, rows)
        manifest.write_bytes(manifest.read_bytes() + b"x" * 200_000 + b"\n")
    else:
        if case == "missing_pdf":
            (pdf_dir / "doc-a.pdf").unlink()
        elif case == "corrupt_pdf":
            (pdf_dir / "doc-a.pdf").write_bytes(b"%PDF not really")
        elif case == "empty_pdf":
            monkeypatch.setattr(seed.pymupdf, "open", lambda path: _ZeroPagePdf())
        elif case == "duplicate_law_id":
            (pdf_dir / "doc-b.pdf").write_bytes(make_pdf_bytes("B"))
            rows.append(_row(seed, "doc-b.pdf", " 01/2020/QH14 "))
        elif case == "duplicate_file":
            (pdf_dir / "doc-b.pdf").write_bytes(make_pdf_bytes("B"))
            rows.append(_row(seed, "doc-a.pdf", "02/2020/QH14"))
            expectations["02/2020/QH14"] = ArticleCount(2, 2, None)
        elif case == "duplicate_pdf_content":
            (pdf_dir / "doc-b.pdf").write_bytes((pdf_dir / "doc-a.pdf").read_bytes())
            rows.append(_row(seed, "doc-b.pdf", "02/2020/QH14"))
            expectations["02/2020/QH14"] = ArticleCount(2, 2, None)
        elif case == "path_traversal":
            rows[0]["file"] = "../doc-a.pdf"
        elif case == "bad_date":
            rows[0]["effective_date"] = "2020-13-40"
        elif case == "expiry_before_effective":
            rows[0]["expiry_date"] = "2019-01-01"
        elif case == "bad_domain":
            rows[0]["domain"] = "khong_ton_tai"
        elif case == "empty_title":
            rows[0]["title_vi"] = "  "
        elif case == "expectations_duplicate":
            expectations = {
                "01/2020/QH14": ArticleCount(2, 2, None),
                " 01/2020/qh14 ": ArticleCount(2, 2, None),
            }
        elif case == "expectations_law_id":
            expectations = {"": ArticleCount(2, 2, None)}
        elif case == "expectations_missing_law_id":
            expectations = {"02/2020/QH14": ArticleCount(2, 2, None)}
        elif case == "expectations_extra_law_id":
            expectations["09/2020/QH14"] = ArticleCount(2, 2, None)
        _write_manifest(manifest, seed, rows)

    def forbidden(*args, **kwargs):
        raise AssertionError("an adapter was built before preflight finished")

    report = tmp_path / "report.md"
    rc = seed.main(
        [
            "--manifest", str(manifest),
            "--pdf-dir", str(pdf_dir),
            "--cache-file", str(tmp_path / "cache.json"),
            "--report", str(report),
        ],
        {},
        open_db=forbidden,
        make_index=forbidden,
        make_store=forbidden,
        make_embedder=forbidden,
        expectations=expectations,
    )
    assert rc == 2
    assert not report.exists()
    assert not (tmp_path / "cache.json").exists()
    stderr = capsys.readouterr().err
    assert "seed_corpus:" in stderr and code in stderr


def test_a_lazy_page_count_failure_is_pdf_unreadable(
    seed, tmp_path: Path, monkeypatch
) -> None:
    pdf_dir = tmp_path / "pdfs"
    pdf_dir.mkdir()
    (pdf_dir / "doc-a.pdf").write_bytes(make_pdf_bytes("A"))
    manifest = tmp_path / "manifest.csv"
    _write_manifest(manifest, seed, [_row(seed, "doc-a.pdf", "01/2020/QH14")])

    class Lazy:
        @property
        def page_count(self):
            raise RuntimeError("lazy page tree failure")

        def close(self):
            pass

    monkeypatch.setattr(seed.pymupdf, "open", lambda path: Lazy())
    with pytest.raises(seed.SeedError) as info:
        seed.preflight(manifest, pdf_dir, {"01/2020/QH14": ArticleCount(2, 2, None)})
    assert info.value.code == "pdf_unreadable"


def test_an_expectations_load_failure_is_expectations_invalid(
    seed, tmp_path: Path, monkeypatch
) -> None:
    corpus = _corpus(tmp_path, seed, [Doc("doc-a.pdf", "01/2020/QH14")])

    def broken():
        raise ValueError("bad expectations csv")

    monkeypatch.setattr(seed, "load_expectations", broken)
    with pytest.raises(seed.SeedError) as info:
        seed.preflight(corpus.manifest, corpus.pdf_dir)
    assert info.value.code == "expectations_invalid"


def test_each_scanned_prefix_matches_one_manifest_row(seed) -> None:
    with open(REAL_MANIFEST, newline="", encoding="utf-8-sig") as handle:
        files = [row["file"] for row in csv.DictReader(handle)]
    for prefix in seed.SCANNED_FILES:
        matches = [name for name in files if name.startswith(prefix)]
        assert len(matches) == 1, (prefix, matches)


def test_valid_corpus_with_missing_env_fails_before_any_write(seed, tmp_path: Path) -> None:
    corpus = _corpus(tmp_path, seed, [Doc("doc-a.pdf", "01/2020/QH14")])

    def forbidden(*args, **kwargs):
        raise AssertionError("an adapter was built before the environment was validated")

    report = tmp_path / "report.md"
    argv = [
        "--manifest", str(corpus.manifest),
        "--pdf-dir", str(corpus.pdf_dir),
        "--report", str(report),
    ]
    for environ, code in (
        ({}, "app_env"),
        ({**_env(), "APP_ENV": "dev"}, "app_env"),
        ({key: value for key, value in _env().items() if key != "DATABASE_URL"}, "missing_env"),
        ({key: value for key, value in _env().items() if key != "DEEPINFRA_API_KEY"}, "missing_env"),
    ):
        rc = seed.main(
            argv,
            environ,
            open_db=forbidden,
            make_index=forbidden,
            make_store=forbidden,
            make_embedder=forbidden,
            expectations=corpus.expectations,
        )
        assert rc == 2
        assert not report.exists()


def test_unavailable_index_exits_four(seed, tmp_path: Path, capsys) -> None:
    corpus = _corpus(tmp_path, seed, [Doc("doc-a.pdf", "01/2020/QH14")])

    def unavailable(url, key):
        raise SearchIndexUnavailable("qdrant is down")

    rc = seed.main(
        [
            "--manifest", str(corpus.manifest),
            "--pdf-dir", str(corpus.pdf_dir),
            "--report", str(tmp_path / "report.md"),
        ],
        _env(),
        make_index=unavailable,
        make_store=lambda *args: FakeObjectStore(),
        make_embedder=lambda env, config: FakeEmbedder(config.dimension),
        expectations=corpus.expectations,
    )
    assert rc == 4
    assert "search_index_unavailable" in capsys.readouterr().err


# --------------------------------------------------------------------------- #
# End-to-end seeding
# --------------------------------------------------------------------------- #
def test_document_metadata_is_promoted_and_unread_columns_are_ignored(
    seed, tmp_path: Path, live, conn: psycopg.Connection
) -> None:
    first = Doc(
        "seedtest-a.pdf",
        " 01/vbhn-vpqh ",
        row={
            "title_vi": "  Bộ luật thử nghiệm  ",
            "doc_type": "Bộ luật",
            "role": "admin",
            "effective_status": "expired",
            "issued_date": "2017-07-10",
            "effective_date": "2018-01-01",
            "expiry_date": "2025-12-31",
            "replaced_by": "Luật 01/2024/QH15",
            "domain": "hinh_su",
        },
    )
    second = Doc("seedtest-b.pdf", "02/2020/QH14")
    run = _run(seed, tmp_path, [first, second])
    assert run.code == 0

    row = _document(conn, "seedtest-a.pdf")
    assert row is not None
    (
        doc_id,
        status,
        law_id,
        title_vi,
        doc_type,
        issued_date,
        effective_date,
        expiry_date,
        replaced_by,
        domain,
        uploaded_by,
        content_hash,
    ) = row
    assert status == "ready"
    assert law_id == "01/VBHN-VPQH"
    assert title_vi == "Bộ luật thử nghiệm"
    assert doc_type == "Bộ luật"
    assert issued_date == date(2017, 7, 10)
    assert effective_date == date(2018, 1, 1)
    assert expiry_date == date(2025, 12, 31)
    assert replaced_by == "Luật 01/2024/QH15"
    assert domain == "hinh_su"
    assert uploaded_by == OPERATOR_EMAIL
    assert content_hash == hashlib.sha256(run.corpus.pdfs["seedtest-a.pdf"]).hexdigest()
    assert _job(conn, doc_id)[0] == "done"

    blank = _document(conn, "seedtest-b.pdf")
    assert blank is not None
    assert blank[6] == date(2020, 7, 1)
    assert blank[7] is None and blank[8] is None  # expiry_date, replaced_by
    assert blank[9] == "dan_su"


def test_first_run_readies_the_document_and_indexes_only_the_live_collection(
    seed, tmp_path: Path, live, conn: psycopg.Connection
) -> None:
    run = _run(seed, tmp_path, [Doc("seedtest-a.pdf", "01/2020/QH14")])
    assert run.code == 0

    doc_id = _document(conn, "seedtest-a.pdf")[0]
    assert _chunk_pairs(conn, doc_id) == set(stages.SEED_LAYOUTS)
    assert _collection_names(run.index) == {PRODUCTION_COLLECTION}
    assert _point_count(run.index) == _chunk_counts(conn, doc_id)["article_bc"]
    assert run.store.contents[f"documents/{doc_id}.pdf"] == run.corpus.pdfs[
        "seedtest-a.pdf"
    ]

    payload = _events(conn, doc_id, "article_count_check")
    assert len(payload) == 1
    assert payload[0]["expected"] == 2 and payload[0]["actual"] == 2
    assert payload[0]["result"] == "pass"
    assert len(_events(conn, doc_id, "upload")) == 1


def test_avgdl_is_the_global_mean_over_all_ready_documents(
    seed, tmp_path: Path, live, conn
) -> None:
    run = _run(
        seed,
        tmp_path,
        [
            Doc("seedtest-a.pdf", "01/2020/QH14", articles=1, body_lines=5),
            Doc("seedtest-b.pdf", "02/2020/QH14", articles=3, body_lines=10),
        ],
    )
    assert run.code == 0
    doc_ids = [
        _document(conn, "seedtest-a.pdf")[0],
        _document(conn, "seedtest-b.pdf")[0],
    ]

    rows = conn.execute(
        "SELECT layout, tokenizer, k1, b, avgdl FROM public.corpus_versions "
        "WHERE name = 'live'"
    ).fetchall()
    conn.commit()
    assert {(row[0], row[1]) for row in rows} == set(stages.SEED_LAYOUTS)
    assert len(rows) == 2

    def chunk_mean(ids, layout, tokenizer):
        mean = conn.execute(
            "SELECT avg(t.dl) FROM public.chunk_terms t "
            "JOIN public.chunks c ON c.chunk_id = t.chunk_id "
            "WHERE c.doc_id = ANY(%s) AND c.layout = %s AND t.tokenizer = %s",
            (ids, layout, tokenizer),
        ).fetchone()[0]
        conn.commit()
        return float(mean)

    for layout, tokenizer, k1, b, avgdl in rows:
        assert float(k1) == 1.2
        assert float(b) == 0.75
        global_mean = chunk_mean(doc_ids, layout, tokenizer)
        first_mean = chunk_mean([doc_ids[0]], layout, tokenizer)
        second_mean = chunk_mean([doc_ids[1]], layout, tokenizer)
        assert float(avgdl) == pytest.approx(global_mean)
        assert abs(first_mean - global_mean) > 1e-9
        assert abs(second_mean - global_mean) > 1e-9


def test_update_avgdl_repairs_k1_and_b_on_conflict(
    seed, tmp_path: Path, live, conn
) -> None:
    run = _run(seed, tmp_path, [Doc("seedtest-a.pdf", "01/2020/QH14")])
    assert run.code == 0
    conn.execute(
        "UPDATE public.corpus_versions SET k1 = 0.5, b = 0.2 WHERE name = 'live'"
    )
    conn.commit()

    seed.update_avgdl(conn)

    rows = conn.execute(
        "SELECT k1, b FROM public.corpus_versions WHERE name = 'live'"
    ).fetchall()
    conn.commit()
    assert len(rows) == 2
    assert all(float(k1) == 1.2 and float(b) == 0.75 for k1, b in rows)


def test_an_incomplete_avgdl_post_pass_exits_one(
    seed, tmp_path: Path, live, monkeypatch, capsys
) -> None:
    monkeypatch.setattr(seed, "update_avgdl", lambda conn: {})
    run = _run(seed, tmp_path, [Doc("seedtest-a.pdf", "01/2020/QH14")])
    assert run.code == 1
    assert "avgdl_incomplete" in capsys.readouterr().err
    assert run.report.is_file()


def test_second_run_skips_ready_documents_and_reembeds_nothing(
    seed, tmp_path: Path, live, conn
) -> None:
    corpus = _corpus(tmp_path, seed, [Doc("seedtest-a.pdf", "01/2020/QH14")])
    shared_index = FakeSearchIndex()
    shared_store = FakeObjectStore()
    first = _invoke(seed, tmp_path, corpus, index=shared_index, store=shared_store, tag="rerun")
    assert first.code == 0
    doc_id = _document(conn, "seedtest-a.pdf")[0]
    chunks_before = _chunk_counts(conn, doc_id)
    points_before = _point_count(shared_index)

    second_embedder = FakeEmbedder(load_models_config().dimension)
    second = _invoke(
        seed,
        tmp_path,
        corpus,
        index=shared_index,
        store=shared_store,
        embedder=second_embedder,
        tag="rerun",
    )
    assert second.code == 0
    assert second_embedder.calls == 1  # the pre-write probe only; every chunk was cached
    assert _document(conn, "seedtest-a.pdf")[1] == "ready"
    assert _chunk_counts(conn, doc_id) == chunks_before
    assert _point_count(shared_index) == points_before
    job = _job(conn, doc_id)
    assert job[0] == "done" and job[4] == 1  # state, attempts (never re-claimed)
    assert "ready (skipped)" in second.report.read_text(encoding="utf-8")
    assert len(_events(conn, doc_id, "upload")) == 1
    assert conn.execute("SELECT count(*) FROM public.ingest_jobs").fetchone()[0] == 1


def test_a_ready_law_id_for_another_source_file_exits_two(
    seed, tmp_path: Path, live, conn, capsys
) -> None:
    first = _run(seed, tmp_path, [Doc("seedtest-a.pdf", "01/2020/QH14")])
    assert first.code == 0

    second = _run(seed, tmp_path, [Doc("seedtest-b.pdf", "01/2020/QH14")])
    assert second.code == 2
    assert "law_id_conflict" in capsys.readouterr().err
    assert _document(conn, "seedtest-b.pdf") is None


def test_main_uses_an_injected_cache_instead_of_the_disk_cache(
    seed, tmp_path: Path, live, monkeypatch
) -> None:
    corpus = _corpus(tmp_path, seed, [Doc("seedtest-a.pdf", "01/2020/QH14")])

    def forbidden(*args, **kwargs):
        raise AssertionError("main replaced the injected EmbedCache with the disk cache")

    monkeypatch.setattr(seed.EmbedCache, "load", classmethod(forbidden))
    injected = EmbedCache()
    run = _invoke(seed, tmp_path, corpus, cache=injected, tag="injected")
    assert run.code == 0
    assert len(injected) > 0


def test_domains_are_seeded_once_and_reruns_are_idempotent(
    seed, tmp_path: Path, live, conn
) -> None:
    corpus = _corpus(tmp_path, seed, [Doc("seedtest-a.pdf", "01/2020/QH14")])
    index = FakeSearchIndex()
    assert _invoke(seed, tmp_path, corpus, index=index, tag="domains").code == 0
    assert _invoke(seed, tmp_path, corpus, index=index, tag="domains").code == 0
    rows = conn.execute("SELECT name FROM public.domains").fetchall()
    conn.commit()
    names = [row[0] for row in rows]
    assert len(names) == 14
    assert set(names) == set(seed.DOMAINS)


def test_resume_after_interruption_converges_without_duplicates(
    seed, tmp_path: Path, live, conn, monkeypatch
) -> None:
    corpus = _corpus(tmp_path, seed, [Doc("seedtest-a.pdf", "01/2020/QH14")])
    shared_index = FakeSearchIndex()
    shared_store = FakeObjectStore()

    with monkeypatch.context() as patch:
        def interrupted(*args, **kwargs):
            raise KeyboardInterrupt

        patch.setattr(worker, "run_ready", interrupted)
        with pytest.raises(KeyboardInterrupt):
            _invoke(
                seed,
                tmp_path,
                corpus,
                index=shared_index,
                store=shared_store,
                embedder=FakeEmbedder(load_models_config().dimension),
                tag="resume",
            )

    row = _document(conn, "seedtest-a.pdf")
    assert row is not None and row[1] == "processing"
    doc_id = row[0]
    job = _job(conn, doc_id)
    assert job[0] == "running" and job[4] == 1
    assert job[5] is True, "the aborted run's lease is still valid; the seed must force-expire it"
    chunks_before = _chunk_counts(conn, doc_id)
    points_before = _point_count(shared_index)
    assert chunks_before and points_before
    assert (tmp_path / "resume.json").is_file(), "the embed cache must survive the interruption"

    resumed_embedder = FakeEmbedder(load_models_config().dimension)
    second = _invoke(
        seed,
        tmp_path,
        corpus,
        index=shared_index,
        store=shared_store,
        embedder=resumed_embedder,
        tag="resume",
    )
    assert second.code == 0
    assert resumed_embedder.calls == 1  # the pre-write probe only; resumed chunks were cached
    assert _document(conn, "seedtest-a.pdf")[1] == "ready"
    job = _job(conn, doc_id)
    assert job[0] == "done" and job[4] == 2
    assert _chunk_counts(conn, doc_id) == chunks_before
    assert _point_count(shared_index) == points_before
    assert len(_events(conn, doc_id, "upload")) == 1


def test_article_count_mismatch_fails_only_that_document(
    seed, tmp_path: Path, live, conn, capsys
) -> None:
    good = Doc("seedtest-good.pdf", "01/2020/QH14")
    bad = Doc("seedtest-bad.pdf", "02/2020/QH14", expected=3)
    run = _run(seed, tmp_path, [good, bad])
    assert run.code == 1
    assert "1 document(s) failed" in capsys.readouterr().err

    good_row = _document(conn, "seedtest-good.pdf")
    assert good_row is not None and good_row[1] == "ready"
    assert _document(conn, "seedtest-bad.pdf") is None
    failed_jobs = conn.execute(
        "SELECT state, failure_code FROM public.ingest_jobs "
        "WHERE doc_id NOT IN (SELECT doc_id FROM public.documents)"
    ).fetchall()
    conn.commit()
    assert failed_jobs == [("failed", "article_count_mismatch")]
    live_pairs = {
        tuple(row)
        for row in conn.execute(
            "SELECT layout, tokenizer FROM public.corpus_versions WHERE name = 'live'"
        )
    }
    conn.commit()
    non_indexed = set(stages.SEED_LAYOUTS) - {("article_bc", "word")}
    assert not (live_pairs & non_indexed), "the post-pass must not run after a failure"
    report = run.report.read_text(encoding="utf-8")
    assert "## Failures" in report and "article_count_mismatch" in report
    assert "- Documents ready: 1" in report and "- Documents failed: 1" in report


def test_embed_failure_marks_the_job_failed_and_writes_no_document_row(
    seed, tmp_path: Path, live, conn
) -> None:
    class ProbeThenFail(FakeEmbedder):
        """The pre-write probe succeeds; later calls fail like an embeddings outage."""

        def embed(self, texts):
            if self.calls == 0:
                return super().embed(texts)
            self.calls += 1
            raise RuntimeError("FakeEmbedder configured to fail")

    embedder = ProbeThenFail(load_models_config().dimension)
    run = _run(seed, tmp_path, [Doc("seedtest-a.pdf", "01/2020/QH14")], embedder=embedder)
    assert run.code == 1
    assert embedder.calls == stages.EMBED_ATTEMPTS + 1  # probe + three failed attempts

    assert _document(conn, "seedtest-a.pdf") is None
    job = conn.execute(
        "SELECT state, failure_code, attempts FROM public.ingest_jobs "
        "WHERE doc_id NOT IN (SELECT doc_id FROM public.documents)"
    ).fetchone()
    conn.commit()
    assert job == ("failed", "embed_failed", 1)
    assert _point_count(run.index) == 0
    assert "embed_failed" in run.report.read_text(encoding="utf-8")


def test_an_approved_exception_is_ready_and_the_report_records_it(
    seed, tmp_path: Path, live, conn
) -> None:
    docs = [
        Doc("seedtest-a.pdf", "01/2020/QH14"),
        Doc(
            "guid_53-2022-seedtest.pdf",
            "02/2020/QH14",
            expected=3,
            actual=2,
            exception="source-PDF defect",
        ),
    ]
    run = _run(seed, tmp_path, docs)
    assert run.code == 0

    doc_id = _document(conn, "guid_53-2022-seedtest.pdf")[0]
    payload = _events(conn, doc_id, "article_count_check")
    assert len(payload) == 1
    assert payload[0]["result"] == "exception"
    assert payload[0]["exception_reason"] == "source-PDF defect"

    report = run.report.read_text(encoding="utf-8")
    assert f"- Actor: `{OPERATOR_EMAIL}`" in report
    assert "- Domains seeded: 14" in report
    assert "- Documents ready: 2" in report and "- Documents failed: 0" in report
    assert "Article counts (actual / expected): 4 / 5" in report
    assert "| `02/2020/QH14` | 2 | 3 | source-PDF defect |" in report
    assert "| `guid_53-2022-seedtest.pdf` | pass | false |" in report
    assert "- `corpus_versions` live: 2/2 cặp (layout, tokenizer), k1=1.2, b=0.75" in report
    assert "## Mốc dữ liệu" in report
    for prefix in seed.SCANNED_FILES:
        assert prefix in report
    assert report.index("## Documents") < report.index("## Scanned documents") < report.index(
        "## avgdl (live corpus_versions)"
    ) < report.index("## Mốc dữ liệu")

    rerun = _invoke(seed, tmp_path, run.corpus, tag="seed")
    assert rerun.code == 0
    rerun_report = rerun.report.read_text(encoding="utf-8")
    assert "| `guid_53-2022-seedtest.pdf` | pass | false |" in rerun_report
    assert "ready (skipped)" in rerun_report


def _outcome(seed, file: str, status: str = "done"):
    return seed.DocOutcome(
        row=seed.SeedRow(
            file=file,
            law_id="01/2020/QH14",
            title_vi="Luật thử nghiệm",
            doc_type="Luật",
            issued_date=date(2020, 1, 1),
            effective_date=date(2020, 7, 1),
            domain="dan_su",
            expiry_date=None,
            replaced_by=None,
            pdf_path=Path(file),
        ),
        status=status,
    )


def _render(seed, outcomes):
    return seed._render_report(
        manifest_path="manifest.csv",
        pdf_dir="pdfs",
        models=_config(),
        outcomes=outcomes,
        checks={outcome.row.file: {"actual": 2} for outcome in outcomes},
        expectations={"01/2020/QH14": ArticleCount(2, 2, None)},
        avgdl={(layout, tokenizer): 1.0 for layout, tokenizer in seed.SEED_LAYOUTS},
        generated_at=datetime(2026, 10, 26, tzinfo=timezone.utc),
    )


def test_the_scanned_section_reports_each_prefix_and_a_failure(seed) -> None:
    names = [f"{prefix}-seedtest.pdf" for prefix in seed.SCANNED_FILES]
    outcomes = [_outcome(seed, name) for name in names]

    report = _render(seed, outcomes)
    for name in names:
        assert f"| `{name}` | pass | false |" in report
    assert "all six documents pass" in report

    outcomes[3] = _outcome(seed, names[3], status="failed")
    failed_report = _render(seed, outcomes)
    assert "all six documents pass" not in failed_report
    assert f"| `{names[3]}` | failed | false |" in failed_report


def test_stage_pipeline_is_the_worker_pipeline_once_per_document(
    seed, tmp_path: Path, live, conn, monkeypatch
) -> None:
    for name in STAGES_IN_ORDER:
        assert getattr(worker, name) is getattr(stages, name), name

    order: list[str] = []
    originals = {name: getattr(worker, name) for name in STAGES_IN_ORDER}

    def spy(name: str):
        def wrapper(*args, **kwargs):
            order.append(name)
            return originals[name](*args, **kwargs)

        return wrapper

    for name in STAGES_IN_ORDER:
        monkeypatch.setattr(worker, name, spy(name))

    run = _run(seed, tmp_path, [Doc("seedtest-a.pdf", "01/2020/QH14")])
    assert run.code == 0
    assert order == list(STAGES_IN_ORDER)


# --------------------------------------------------------------------------- #
# EmbedCache persistence
# --------------------------------------------------------------------------- #
def test_embed_cache_round_trips_with_the_config_header(tmp_path: Path) -> None:
    cache = EmbedCache()
    cache.put("key", [0.25, -0.5])
    path = tmp_path / "nested" / "cache.json"
    cache.save(path, provider="openai", model="text-embedding-3-large", dimension=2)
    loaded = EmbedCache.load(
        path, provider="openai", model="text-embedding-3-large", dimension=2
    )
    assert len(loaded) == 1
    assert loaded.get("key") == (0.25, -0.5)


def test_embed_cache_discards_stale_configs_and_malformed_files(tmp_path: Path) -> None:
    cache = EmbedCache()
    cache.put("key", [1.0, 2.0])
    path = tmp_path / "cache.json"
    cache.save(path, provider="openai", model="text-embedding-3-large", dimension=2)

    assert len(EmbedCache.load(path, provider="openai", model="other", dimension=2)) == 0
    assert len(EmbedCache.load(path, provider="other", model="text-embedding-3-large", dimension=2)) == 0
    assert len(EmbedCache.load(path, provider="openai", model="text-embedding-3-large", dimension=3)) == 0

    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["vectors"] = {"key": [1.0]}
    path.write_text(json.dumps(payload), encoding="utf-8")
    assert len(EmbedCache.load(path, provider="openai", model="text-embedding-3-large", dimension=2)) == 0

    payload["vectors"] = {
        "nan": [float("nan"), 1.0],
        "inf": [1.0, float("inf")],
        "ok": [0.5, 0.25],
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    loaded = EmbedCache.load(
        path, provider="openai", model="text-embedding-3-large", dimension=2
    )
    assert len(loaded) == 1
    assert loaded.get("ok") == (0.5, 0.25)

    path.write_text("{not json", encoding="utf-8")
    assert len(EmbedCache.load(path, provider="openai", model="text-embedding-3-large", dimension=2)) == 0
    assert len(EmbedCache.load(tmp_path / "absent.json", provider="openai", model="m", dimension=2)) == 0


# --------------------------------------------------------------------------- #
# OpenAI embeddings adapter
# --------------------------------------------------------------------------- #
def _config(*, normalize: bool = True, dimension: int = 4) -> EmbeddingConfig:
    return EmbeddingConfig(
        provider="openai",
        model="text-embedding-3-large",
        dimension=dimension,
        normalize=normalize,
        batch_size=64,
    )


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_connect_requires_the_api_key_and_honors_the_base_url() -> None:
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        connect_embedder({}, _config())
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        connect_embedder({"OPENAI_API_KEY": "   "}, _config())

    default = connect_embedder({"OPENAI_API_KEY": "sk-test"}, _config())
    assert default._base_url == DEFAULT_BASE_URL

    proxy = connect_embedder(
        {"OPENAI_API_KEY": "sk-test", "OPENAI_BASE_URL": "https://proxy.invalid/v1/"},
        _config(),
    )
    assert proxy._base_url == "https://proxy.invalid/v1"


def test_embed_posts_the_configured_request_sorts_by_index_and_normalizes() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("Authorization")
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "data": [
                    {"index": 1, "embedding": [0.0, 0.0, 3.0, 4.0]},
                    {"index": 0, "embedding": [3.0, 4.0, 0.0, 0.0]},
                ]
            },
        )

    embedder = OpenAIEmbedder(_config(), "sk-test", client=_client(handler))
    vectors = embedder.embed(["first", "second"])
    assert seen["url"] == f"{DEFAULT_BASE_URL}/embeddings"
    assert seen["auth"] == "Bearer sk-test"
    assert seen["body"] == {
        "model": "text-embedding-3-large",
        "input": ["first", "second"],
        "dimensions": 4,
        "encoding_format": "float",
    }
    assert vectors == [[0.6, 0.8, 0.0, 0.0], [0.0, 0.0, 0.6, 0.8]]
    assert embedder.embed([]) == []


def test_embed_can_skip_normalization() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [3.0, 4.0, 0.0, 0.0]}]})

    embedder = OpenAIEmbedder(_config(normalize=False), "sk-test", client=_client(handler))
    assert embedder.embed(["text"]) == [[3.0, 4.0, 0.0, 0.0]]


@pytest.mark.parametrize(
    ("status", "body", "message"),
    [
        (429, {"error": {"message": "rate limited"}}, "429"),
        (500, {}, "500"),
        (400, {"error": {"message": "bad input"}}, "bad input"),
    ],
)
def test_api_error_statuses_are_embedder_unavailable(status, body, message) -> None:
    embedder = OpenAIEmbedder(
        _config(), "sk-test", client=_client(lambda request: httpx.Response(status, json=body))
    )
    with pytest.raises(EmbedderUnavailable, match=message):
        embedder.embed(["text"])


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ({"data": [{"index": 0, "embedding": [1.0, 2.0, 3.0]}]}, "expected 4"),
        ({"data": []}, "0 item"),
        ({"data": [{"embedding": [1.0, 2.0, 3.0, 4.0]}]}, "index"),
        ({"data": [{"index": 0, "embedding": ["x", 2.0, 3.0, 4.0]}]}, "non-numeric"),
    ],
)
def test_malformed_responses_are_embedder_unavailable(payload, message) -> None:
    embedder = OpenAIEmbedder(
        _config(), "sk-test", client=_client(lambda request: httpx.Response(200, json=payload))
    )
    with pytest.raises(EmbedderUnavailable, match=message):
        embedder.embed(["text"])


def test_duplicate_response_indices_are_embedder_unavailable() -> None:
    payload = {
        "data": [
            {"index": 0, "embedding": [1.0, 2.0, 3.0, 4.0]},
            {"index": 0, "embedding": [1.0, 2.0, 3.0, 4.0]},
        ]
    }
    embedder = OpenAIEmbedder(
        _config(), "sk-test", client=_client(lambda request: httpx.Response(200, json=payload))
    )
    with pytest.raises(EmbedderUnavailable, match="indices"):
        embedder.embed(["first", "second"])


def test_transport_failures_are_embedder_unavailable() -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    embedder = OpenAIEmbedder(_config(), "sk-test", client=_client(timeout))
    with pytest.raises(EmbedderUnavailable, match="timed out"):
        embedder.embed(["text"])

    def broken(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    embedder = OpenAIEmbedder(_config(), "sk-test", client=_client(broken))
    with pytest.raises(EmbedderUnavailable, match="request failed"):
        embedder.embed(["text"])
