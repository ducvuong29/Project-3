"""HTML (crawler) documents through the ingest worker: fetch, parse, expectation, outcome."""
from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

import psycopg
import pytest
from psycopg.types.json import Jsonb

from adapters.object_store.fake import FakeObjectStore
from rag.ingest.parse import NO_ARTICLES_FOUND, IngestFailure
from rag.ingest.stages import (
    CONTENT_HASH_MISMATCH,
    IngestDocument,
    load_document,
    run_fetch,
    run_parse,
)

from test_worker_smoke import (  # noqa: F401 - fixtures
    DATABASE_URL,
    conn,
    doc_event_rows,
    document_exists,
    document_row,
    index,
    job_row,
    public_schema,
    run_worker,
    world,
)

HTML = (Path(__file__).parent / "fixtures" / "luat_hngd_52_2014.html").read_bytes()
HTML_ARTICLES = 133


def html_document(world, conn, *, html: bytes = HTML, detail: dict | None = None):
    """A processing html document + queued job; returns (doc_id, job_id)."""
    doc_id = world.document(pdf=html)
    conn.execute(
        "UPDATE public.documents SET source_kind = 'html', "
        "source_url = 'https://phapluat.gov.vn/legal-documents/36870' WHERE doc_id = %s",
        (doc_id,),
    )
    job_id = world.job(doc_id)
    if detail is not None:
        conn.execute(
            "UPDATE public.ingest_jobs SET detail = %s WHERE job_id = %s", (Jsonb(detail), job_id)
        )
    return doc_id, job_id


def html_store(doc_id, html: bytes = HTML) -> FakeObjectStore:
    return FakeObjectStore(contents={f"documents/{doc_id}.html": html})


@pytest.fixture()
def candidates():
    made: list[uuid.UUID] = []

    def make(doc_id) -> uuid.UUID:
        cid = uuid.uuid4()
        with psycopg.connect(DATABASE_URL, autocommit=True) as c:
            c.execute(
                "INSERT INTO public.crawl_candidates (candidate_id, portal_id, law_id, title, "
                "status, doc_id) VALUES (%s, %s, 'X', 'T', 'approved', %s)",
                (cid, f"t-{cid}", doc_id),
            )
        made.append(cid)
        return cid

    yield make
    with psycopg.connect(DATABASE_URL, autocommit=True) as c:
        c.execute("DELETE FROM public.crawl_candidates WHERE candidate_id = ANY(%s)", (made,))


def candidate_status(cid) -> str:
    with psycopg.connect(DATABASE_URL) as c:
        return c.execute(
            "SELECT status FROM public.crawl_candidates WHERE candidate_id = %s", (cid,)
        ).fetchone()[0]


def candidate_failure_code(cid) -> str | None:
    with psycopg.connect(DATABASE_URL) as c:
        return c.execute(
            "SELECT failure_code FROM public.crawl_candidates WHERE candidate_id = %s", (cid,)
        ).fetchone()[0]


def test_load_document_carries_source_kind(conn, world) -> None:
    doc_id, _ = html_document(world, conn)
    assert load_document(conn, doc_id).source_kind == "html"
    pdf_id = world.document(pdf=b"%PDF-x")
    assert load_document(conn, pdf_id).source_kind == "pdf"


def _doc(kind: str, data: bytes) -> IngestDocument:
    from datetime import date

    return IngestDocument(
        doc_id=uuid.uuid4(), title="t", law_id="L", domain="dan_su",
        effective_date=date(2015, 1, 1), expiry_date=None,
        content_hash=hashlib.sha256(data).hexdigest(), source_kind=kind,
    )


def test_fetch_reads_the_html_key_and_verifies_the_hash() -> None:
    doc = _doc("html", HTML)
    assert run_fetch(html_store(doc.doc_id), doc) == HTML
    bad = _doc("html", b"other")
    with pytest.raises(IngestFailure) as info:
        run_fetch(html_store(bad.doc_id), bad)
    assert info.value.failure_code == CONTENT_HASH_MISMATCH
    assert info.value.detail["path"] == f"documents/{bad.doc_id}.html"


def test_run_parse_html_decodes_utf8_and_returns_the_article_index(conn, world) -> None:
    doc_id, _ = html_document(world, conn)
    result = run_parse(conn, doc_id, HTML, source_kind="html")
    assert len(result.index.articles) == HTML_ARTICLES


def test_run_parse_html_without_articles_fails(conn, world) -> None:
    doc_id, _ = html_document(world, conn)
    with pytest.raises(IngestFailure) as info:
        run_parse(conn, doc_id, b"<p>khong co dieu nao</p>", source_kind="html")
    assert info.value.failure_code == NO_ARTICLES_FOUND


def test_html_job_reaches_ready_with_crawler_expectation(index, conn, world, candidates) -> None:
    detail = {"source": "crawler", "expected_articles": HTML_ARTICLES}
    doc_id, job_id = html_document(world, conn, detail=detail)
    cid = candidates(doc_id)

    assert run_worker(doc_id, index=index, store=html_store(doc_id), expectations={}) == 0

    assert job_row(job_id)["state"] == "done"
    assert document_row(doc_id)["status"] == "ready"
    with psycopg.connect(DATABASE_URL) as c:
        pages = c.execute(
            "SELECT DISTINCT start_page, end_page FROM public.chunks WHERE doc_id = %s", (doc_id,)
        ).fetchall()
    assert pages == [(1, 1)]
    payload = doc_event_rows(doc_id, "article_count_check")[0]["payload"]
    assert (payload["expected"], payload["actual"], payload["result"]) == (
        HTML_ARTICLES, HTML_ARTICLES, "pass",
    )
    # The crawler counted with the same parser: a self-check, recorded as such (review M1).
    assert payload["expected_source"] == "parsed" and payload["article_check"] == "self_parsed"
    assert candidate_status(cid) == "ingested"


def test_html_job_without_expected_articles_falls_back_to_the_parsed_count(
    index, conn, world, candidates
) -> None:
    doc_id, job_id = html_document(world, conn)
    cid = candidates(doc_id)

    assert run_worker(doc_id, index=index, store=html_store(doc_id), expectations={}) == 0

    assert job_row(job_id)["state"] == "done"
    payload = doc_event_rows(doc_id, "article_count_check")[0]["payload"]
    assert payload["expected_source"] == "parsed" and payload["article_check"] == "self_parsed"
    assert payload["expected"] == payload["actual"] == HTML_ARTICLES
    assert candidate_status(cid) == "ingested"


def test_html_count_mismatch_fails_the_job_cleans_the_html_and_marks_the_candidate(
    index, conn, world, candidates
) -> None:
    detail = {"source": "crawler", "expected_articles": HTML_ARTICLES - 3}
    doc_id, job_id = html_document(world, conn, detail=detail)
    cid = candidates(doc_id)
    store = html_store(doc_id)

    assert run_worker(doc_id, index=index, store=store, expectations={}) == 0

    assert job_row(job_id)["failure_code"] == "article_count_mismatch"
    assert not document_exists(doc_id)
    assert store.removed == [f"documents/{doc_id}.html"]
    assert candidate_status(cid) == "failed"
    assert candidate_failure_code(cid) == "article_count_mismatch"


def test_upload_sourced_pdf_jobs_are_unaffected_by_candidate_updates(index, conn, world) -> None:
    from test_worker_smoke import make_pdf_bytes

    pdf = make_pdf_bytes("html-neg")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)
    assert run_worker(doc_id, pdf, index=index) == 0
    assert job_row(job_id)["state"] == "done"
