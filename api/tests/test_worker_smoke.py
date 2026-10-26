"""Story 2.3a worker entrypoint smoke, plus the helpers the ingest suites share.

Runs ``worker.main`` against a real Postgres (``DATABASE_URL``; skipped outside CI when
unset) and against the real Qdrant when ``QDRANT_URL`` is set (CI), else Qdrant's
in-process mode. The worker commits, so every test cleans up its own documents, jobs,
events and the ``test`` ``corpus_versions`` rows in teardown; the ``index`` fixture drops
every ``test__*`` collection around each test.
"""

from __future__ import annotations

import hashlib
import os
import tempfile
import time
import uuid
from collections.abc import Iterator, Mapping, Sequence
from datetime import date, datetime
from pathlib import Path

import httpx
import psycopg
import pymupdf
import pytest
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from adapters.embed.fake import FakeEmbedder
from adapters.object_store.fake import FakeObjectStore
from adapters.search_index.fake import FakeSearchIndex
from adapters.search_index.qdrant import QdrantIndex, connect
from config.ingest import IngestConfig
from config.models import load_models_config
from fixtures.make_synthetic_pdfs import find_font
from rag.ingest import worker
from rag.ingest.chunk import load_chunk_config
from rag.ingest.expectations import ArticleCount
from rag.ingest.parse import parse_pdf
from rag.ingest.stages import DEFAULT_LAYOUTS, EmbedCache, load_document
from rag.ingest.worker import WorkerDeps
from rag.ports import (
    LAYOUTS,
    PRODUCTION_COLLECTION,
    CollectionSpec,
    IndexPoint,
    PointPayload,
)

# Reused fixtures: DATABASE_URL guard, Supabase stub roles, migrations runner.
from test_migrations import (  # noqa: F401
    DATABASE_URL,
    MIGRATIONS_DIR,
    _STUB_SQL,
    _run_migrate,
)

COLLECTION = "test__article_bc__word"
APP_ENV = "test"
TITLE = "Luật thử nghiệm ingest"
QDRANT_URL = os.environ.get("QDRANT_URL")
JOB_COLUMNS = (
    "state", "stage", "progress", "failure_code", "detail",
    "attempts", "heartbeat_at", "lease_expires_at", "updated_at", "created_at",
    "test_questions", "replaces_doc_id", "succeeds_law_id", "succeeds_expiry_date",
)


def _ci_is_true() -> bool:
    return os.environ.get("CI", "").strip().lower() not in ("", "0", "false")


# --------------------------------------------------------------------------- #
# Migrations (the api-tests CI job starts from an empty database)
# --------------------------------------------------------------------------- #
_LEDGER_SCHEMA = f"worker_test_{uuid.uuid4().hex[:10]}"
_MIGRATED = False


@pytest.fixture(scope="session", autouse=True)
def public_schema() -> Iterator[None]:
    """Apply the migrations once so ``public.ingest_jobs``/``doc_events`` exist.

    The migration ledger lives in a throwaway schema; the corpus and ingest tables are
    ``public.``-qualified and shared with the other DB suites (which roll back). The
    schema this fixture created is dropped when the session ends.
    """
    global _MIGRATED
    created = False
    if not _MIGRATED:
        if not DATABASE_URL:
            if _ci_is_true():
                pytest.fail("DATABASE_URL is not set in CI; the ingest worker tests must not skip")
            pytest.skip("DATABASE_URL is not set; skipping the ingest worker tests")
        with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
            conn.execute(_STUB_SQL)
            conn.execute(f'CREATE SCHEMA IF NOT EXISTS "{_LEDGER_SCHEMA}"')
        result = _run_migrate(MIGRATIONS_DIR, _LEDGER_SCHEMA)
        assert result.returncode == 0, result.stderr
        _MIGRATED = True
        created = True
    yield
    if created:
        with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
            conn.execute(f'DROP SCHEMA IF EXISTS "{_LEDGER_SCHEMA}" CASCADE')


@pytest.fixture()
def conn(public_schema: None) -> Iterator[psycopg.Connection]:
    """Autocommit connection for test fixtures; the worker opens its own connections."""
    with psycopg.connect(DATABASE_URL, autocommit=True) as c:
        yield c


# --------------------------------------------------------------------------- #
# Index fixture (real Qdrant when available, else in-process mode)
# --------------------------------------------------------------------------- #
def collection_names() -> list[str]:
    return [f"test__{layout}__{tokenizer}" for layout in LAYOUTS for tokenizer in ("word", "syllable")]


def _drop_test_collections(idx: QdrantIndex) -> None:
    for name in collection_names():
        if idx._client.collection_exists(name):
            idx._client.delete_collection(name)


@pytest.fixture()
def index(public_schema: None) -> Iterator[QdrantIndex]:
    if QDRANT_URL:
        deadline = time.monotonic() + 60
        while True:
            try:
                if httpx.get(f"{QDRANT_URL.rstrip('/')}/readyz", timeout=2).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            if time.monotonic() > deadline:
                pytest.fail(f"Qdrant at {QDRANT_URL} not ready after 60 s")
            time.sleep(1)
        idx = QdrantIndex(connect(QDRANT_URL, os.environ.get("QDRANT_API_KEY")))
    elif _ci_is_true():
        pytest.fail("QDRANT_URL is not set in CI; the ingest tests must not use local mode")
    else:
        idx = FakeSearchIndex()
    _drop_test_collections(idx)
    yield idx
    _drop_test_collections(idx)


def point_count(index: QdrantIndex, collection: str = COLLECTION) -> int:
    if not index._client.collection_exists(collection):
        return 0
    return index.count(collection)


# --------------------------------------------------------------------------- #
# PDF builders
# --------------------------------------------------------------------------- #
def _write_lines(lines: Sequence[str], *, image_pages: int = 0) -> bytes:
    font = find_font()
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_font(fontname="vn", fontfile=font)
    y = 80.0
    for line in lines:
        page.insert_text((60, y), line, fontname="vn", fontsize=11)
        y += 16
    for _ in range(image_pages):
        pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 200, 200), False)
        pix.set_rect(pix.irect, (200, 200, 200))
        doc.new_page(width=595, height=842).insert_image(
            pymupdf.Rect(50, 50, 545, 792), pixmap=pix
        )
    data = doc.tobytes()
    doc.close()
    return data


def write_pdf_lines(lines: Sequence[str], *, image_pages: int = 0) -> bytes:
    """A one-page PDF with exactly these lines (plus optional image-only pages)."""
    return _write_lines(lines, image_pages=image_pages)


def make_pdf_bytes(marker: str, *, articles: int = 2, body_lines: int = 10) -> bytes:
    """A one-page law with ``articles`` Articles, each over the tiny-article threshold."""
    lines = ["QUỐC HỘI", "Luật số: 99/2024/QH15", f"LUẬT THỬ NGHIỆM {marker.upper()}"]
    for number in range(1, articles + 1):
        lines.append(f"Điều {number}. Phạm vi điều chỉnh số {number}")
        lines += [
            f"{i}. {marker} nội dung quy định chi tiết số {i} của điều {number}."
            for i in range(1, body_lines + 1)
        ]
    return _write_lines(lines)


def make_merge_pdf_bytes(marker: str) -> bytes:
    """Two adjacent tiny Articles, one big Article, two more tiny Articles.

    Expected ``article_bc`` chunks: ``[1, 2]`` (tiny_article), ``[3]``, ``[4, 5]``
    (tiny_article) -- two ``merge_record``s and three chunks.
    """
    filler = [
        f"Căn cứ Hiến pháp nước Cộng hòa xã hội chủ nghĩa Việt Nam {marker} {i}."
        for i in range(1, 4)
    ]
    lines = ["QUỐC HỘI", "Luật số: 99/2024/QH15", "LUẬT THỬ NGHIỆM MERGE", *filler]
    lines += ["Điều 1. Phạm vi điều chỉnh", "1. Quy định ngắn."]
    lines += ["Điều 2. Đối tượng áp dụng", "1. Quy định ngắn."]
    lines += ["Điều 3. Nội dung chi tiết"]
    lines += [f"{i}. {marker} nội dung quy định chi tiết số {i} của điều này." for i in range(1, 21)]
    lines += ["Điều 4. Tổ chức thực hiện", "1. Quy định ngắn."]
    lines += ["Điều 5. Hiệu lực thi hành", "1. Quy định ngắn."]
    return _write_lines(lines)


def make_mixed_pdf_bytes(*, text_pages: int = 18, image_pages: int = 2) -> bytes:
    """``text_pages`` text pages (>= 200 non-whitespace chars) then image-only pages.

    Each page's Article heading sits below the two edge lines so the repeated-header
    cleaner (which strips repeated shapes in the first/last two lines) keeps it.
    """
    font = find_font()
    doc = pymupdf.open()
    for number in range(1, text_pages + 1):
        page = doc.new_page(width=595, height=842)
        page.insert_font(fontname="vn", fontfile=font)
        y = 80.0
        lines = [
            f"Trang {number}",
            f"Mục {number}",
            f"Điều {number}. Quy định số {number}",
        ]
        lines += [
            f"{i}. Nội dung quy định chi tiết số {i} của trang {number} và điều {number}."
            for i in range(1, 9)
        ]
        for line in lines:
            page.insert_text((60, y), line, fontname="vn", fontsize=11)
            y += 16
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 200, 200), False)
    pix.set_rect(pix.irect, (200, 200, 200))
    for _ in range(image_pages):
        doc.new_page(width=595, height=842).insert_image(
            pymupdf.Rect(50, 50, 545, 792), pixmap=pix
        )
    data = doc.tobytes()
    doc.close()
    return data


# --------------------------------------------------------------------------- #
# Row helpers
# --------------------------------------------------------------------------- #
def insert_document(
    conn: psycopg.Connection,
    *,
    doc_id: uuid.UUID | None = None,
    pdf: bytes = b"",
    content_hash: str | None = None,
    title: str = TITLE,
    law_id: str | None = None,
    domain: str = "dan_su",
    effective_date: date = date(2015, 7, 1),
    expiry_date: date | None = None,
    status: str = "processing",
    uploaded_by: str | None = None,
) -> uuid.UUID:
    doc_id = doc_id or uuid.uuid4()
    if content_hash is None:
        # A random hash keeps the live-content unique index happy when two fixture
        # documents share the same (or no) PDF; fetch tests pass the real SHA-256.
        content_hash = hashlib.sha256(pdf).hexdigest() if pdf else uuid.uuid4().hex
    conn.execute(
        "INSERT INTO public.documents (doc_id, law_id, title_vi, domain, doc_type, issued_date, "
        "effective_date, expiry_date, content_hash, status, uploaded_by) "
        "VALUES (%s, %s, %s, %s, 'luat', %s, %s, %s, %s, %s, %s)",
        (
            doc_id,
            law_id or f"ING-{doc_id}",
            title,
            domain,
            date(2014, 11, 24),
            effective_date,
            expiry_date,
            content_hash,
            status,
            uploaded_by,
        ),
    )
    return doc_id


def insert_job(
    conn: psycopg.Connection,
    doc_id: uuid.UUID,
    *,
    job_id: uuid.UUID | None = None,
    created_at: datetime | None = None,
    state: str = "queued",
    attempts: int = 0,
    lease_expires_at: datetime | None = None,
    test_questions: Sequence[Mapping[str, object]] | None = None,
    replaces_doc_id: uuid.UUID | None = None,
    succeeds_law_id: str | None = None,
    succeeds_expiry_date: date | None = None,
) -> uuid.UUID:
    job_id = job_id or uuid.uuid4()
    conn.execute(
        "INSERT INTO public.ingest_jobs (job_id, doc_id, state, attempts, lease_expires_at, "
        "created_at, updated_at, test_questions, replaces_doc_id, succeeds_law_id, "
        "succeeds_expiry_date) "
        "VALUES (%s, %s, %s, %s, %s, COALESCE(%s, now()), now(), %s, %s, %s, %s)",
        (
            job_id,
            doc_id,
            state,
            attempts,
            lease_expires_at,
            created_at,
            Jsonb(list(test_questions) if test_questions is not None else []),
            replaces_doc_id,
            succeeds_law_id,
            succeeds_expiry_date,
        ),
    )
    return job_id


def cleanup(doc_ids: Sequence[uuid.UUID] = (), job_ids: Sequence[uuid.UUID] = ()) -> None:
    """Delete the test's documents (cascading chunks/terms), jobs, events and corpus rows."""
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        if doc_ids:
            conn.execute(
                "DELETE FROM public.doc_search_checks WHERE doc_id = ANY(%s)", (list(doc_ids),)
            )
            conn.execute("DELETE FROM public.doc_events WHERE doc_id = ANY(%s)", (list(doc_ids),))
            conn.execute("DELETE FROM public.ingest_jobs WHERE doc_id = ANY(%s)", (list(doc_ids),))
            conn.execute("DELETE FROM public.documents WHERE doc_id = ANY(%s)", (list(doc_ids),))
        if job_ids:
            conn.execute("DELETE FROM public.ingest_jobs WHERE job_id = ANY(%s)", (list(job_ids),))
        conn.execute("DELETE FROM public.corpus_versions WHERE name = 'test'")


class World:
    """Fixture rows created by one test, removed by the ``world`` fixture's teardown."""

    def __init__(self, conn: psycopg.Connection) -> None:
        self.conn = conn
        self.docs: list[uuid.UUID] = []
        self.jobs: list[uuid.UUID] = []

    def document(self, **kwargs) -> uuid.UUID:
        doc_id = insert_document(self.conn, **kwargs)
        self.docs.append(doc_id)
        return doc_id

    def job(self, doc_id: uuid.UUID, **kwargs) -> uuid.UUID:
        job_id = insert_job(self.conn, doc_id, **kwargs)
        self.jobs.append(job_id)
        return job_id


@pytest.fixture()
def world(conn: psycopg.Connection) -> Iterator[World]:
    state = World(conn)
    yield state
    cleanup(state.docs, state.jobs)


def job_row(job_id: uuid.UUID) -> dict:
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        row = conn.execute(
            f"SELECT {', '.join(JOB_COLUMNS)} FROM public.ingest_jobs WHERE job_id = %s",
            (job_id,),
        ).fetchone()
    assert row is not None, f"ingest_jobs row {job_id} is missing"
    return row


def job_rows(doc_id: uuid.UUID) -> list[dict]:
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        return conn.execute(
            f"SELECT {', '.join(JOB_COLUMNS)} FROM public.ingest_jobs WHERE doc_id = %s "
            "ORDER BY created_at",
            (doc_id,),
        ).fetchall()


def chunks(doc_id: uuid.UUID) -> list[dict]:
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        return conn.execute(
            "SELECT chunk_id, layout, ordinal, breadcrumb, text, merge_record "
            "FROM public.chunks WHERE doc_id = %s ORDER BY layout, ordinal",
            (doc_id,),
        ).fetchall()


def chunk_terms(doc_id: uuid.UUID) -> list[dict]:
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        return conn.execute(
            "SELECT t.chunk_id, t.tokenizer, t.dl, t.counts FROM public.chunk_terms t "
            "JOIN public.chunks c ON c.chunk_id = t.chunk_id WHERE c.doc_id = %s "
            "ORDER BY c.layout, c.ordinal, t.tokenizer",
            (doc_id,),
        ).fetchall()


def corpus_row(name: str, layout: str, tokenizer: str) -> dict | None:
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        return conn.execute(
            "SELECT k1, b, avgdl FROM public.corpus_versions "
            "WHERE name = %s AND layout = %s AND tokenizer = %s",
            (name, layout, tokenizer),
        ).fetchone()


def document_row(doc_id: uuid.UUID) -> dict:
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        row = conn.execute(
            "SELECT status, pages_unindexed, pages_unindexed_pages, law_id, uploaded_by, "
            "uploaded_at, replaced_by, expiry_date, deleted_at FROM public.documents "
            "WHERE doc_id = %s",
            (doc_id,),
        ).fetchone()
    assert row is not None
    return row


def search_checks(doc_id: uuid.UUID) -> list[dict]:
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        return conn.execute(
            "SELECT check_id, doc_id, question, expected_article, hit_before, hit_after, "
            "rank_before, rank_after, status, summary_hits, summary_total, checked_at "
            "FROM public.doc_search_checks WHERE doc_id = %s ORDER BY check_id",
            (doc_id,),
        ).fetchall()


def doc_event_rows(doc_id: uuid.UUID, event_type: str | None = None) -> list[dict]:
    sql = (
        "SELECT event_id, event_type, actor, payload, created_at FROM public.doc_events "
        "WHERE doc_id = %s"
    )
    params: list[object] = [doc_id]
    if event_type is not None:
        sql += " AND event_type = %s"
        params.append(event_type)
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        return conn.execute(sql + " ORDER BY event_id", params).fetchall()


def document_exists(doc_id: uuid.UUID) -> bool:
    with psycopg.connect(DATABASE_URL) as conn:
        row = conn.execute(
            "SELECT 1 FROM public.documents WHERE doc_id = %s", (doc_id,)
        ).fetchone()
    return row is not None


def _derived_expectations(
    doc_id: uuid.UUID, pdf: bytes
) -> dict[str, ArticleCount]:
    """Auto-expect this fixture document's declared article count for worker tests.

    Production always loads the shipped CSV. The tests instead expect the fixture document
    to match its own parsed index, so any fixture PDF can reach ``ready``; a test that needs
    the shipped CSV (or ``expectation_missing``) passes ``expectations=`` explicitly.
    """
    if not pdf:
        return {}
    with psycopg.connect(DATABASE_URL) as conn:
        row = conn.execute(
            "SELECT law_id FROM public.documents WHERE doc_id = %s", (doc_id,)
        ).fetchone()
    if row is None:
        return {}
    try:
        with tempfile.TemporaryDirectory(prefix="expect-", ignore_cleanup_errors=True) as tmp:
            path = Path(tmp) / f"{doc_id}.pdf"
            path.write_bytes(pdf)
            count = len(parse_pdf(path).index.articles)
    except Exception:
        # A PDF that cannot be parsed fails before verify; no expectation is needed.
        return {}
    return {row[0]: ArticleCount(count, count, None)}


# --------------------------------------------------------------------------- #
# Worker invocation
# --------------------------------------------------------------------------- #
def make_deps(
    doc_id: uuid.UUID,
    pdf: bytes = b"",
    *,
    index: QdrantIndex,
    embedder: FakeEmbedder | None = None,
    store: FakeObjectStore | None = None,
    cache: EmbedCache | None = None,
    layouts: Sequence[tuple[str, str]] = DEFAULT_LAYOUTS,
    index_target: str | None = COLLECTION,
    ingest_config: IngestConfig | None = None,
    expectations: Mapping[str, ArticleCount] | None = None,
) -> WorkerDeps:
    return WorkerDeps(
        embedder=embedder if embedder is not None else FakeEmbedder(load_models_config().dimension),
        index=index,
        store=(
            store
            if store is not None
            else FakeObjectStore(contents={f"documents/{doc_id}.pdf": pdf})
        ),
        embed_cache=cache if cache is not None else EmbedCache(),
        layouts=tuple(layouts),
        index_target=index_target,
        chunk_config=load_chunk_config(),
        ingest_config=ingest_config or IngestConfig(heartbeat_seconds=30, lease_seconds=300),
        models_config=load_models_config(),
        expectations=(
            _derived_expectations(doc_id, pdf)
            if expectations is None
            else expectations
        ),
    )


def run_worker(
    doc_id: uuid.UUID,
    pdf: bytes = b"",
    *,
    index: QdrantIndex,
    environ: dict[str, str] | None = None,
    **deps_kwargs,
) -> int:
    deps = make_deps(doc_id, pdf, index=index, **deps_kwargs)
    env = {"APP_ENV": APP_ENV, "DATABASE_URL": DATABASE_URL} if environ is None else environ
    return worker.main([], environ=env, deps=deps)


def fixture_article_index(pdf: bytes, doc_id: uuid.UUID):
    """Parse a fixture PDF exactly as the parse stage would (for stage-level verify tests)."""
    with tempfile.TemporaryDirectory(prefix="index-", ignore_cleanup_errors=True) as tmp:
        path = Path(tmp) / f"{doc_id}.pdf"
        path.write_bytes(pdf)
        return parse_pdf(path).index


def prepare_indexed(
    index: QdrantIndex,
    world: World,
    pdf: bytes,
    monkeypatch: pytest.MonkeyPatch,
    **document_kwargs,
):
    """Run the eight 2.3a stages and stop before verify/ready for stage-level tests."""
    doc_id = world.document(pdf=pdf, **document_kwargs)
    world.job(doc_id)
    monkeypatch.setattr(worker, "run_verify", lambda *args, **kwargs: None)
    monkeypatch.setattr(worker, "run_ready", lambda *args, **kwargs: None)
    assert run_worker(doc_id, pdf, index=index) == 0
    with psycopg.connect(DATABASE_URL) as conn:
        document = load_document(conn, doc_id)
    return document, fixture_article_index(pdf, doc_id)


def seed_point(
    index: QdrantIndex,
    *,
    doc_id: uuid.UUID,
    law_id: str,
    article_ids: Sequence[str] = ("1",),
    lifecycle: str = "ready",
    dense: Sequence[float] | None = None,
    domain: str = "dan_su",
    effective_date: date = date(2015, 7, 1),
) -> uuid.UUID:
    """Insert one point directly (pre-seeded ready hits for the verify checks)."""
    dimension = load_models_config().dimension
    if not index._client.collection_exists(COLLECTION):
        index.ensure_collection(CollectionSpec(name=COLLECTION, dimension=dimension))
    chunk_id = uuid.uuid4()
    vector = tuple(
        dense
        if dense is not None
        else [1.0] + [0.0] * (dimension - 1)
    )
    payload = PointPayload(
        doc_id=doc_id,
        law_id=law_id,
        article_ids=tuple(article_ids),
        domain=domain,
        lifecycle=lifecycle,
        effective_date=effective_date,
        expiry_date=None,
    )
    index.upsert(COLLECTION, [IndexPoint(chunk_id, vector, None, payload)])
    return chunk_id


# --------------------------------------------------------------------------- #
# Smoke tests (AC 3 and the default-target rule)
# --------------------------------------------------------------------------- #
def test_entrypoint_runs_every_stage_and_marks_the_job_done(index, world) -> None:
    pdf = make_pdf_bytes("smoke")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)

    assert run_worker(doc_id, pdf, index=index) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["progress"]) == ("done", "ready", 100)
    assert row["failure_code"] is None and row["detail"] is None
    assert row["attempts"] == 1
    assert row["updated_at"] >= row["created_at"]

    rows = chunks(doc_id)
    assert [r["layout"] for r in rows] == ["article_bc", "article_bc"]
    assert [r["ordinal"] for r in rows] == [0, 1]
    assert [r["chunk_id"] for r in rows] == [
        uuid.uuid5(doc_id, "article_bc:0"),
        uuid.uuid5(doc_id, "article_bc:1"),
    ]

    terms = chunk_terms(doc_id)
    assert [t["tokenizer"] for t in terms] == ["word", "word"]
    assert all(t["dl"] > 0 and sum(t["counts"].values()) == t["dl"] for t in terms)

    payloads = index.scan_payloads(COLLECTION, doc_id=doc_id)
    assert set(payloads) == {r["chunk_id"] for r in rows}
    for payload in payloads.values():
        assert set(payload) == {
            "doc_id", "law_id", "article_ids", "domain",
            "lifecycle", "effective_date", "expiry_date",
        }
        assert payload["lifecycle"] == "ready"
        assert payload["doc_id"] == str(doc_id)

    doc = document_row(doc_id)
    assert (doc["pages_unindexed"], doc["pages_unindexed_pages"]) == (0, [])
    assert doc["status"] == "ready"

    corpus = corpus_row("test", "article_bc", "word")
    assert corpus is not None
    assert (corpus["k1"], corpus["b"]) == (1.2, 0.75)
    assert corpus["avgdl"] > 0
    assert corpus["avgdl"] == pytest.approx(sum(t["dl"] for t in terms) / len(terms))


def test_a_second_run_on_an_empty_queue_exits_zero(index, world) -> None:
    doc_id = world.document(pdf=b"")  # no job row -> nothing to claim
    assert run_worker(doc_id, b"", index=index) == 0
    assert chunks(doc_id) == []
    assert point_count(index) == 0


def test_the_default_target_is_the_environments_production_collection(index, world) -> None:
    from rag.ingest.worker import _production_collection

    assert _production_collection("prod") == PRODUCTION_COLLECTION
    assert _production_collection("dev") == "dev__article_bc__word"
    assert _production_collection("test") == "test__article_bc__word"

    pdf = make_pdf_bytes("default-target")
    doc_id = world.document(pdf=pdf)
    world.job(doc_id)
    assert run_worker(doc_id, pdf, index=index, index_target=None) == 0

    assert point_count(index, COLLECTION) == 2
    assert corpus_row("test", "article_bc", "word") is not None


def test_a_done_job_is_not_reclaimed(index, world) -> None:
    pdf = make_pdf_bytes("no-reclaim")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)
    assert run_worker(doc_id, pdf, index=index) == 0
    assert run_worker(doc_id, pdf, index=index) == 0
    assert job_row(job_id)["attempts"] == 1
    assert point_count(index) == 2
