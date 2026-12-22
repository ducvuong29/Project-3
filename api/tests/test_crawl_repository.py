"""CrawlRepository against a real Postgres (DATABASE_URL, like test_migrations): the upsert state rules.

Every test runs inside a transaction that is rolled back, so nothing is left behind.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from dataclasses import replace
from datetime import date, datetime, timezone

import psycopg
import pytest

from rag.crawl.repository import (
    INSERTED, REFRESHED, UNCHANGED, Candidate, CrawlRepository, ExistingCandidate, would_refresh,
)
from test_migrations import DATABASE_URL, MIGRATIONS_DIR, _STUB_SQL, _run_migrate  # noqa: F401

pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL is not set")

T1 = datetime(2026, 4, 4, 13, 22, 16, tzinfo=timezone.utc)
T2 = datetime(2026, 5, 5, 9, 0, 0, tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def _migrated() -> Iterator[None]:
    schema = f"crawl_repo_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(DATABASE_URL, autocommit=True) as c:
        c.execute(_STUB_SQL)
        c.execute(f'CREATE SCHEMA "{schema}"')
    try:
        result = _run_migrate(MIGRATIONS_DIR, schema)
        assert result.returncode == 0, result.stderr
        yield
    finally:
        with psycopg.connect(DATABASE_URL, autocommit=True) as c:
            c.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')


@pytest.fixture()
def repo(_migrated: None) -> Iterator[CrawlRepository]:
    with psycopg.connect(DATABASE_URL) as conn:  # not autocommit: roll back at the end
        yield CrawlRepository(conn)
        conn.rollback()


def candidate(**changes: object) -> Candidate:
    base = Candidate(
        portal_id=f"t-{uuid.uuid4().hex[:10]}", law_id="1/2026/QH15", title="Luật thử", doc_type_name="Luật",
        agency_name="Quốc hội", issue_date=date(2026, 1, 2), effective_date=date(2026, 7, 1), expiry_date=None,
        eff_status="Còn hiệu lực", portal_fields=[{"id": "1", "name": "x"}], suggested_domain="dan_su",
        relations={"documentNamesByType": {}}, portal_updated_at=T1, content_storage_path="crawl/x/a.html",
        content_sha256="a" * 64, n_articles=3, expected_source="parsed", already_in_corpus=False,
    )
    return replace(base, **changes)


def status_of(repo: CrawlRepository, portal_id: str) -> tuple:
    return repo._conn.execute(
        "SELECT status, title, reviewed_by, last_checked_at IS NOT NULL FROM public.crawl_candidates WHERE portal_id = %s",
        (portal_id,),
    ).fetchone()


def set_status(repo: CrawlRepository, portal_id: str, status: str) -> None:
    repo._conn.execute(
        "UPDATE public.crawl_candidates SET status = %s, reviewed_by = 'admin' WHERE portal_id = %s", (status, portal_id)
    )


def test_insert_creates_pending_candidate_and_a_seen_row(repo: CrawlRepository) -> None:
    c = candidate()
    assert repo.upsert_candidate(c, date(2026, 1, 2)) == INSERTED
    assert status_of(repo, c.portal_id) == ("pending", "Luật thử", None, True)
    assert c.portal_id in repo.seen_ids()
    outcome = repo._conn.execute("SELECT outcome FROM public.crawl_seen WHERE portal_id = %s", (c.portal_id,)).fetchone()
    assert outcome == ("candidate",)


def test_same_updated_date_changes_nothing(repo: CrawlRepository) -> None:
    c = candidate()
    repo.upsert_candidate(c, None)
    assert repo.upsert_candidate(replace(c, title="Đổi tên"), None) == UNCHANGED
    assert status_of(repo, c.portal_id)[1] == "Luật thử"


def test_rejected_candidate_with_new_updated_date_goes_back_to_pending(repo: CrawlRepository) -> None:
    c = candidate()
    repo.upsert_candidate(c, None)
    set_status(repo, c.portal_id, "rejected")
    repo._conn.execute(
        "UPDATE public.crawl_candidates SET reject_reason = 'trùng' WHERE portal_id = %s", (c.portal_id,)
    )
    assert repo.upsert_candidate(replace(c, title="Luật thử (sửa)", portal_updated_at=T2), None) == REFRESHED
    assert status_of(repo, c.portal_id)[:3] == ("pending", "Luật thử (sửa)", None)
    assert repo._conn.execute(
        "SELECT reject_reason FROM public.crawl_candidates WHERE portal_id = %s", (c.portal_id,)
    ).fetchone() == (None,)


def test_rejected_candidate_with_same_updated_date_stays_rejected(repo: CrawlRepository) -> None:
    c = candidate()
    repo.upsert_candidate(c, None)
    set_status(repo, c.portal_id, "rejected")
    assert repo.upsert_candidate(c, None) == UNCHANGED
    assert status_of(repo, c.portal_id)[0] == "rejected"


@pytest.mark.parametrize("status", ["approved", "ingested"])
def test_approved_and_ingested_rows_are_never_touched(repo: CrawlRepository, status: str) -> None:
    c = candidate()
    repo.upsert_candidate(c, None)
    set_status(repo, c.portal_id, status)
    assert repo.upsert_candidate(replace(c, title="Khác", portal_updated_at=T2), None) == UNCHANGED
    assert status_of(repo, c.portal_id)[:3] == (status, "Luật thử", "admin")


def test_failed_candidate_is_reopened_when_the_portal_updates_and_loses_its_failure_code(
    repo: CrawlRepository,
) -> None:
    c = candidate()
    repo.upsert_candidate(c, None)
    set_status(repo, c.portal_id, "failed")
    repo._conn.execute(
        "UPDATE public.crawl_candidates SET failure_code = 'article_count_mismatch' WHERE portal_id = %s",
        (c.portal_id,),
    )
    assert repo.upsert_candidate(c, None) == UNCHANGED  # nothing changed on the portal
    assert repo.upsert_candidate(replace(c, portal_updated_at=T2), None) == REFRESHED
    assert status_of(repo, c.portal_id)[0] == "pending"
    assert repo._conn.execute(
        "SELECT failure_code FROM public.crawl_candidates WHERE portal_id = %s", (c.portal_id,)
    ).fetchone() == (None,)


def test_a_changed_content_hash_refreshes_even_with_the_same_updated_date(repo: CrawlRepository) -> None:
    c = candidate()
    repo.upsert_candidate(c, None)
    changed = replace(c, content_sha256="b" * 64, content_storage_path="crawl/x/b.html", n_articles=4)
    assert repo.upsert_candidate(changed, None) == REFRESHED
    assert repo._conn.execute(
        "SELECT content_sha256, n_articles FROM public.crawl_candidates WHERE portal_id = %s", (c.portal_id,)
    ).fetchone() == ("b" * 64, 4)


def test_existing_returns_the_stored_state_and_would_refresh_mirrors_the_upsert(repo: CrawlRepository) -> None:
    c = candidate()
    assert repo.existing(c.portal_id) is None
    repo.upsert_candidate(c, None)
    stored = repo.existing(c.portal_id)
    assert stored == ExistingCandidate("pending", T1, "a" * 64, "crawl/x/a.html")
    assert not would_refresh(stored, c)
    assert would_refresh(stored, replace(c, portal_updated_at=T2))
    assert would_refresh(stored, replace(c, content_sha256="c" * 64))
    assert not would_refresh(replace(stored, status="approved"), replace(c, portal_updated_at=T2))


def test_recheck_targets_are_oldest_checked_first_and_only_open_statuses(repo: CrawlRepository) -> None:
    a, b, done = candidate(), candidate(), candidate()
    for c in (a, b, done):
        repo.upsert_candidate(c, None)
    set_status(repo, done.portal_id, "approved")
    set_status(repo, b.portal_id, "failed")  # failed rows are re-checked too
    repo._conn.execute("UPDATE public.crawl_candidates SET last_checked_at = now() - interval '2 days' WHERE portal_id = %s", (a.portal_id,))
    repo._conn.execute("UPDATE public.crawl_candidates SET last_checked_at = now() - interval '5 days' WHERE portal_id = %s", (b.portal_id,))
    ours = [t.portal_id for t in repo.recheck_targets(10_000) if t.portal_id in {a.portal_id, b.portal_id, done.portal_id}]
    assert ours == [b.portal_id, a.portal_id]
    assert repo.recheck_targets(0) == []
    repo.touch_checked(b.portal_id)
    ours = [t.portal_id for t in repo.recheck_targets(10_000) if t.portal_id in {a.portal_id, b.portal_id}]
    assert ours == [a.portal_id, b.portal_id]


def test_record_seen_upserts_and_validates_outcome(repo: CrawlRepository) -> None:
    pid = f"s-{uuid.uuid4().hex[:8]}"
    repo.record_seen(pid, "skipped_local", date(2026, 12, 1), {"agency": "UBND"})
    repo.record_seen(pid, "error", None, {"reason": "x"})
    row = repo._conn.execute("SELECT outcome, sitemap_lastmod, detail FROM public.crawl_seen WHERE portal_id = %s", (pid,)).fetchone()
    assert row == ("error", date(2026, 12, 1), {"reason": "x"})  # lastmod kept when the new one is unknown
    with pytest.raises(ValueError):
        repo.record_seen(pid, "bogus", None, {})


def test_law_domains_lists_only_live_ready_documents(repo: CrawlRepository) -> None:
    law = f"9/{uuid.uuid4().int % 9000 + 1000}/QH15"
    base = ("INSERT INTO public.documents (law_id, title_vi, domain, doc_type, issued_date, effective_date, "
            "content_hash, status) VALUES (%s, 't', 'dan_su', 'luat', '2020-01-01', '2020-01-01', %s, %s)")
    repo._conn.execute(base, (law, uuid.uuid4().hex, "ready"))
    repo._conn.execute(base, (law + "x", uuid.uuid4().hex, "processing"))
    laws = repo.law_domains()
    assert laws[law] == "dan_su" and law + "x" not in laws
