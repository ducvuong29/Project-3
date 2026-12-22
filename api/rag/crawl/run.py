"""One crawl run: discover new ids, fetch + filter + classify, upload HTML, upsert candidates,
then re-check pending/rejected candidates for portal updates.

A structural parse failure records ``crawl_seen.outcome = 'error'`` and is logged; no partial
candidate is ever written. A transient fetch failure (after the client's retries) is only
counted, so the id is tried again on the next run.

Storage hygiene: a page's HTML is uploaded only when the candidate row will change (its hash is
known first), the previous object of a refreshed candidate is removed, and an object whose
database write failed is removed again.

``n_articles`` is counted with the same parser the worker uses (``parse_html``), so for crawled
documents the worker's article-count check is a self-consistency check; human review of the
candidate is the completeness gate (``expected_source = 'parsed'``, AD-20).
"""
from __future__ import annotations

import hashlib
import logging
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from typing import Any

from config.crawl import CrawlConfig
from rag.ingest.parse import IngestFailure
from rag.ingest.parse_html import parse_html
from rag.ports import ObjectStore, ObjectStoreUnavailable

from .classify import suggest_domain
from .ports import PortalClient, PortalHttpError
from .filters import is_allowed_type, is_central
from .portal import PortalDocument, PortalParseError, parse_page, relations_from_diagram
from .repository import (
    INSERTED, REFRESHED, SEEN_ERROR, SEEN_SKIPPED_LOCAL, SEEN_SKIPPED_TYPE, Candidate,
    CrawlRepository, would_refresh,
)
from .sitemap import SitemapUnavailable, iter_sitemap

logger = logging.getLogger(__name__)

GONE_STATUSES = frozenset({404, 410})  # a page the sitemap lists but the portal no longer serves
EXPECTED_SOURCE = "parsed"  # the provision-tree endpoint over-counts (BLDS: 753 vs 689 Điều)


def content_key(portal_id: str, sha256: str) -> str:
    return f"crawl/{portal_id}/{sha256}.html"


def discover(
    client: PortalClient, seen: set[str], today: date, lookback_days: int
) -> list[tuple[str, date | None]]:
    """Unknown ids with sitemap lastmod >= today - lookback_days, newest first."""
    cutoff = today - timedelta(days=lookback_days)
    found: dict[str, date | None] = {}
    for portal_id, lastmod in iter_sitemap(client):
        if portal_id in seen or portal_id in found:
            continue
        if lastmod is not None and lastmod >= cutoff:
            found[portal_id] = lastmod
    return sorted(found.items(), key=lambda item: item[1] or date.min, reverse=True)


def build_candidate(
    doc: PortalDocument,
    relations: dict[str, Any],
    law_domains: dict[str, str],
    config: CrawlConfig,
) -> tuple[Candidate, bytes]:
    """The candidate row plus the HTML bytes to store. Raises ``IngestFailure`` on unparseable text."""
    n_articles = len(parse_html(doc.content_html).index.articles)
    data = doc.content_html.encode("utf-8")
    sha256 = hashlib.sha256(data).hexdigest()
    candidate = Candidate(
        portal_id=doc.portal_id,
        law_id=doc.law_id,
        title=doc.title,
        doc_type_name=doc.doc_type_name,
        agency_name=doc.agency_name,
        issue_date=doc.issue_date,
        effective_date=doc.effective_date,
        expiry_date=doc.expiry_date,
        eff_status=doc.eff_status,
        portal_fields=doc.portal_fields,
        suggested_domain=suggest_domain(doc.title, doc.abstract, relations, law_domains, config),
        relations=relations,
        portal_updated_at=doc.updated_at,
        content_storage_path=content_key(doc.portal_id, sha256),
        content_sha256=sha256,
        n_articles=n_articles,
        expected_source=EXPECTED_SOURCE,
        already_in_corpus=doc.law_id in law_domains,
    )
    return candidate, data


def fetch_document(client: PortalClient, portal_id: str) -> PortalDocument:
    return parse_page(client.get_text(client.page_url(portal_id)), portal_id)


def fetch_relations(client: PortalClient, portal_id: str) -> dict[str, Any]:
    return relations_from_diagram(client.get_json(client.diagram_url(portal_id)))


@dataclass
class CrawlCounts:
    """The run summary: every counter starts at zero and only grows."""

    discovered: int = 0
    fetched: int = 0
    new_candidates: int = 0
    refreshed: int = 0
    unchanged: int = 0
    skipped_local: int = 0
    skipped_type: int = 0
    errors: int = 0
    fetch_failures: int = 0
    relations_failures: int = 0
    sitemap_failed: int = 0
    rechecked: int = 0
    recheck_refreshed: int = 0
    recheck_failures: int = 0
    recheck_gone: int = 0


class _Crawl:
    """One run's collaborators and counters; the methods are the run's steps."""

    def __init__(
        self,
        client: PortalClient,
        repo: CrawlRepository,
        store: ObjectStore,
        config: CrawlConfig,
        dry_run: bool,
    ) -> None:
        self.client, self.repo, self.store, self.config, self.dry_run = client, repo, store, config, dry_run
        self.law_domains = repo.law_domains()
        self.counts = CrawlCounts()

    # --- bookkeeping -------------------------------------------------------------
    def _record_error(self, portal_id: str, lastmod: date | None, exc: Exception) -> None:
        self.counts.errors += 1
        if not self.dry_run:
            self.repo.record_seen(portal_id, SEEN_ERROR, lastmod, {"reason": str(exc)[:300]})

    def _remove_quietly(self, path: str) -> None:
        try:
            self.store.remove([path])
        except ObjectStoreUnavailable as exc:
            logger.warning("crawl: could not remove %s: %s", path, exc)

    # --- one document ------------------------------------------------------------
    def _relations(self, portal_id: str) -> dict[str, Any]:
        """The relations diagram is optional: without it the domain falls back to keywords/khac."""
        try:
            return fetch_relations(self.client, portal_id)
        except (PortalHttpError, PortalParseError) as exc:
            logger.warning("crawl: %s: relations unavailable, continuing without: %s", portal_id, exc)
            self.counts.relations_failures += 1
            return {}

    def store_candidate(self, doc: PortalDocument, lastmod: date | None, *, mark_error: bool = True) -> str | None:
        """Build, upload (only if the row changes) and upsert one candidate; None on a counted failure."""
        relations = self._relations(doc.portal_id)
        try:
            candidate, data = build_candidate(doc, relations, self.law_domains, self.config)
        except IngestFailure as exc:
            logger.error("crawl: %s: structural parse failure: %s", doc.portal_id, exc)
            if mark_error:
                self._record_error(doc.portal_id, lastmod, exc)
            else:
                self.counts.errors += 1
            return None
        if self.dry_run:
            return INSERTED
        previous = self.repo.existing(doc.portal_id)
        if previous is not None and not would_refresh(previous, candidate):
            return self.repo.upsert_candidate(candidate, lastmod)  # unchanged: nothing to upload
        new_path = candidate.content_storage_path
        self.store.put(new_path, data)
        try:
            outcome = self.repo.upsert_candidate(candidate, lastmod)
        except Exception:
            if previous is None or previous.content_storage_path != new_path:
                self._remove_quietly(new_path)  # never leave an orphan behind a failed write
            raise
        old_path = previous.content_storage_path if previous else None
        if outcome == REFRESHED and old_path and old_path != new_path:
            self._remove_quietly(old_path)
        return outcome

    def _count_outcome(self, outcome: str | None, *, recheck: bool = False) -> None:
        if recheck:
            if outcome in (INSERTED, REFRESHED):
                self.counts.recheck_refreshed += 1
        elif outcome == INSERTED:
            self.counts.new_candidates += 1
        elif outcome == REFRESHED:
            self.counts.refreshed += 1
        elif outcome is not None:
            self.counts.unchanged += 1

    def _filter_skip(self, doc: PortalDocument) -> str | None:
        if not self.config.include_local and not is_central(doc):
            return SEEN_SKIPPED_LOCAL
        if not is_allowed_type(doc, self.config):
            return SEEN_SKIPPED_TYPE
        return None

    def _crawl_one(self, portal_id: str, lastmod: date | None) -> None:
        counts = self.counts
        counts.fetched += 1
        try:
            doc = fetch_document(self.client, portal_id)
        except PortalHttpError as exc:
            if exc.status not in GONE_STATUSES:  # transient: not recorded, tried again next run
                logger.warning("crawl: %s: page fetch failed: %s", portal_id, exc)
                counts.fetch_failures += 1
                return
            logger.error("crawl: %s: page is gone: %s", portal_id, exc)
            self._record_error(portal_id, lastmod, exc)
            return
        except PortalParseError as exc:
            logger.error("crawl: %s: structural parse failure: %s", portal_id, exc)
            self._record_error(portal_id, lastmod, exc)
            return
        skip = self._filter_skip(doc)
        if skip:
            setattr(counts, skip, getattr(counts, skip) + 1)
            if not self.dry_run:
                self.repo.record_seen(
                    portal_id, skip, lastmod,
                    {"doc_type": doc.doc_type_name, "agency": doc.agency_name, "law_id": doc.law_id},
                )
            return
        self._count_outcome(self.store_candidate(doc, lastmod))

    # --- the two phases ----------------------------------------------------------
    def crawl_new(
        self,
        targets: list[tuple[str, date | None]],
        max_new: int,
        max_fetch: int,
    ) -> None:
        for portal_id, lastmod in targets:
            if self.counts.fetched >= max_fetch or self.counts.new_candidates >= max_new:
                break
            self._crawl_one(portal_id, lastmod)

    def recheck(self, limit: int) -> None:
        """Re-fetch open candidates: touch the unchanged ones, refresh those the portal changed."""
        for target in self.repo.recheck_targets(limit):
            self.counts.rechecked += 1
            try:
                doc = fetch_document(self.client, target.portal_id)
            except (PortalHttpError, PortalParseError) as exc:
                logger.warning("crawl: %s: re-check failed: %s", target.portal_id, exc)
                self._touch(target.portal_id)  # a persistent failure must not starve the others
                if isinstance(exc, PortalHttpError) and exc.status in GONE_STATUSES:
                    self.counts.recheck_gone += 1
                    if not self.dry_run:
                        self.repo.record_seen(
                            target.portal_id, SEEN_ERROR, None, {"reason": "gone", "status": exc.status}
                        )
                else:
                    self.counts.recheck_failures += 1
                continue
            sha256 = hashlib.sha256(doc.content_html.encode("utf-8")).hexdigest()
            if doc.updated_at == target.portal_updated_at and target.content_sha256 in (None, sha256):
                self._touch(target.portal_id)
                continue
            self._count_outcome(self.store_candidate(doc, None, mark_error=False), recheck=True)

    def _touch(self, portal_id: str) -> None:
        if not self.dry_run:
            self.repo.touch_checked(portal_id)


def run_crawl(
    *,
    client: PortalClient,
    repo: CrawlRepository,
    store: ObjectStore,
    config: CrawlConfig,
    today: date,
    max_new: int | None = None,
    max_fetch: int | None = None,
    lookback_days: int | None = None,
    recheck: int | None = None,
    ids: Iterable[str] | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Run one crawl and return a summary of counts (no secrets, no document text)."""
    max_new = config.max_new if max_new is None else max_new
    max_fetch = config.max_fetch if max_fetch is None else max_fetch
    lookback_days = config.lookback_days if lookback_days is None else lookback_days
    # Explicit --ids means "just these": no re-check unless asked for.
    recheck = (0 if ids is not None else config.recheck) if recheck is None else recheck
    crawl = _Crawl(client, repo, store, config, dry_run)
    if ids is not None:
        targets: list[tuple[str, date | None]] = [(i, None) for i in ids]
    else:
        try:
            targets = discover(client, repo.seen_ids(), today, lookback_days)
        except SitemapUnavailable as exc:
            logger.error("crawl: %s", exc)
            crawl.counts.sitemap_failed = 1
            targets = []
        crawl.counts.discovered = len(targets)
    crawl.crawl_new(targets, max_new, max_fetch)
    crawl.recheck(recheck)
    summary: dict[str, Any] = asdict(crawl.counts)
    summary["dry_run"] = dry_run
    return summary
