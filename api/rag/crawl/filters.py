"""Which portal documents the crawler wants: central-level legal texts of allowed types.

Central vs local (evidence from live samples, 2026-12): central documents carry
``organization.orgType == "0"`` (Quốc hội / Bộ Tư pháp, Ngân hàng Nhà nước); every provincial
HĐND/UBND document carries ``"1"`` or, for some (Đà Nẵng), no ``orgType`` but an issuing agency
starting with HĐND / UBND. A local agency name always wins; when ``orgType`` is absent and the
agency does not say, a ``-HĐND``/``-UBND`` suffix in the số hiệu decides.
"""
from __future__ import annotations

import re

from config.crawl import CrawlConfig
from rag.text import nfc

from .portal import PortalDocument

_LOCAL_AGENCY = re.compile(
    r"^(?:CT\s+|Chủ tịch\s+)?(?:HĐND|UBND|Hội đồng nhân dân|Ủy ban nhân dân|Uỷ ban nhân dân)\b",
    re.IGNORECASE,
)
_LOCAL_DOC_NUM = re.compile(r"[-/](?:HĐND|UBND|CTUBND)\b", re.IGNORECASE)


def is_central(doc: PortalDocument) -> bool:
    """True for a central-level document (False for provincial / municipal / commune)."""
    if _LOCAL_AGENCY.match(nfc(doc.agency_name or "")):
        return False
    if doc.org_type == "1":
        return False
    if doc.org_type == "0":
        return True
    return not _LOCAL_DOC_NUM.search(nfc(doc.law_id))


def is_allowed_type(doc: PortalDocument, config: CrawlConfig) -> bool:
    """True when ``docType.name`` is an allowed type and any agency rule for it holds."""
    name = nfc(doc.doc_type_name or "").casefold()
    allowed = {nfc(t).casefold() for t in config.allowed_doc_types}
    if name not in allowed:
        return False
    for type_name, pattern in config.doc_type_agency_rules.items():
        if nfc(type_name).casefold() == name:
            return re.search(pattern, nfc(doc.agency_name or ""), re.IGNORECASE) is not None
    return True
