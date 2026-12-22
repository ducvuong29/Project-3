"""Supabase Storage adapter for the ``ObjectStore`` port. The only module that imports
``supabase`` / ``storage3`` (guarded by ``tests/test_boundary.py``).

``storage3`` lists one folder level per call, paged by ``limit``/``offset``; folders come back
with ``id: None``. The port returns full paths so callers can hand them straight to ``remove``.
"""
from __future__ import annotations

import mimetypes
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any

import httpx
from storage3.exceptions import StorageException

from rag.ports import ObjectStoreUnavailable, StoredObject

PAGE_SIZE = 100
REMOVE_BATCH = 100


def connect(url: str, service_role_key: str, bucket: str) -> "SupabaseObjectStore":
    from supabase import create_client

    return SupabaseObjectStore(create_client(url, service_role_key).storage.from_(bucket))


@contextmanager
def _mapped_errors() -> Iterator[None]:
    try:
        yield
    except (StorageException, httpx.HTTPError) as exc:
        raise ObjectStoreUnavailable(f"{type(exc).__name__}: {' '.join(str(exc).split())}") from exc


def _parse_time(raw: str) -> datetime:
    parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


class SupabaseObjectStore:
    def __init__(self, bucket_api: Any) -> None:
        """``bucket_api`` is ``client.storage.from_(bucket)`` (or a stub with ``list``/``remove``)."""
        self._bucket = bucket_api

    def list(self, prefix: str) -> list[StoredObject]:
        folder = prefix.strip("/")
        seen: set[str] = set()
        out: list[StoredObject] = []
        offset = 0
        with _mapped_errors():
            while True:
                page = self._bucket.list(
                    folder,
                    {"limit": PAGE_SIZE, "offset": offset, "sortBy": {"column": "created_at", "order": "asc"}},
                )
                for entry in page:
                    name, created = entry.get("name"), entry.get("created_at")
                    if entry.get("id") is None or not name or not created:
                        continue  # folder entry, or no age to judge by
                    full = f"{folder}/{name}" if folder else name
                    if full in seen:
                        continue
                    seen.add(full)
                    out.append(StoredObject(full, _parse_time(created)))
                if len(page) < PAGE_SIZE:
                    return out
                offset += PAGE_SIZE

    def put(self, path: str, data: bytes) -> None:
        with _mapped_errors():
            # Upsert: a resumed seed re-uploads the same document and must not fail.
            options = {"upsert": "true"}
            # storage3 defaults to text/plain, which makes a browser show a PDF as text.
            content_type, _ = mimetypes.guess_type(path)
            if content_type:
                options["content-type"] = content_type
            self._bucket.upload(path, data, options)

    def download(self, path: str) -> bytes:
        with _mapped_errors():
            return self._bucket.download(path)

    def copy(self, source: str, destination: str) -> None:
        with _mapped_errors():
            self._bucket.copy(source, destination)

    def remove(self, paths: Sequence[str]) -> None:
        with _mapped_errors():
            for start in range(0, len(paths), REMOVE_BATCH):
                self._bucket.remove(list(paths[start : start + REMOVE_BATCH]))

    def signed_upload_url(self, path: str, *, expires_seconds: int) -> str:
        # storage3 offers no per-request TTL (options carry only ``upsert``); the API-side
        # ``upload_urls.expires_at`` is the authoritative 2-hour window.
        with _mapped_errors():
            result = self._bucket.create_signed_upload_url(path)
        url = None
        if isinstance(result, dict):
            url = result.get("signed_url") or result.get("signedUrl")
        if not url:
            raise ObjectStoreUnavailable("storage returned no signed upload url")
        return str(url)

    def signed_download_url(self, path: str, *, expires_seconds: int) -> str:
        with _mapped_errors():
            result = self._bucket.create_signed_url(path, expires_seconds)
        url = None
        if isinstance(result, dict):
            url = result.get("signedURL") or result.get("signedUrl") or result.get("signed_url")
        if not url:
            raise ObjectStoreUnavailable("storage returned no signed download url")
        url = str(url)
        if url.startswith("/"):
            # storage3 normally returns an absolute URL; a relative one needs the storage base.
            base = getattr(self._bucket, "_base_url", None)
            if base is None:
                raise ObjectStoreUnavailable("storage returned a relative signed url without a base")
            url = str(base).rstrip("/") + url
        return url
