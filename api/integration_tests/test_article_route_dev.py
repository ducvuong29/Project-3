"""Story 3.12a against dev: the article SQL and its row unpack on a real schema.

Everything runs in one transaction that is rolled back, so no row is left behind.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import date

import psycopg
import pytest

from adapters.object_store.fake import FakeObjectStore
from conftest import DevEnv
from rag.articles import load_article

TITLE = "Việc trông nom con sau khi ly hôn"
TEXT = f"Điều 81. {TITLE} 1. Sau khi ly hôn, cha mẹ vẫn có quyền. 2. Vợ, chồng thỏa thuận. 3. Con dưới 36 tháng."
TODAY = date(2026, 6, 1)


@pytest.fixture()
def seeded(dev_env: DevEnv) -> Iterator[tuple[psycopg.Connection, uuid.UUID, uuid.UUID]]:
    doc_id, chunk_id, token = uuid.uuid4(), uuid.uuid4(), uuid.uuid4().hex
    with psycopg.connect(dev_env.database_url) as conn:
        conn.execute(
            "INSERT INTO public.documents (doc_id, law_id, title_vi, domain, doc_type, issued_date, "
            "effective_date, expiry_date, content_hash, status) "
            "VALUES (%s, %s, 'Luật thử nghiệm', 'khac', 'luat', '2014-06-19', '2015-01-01', '2027-12-31', %s, 'ready')",
            (doc_id, f"it-{token}/2014/QH13", token),
        )
        conn.execute(
            "INSERT INTO public.chunks (chunk_id, doc_id, layout, ordinal, article_ids, article_title, "
            "text, start_page, end_page, dense) "
            "VALUES (%s, %s, 'article', 0, ARRAY['81'], %s, %s, 24, 25, "
            "('[1' || repeat(',0', 1023) || ']')::extensions.halfvec(1024))",
            (chunk_id, doc_id, TITLE, TEXT),
        )
        try:
            yield conn, doc_id, chunk_id
        finally:
            conn.rollback()


def test_article_row_lands_in_the_right_fields(seeded) -> None:
    conn, doc_id, chunk_id = seeded
    article = load_article(conn, FakeObjectStore(), chunk_id, "k2", TODAY)
    assert article is not None
    assert article.doc_id == doc_id and article.chunk_id == chunk_id
    assert article.law_id == article.doc_number and article.law_id.startswith("it-")
    assert article.title_vi == "Luật thử nghiệm"
    assert article.article_title == TITLE and article.article_ids == ["81"]
    assert article.text == TEXT
    assert article.effective_date == date(2015, 1, 1) and article.expiry_date == date(2027, 12, 31)
    assert article.effective_status == "in_force"
    assert article.pdf_url.endswith("#page=24")
    assert article.clause_span is not None
    assert TEXT[article.clause_span.start_char : article.clause_span.end_char].startswith("2. Vợ")


def test_a_tombstoned_document_is_not_served(seeded) -> None:
    conn, doc_id, chunk_id = seeded
    conn.execute("UPDATE public.documents SET deleted_at = now() WHERE doc_id = %s", (doc_id,))
    assert load_article(conn, FakeObjectStore(), chunk_id, None, TODAY) is None


def test_a_processing_document_is_not_served(seeded) -> None:
    conn, doc_id, chunk_id = seeded
    conn.execute("UPDATE public.documents SET status = 'processing' WHERE doc_id = %s", (doc_id,))
    assert load_article(conn, FakeObjectStore(), chunk_id, None, TODAY) is None
