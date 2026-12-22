"""run_crawl orchestration against fixtures: fake portal (httpx MockTransport), store and repository."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from adapters.object_store.fake import FakeObjectStore
from config.crawl import load_crawl_config
from adapters.portal.client import HttpxPortalClient as PortalClient
from rag.crawl.repository import (
    INSERTED, REFRESHED, UNCHANGED, Candidate, ExistingCandidate, RecheckTarget, would_refresh,
)
from rag.crawl.run import fetch_document, run_crawl

FIXTURES = Path(__file__).parent / "fixtures" / "crawl"
TODAY = date(2026, 12, 23)
CENTRAL_LUAT = ("36870", "page_36870_luat_hngd.html")
CENTRAL_VBHN = ("1990aab0-fab2-11f1-b748-5571157463f9", "page_1990_vbhn_nhnn.html")
LOCAL_NQ = ("185163", "page_185163_nq_hdnd_danang.html")
LOCAL_QD = ("4ca1bd70-fda7-11f1-9c32-1bf1ca9fe86e", "page_4ca1_qd_ubnd_sonla.html")
PAGES = dict([CENTRAL_LUAT, CENTRAL_VBHN, LOCAL_NQ, LOCAL_QD])
CONFIG = load_crawl_config()


class FakeRepo:
    def __init__(self, seen: set[str] | None = None, laws: dict[str, str] | None = None,
                 targets: list[RecheckTarget] | None = None) -> None:
        self.seen = set(seen or ())
        self.laws = dict(laws or {})
        self.targets = list(targets or [])
        self.candidates: dict[str, Candidate] = {}
        self.seen_rows: dict[str, tuple[str, dict]] = {}
        self.touched: list[str] = []
        self.existing_status: dict[str, str] = {}  # portal_id -> stored status (default pending)

    def seen_ids(self) -> set[str]:
        return set(self.seen)

    def law_domains(self) -> dict[str, str]:
        return dict(self.laws)

    def recheck_targets(self, limit: int) -> list[RecheckTarget]:
        return self.targets[:limit]

    def touch_checked(self, portal_id: str) -> None:
        self.touched.append(portal_id)

    def record_seen(self, portal_id: str, outcome: str, lastmod: date | None, detail: dict) -> None:
        self.seen_rows[portal_id] = (outcome, detail)

    def existing(self, portal_id: str) -> ExistingCandidate | None:
        c = self.candidates.get(portal_id)
        if c is None:
            return None
        status = self.existing_status.get(portal_id, "pending")
        return ExistingCandidate(status, c.portal_updated_at, c.content_sha256, c.content_storage_path)

    def upsert_candidate(self, candidate: Candidate, lastmod: date | None) -> str:
        stored = self.existing(candidate.portal_id)
        self.seen_rows[candidate.portal_id] = ("candidate", {})
        if stored is not None and not would_refresh(stored, candidate):
            return UNCHANGED
        self.candidates[candidate.portal_id] = candidate
        return INSERTED if stored is None else REFRESHED


class Portal:
    """Serves fixtures; remembers the paths that were requested, in order."""

    def __init__(self, sitemap: list[tuple[str, date]] | None = None, broken: set[str] | None = None) -> None:
        self.sitemap = sitemap or []
        self.broken = broken or set()
        self.requests: list[str] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.requests.append(path)
        if path == "/sitemap.xml":
            return httpx.Response(200, text=(FIXTURES / "sitemap_index.xml").read_text(encoding="utf-8"))
        if path == "/sitemaps/legal-1.xml":
            urls = "".join(
                f"<url><loc>https://phapluat.gov.vn/legal-documents/{i}</loc><lastmod>{d.isoformat()}T00:00:00.000Z</lastmod></url>"
                for i, d in self.sitemap
            )
            return httpx.Response(200, text=f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>')
        if path == "/sitemaps/legal-2.xml":
            return httpx.Response(200, text='<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"></urlset>')
        if path.startswith("/legal-documents/"):
            portal_id = path.rsplit("/", 1)[1]
            if portal_id in self.broken:
                return httpx.Response(200, text="<html>no flight data</html>")
            if portal_id not in PAGES:
                return httpx.Response(404, text="Not found")
            return httpx.Response(200, text=(FIXTURES / PAGES[portal_id]).read_text(encoding="utf-8"))
        if path == "/api/legal-documents/diagram":
            return httpx.Response(200, text=(FIXTURES / "diagram_36870.json").read_text(encoding="utf-8"))
        return httpx.Response(404)

    def client(self) -> PortalClient:
        return PortalClient(CONFIG, transport=httpx.MockTransport(self.handler), sleep=lambda s: None)

    @property
    def pages(self) -> list[str]:
        return [p.rsplit("/", 1)[1] for p in self.requests if p.startswith("/legal-documents/")]


SITEMAP = [
    (CENTRAL_LUAT[0], date(2026, 12, 18)),
    (CENTRAL_VBHN[0], date(2026, 12, 22)),
    (LOCAL_NQ[0], date(2026, 12, 20)),
    (LOCAL_QD[0], date(2026, 12, 21)),
    ("17605", date(2005, 1, 5)),  # outside the 30-day lookback
]


def crawl(portal: Portal, repo: FakeRepo, store: FakeObjectStore | None = None, **kwargs: Any) -> dict:
    return run_crawl(client=portal.client(), repo=repo, store=store or FakeObjectStore(),
                     config=CONFIG, today=TODAY, **kwargs)


def test_discovery_fetches_newest_first_within_lookback_and_filters_local() -> None:
    portal, repo, store = Portal(SITEMAP), FakeRepo(), FakeObjectStore()
    summary = crawl(portal, repo, store)
    assert portal.pages == [CENTRAL_VBHN[0], LOCAL_QD[0], LOCAL_NQ[0], CENTRAL_LUAT[0]]  # newest first, no 17605
    assert summary["discovered"] == 4 and summary["fetched"] == 4
    assert summary["new_candidates"] == 2 and summary["skipped_local"] == 2
    assert set(repo.candidates) == {CENTRAL_VBHN[0], CENTRAL_LUAT[0]}
    assert repo.seen_rows[LOCAL_NQ[0]][0] == "skipped_local"
    assert repo.seen_rows[LOCAL_NQ[0]][1]["agency"].startswith("HĐND")


def test_candidate_row_and_stored_html() -> None:
    portal, repo, store = Portal(SITEMAP), FakeRepo(laws={"33/2005/QH11": "dan_su"}), FakeObjectStore()
    crawl(portal, repo, store)
    cand = repo.candidates[CENTRAL_LUAT[0]]
    assert cand.law_id == "52/2014/QH13" and cand.n_articles == 3 and cand.expected_source == "parsed"
    assert cand.suggested_domain == "hon_nhan_gia_dinh"  # title keywords beat the citation of a civil-law document
    assert cand.already_in_corpus is False
    assert cand.relations["documentNamesByType"]
    key = cand.content_storage_path
    data = store.download(key)
    assert key == f"crawl/36870/{hashlib.sha256(data).hexdigest()}.html" == f"crawl/36870/{cand.content_sha256}.html"
    assert b"\xc4\x90i\xe1\xbb\x81u 1" in data  # "Điều 1" as UTF-8 bytes
    assert isinstance(cand.portal_updated_at, datetime)


def test_already_in_corpus_flag_follows_law_id() -> None:
    repo = FakeRepo(laws={"52/2014/QH13": "hon_nhan_gia_dinh"})
    crawl(Portal(SITEMAP), repo)
    assert repo.candidates[CENTRAL_LUAT[0]].already_in_corpus is True
    assert repo.candidates[CENTRAL_VBHN[0]].already_in_corpus is False


def test_seen_ids_are_not_fetched_again() -> None:
    portal, repo = Portal(SITEMAP), FakeRepo(seen={LOCAL_NQ[0], LOCAL_QD[0], CENTRAL_LUAT[0]})
    summary = crawl(portal, repo)
    assert portal.pages == [CENTRAL_VBHN[0]] and summary["discovered"] == 1


def test_max_new_stops_after_that_many_candidates() -> None:
    portal, repo = Portal(SITEMAP), FakeRepo()
    summary = crawl(portal, repo, max_new=1)
    assert summary["new_candidates"] == 1
    assert portal.pages == [CENTRAL_VBHN[0]]


def test_max_fetch_caps_page_requests_including_skipped_ones() -> None:
    portal, repo = Portal(SITEMAP), FakeRepo()
    summary = crawl(portal, repo, max_fetch=2)
    assert summary["fetched"] == 2 and len(portal.pages) == 2
    assert summary["new_candidates"] == 1 and summary["skipped_local"] == 1


def test_lookback_days_override_widens_the_window() -> None:
    portal = Portal(SITEMAP)
    portal_repo = FakeRepo()
    summary = crawl(portal, portal_repo, lookback_days=100000)
    assert "17605" in portal.pages
    assert summary["errors"] == 1 and portal_repo.seen_rows["17605"][0] == "error"  # a gone page is not retried nightly


def test_ids_bypass_discovery_and_recheck() -> None:
    portal = Portal(SITEMAP)
    repo = FakeRepo(targets=[RecheckTarget(CENTRAL_LUAT[0], None)])
    summary = crawl(portal, repo, ids=[CENTRAL_LUAT[0], LOCAL_QD[0]])
    assert not any(p.startswith("/sitemap") for p in portal.requests)
    assert portal.pages == [CENTRAL_LUAT[0], LOCAL_QD[0]]
    assert summary["new_candidates"] == 1 and summary["skipped_local"] == 1 and summary["rechecked"] == 0


def test_document_type_not_wanted_is_recorded_as_skipped_type() -> None:
    portal, repo = Portal(SITEMAP), FakeRepo()
    # Local pages are rejected as local first; swap the config to see the type rule fire.
    from dataclasses import replace
    config = replace(CONFIG, include_local=True, allowed_doc_types=("Luật",))
    run_crawl(client=portal.client(), repo=repo, store=FakeObjectStore(), config=config,
              today=TODAY, ids=[LOCAL_NQ[0], CENTRAL_LUAT[0]])
    assert repo.seen_rows[LOCAL_NQ[0]][0] == "skipped_type"
    assert CENTRAL_LUAT[0] in repo.candidates


def test_structural_parse_failure_records_error_and_writes_no_candidate() -> None:
    portal, repo, store = Portal(SITEMAP, broken={CENTRAL_VBHN[0]}), FakeRepo(), FakeObjectStore()
    summary = crawl(portal, repo, store)
    assert summary["errors"] == 1
    assert repo.seen_rows[CENTRAL_VBHN[0]][0] == "error"
    assert CENTRAL_VBHN[0] not in repo.candidates
    assert not any(k.startswith(f"crawl/{CENTRAL_VBHN[0]}") for k in store.contents)
    assert CENTRAL_LUAT[0] in repo.candidates  # the run carries on


def test_unparseable_article_text_is_an_error_not_a_partial_candidate(monkeypatch: pytest.MonkeyPatch) -> None:
    from rag.crawl import run as run_module
    from rag.ingest.parse import IngestFailure

    def boom(html: str):
        raise IngestFailure("no_articles_found", "no headings", {"cause": "html_no_articles"})

    monkeypatch.setattr(run_module, "parse_html", boom)
    repo, store = FakeRepo(), FakeObjectStore()
    summary = crawl(Portal(SITEMAP), repo, store)
    assert summary["errors"] == 2 and repo.candidates == {} and store.contents == {}


def test_dry_run_writes_nothing_but_reports_what_it_would_do() -> None:
    portal, repo, store = Portal(SITEMAP), FakeRepo(), FakeObjectStore()
    summary = crawl(portal, repo, store, dry_run=True)
    assert summary["dry_run"] is True and summary["new_candidates"] == 2 and summary["skipped_local"] == 2
    assert repo.candidates == {} and repo.seen_rows == {} and store.contents == {}


def test_recheck_touches_unchanged_and_refreshes_updated_candidates() -> None:
    updated = fetch_document(Portal([]).client(), CENTRAL_LUAT[0]).updated_at  # the page's real updatedDate
    repo = FakeRepo(targets=[
        RecheckTarget(CENTRAL_LUAT[0], updated),  # same updatedDate -> only last_checked_at moves
        RecheckTarget(CENTRAL_VBHN[0], None),  # portal now reports a date -> refreshed
    ])
    store = FakeObjectStore()
    summary = crawl(Portal([]), repo, store, recheck=5)
    assert repo.touched == [CENTRAL_LUAT[0]]
    assert summary["rechecked"] == 2 and summary["recheck_refreshed"] == 1
    assert set(repo.candidates) == {CENTRAL_VBHN[0]}


def test_recheck_limit_comes_from_config_and_can_be_zero() -> None:
    repo = FakeRepo(targets=[RecheckTarget(CENTRAL_LUAT[0], None)])
    assert crawl(Portal([]), repo, recheck=0)["rechecked"] == 0


def test_transient_page_failure_is_counted_but_not_recorded_as_seen() -> None:
    portal, repo = Portal(SITEMAP), FakeRepo()
    original = portal.handler

    def flaky(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith(CENTRAL_VBHN[0]):
            return httpx.Response(503)
        return original(request)

    client = PortalClient(CONFIG, transport=httpx.MockTransport(flaky), sleep=lambda s: None)
    summary = run_crawl(client=client, repo=repo, store=FakeObjectStore(), config=CONFIG, today=TODAY)
    assert summary["fetch_failures"] == 1 and CENTRAL_VBHN[0] not in repo.seen_rows


# ---------------------------------------------------------------- review fixes


def seed_stored(repo: FakeRepo, store: FakeObjectStore, portal_id: str, **changes: Any) -> Candidate:
    """Crawl one document so the repo + store hold its first version, then apply ``changes`` to the record."""
    crawl(Portal([]), repo, store, ids=[portal_id])
    stored = repo.candidates[portal_id]
    repo.candidates[portal_id] = replace(stored, **changes)
    return repo.candidates[portal_id]


def test_unchanged_candidate_uploads_nothing_new() -> None:
    repo, store = FakeRepo(), FakeObjectStore()
    seed_stored(repo, store, CENTRAL_LUAT[0])
    puts: list[str] = []
    original = store.put
    store.put = lambda path, data: (puts.append(path), original(path, data))[1]  # type: ignore[method-assign]
    summary = crawl(Portal([]), repo, store, ids=[CENTRAL_LUAT[0]])
    assert puts == [] and summary["unchanged"] == 1


def test_refresh_uploads_the_new_html_and_removes_the_previous_object() -> None:
    repo, store = FakeRepo(), FakeObjectStore()
    old = seed_stored(repo, store, CENTRAL_LUAT[0], content_sha256="0" * 64,
                      content_storage_path=f"crawl/{CENTRAL_LUAT[0]}/{'0' * 64}.html")
    store.put(old.content_storage_path, b"old html")
    summary = crawl(Portal([]), repo, store, ids=[CENTRAL_LUAT[0]])
    new = repo.candidates[CENTRAL_LUAT[0]]
    assert summary["refreshed"] == 1 and new.content_sha256 != "0" * 64  # hash change alone refreshes (C14)
    assert new.content_storage_path in store.contents
    assert old.content_storage_path not in store.contents


def test_a_failed_database_write_leaves_no_orphan_object() -> None:
    class Boom(FakeRepo):
        def upsert_candidate(self, candidate: Candidate, lastmod: date | None) -> str:
            raise RuntimeError("db down")

    store = FakeObjectStore()
    with pytest.raises(RuntimeError):
        crawl(Portal([]), Boom(), store, ids=[CENTRAL_LUAT[0]])
    assert store.contents == {}


def test_approved_candidates_are_not_uploaded_again() -> None:
    repo, store = FakeRepo(), FakeObjectStore()
    seed_stored(repo, store, CENTRAL_LUAT[0], content_sha256="0" * 64, content_storage_path="crawl/x/0.html")
    repo.existing_status[CENTRAL_LUAT[0]] = "approved"
    before = dict(store.contents)
    summary = crawl(Portal([]), repo, store, ids=[CENTRAL_LUAT[0]])
    assert summary["unchanged"] == 1 and store.contents == before


def test_missing_relations_do_not_block_the_candidate() -> None:
    portal = Portal(SITEMAP)
    original = portal.handler

    def no_diagram(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/legal-documents/diagram":
            return httpx.Response(500)
        return original(request)

    repo = FakeRepo()
    client = PortalClient(CONFIG, transport=httpx.MockTransport(no_diagram), sleep=lambda s: None)
    summary = run_crawl(client=client, repo=repo, store=FakeObjectStore(), config=CONFIG, today=TODAY)
    assert summary["new_candidates"] == 2 and summary["relations_failures"] == 2
    assert summary["fetch_failures"] == 0
    assert repo.candidates[CENTRAL_LUAT[0]].relations == {}
    assert repo.candidates[CENTRAL_LUAT[0]].suggested_domain == "hon_nhan_gia_dinh"  # keywords still work


def test_a_malformed_diagram_is_also_tolerated() -> None:
    portal = Portal(SITEMAP)
    original = portal.handler

    def bad_json(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/legal-documents/diagram":
            return httpx.Response(200, json={"data": "nope"})
        return original(request)

    repo = FakeRepo()
    client = PortalClient(CONFIG, transport=httpx.MockTransport(bad_json), sleep=lambda s: None)
    summary = run_crawl(client=client, repo=repo, store=FakeObjectStore(), config=CONFIG, today=TODAY,
                        ids=[CENTRAL_LUAT[0]])
    assert summary["new_candidates"] == 1 and summary["relations_failures"] == 1


def test_recheck_touches_failures_and_records_gone_pages() -> None:
    repo = FakeRepo(targets=[RecheckTarget("17605", None), RecheckTarget("1990-broken", None)])
    portal = Portal([], broken={"1990-broken"})
    summary = crawl(portal, repo, recheck=5)
    assert repo.touched == ["17605", "1990-broken"]  # every attempt moves last_checked_at
    assert summary["recheck_gone"] == 1 and summary["recheck_failures"] == 1
    assert repo.seen_rows["17605"][0] == "error" and repo.seen_rows["17605"][1]["status"] == 404


def test_recheck_dry_run_touches_nothing() -> None:
    repo = FakeRepo(targets=[RecheckTarget("17605", None)])
    crawl(Portal([]), repo, recheck=5, dry_run=True)
    assert repo.touched == [] and repo.seen_rows == {}


def test_recheck_refreshes_when_only_the_content_hash_differs() -> None:
    updated = fetch_document(Portal([]).client(), CENTRAL_LUAT[0]).updated_at
    repo = FakeRepo(targets=[RecheckTarget(CENTRAL_LUAT[0], updated, "f" * 64)])
    summary = crawl(Portal([]), repo, recheck=5)
    assert repo.touched == [] and summary["recheck_refreshed"] == 1


def test_a_failing_sitemap_index_is_reported_not_raised() -> None:
    client = PortalClient(CONFIG, transport=httpx.MockTransport(lambda r: httpx.Response(403)), sleep=lambda s: None)
    summary = run_crawl(client=client, repo=FakeRepo(), store=FakeObjectStore(), config=CONFIG, today=TODAY)
    assert summary["sitemap_failed"] == 1 and summary["discovered"] == 0 and summary["fetched"] == 0


def test_all_sitemap_shards_failing_is_reported_not_silent() -> None:
    portal = Portal(SITEMAP)
    original = portal.handler

    def shards_down(request: httpx.Request) -> httpx.Response:
        if request.url.path.startswith("/sitemaps/"):
            return httpx.Response(404)
        return original(request)

    client = PortalClient(CONFIG, transport=httpx.MockTransport(shards_down), sleep=lambda s: None)
    summary = run_crawl(client=client, repo=FakeRepo(), store=FakeObjectStore(), config=CONFIG, today=TODAY)
    assert summary["sitemap_failed"] == 1 and summary["discovered"] == 0 and summary["fetched"] == 0
