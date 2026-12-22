"""suggested_domain: keyword rules first, else relation to a corpus law, else ``khac``.

Keywords go first because a law often cites documents of another domain (the Marriage and Family
Law cites the Civil Code); relations are only the fallback for titles without a keyword hit.

The portal's own ``documentFields`` is unreliable ("Chưa phân loại" for the Civil Code), so it
is kept as data but never used here.
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping
from typing import Any

from config.crawl import CrawlConfig
from rag.text import nfc

FALLBACK_DOMAIN = "khac"
_LAW_NUMBER = re.compile(r"\d+/\d{4}/[A-ZĐ0-9-]+")


def _outgoing_names(relations: Mapping[str, Any]) -> list[str]:
    """Names of the documents this one points at (``documentNamesByType``); incoming citers are noise."""
    names: list[str] = []
    groups = relations.get("documentNamesByType")
    if isinstance(groups, dict):
        for items in groups.values():
            if isinstance(items, list):
                names.extend(str(i["name"]) for i in items if isinstance(i, dict) and i.get("name"))
    return names


def domain_from_relations(relations: Mapping[str, Any], law_domains: Mapping[str, str]) -> str | None:
    """The most common domain among related documents whose số hiệu is a live corpus ``law_id``."""
    known = {nfc(law_id).upper(): domain for law_id, domain in law_domains.items()}
    votes: Counter[str] = Counter()
    for name in _outgoing_names(relations):
        for number in _LAW_NUMBER.findall(nfc(name).upper()):
            if number in known:
                votes[known[number]] += 1
    return votes.most_common(1)[0][0] if votes else None


def domain_from_keywords(title: str, abstract: str, config: CrawlConfig) -> str | None:
    """Highest keyword score (title hits weigh ``config.title_weight``, abstract 1); ties go to the earlier domain."""
    title_text, abstract_text = nfc(title).lower(), nfc(abstract).lower()
    best: tuple[int, str] | None = None
    for domain, words in config.domain_keywords.items():
        score = sum(
            (config.title_weight if word in title_text else 0) + (1 if word in abstract_text else 0)
            for word in (nfc(w).lower() for w in words)
        )
        if score > 0 and (best is None or score > best[0]):
            best = (score, domain)
    return best[1] if best else None


def suggest_domain(
    title: str,
    abstract: str,
    relations: Mapping[str, Any],
    law_domains: Mapping[str, str],
    config: CrawlConfig,
) -> str:
    return (
        domain_from_keywords(title, abstract, config)
        or domain_from_relations(relations, law_domains)
        or FALLBACK_DOMAIN
    )
