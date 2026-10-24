"""Test double: the real :class:`QdrantIndex` over Qdrant's in-process local mode.

Search, filters and RRF are Qdrant's own code, not a reimplementation. Local mode differs
from a server in three ways the tests must know: it builds no payload indexes, it has no
snapshots (replaced here by a deterministic :class:`SnapshotRef`), and a missing collection
raises ``ValueError`` instead of a 404.
"""
from __future__ import annotations

import hashlib

from qdrant_client import QdrantClient

from adapters.search_index.qdrant import QdrantIndex
from rag.ports import SnapshotRef


class FakeSearchIndex(QdrantIndex):
    def __init__(self) -> None:
        super().__init__(QdrantClient(":memory:"))

    def create_snapshot(self, collection: str) -> SnapshotRef:
        count = self.count(collection)
        digest = hashlib.sha256(f"{collection}:{count}".encode()).hexdigest()
        return SnapshotRef(name=f"{collection}-{digest[:12]}.snapshot", size=count, checksum=digest)
