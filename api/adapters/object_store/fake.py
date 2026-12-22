"""In-memory ``ObjectStore`` for tests."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone

from rag.ports import ObjectStoreUnavailable, StoredObject


class FakeObjectStore:
    def __init__(
        self,
        objects: dict[str, datetime] | None = None,
        contents: dict[str, bytes] | None = None,
    ) -> None:
        self.objects: dict[str, datetime] = dict(objects or {})
        self.contents: dict[str, bytes] = dict(contents or {})
        self.removed: list[str] = []
        self.copies: list[tuple[str, str]] = []
        self.signed_urls: list[tuple[str, int]] = []
        self.signed_downloads: list[tuple[str, int]] = []

    def list(self, prefix: str) -> list[StoredObject]:
        folder = prefix.strip("/") + "/"
        found = [
            StoredObject(name, created)
            for name, created in self.objects.items()
            if name.startswith(folder) and "/" not in name[len(folder) :]
        ]
        return sorted(found, key=lambda o: o.created_at)

    def put(self, path: str, data: bytes) -> None:
        self.contents[path] = data
        # Record an age so list() keeps returning objects oldest first.
        self.objects[path] = datetime.now(timezone.utc)

    def download(self, path: str) -> bytes:
        try:
            return self.contents[path]
        except KeyError:
            raise ObjectStoreUnavailable(f"object {path!r} not found") from None

    def copy(self, source: str, destination: str) -> None:
        data = self.download(source)
        self.put(destination, data)
        self.copies.append((source, destination))

    def remove(self, paths: Sequence[str]) -> None:
        for path in paths:
            self.objects.pop(path, None)
            self.contents.pop(path, None)
            self.removed.append(path)

    def signed_upload_url(self, path: str, *, expires_seconds: int) -> str:
        self.signed_urls.append((path, expires_seconds))
        return f"https://fake.storage/{path}?token=fake-{expires_seconds}"

    def signed_download_url(self, path: str, *, expires_seconds: int) -> str:
        self.signed_downloads.append((path, expires_seconds))
        return f"https://fake.storage/sign/{path}?token=dl-{expires_seconds}"
