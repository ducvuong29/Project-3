"""httpx adapter of the ``PortalClient`` port: polite HTTP client for phapluat.gov.vn.

At most one request per ``min_interval`` seconds, a generic User-Agent, retry with exponential
backoff on 429 / 5xx / timeouts / connection errors, and a hard refusal of the download
endpoint that robots.txt disallows (``/api/legal-documents/download``).
"""
from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit

import httpx

from config.crawl import CrawlConfig
from rag.crawl.ports import FORBIDDEN_PATH_PREFIX, ForbiddenUrl, PortalHttpError, check_portal_id

logger = logging.getLogger(__name__)

RETRY_STATUSES = frozenset({429}) | frozenset(range(500, 600))
MAX_RETRY_AFTER_SECONDS = 60.0
# Response byte caps, enforced while streaming so a hostile or broken answer cannot fill memory.
MAX_PAGE_BYTES = 20 * 1024 * 1024
MAX_SITEMAP_BYTES = 50 * 1024 * 1024
MAX_JSON_BYTES = 5 * 1024 * 1024
XML_ACCEPT = "application/xml"


class HttpxPortalClient:
    def __init__(
        self,
        config: CrawlConfig,
        *,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._config = config
        self._base = config.base_url.rstrip("/")
        self._http = httpx.Client(
            headers={"User-Agent": config.user_agent},
            timeout=config.timeout_seconds,
            transport=transport,
        )
        self._sleep = sleep
        self._monotonic = monotonic
        self._last_request: float | None = None

    def __enter__(self) -> "HttpxPortalClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._http.close()

    # --- URL helpers -----------------------------------------------------------------
    def page_url(self, portal_id: str) -> str:
        return f"{self._base}/legal-documents/{check_portal_id(portal_id)}"

    def diagram_url(self, portal_id: str) -> str:
        return f"{self._base}/api/legal-documents/diagram?docGUId={check_portal_id(portal_id)}"

    def sitemap_url(self, name: str = "sitemap.xml") -> str:
        return f"{self._base}/{name}" if not name.startswith("http") else name

    # --- requests --------------------------------------------------------------------
    def get_text(self, url: str, *, accept: str = "text/html") -> str:
        limit = MAX_SITEMAP_BYTES if accept == XML_ACCEPT else MAX_PAGE_BYTES
        body, encoding = self._get(url, accept, limit)
        return body.decode(encoding, errors="replace")

    def get_json(self, url: str) -> Any:
        body, encoding = self._get(url, "application/json", MAX_JSON_BYTES)
        try:
            return json.loads(body.decode(encoding))
        except ValueError as exc:
            raise PortalHttpError(url, 200, "response is not JSON") from exc

    def _check_url(self, url: str) -> None:
        """Only https on the configured portal host; never the download endpoint (robots.txt)."""
        parts = urlsplit(url)
        base = urlsplit(self._base)
        if parts.scheme != "https" or (parts.hostname or "") != (base.hostname or "") or parts.port not in (None, 443):
            raise ForbiddenUrl(f"{url}: not an https URL on {base.hostname}")
        if parts.path.lower().startswith(FORBIDDEN_PATH_PREFIX):
            raise ForbiddenUrl(f"{url}: disallowed by robots.txt")

    def _get(self, url: str, accept: str, max_bytes: int) -> tuple[bytes, str]:
        self._check_url(url)
        attempts = self._config.max_attempts
        for attempt in range(1, attempts + 1):
            self._wait_turn()
            retry_after: float | None = None
            try:
                with self._http.stream("GET", url, headers={"Accept": accept}) as response:
                    if response.status_code == 200:
                        return _read_capped(url, response, max_bytes), response.encoding or "utf-8"
                    if response.status_code not in RETRY_STATUSES:
                        raise PortalHttpError(url, response.status_code, f"HTTP {response.status_code}")
                    failure = f"HTTP {response.status_code}"
                    retry_after = _retry_after(response)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                failure = f"{type(exc).__name__}"
            if attempt == attempts:
                raise PortalHttpError(url, None, f"gave up after {attempts} attempts ({failure})")
            delay = retry_after if retry_after is not None else self._config.backoff_seconds * 2 ** (attempt - 1)
            logger.warning("crawl: %s on %s; retry %d/%d in %.1fs", failure, url, attempt, attempts - 1, delay)
            self._sleep(delay)
        raise AssertionError("unreachable")  # pragma: no cover

    def _wait_turn(self) -> None:
        now = self._monotonic()
        if self._last_request is not None:
            remaining = self._config.min_interval_seconds - (now - self._last_request)
            if remaining > 0:
                self._sleep(remaining)
                now = self._monotonic()
        self._last_request = now


def _read_capped(url: str, response: httpx.Response, max_bytes: int) -> bytes:
    """The body, refusing (without retry) anything larger than ``max_bytes``."""
    declared = response.headers.get("Content-Length", "")
    if declared.isdigit() and int(declared) > max_bytes:
        raise PortalHttpError(url, None, f"response larger than {max_bytes} bytes")
    chunks: list[bytes] = []
    size = 0
    for chunk in response.iter_bytes():
        size += len(chunk)
        if size > max_bytes:
            raise PortalHttpError(url, None, f"response larger than {max_bytes} bytes")
        chunks.append(chunk)
    return b"".join(chunks)


def _retry_after(response: httpx.Response) -> float | None:
    raw = response.headers.get("Retry-After", "")
    try:
        return min(max(float(raw), 0.0), MAX_RETRY_AFTER_SECONDS)
    except ValueError:
        return None
