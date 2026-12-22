"""Migration 0016 (crawl candidates + HTML source columns): static SQL guards, no database.

The live shape is asserted in ``test_migrations.py`` (needs DATABASE_URL) and
``api/integration_tests/test_crawl_candidates_dev.py`` (CI, dev DB).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

SQL_PATH = Path(__file__).resolve().parents[1] / "db" / "migrations" / "0016_crawl_candidates.sql"


@pytest.fixture(scope="module")
def sql() -> str:
    return SQL_PATH.read_text(encoding="utf-8")


def _code(sql: str) -> str:
    """The SQL with ``--`` comments removed."""
    return "\n".join(line.split("--", 1)[0] for line in sql.splitlines())


def test_header_comment_explains_why(sql: str) -> None:
    assert sql.lstrip().startswith("--")
    assert "crawl" in sql.split("CREATE", 1)[0].lower()


def test_no_transaction_control_the_runner_owns_it(sql: str) -> None:
    assert not re.search(r"\b(BEGIN|COMMIT|ROLLBACK)\b", _code(sql), re.IGNORECASE)


def test_every_create_is_idempotent_and_public_qualified(sql: str) -> None:
    code = _code(sql)
    for stmt in re.findall(r"CREATE\s+(?:UNIQUE\s+)?(?:TABLE|INDEX|EXTENSION)[^;]*", code, re.I):
        assert "IF NOT EXISTS" in stmt.upper(), stmt
    assert "CREATE TABLE IF NOT EXISTS public.crawl_candidates" in code
    assert "CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA extensions" in code


def test_crawl_candidates_has_rls_and_client_roles_revoked_with_no_policy(sql: str) -> None:
    code = _code(sql)
    assert "ALTER TABLE public.crawl_candidates ENABLE ROW LEVEL SECURITY" in code
    assert "REVOKE ALL ON public.crawl_candidates FROM anon, authenticated" in code
    assert "CREATE POLICY" not in code.upper()


def test_status_is_check_constrained_to_the_five_values(sql: str) -> None:
    flat = " ".join(_code(sql).split())
    assert "status text NOT NULL DEFAULT 'pending'" in flat
    for value in ("pending", "approved", "rejected", "ingested", "failed"):
        assert f"'{value}'" in flat


def test_portal_id_is_unique_and_trigram_indexes_cover_search(sql: str) -> None:
    flat = " ".join(_code(sql).split())
    assert "portal_id text NOT NULL UNIQUE" in flat
    assert "USING gin (title extensions.gin_trgm_ops)" in flat
    assert "USING gin (law_id extensions.gin_trgm_ops)" in flat


def test_list_indexes_serve_the_filters_sorted_by_issue_date_desc(sql: str) -> None:
    flat = " ".join(_code(sql).split())
    for lead in ("status", "suggested_domain", "doc_type_name"):
        assert f"({lead}, issue_date DESC" in flat


def test_documents_gets_source_kind_and_source_url_idempotently(sql: str) -> None:
    flat = " ".join(_code(sql).split())
    assert "ALTER TABLE public.documents" in flat
    # the inline CHECK rides on ADD COLUMN IF NOT EXISTS, so a re-run adds nothing and cannot fail
    assert (
        "ADD COLUMN IF NOT EXISTS source_kind text NOT NULL DEFAULT 'pdf' "
        "CHECK (source_kind IN ('pdf', 'html'))" in flat
    )
    assert "ADD COLUMN IF NOT EXISTS source_url text" in flat


def test_giao_thong_domain_is_seeded_without_failing_on_rerun(sql: str) -> None:
    flat = " ".join(_code(sql).split())
    assert "INSERT INTO public.domains (name) VALUES ('giao_thong') ON CONFLICT DO NOTHING" in flat
