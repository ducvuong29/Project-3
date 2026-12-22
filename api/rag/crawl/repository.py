"""Database access for the crawler (``crawl_candidates`` + ``crawl_seen``), psycopg style.

State rules (spec decision 3): a candidate row is re-opened (``status='pending'``) only when its
portal ``updatedDate`` or its content hash changed AND it is still pending, rejected or failed
(a failed ingest is retried once the portal fixes the text). Approved / ingested rows are never
touched by the crawler.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from psycopg.types.json import Jsonb

INSERTED = "inserted"
REFRESHED = "refreshed"
UNCHANGED = "unchanged"

SEEN_CANDIDATE = "candidate"
SEEN_SKIPPED_LOCAL = "skipped_local"
SEEN_SKIPPED_TYPE = "skipped_type"
SEEN_ERROR = "error"
OUTCOMES = (SEEN_CANDIDATE, SEEN_SKIPPED_LOCAL, SEEN_SKIPPED_TYPE, SEEN_ERROR)


@dataclass(frozen=True)
class Candidate:
    """What the crawler writes for one portal document."""

    portal_id: str
    law_id: str
    title: str
    doc_type_name: str | None
    agency_name: str | None
    issue_date: date | None
    effective_date: date | None
    expiry_date: date | None
    eff_status: str | None
    portal_fields: list[dict[str, Any]]
    suggested_domain: str
    relations: dict[str, Any]
    portal_updated_at: datetime | None
    content_storage_path: str
    content_sha256: str
    n_articles: int
    expected_source: str
    already_in_corpus: bool


@dataclass(frozen=True)
class RecheckTarget:
    portal_id: str
    portal_updated_at: datetime | None
    content_sha256: str | None = None  # None: compare only ``updatedDate``


@dataclass(frozen=True)
class ExistingCandidate:
    """The stored state the crawler compares a fresh fetch against."""

    status: str
    portal_updated_at: datetime | None
    content_sha256: str | None
    content_storage_path: str | None


REOPENABLE_STATUSES = ("pending", "rejected", "failed")


def would_refresh(existing: ExistingCandidate, candidate: Candidate) -> bool:
    """Mirror of the upsert's ``WHERE``: does this fetch change the stored row?"""
    return existing.status in REOPENABLE_STATUSES and (
        existing.portal_updated_at != candidate.portal_updated_at
        or existing.content_sha256 != candidate.content_sha256
    )


UPSERT_CANDIDATE_SQL = """
INSERT INTO public.crawl_candidates (
    portal_id, law_id, title, doc_type_name, agency_name, issue_date, effective_date, expiry_date,
    eff_status, portal_fields, suggested_domain, relations, portal_updated_at,
    content_storage_path, content_sha256, n_articles, expected_source, already_in_corpus,
    last_checked_at
) VALUES (%(portal_id)s, %(law_id)s, %(title)s, %(doc_type_name)s, %(agency_name)s, %(issue_date)s,
    %(effective_date)s, %(expiry_date)s, %(eff_status)s, %(portal_fields)s, %(suggested_domain)s,
    %(relations)s, %(portal_updated_at)s, %(content_storage_path)s, %(content_sha256)s,
    %(n_articles)s, %(expected_source)s, %(already_in_corpus)s, now())
ON CONFLICT (portal_id) DO UPDATE SET
    law_id = EXCLUDED.law_id, title = EXCLUDED.title, doc_type_name = EXCLUDED.doc_type_name,
    agency_name = EXCLUDED.agency_name, issue_date = EXCLUDED.issue_date,
    effective_date = EXCLUDED.effective_date, expiry_date = EXCLUDED.expiry_date,
    eff_status = EXCLUDED.eff_status, portal_fields = EXCLUDED.portal_fields,
    suggested_domain = EXCLUDED.suggested_domain, relations = EXCLUDED.relations,
    portal_updated_at = EXCLUDED.portal_updated_at,
    content_storage_path = EXCLUDED.content_storage_path, content_sha256 = EXCLUDED.content_sha256,
    n_articles = EXCLUDED.n_articles, expected_source = EXCLUDED.expected_source,
    already_in_corpus = EXCLUDED.already_in_corpus,
    status = 'pending', reviewed_by = NULL, reviewed_at = NULL, reject_reason = NULL,
    failure_code = NULL, last_checked_at = now(), updated_at = now()
WHERE public.crawl_candidates.status IN ('pending', 'rejected', 'failed')
  AND (public.crawl_candidates.portal_updated_at IS DISTINCT FROM EXCLUDED.portal_updated_at
       OR public.crawl_candidates.content_sha256 IS DISTINCT FROM EXCLUDED.content_sha256)
RETURNING (xmax = 0) AS inserted
"""

UPSERT_SEEN_SQL = """
INSERT INTO public.crawl_seen (portal_id, outcome, sitemap_lastmod, detail)
VALUES (%s, %s, %s, %s)
ON CONFLICT (portal_id) DO UPDATE SET
    outcome = EXCLUDED.outcome,
    sitemap_lastmod = COALESCE(EXCLUDED.sitemap_lastmod, public.crawl_seen.sitemap_lastmod),
    detail = EXCLUDED.detail, last_seen_at = now()
"""


class CrawlRepository:
    """``conn`` is a psycopg connection (autocommit or not); each write is its own transaction."""

    def __init__(self, conn: Any) -> None:
        self._conn = conn

    def seen_ids(self) -> set[str]:
        """Every portal id the crawler already decided on (seen or already a candidate)."""
        rows = self._conn.execute(
            "SELECT portal_id FROM public.crawl_seen UNION SELECT portal_id FROM public.crawl_candidates"
        ).fetchall()
        return {row[0] for row in rows}

    def law_domains(self) -> dict[str, str]:
        """``law_id -> domain`` of every live ready document (the corpus the candidates join)."""
        rows = self._conn.execute(
            "SELECT law_id, domain FROM public.documents WHERE status = 'ready' AND deleted_at IS NULL"
        ).fetchall()
        return {row[0]: row[1] for row in rows}

    def recheck_targets(self, limit: int) -> list[RecheckTarget]:
        """Pending/rejected/failed candidates, least recently checked first."""
        if limit <= 0:
            return []
        rows = self._conn.execute(
            "SELECT portal_id, portal_updated_at, content_sha256 FROM public.crawl_candidates "
            "WHERE status IN ('pending', 'rejected', 'failed') "
            "ORDER BY last_checked_at NULLS FIRST, created_at, portal_id LIMIT %s",
            (limit,),
        ).fetchall()
        return [RecheckTarget(row[0], row[1], row[2]) for row in rows]

    def existing(self, portal_id: str) -> ExistingCandidate | None:
        row = self._conn.execute(
            "SELECT status, portal_updated_at, content_sha256, content_storage_path "
            "FROM public.crawl_candidates WHERE portal_id = %s",
            (portal_id,),
        ).fetchone()
        return None if row is None else ExistingCandidate(*row)

    def touch_checked(self, portal_id: str) -> None:
        self._conn.execute(
            "UPDATE public.crawl_candidates SET last_checked_at = now() WHERE portal_id = %s",
            (portal_id,),
        )

    def record_seen(self, portal_id: str, outcome: str, lastmod: date | None, detail: dict[str, Any]) -> None:
        if outcome not in OUTCOMES:
            raise ValueError(f"unknown crawl_seen outcome {outcome!r}")
        self._conn.execute(UPSERT_SEEN_SQL, (portal_id, outcome, lastmod, Jsonb(detail)))

    def upsert_candidate(self, candidate: Candidate, lastmod: date | None) -> str:
        """Insert or refresh per the state rules; returns ``inserted`` / ``refreshed`` / ``unchanged``."""
        params = {
            **candidate.__dict__,
            "portal_fields": Jsonb(candidate.portal_fields),
            "relations": Jsonb(candidate.relations),
        }
        with self._conn.transaction():
            row = self._conn.execute(UPSERT_CANDIDATE_SQL, params).fetchone()
            self.record_seen(candidate.portal_id, SEEN_CANDIDATE, lastmod, {})
        if row is None:
            return UNCHANGED
        return INSERTED if row[0] else REFRESHED
