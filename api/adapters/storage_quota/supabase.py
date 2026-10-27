"""Supabase platform storage-usage probe for the ``StorageQuota`` port (Story 2.6a).

Supabase Storage exposes no per-bucket usage endpoint; the platform's Management API
``GET /v1/projects/{ref}/usage`` reports byte usage and limit per resource (the
``storageSize`` entry). The response schema is lightly documented and has changed, so the
parser is tolerant: it scans for ``storageSize``/``storage_size`` (or a ``storage`` object
carrying usage+limit) and accepts numeric or numeric-string values. Anything it cannot
read means "not full" — the caller fails open, so a probe outage never blocks uploads.
"""
from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

import httpx

from rag.ports import StorageQuotaUnavailable

MANAGEMENT_API = "https://api.supabase.com"
USAGE_PATH = "/v1/projects/{ref}/usage"
PROBE_TIMEOUT_SECONDS = 5.0


def project_ref(supabase_url: str) -> str | None:
    """The project ref from ``https://<ref>.supabase.co``; None for a local URL."""
    host = urlsplit(supabase_url).hostname or ""
    if not host.endswith(".supabase.co"):
        return None
    ref = host.removesuffix(".supabase.co")
    return ref or None


def connect(
    supabase_url: str, access_token: str, *, http_get: Any = None
) -> "SupabaseStorageQuota":
    return SupabaseStorageQuota(
        project_ref(supabase_url), access_token, http_get=http_get
    )


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None


def _first_number(entry: dict[str, Any], names: tuple[str, ...]) -> float | None:
    for name in names:
        number = _number(entry.get(name))
        if number is not None:
            return number
    return None


def _storage_entry(payload: Any) -> dict[str, Any] | None:
    """Find the storage usage record in a Management API usage response."""
    if isinstance(payload, dict):
        for key, value in payload.items():
            if key in ("storageSize", "storage_size") and isinstance(value, dict):
                return value
        for key, value in payload.items():
            if (
                key == "storage"
                and isinstance(value, dict)
                and any(name in value for name in ("usage", "used", "size", "value"))
            ):
                return value
        for value in payload.values():
            found = _storage_entry(value)
            if found is not None:
                return found
    elif isinstance(payload, list):
        for value in payload:
            found = _storage_entry(value)
            if found is not None:
                return found
    return None


def storage_bytes(payload: Any) -> tuple[float | None, float | None]:
    """``(used, limit)`` bytes from a usage response, or ``(None, None)``."""
    entry = _storage_entry(payload)
    if entry is None:
        return None, None
    used = _first_number(entry, ("usage", "used", "size", "value"))
    limit = _first_number(entry, ("limit", "capacity", "quota"))
    return used, limit


class SupabaseStorageQuota:
    def __init__(
        self,
        ref: str | None,
        access_token: str,
        *,
        http_get: Any = None,
        base_url: str = MANAGEMENT_API,
    ) -> None:
        self._ref = ref
        self._token = access_token
        self._http_get = http_get
        self._base_url = base_url

    def is_full(self) -> bool:
        if not self._ref or not self._token:
            raise StorageQuotaUnavailable("SUPABASE_ACCESS_TOKEN or project ref is missing")
        get = self._http_get or httpx.get
        try:
            response = get(
                f"{self._base_url}{USAGE_PATH.format(ref=self._ref)}",
                headers={"Authorization": f"Bearer {self._token}"},
                timeout=PROBE_TIMEOUT_SECONDS,
            )
            if response.status_code != 200:
                raise StorageQuotaUnavailable(
                    f"usage probe returned HTTP {response.status_code}"
                )
            payload = response.json()
        except StorageQuotaUnavailable:
            raise
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise StorageQuotaUnavailable(f"{type(exc).__name__}: {exc}") from exc
        used, limit = storage_bytes(payload)
        if used is None or limit is None or limit <= 0:
            return False
        return used >= limit
