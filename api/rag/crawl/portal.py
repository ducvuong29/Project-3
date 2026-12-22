"""Parse a phapluat.gov.vn document page (Next.js App Router) into metadata + full-text HTML.

The page embeds the React Server Components "flight" stream as ``self.__next_f.push([1,"..."])``
chunks. Concatenated and JSON-unescaped they hold the document object (it starts at
``{"id":"<id>","docType"``) and the full text as an RSC text row ``<ref>:T<hex utf8 byte
length>,<html>``; the document's ``documentContent.content`` is ``"$<ref>"``. The text row is
not newline-prefixed, so it is matched with a look-behind instead of a line anchor.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any

FLIGHT_RE = re.compile(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', re.S)
_ICT = timezone(timedelta(hours=7))


class PortalParseError(Exception):
    """The page does not have the expected structure (a structural failure, never transient)."""


def flight_payload(page: str) -> str:
    """Concatenate the Next.js flight chunks embedded in the page."""
    try:
        return "".join(json.loads('"' + chunk + '"') for chunk in FLIGHT_RE.findall(page))
    except ValueError as exc:  # JSONDecodeError / bad escape: a structural failure, not a crash
        raise PortalParseError(f"flight chunk is not valid JSON: {exc}") from exc


def rsc_text_row(flight: str, ref: str) -> str:
    """Body of RSC text row ``ref`` (``<ref>:T<hex byte length>,<text>``), '' when absent."""
    match = re.search(r"(?<![0-9a-zA-Z])" + re.escape(ref) + r":T([0-9a-f]+),", flight)
    if not match:
        return ""
    length = int(match.group(1), 16)
    return flight[match.end():].encode("utf-8")[:length].decode("utf-8", "ignore")


def _name(value: Any) -> str | None:
    name = value.get("name") if isinstance(value, dict) else value
    return str(name) if name else None


def _day(value: Any) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


@dataclass(frozen=True)
class PortalDocument:
    """One portal document: raw metadata (without the content reference) and the full-text HTML."""

    portal_id: str
    meta: dict[str, Any]
    content_html: str

    @property
    def law_id(self) -> str:
        return str(self.meta["docNum"]).strip()

    @property
    def title(self) -> str:
        return str(self.meta.get("title") or self.law_id).strip()

    @property
    def abstract(self) -> str:
        return str(self.meta.get("docAbs") or "").strip()

    @property
    def doc_type_name(self) -> str | None:
        return _name(self.meta.get("docType"))

    @property
    def agency_name(self) -> str | None:
        return str(self.meta["agencyName"]).strip() if self.meta.get("agencyName") else None

    @property
    def org_type(self) -> str | None:
        org = self.meta.get("organization")
        value = org.get("orgType") if isinstance(org, dict) else None
        return None if value is None else str(value)

    @property
    def eff_status(self) -> str | None:
        return _name(self.meta.get("effStatus"))

    @property
    def issue_date(self) -> date | None:
        return _day(self.meta.get("issueDate"))

    @property
    def effective_date(self) -> date | None:
        return _day(self.meta.get("effFrom"))

    @property
    def expiry_date(self) -> date | None:
        return _day(self.meta.get("effTo"))

    @property
    def portal_fields(self) -> list[dict[str, Any]]:
        fields = self.meta.get("documentFields")
        return [f for f in fields if isinstance(f, dict)] if isinstance(fields, list) else []

    @property
    def updated_at(self) -> datetime | None:
        """``updatedDate`` is a naive local timestamp; the portal runs on Vietnam time (ICT)."""
        raw = self.meta.get("updatedDate")
        if not raw:
            return None
        try:
            parsed = datetime.fromisoformat(str(raw))
        except ValueError:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=_ICT)


def parse_page(page: str, portal_id: str) -> PortalDocument:
    """Extract the document object and its full-text HTML; raise :class:`PortalParseError`."""
    flight = flight_payload(page)
    start = flight.find('{"id":"%s","docType"' % portal_id)
    if start < 0:
        raise PortalParseError(f"{portal_id}: document object not found in page")
    try:
        meta, _ = json.JSONDecoder().raw_decode(flight, start)
    except json.JSONDecodeError as exc:
        raise PortalParseError(f"{portal_id}: document object is not valid JSON: {exc}") from exc
    if not str(meta.get("docNum") or "").strip():
        raise PortalParseError(f"{portal_id}: document has no docNum")
    ref = (meta.get("documentContent") or {}).get("content", "")
    content = rsc_text_row(flight, ref[1:]) if isinstance(ref, str) and ref.startswith("$") else ""
    if not content.strip():
        raise PortalParseError(f"{portal_id}: full-text content row not found")
    meta = {key: value for key, value in meta.items() if key != "documentContent"}
    return PortalDocument(portal_id=portal_id, meta=meta, content_html=content)


def relations_from_diagram(payload: Any) -> dict[str, Any]:
    """The diagram's ``data`` object (outgoing ``documentNamesByType`` + incoming ``...BySource``).

    The relation codes are not documented, so the raw structure is kept for the admin to read.
    """
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict):
        raise PortalParseError("diagram response has no data object")
    return data
