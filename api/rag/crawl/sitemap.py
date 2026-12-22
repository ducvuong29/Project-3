"""Sitemap discovery: ``sitemap.xml`` -> ``sitemaps/legal-N.xml`` -> (portal id, lastmod).

``<lastmod>`` is the document's issue date, not its update date, and the shards are not
globally ordered, so discovery reads every legal shard and filters by lastmod.
"""
from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from datetime import date

from .ports import ForbiddenUrl, PortalClient, PortalHttpError

logger = logging.getLogger(__name__)

_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
_LEGAL_SHARD = re.compile(r"/sitemaps/legal-\d+\.xml$")
_LEGAL_DOC = re.compile(r"/legal-documents/([^/?#]+)$")


def parse_index(xml: str) -> list[str]:
    """URLs of the ``legal-N.xml`` shards listed in the sitemap index."""
    root = ET.fromstring(xml)
    locs = (el.text.strip() for el in root.iterfind("sm:sitemap/sm:loc", _NS) if el.text)
    return [loc for loc in locs if _LEGAL_SHARD.search(loc)]


def parse_shard(xml: str) -> list[tuple[str, date | None]]:
    """``(portal_id, lastmod)`` for every legal document URL of one shard."""
    root = ET.fromstring(xml)
    out: list[tuple[str, date | None]] = []
    for url in root.iterfind("sm:url", _NS):
        loc = url.findtext("sm:loc", default="", namespaces=_NS).strip()
        match = _LEGAL_DOC.search(loc)
        if not match:
            continue
        raw = url.findtext("sm:lastmod", default="", namespaces=_NS).strip()
        try:
            lastmod = date.fromisoformat(raw[:10]) if raw else None
        except ValueError:
            lastmod = None
        out.append((match.group(1), lastmod))
    return out


class SitemapUnavailable(Exception):
    """The sitemap index or every legal shard failed: the run found nothing because it could not look, not because
    there is nothing new."""


def iter_sitemap(client: PortalClient) -> Iterator[tuple[str, date | None]]:
    """Every legal document in the sitemap. A shard that fails is logged and skipped; when
    all of them fail (and there were some), or the index itself cannot be read,
    :class:`SitemapUnavailable` is raised.
    A shard URL off the portal host or not https is refused by the client (``ForbiddenUrl``)."""
    try:
        shards = parse_index(client.get_text(client.sitemap_url(), accept="application/xml"))
    except (PortalHttpError, ForbiddenUrl, ET.ParseError) as exc:
        raise SitemapUnavailable(f"sitemap index unreadable: {exc}") from exc
    failed = 0
    for shard in shards:
        try:
            entries = parse_shard(client.get_text(shard, accept="application/xml"))
        except (PortalHttpError, ForbiddenUrl, ET.ParseError) as exc:
            logger.warning("crawl: skipping sitemap shard %s: %s", shard, exc)
            failed += 1
            continue
        yield from entries
    if shards and failed == len(shards):
        raise SitemapUnavailable(f"all {failed} sitemap shard(s) failed")
