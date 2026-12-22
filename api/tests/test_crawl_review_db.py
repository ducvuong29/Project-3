"""Real-schema run of the review-queue SQL (list/facets/approve/reject). Skips without DATABASE_URL."""

from __future__ import annotations

import hashlib
import uuid
from datetime import date, datetime, timezone

from adapters.object_store.fake import FakeObjectStore
from adapters.storage_quota.fake import FakeStorageQuota
from rag import crawl_review, upload
from test_upload_db import _public_schema, conn  # noqa: F401  (fixtures)

NOW = datetime(2026, 12, 23, 9, 0, tzinfo=timezone.utc)
HTML = "<p>Điều 1. Phạm vi</p>".encode()


def _candidate(conn, tag: str, **over) -> uuid.UUID:
    sha = hashlib.sha256(HTML + tag.encode()).hexdigest()
    row = dict(
        portal_id=f"t-{tag}", law_id=f"db-crawl/{tag}", title=f"Luật thử nghiệm {tag}",
        doc_type_name="Luật", agency_name="Quốc hội", issue_date=date(2020, 1, 1),
        effective_date=date(2021, 1, 1), suggested_domain="dan_su", n_articles=1,
        content_storage_path=f"crawl/t-{tag}/{sha}.html", content_sha256=sha,
    )
    row.update(over)
    cols = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    return conn.execute(
        f"INSERT INTO public.crawl_candidates ({cols}) VALUES ({marks}) RETURNING candidate_id",
        tuple(row.values()),
    ).fetchone()[0]


def test_list_facets_reject_and_approve_against_the_real_schema(conn):
    tag = uuid.uuid4().hex[:8]
    sha = hashlib.sha256(HTML).hexdigest()
    ok = _candidate(conn, tag, content_sha256=sha, content_storage_path=f"crawl/{tag}.html")
    other = _candidate(conn, tag + "b", agency_name=f"UB-{tag}")
    doc_id = None
    try:
        listed = crawl_review.list_candidates(
            conn, crawl_review.ListQuery(q=f"db-crawl/{tag}", status="pending")
        )
        assert listed.total == 2 and {i.candidate_id for i in listed.items} == {ok, other}
        assert crawl_review.list_candidates(
            conn, crawl_review.ListQuery(q="100%_nope", agency=f"UB-{tag}")
        ).total == 0
        facets = crawl_review.get_facets(conn)
        assert ("pending" in {f.value for f in facets.status})

        [rej] = crawl_review.reject_candidates(
            conn, [other], reason=" trùng nội dung ", actor="t@example.com", now=NOW
        )
        assert rej.ok
        assert conn.execute(
            "SELECT reject_reason FROM public.crawl_candidates WHERE candidate_id = %s", (other,)
        ).fetchone() == ("trùng nội dung",)
        again = crawl_review.reject_candidates(
            conn, [other], reason=None, actor="t@example.com", now=NOW
        )
        assert again[0].error_code == "not_pending"

        store = FakeObjectStore(contents={f"crawl/{tag}.html": HTML})
        deps = upload.UploadDeps(
            conn=conn, store=store, quota=FakeStorageQuota(), clock=lambda: NOW
        )
        [res] = crawl_review.approve_candidates(deps, [ok], None, actor="t@example.com")
        assert res.ok, res
        doc_id = res.doc_id
        row = conn.execute(
            "SELECT source_kind, source_url, status, doc_type FROM public.documents WHERE doc_id = %s",
            (doc_id,),
        ).fetchone()
        assert row[0] == "html" and row[2] == "processing" and row[3] == "luat"
        detail = conn.execute(
            "SELECT detail FROM public.ingest_jobs WHERE job_id = %s", (res.job_id,)
        ).fetchone()[0]
        assert detail["source"] == "crawler" and detail["expected_articles"] == 1
        assert conn.execute(
            "SELECT status, doc_id FROM public.crawl_candidates WHERE candidate_id = %s", (ok,)
        ).fetchone() == ("approved", doc_id)
    finally:
        conn.execute("DELETE FROM public.crawl_candidates WHERE law_id LIKE %s", (f"db-crawl/{tag}%",))
        if doc_id is not None:
            conn.execute("DELETE FROM public.doc_events WHERE doc_id = %s", (doc_id,))
            conn.execute("DELETE FROM public.ingest_jobs WHERE doc_id = %s", (doc_id,))
            conn.execute("DELETE FROM public.documents WHERE doc_id = %s", (doc_id,))


def _ready_document(conn, law_id: str) -> uuid.UUID:
    doc_id = uuid.uuid4()
    conn.execute(
        "INSERT INTO public.documents (doc_id, law_id, source_file, title_vi, domain, doc_type, "
        "issued_date, effective_date, content_hash, status, uploaded_by, uploaded_at, file_name, "
        "file_size) VALUES (%s, %s, 'x.pdf', 'Cũ', 'dan_su', 'luat', '2010-01-01', '2010-01-01', "
        "%s, 'ready', 'seed', now(), 'x.pdf', 1)",
        (doc_id, law_id, uuid.uuid4().hex),
    )
    conn.commit()
    return doc_id


def test_replace_flag_failed_retry_and_live_already_in_corpus_on_the_real_schema(conn):
    tag = uuid.uuid4().hex[:8]
    sha = hashlib.sha256(HTML).hexdigest()
    cid = _candidate(
        conn, tag, content_sha256=sha, content_storage_path=f"crawl/{tag}.html",
        status="failed", failure_code="article_count_mismatch",
    )
    conn.commit()
    old = _ready_document(conn, f"db-crawl/{tag}")
    new_doc = None
    try:
        # the stored flag says False; the live value follows the ready document
        listed = crawl_review.list_candidates(conn, crawl_review.ListQuery(q=tag, status="failed"))
        assert listed.items[0].already_in_corpus is True
        assert listed.items[0].failure_code == "article_count_mismatch"
        assert crawl_review.list_candidates(
            conn, crawl_review.ListQuery(q=tag, status="failed", already_in_corpus=False)
        ).total == 0

        store = FakeObjectStore(contents={f"crawl/{tag}.html": HTML})
        deps = upload.UploadDeps(conn=conn, store=store, quota=FakeStorageQuota(), clock=lambda: NOW)
        [refused] = crawl_review.approve_candidates(deps, [cid], None, actor="t@example.com")
        assert refused.error_code == "requires_replace" and store.copies == []

        [res] = crawl_review.approve_candidates(deps, [cid], None, actor="t@example.com", replace=True)
        assert res.ok, res
        new_doc = res.doc_id
        assert conn.execute(
            "SELECT replaces_doc_id FROM public.ingest_jobs WHERE job_id = %s", (res.job_id,)
        ).fetchone() == (old,)
        assert conn.execute(
            "SELECT status, failure_code FROM public.crawl_candidates WHERE candidate_id = %s", (cid,)
        ).fetchone() == ("approved", None)

        # the new document is still processing: a second candidate for the same law is blocked
        other = _candidate(conn, tag, portal_id=f"t-{tag}-2", content_sha256=sha,
                           content_storage_path=f"crawl/{tag}.html")
        conn.commit()
        [blocked] = crawl_review.approve_candidates(deps, [other], None, actor="t@example.com", replace=True)
        assert blocked.error_code == "document_exists"
    finally:
        conn.rollback()
        conn.execute("DELETE FROM public.crawl_candidates WHERE law_id LIKE %s", (f"db-crawl/{tag}%",))
        for d in (new_doc, old):
            if d is not None:
                conn.execute("DELETE FROM public.doc_events WHERE doc_id = %s", (d,))
                conn.execute("DELETE FROM public.ingest_jobs WHERE doc_id = %s", (d,))
                conn.execute("DELETE FROM public.documents WHERE doc_id = %s", (d,))
        conn.commit()
