"""In-memory ``StorageQuota`` for tests."""
from __future__ import annotations

from rag.ports import StorageQuotaUnavailable


class FakeStorageQuota:
    def __init__(self, full: bool = False, error: Exception | None = None) -> None:
        self.full = full
        self.error = error
        self.calls = 0

    def is_full(self) -> bool:
        self.calls += 1
        if self.error is not None:
            raise StorageQuotaUnavailable(str(self.error))
        return self.full
