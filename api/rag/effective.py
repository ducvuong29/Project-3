"""Canonical effective-status rule for documents (AD-18).

The status of a Document at a date is computed from its dates, never stored (AD-13) and
never from the manifest ``role`` column (AD-14):

    in force on D  <=>  effective_date <= D and (expiry_date is NULL or D <= expiry_date)

``expiry_date`` is the last day in force. ``replaced_by`` never changes the answer: legal
succession leaves both documents usable, so only the dates decide.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from enum import StrEnum
from zoneinfo import ZoneInfo

__all__ = ["effective_status_at", "today_ict", "EffectiveStatus"]

# ICT is UTC+07:00 and has no daylight saving. Windows has no system tz database, so the
# pinned ``tzdata`` package is the fallback that supplies this zone there; images with a
# system zone database resolve it from that instead.
_ICT = ZoneInfo("Asia/Ho_Chi_Minh")


class EffectiveStatus(StrEnum):
    """The only three outcomes of the AD-18 rule; there is no ``unknown`` in product code."""

    not_yet_in_force = "not_yet_in_force"
    in_force = "in_force"
    replaced_repealed = "replaced_repealed"


def effective_status_at(effective_date: date, expiry_date: date | None, d: date) -> EffectiveStatus:
    """Return the effective status of a document on ``d`` (AD-18).

    ``expiry_date`` is the last day in force, inclusive. Raises ``ValueError`` when
    ``expiry_date`` precedes ``effective_date`` (the DB CHECK in migration 0005 mirrors it).
    """
    if expiry_date is not None and expiry_date < effective_date:
        raise ValueError(
            f"expiry_date {expiry_date.isoformat()} precedes effective_date {effective_date.isoformat()}"
        )
    if d < effective_date:
        return EffectiveStatus.not_yet_in_force
    if expiry_date is not None and d > expiry_date:
        return EffectiveStatus.replaced_repealed
    return EffectiveStatus.in_force


def today_ict(now: datetime | None = None) -> date:
    """Return "today" in Asia/Ho_Chi_Minh (ICT) from an injectable clock.

    ``now`` must be timezone-aware (default: the current UTC time). A naive datetime raises
    ``ValueError`` because the machine-local zone would silently shift "today" off ICT.
    """
    if now is None:
        now = datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware; a naive datetime has no unambiguous ICT date")
    return now.astimezone(_ICT).date()
