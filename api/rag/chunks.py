"""Hydration: chunk ids from Qdrant to the Supabase source-of-truth text (AD-5/6).

Qdrant payloads carry no text, so the pipeline reads each hit's chunk row and its
document row after retrieval. A hit with no matching row is a sync fault: the
pipeline drops it and records the id.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol
from uuid import UUID

import psycopg


@dataclass(frozen=True)
class HydratedChunk:
    """One ``chunks`` row joined with the columns the pipeline needs from ``documents``."""

    chunk_id: UUID
    doc_id: UUID
    text: str
    article_ids: tuple[str, ...]
    article_title: str
    start_page: int
    end_page: int
    law_id: str
    title_vi: str
    source_file: str
    effective_date: date
    expiry_date: date | None
    pages_unindexed: int = 0


class ChunkStore(Protocol):
    """The pipeline's hydrate port: chunk id -> source-of-truth chunk."""

    def fetch(self, chunk_ids: Iterable[UUID]) -> dict[UUID, HydratedChunk]: ...


class InMemoryChunkStore(ChunkStore):
    """Test/fake store; unknown ids are simply absent, like a missing row."""

    def __init__(self, chunks: Iterable[HydratedChunk] = ()) -> None:
        self._chunks = {chunk.chunk_id: chunk for chunk in chunks}

    def fetch(self, chunk_ids: Iterable[UUID]) -> dict[UUID, HydratedChunk]:
        wanted = set(chunk_ids)
        return {
            key: chunk
            for key, chunk in self._chunks.items()
            if key in wanted
        }


_HYDRATE_SQL = """
SELECT c.chunk_id, c.doc_id, c.text, c.article_ids, c.article_title,
       c.start_page, c.end_page, d.law_id, d.title_vi,
       COALESCE(d.source_file, ''), d.effective_date, d.expiry_date, d.pages_unindexed
FROM public.chunks AS c
JOIN public.documents AS d ON d.doc_id = c.doc_id
WHERE c.chunk_id = ANY(%s)
"""


class PostgresChunkStore(ChunkStore):
    """Reads ``public.chunks`` joined to ``public.documents`` over one connection."""

    def __init__(self, conn: psycopg.Connection[Any]) -> None:
        self._conn = conn

    def fetch(self, chunk_ids: Iterable[UUID]) -> dict[UUID, HydratedChunk]:
        wanted = list(dict.fromkeys(chunk_ids))
        if not wanted:
            return {}
        rows = self._conn.execute(_HYDRATE_SQL, (wanted,)).fetchall()
        chunks: dict[UUID, HydratedChunk] = {}
        for row in rows:
            chunk = HydratedChunk(
                chunk_id=row[0],
                doc_id=row[1],
                text=row[2],
                article_ids=tuple(row[3]),
                article_title=row[4],
                start_page=row[5],
                end_page=row[6],
                law_id=row[7],
                title_vi=row[8],
                source_file=row[9],
                effective_date=row[10],
                expiry_date=row[11],
                pages_unindexed=row[12],
            )
            chunks[chunk.chunk_id] = chunk
        return chunks
