"""Polite client (rate limit, retry, download guard) and sitemap parsing, all offline."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import httpx
import pytest

from config.crawl import load_crawl_config
from adapters.portal.client import HttpxPortalClient as PortalClient
from rag.crawl.ports import ForbiddenUrl, PortalHttpError
from rag.crawl.sitemap import iter_sitemap, parse_index, parse_shard

FIXTURES = Path(__file__).parent / "fixtures" / "crawl"
CONFIG = load_crawl_config()


class Clock:
    """Virtual time: sleeping advances the monotonic clock."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds

    def monotonic(self) -> float:
        return self.now


def make_client(handler, clock: Clock | None = None):
    clock = clock or Clock()
    client = PortalClient(
        CONFIG, transport=httpx.MockTransport(handler), sleep=clock.sleep, monotonic=clock.monotonic
    )
    return client, clock


def test_requests_are_spaced_by_the_politeness_interval() -> None:
    client, clock = make_client(lambda request: httpx.Response(200, text="ok"))
    for _ in range(3):
        client.get_text("https://phapluat.gov.vn/legal-documents/1")
    assert clock.sleeps == [1.0, 1.0]


def test_generic_user_agent_and_accept_header_are_sent() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"ok": True})

    client, _ = make_client(handler)
    assert client.get_json("https://phapluat.gov.vn/api/legal-documents/diagram?docGUId=1") == {"ok": True}
    assert seen[0].headers["user-agent"] == CONFIG.user_agent
    assert seen[0].headers["accept"] == "application/json"


def test_retries_429_and_5xx_with_exponential_backoff_then_succeeds() -> None:
    statuses = iter([429, 503, 200])
    client, clock = make_client(lambda r: httpx.Response(next(statuses), text="done"))
    assert client.get_text("https://phapluat.gov.vn/x") == "done"
    # backoff 2s then 4s (the 1s interval is already covered by those waits)
    assert [s for s in clock.sleeps if s >= 2] == [2.0, 4.0]


def test_retry_after_header_is_honoured_and_capped() -> None:
    answers = iter([httpx.Response(429, headers={"Retry-After": "500"}), httpx.Response(200, text="ok")])
    client, clock = make_client(lambda r: next(answers))
    client.get_text("https://phapluat.gov.vn/x")
    assert 60.0 in clock.sleeps


def test_timeouts_are_retried_and_exhaustion_raises() -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        raise httpx.ReadTimeout("slow", request=request)

    client, _ = make_client(handler)
    with pytest.raises(PortalHttpError, match="gave up after 4 attempts"):
        client.get_text("https://phapluat.gov.vn/x")
    assert len(calls) == CONFIG.max_attempts


def test_non_retryable_status_fails_immediately() -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(404, text="nope")

    client, _ = make_client(handler)
    with pytest.raises(PortalHttpError) as info:
        client.get_text("https://phapluat.gov.vn/x")
    assert info.value.status == 404 and len(calls) == 1


@pytest.mark.parametrize(
    "url",
    [
        "https://phapluat.gov.vn/api/legal-documents/download?id=1",
        "https://phapluat.gov.vn/api/legal-documents/download",
        "https://phapluat.gov.vn/API/legal-documents/Download/x",
    ],
)
def test_download_endpoint_is_never_requested(url: str) -> None:
    calls = []
    client, _ = make_client(lambda r: calls.append(r) or httpx.Response(200))
    with pytest.raises(ForbiddenUrl):
        client.get_text(url)
    assert calls == []


def test_portal_ids_are_validated_before_building_urls() -> None:
    client, _ = make_client(lambda r: httpx.Response(200))
    assert client.page_url("36870").endswith("/legal-documents/36870")
    assert client.diagram_url("e0da9b90-7ea6").endswith("docGUId=e0da9b90-7ea6")
    for bad in ("../api/legal-documents/download", "a b", "x?y=1", ""):
        with pytest.raises(ValueError):
            client.page_url(bad)


def test_sitemap_index_lists_only_legal_shards() -> None:
    shards = parse_index((FIXTURES / "sitemap_index.xml").read_text(encoding="utf-8"))
    assert shards == [
        "https://phapluat.gov.vn/sitemaps/legal-1.xml",
        "https://phapluat.gov.vn/sitemaps/legal-2.xml",
    ]


def test_sitemap_shard_yields_ids_and_lastmod_for_numeric_and_uuid_ids() -> None:
    entries = parse_shard((FIXTURES / "sitemap_legal_sample.xml").read_text(encoding="utf-8"))
    assert entries[0] == ("17605", date(2005, 1, 5))
    assert ("ec030ac0-fde0-11f1-87cc-bdcd2298f38a", date(2026, 12, 22)) in entries
    assert len(entries) == 4


def test_iter_sitemap_skips_a_shard_that_keeps_failing() -> None:
    index = (FIXTURES / "sitemap_index.xml").read_text(encoding="utf-8")
    shard = (FIXTURES / "sitemap_legal_sample.xml").read_text(encoding="utf-8")

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/sitemap.xml":
            return httpx.Response(200, text=index)
        if path.endswith("legal-1.xml"):
            return httpx.Response(404, text="Not found")
        return httpx.Response(200, text=shard)

    client, _ = make_client(handler)
    ids = [portal_id for portal_id, _ in iter_sitemap(client)]
    assert len(ids) == 4 and ids[0] == "17605"


@pytest.mark.parametrize(
    "url",
    [
        "http://phapluat.gov.vn/sitemaps/legal-1.xml",  # not https
        "https://evil.example.com/sitemaps/legal-1.xml",  # another host
        "https://phapluat.gov.vn.evil.example.com/x",  # look-alike host
        "https://phapluat.gov.vn:8443/x",  # another port
        "file:///etc/passwd",
    ],
)
def test_only_https_on_the_portal_host_is_requested(url: str) -> None:
    calls = []
    client, _ = make_client(lambda r: calls.append(r) or httpx.Response(200, text="x"))
    with pytest.raises(ForbiddenUrl):
        client.get_text(url)
    assert calls == []


def test_a_sitemap_shard_off_the_portal_host_is_skipped_not_fetched() -> None:
    index = (
        '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        "<sitemap><loc>https://evil.example.com/sitemaps/legal-1.xml</loc></sitemap>"
        "<sitemap><loc>https://phapluat.gov.vn/sitemaps/legal-2.xml</loc></sitemap></sitemapindex>"
    )
    shard = (FIXTURES / "sitemap_legal_sample.xml").read_text(encoding="utf-8")
    hosts: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        hosts.append(request.url.host)
        return httpx.Response(200, text=index if request.url.path == "/sitemap.xml" else shard)

    client, _ = make_client(handler)
    assert len([i for i, _ in iter_sitemap(client)]) == 4
    assert set(hosts) == {"phapluat.gov.vn"}


def test_all_shards_failing_raises_sitemap_unavailable() -> None:
    from rag.crawl.sitemap import SitemapUnavailable

    index = (FIXTURES / "sitemap_index.xml").read_text(encoding="utf-8")
    client, _ = make_client(
        lambda r: httpx.Response(200, text=index) if r.url.path == "/sitemap.xml" else httpx.Response(404)
    )
    with pytest.raises(SitemapUnavailable):
        list(iter_sitemap(client))


def test_a_failing_sitemap_index_raises_sitemap_unavailable() -> None:
    from rag.crawl.sitemap import SitemapUnavailable

    client, _ = make_client(lambda r: httpx.Response(403))
    with pytest.raises(SitemapUnavailable):
        list(iter_sitemap(client))


def test_response_byte_caps_apply_per_kind_and_are_not_retried(monkeypatch) -> None:
    import adapters.portal.client as client_module

    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(200, content=b"x" * 100)

    client, _ = make_client(handler)
    monkeypatch.setattr(client_module, "MAX_PAGE_BYTES", 50)
    with pytest.raises(PortalHttpError, match="larger than"):
        client.get_text("https://phapluat.gov.vn/legal-documents/1")
    monkeypatch.setattr(client_module, "MAX_SITEMAP_BYTES", 50)
    with pytest.raises(PortalHttpError, match="larger than"):
        client.get_text("https://phapluat.gov.vn/sitemap.xml", accept="application/xml")
    monkeypatch.setattr(client_module, "MAX_JSON_BYTES", 50)
    with pytest.raises(PortalHttpError, match="larger than"):
        client.get_json("https://phapluat.gov.vn/api/legal-documents/diagram?docGUId=1")
    assert len(calls) == 3  # one request each: an oversized answer is not retried
    monkeypatch.setattr(client_module, "MAX_PAGE_BYTES", 1000)
    assert len(client.get_text("https://phapluat.gov.vn/legal-documents/1")) == 100


def test_the_declared_content_length_is_checked_before_reading(monkeypatch) -> None:
    import adapters.portal.client as client_module

    monkeypatch.setattr(client_module, "MAX_PAGE_BYTES", 10)
    client, _ = make_client(lambda r: httpx.Response(200, content=b"x" * 5, headers={"Content-Length": "999"}))
    with pytest.raises(PortalHttpError, match="larger than"):
        client.get_text("https://phapluat.gov.vn/legal-documents/1")


def test_non_json_body_is_a_portal_http_error() -> None:
    client, _ = make_client(lambda r: httpx.Response(200, text="<html>"))
    with pytest.raises(PortalHttpError, match="not JSON"):
        client.get_json("https://phapluat.gov.vn/api/legal-documents/diagram?docGUId=1")
