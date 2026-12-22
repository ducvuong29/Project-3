"""Port for the portal HTTP client plus its errors (the httpx adapter lives in ``adapters/portal``)."""
from __future__ import annotations

import re
from typing import Any, Protocol

FORBIDDEN_PATH_PREFIX = "/api/legal-documents/download"  # robots.txt: never requested
_PORTAL_ID = re.compile(r"^[A-Za-z0-9_-]+$")


class ForbiddenUrl(ValueError):
    """The URL is disallowed by robots.txt; no request is sent."""


class PortalHttpError(Exception):
    """The portal answered with a non-retryable status, or retries were exhausted."""

    def __init__(self, url: str, status: int | None, reason: str) -> None:
        super().__init__(f"{url}: {reason}")
        self.url = url
        self.status = status


def check_portal_id(portal_id: str) -> str:
    if not _PORTAL_ID.match(portal_id):
        raise ValueError(f"invalid portal id {portal_id!r}")
    return portal_id


class PortalClient(Protocol):
    """Polite portal access: rate limit, retry and the download guard are the adapter's job."""

    def page_url(self, portal_id: str) -> str: ...

    def diagram_url(self, portal_id: str) -> str: ...

    def sitemap_url(self, name: str = "sitemap.xml") -> str: ...

    def get_text(self, url: str, *, accept: str = "text/html") -> str: ...

    def get_json(self, url: str) -> Any: ...
