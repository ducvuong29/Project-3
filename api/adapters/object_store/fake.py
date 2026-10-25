"""In-memory ``ObjectStore`` for tests."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from rag.ports import StoredObject


class FakeObjectStore:
    def __init__(self, objects: dict[str, datetime] | None = None) -> None:
        self.objects: dict[str, datetime] = dict(objects or {})
        self.removed: list[str] = []

    def list(self, prefix: str) -> list[StoredObject]:
        folder = prefix.strip("/") + "/"
        found = [
            StoredObject(name, created)
            for name, created in self.objects.items()
            if name.startswith(folder) and "/" not in name[len(folder) :]
        ]
        return sorted(found, key=lambda o: o.created_at)

    def remove(self, paths: Sequence[str]) -> None:
        for path in paths:
            self.objects.pop(path, None)
            self.removed.append(path)
