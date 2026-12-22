"""Migration 0016 against dev: crawl_candidates shape, closed client door, documents source columns."""

from __future__ import annotations

import psycopg
import pytest

from conftest import DevEnv

EXPECTED_COLUMNS = {
    "candidate_id", "portal_id", "law_id", "title", "doc_type_name", "agency_name", "issue_date",
    "effective_date", "expiry_date", "eff_status", "portal_fields", "suggested_domain", "relations",
    "portal_updated_at", "content_storage_path", "content_sha256", "n_articles", "expected_source",
    "status", "already_in_corpus", "doc_id", "reviewed_by", "reviewed_at", "created_at", "updated_at", "last_checked_at",
    "reject_reason", "failure_code",
}


@pytest.fixture(scope="module")
def conn(dev_env: DevEnv):
    with psycopg.connect(dev_env.database_url, autocommit=True) as c:
        yield c


def test_crawl_candidates_columns(conn: psycopg.Connection) -> None:
    rows = conn.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = 'crawl_candidates'"
    ).fetchall()
    assert {r[0] for r in rows} == EXPECTED_COLUMNS


def test_crawl_candidates_has_rls_enabled_and_no_client_grants(conn: psycopg.Connection) -> None:
    (rls,) = conn.execute(
        "SELECT relrowsecurity FROM pg_class WHERE oid = 'public.crawl_candidates'::regclass"
    ).fetchone()
    assert rls is True
    grants = conn.execute(
        "SELECT grantee FROM information_schema.role_table_grants "
        "WHERE table_schema = 'public' AND table_name = 'crawl_candidates' "
        "AND grantee IN ('anon', 'authenticated')"
    ).fetchall()
    assert grants == []


def test_documents_source_columns_and_giao_thong_domain(conn: psycopg.Connection) -> None:
    rows = conn.execute(
        "SELECT column_name, is_nullable FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = 'documents' "
        "AND column_name IN ('source_kind', 'source_url')"
    ).fetchall()
    assert dict(rows) == {"source_kind": "NO", "source_url": "YES"}
    assert conn.execute("SELECT 1 FROM public.domains WHERE name = 'giao_thong'").fetchone() == (1,)
