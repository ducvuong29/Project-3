"""Seed a small corpus into Supabase for sync-check / rebuild tests, CI and the dev check.

Four documents (all ``law_id`` values start with ``law_id_prefix`` so ``purge`` can find them):
two ``ready``, one tombstoned (``deleted_at`` set, still ``ready``) and one ``processing``.
Every document has two ``article_bc`` chunks and one ``fixed`` chunk; ``chunk_terms`` exist for
the ``word`` tokenizer only. ``corpus_versions`` rows (avgdl > 0) are upserted for both layouts.
Dense vectors come from ``FakeEmbedder``; nothing here talks to Qdrant.

    PYTHONPATH=api python -m testing.index_fixture seed --version test --prefix ci
    PYTHONPATH=api python -m testing.index_fixture purge --prefix ci

(``DATABASE_URL`` must be set; the CLI commits.)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from dataclasses import dataclass, field
from datetime import date

import psycopg

from adapters.embed.fake import FakeEmbedder
from config.models import load_models_config

TOKENIZER = "word"
LAYOUT_CHUNKS = {"article_bc": 2, "fixed": 1}
_NS = uuid.UUID("5e0d1f0e-2d6c-4b8e-9a52-0a1b2c3d4e5f")
_ROLES = ("ready_a", "ready_b", "tombstoned", "processing")


@dataclass(frozen=True)
class Seeded:
    docs: dict[str, uuid.UUID]  # role -> doc_id
    chunks: dict[tuple[str, str], list[uuid.UUID]] = field(default_factory=dict)  # (role, layout) -> chunk ids

    def chunk_ids(self, layout: str, *roles: str) -> set[uuid.UUID]:
        return {c for role in roles for c in self.chunks[(role, layout)]}


def _literal(vector: list[float]) -> str:
    return "[" + ",".join(f"{x:.8g}" for x in vector) + "]"


def seed(conn: psycopg.Connection, *, version: str, law_id_prefix: str) -> Seeded:
    """Insert the fixture (does not commit). Run ``purge`` first when re-seeding a prefix."""
    embedder = FakeEmbedder(load_models_config().dimension)
    docs = {role: uuid.uuid5(_NS, f"{law_id_prefix}:{role}") for role in _ROLES}
    seeded = Seeded(docs=docs)
    dls: dict[str, list[int]] = {layout: [] for layout in LAYOUT_CHUNKS}

    for number, role in enumerate(_ROLES):
        status = "processing" if role == "processing" else "ready"
        conn.execute(
            "INSERT INTO public.documents (doc_id, law_id, title_vi, domain, doc_type, issued_date, "
            "effective_date, expiry_date, content_hash, status, deleted_at) "
            "VALUES (%s, %s, %s, %s, 'luat', %s, %s, %s, %s, %s, CASE WHEN %s THEN now() END)",
            (
                docs[role], f"{law_id_prefix}-{role}", f"Fixture {role}", "dan_su" if number % 2 == 0 else "hinh_su",
                date(2014, 11, 24), date(2015, 7, 1), date(2030, 12, 31) if role == "ready_b" else None,
                f"{law_id_prefix}-{role}-hash", status, role == "tombstoned",
            ),
        )
        for layout, count in LAYOUT_CHUNKS.items():
            ids = []
            for ordinal in range(count):
                chunk_id = uuid.uuid5(_NS, f"{law_id_prefix}:{role}:{layout}:{ordinal}")
                text = f"{law_id_prefix} {role} {layout} {ordinal}"
                dense = embedder.embed([text])[0]
                conn.execute(
                    "INSERT INTO public.chunks (chunk_id, doc_id, layout, ordinal, article_ids, text, "
                    "start_page, end_page, dense) VALUES (%s, %s, %s, %s, %s, %s, 1, 1, %s::extensions.halfvec)",
                    (chunk_id, docs[role], layout, ordinal, [str(number * 10 + ordinal + 1)], text, _literal(dense)),
                )
                counts = {str(number * 10 + ordinal + 1): 2, str(900 + ordinal): 1, "7": 3}
                dl = sum(counts.values())
                dls[layout].append(dl)
                conn.execute(
                    "INSERT INTO public.chunk_terms (chunk_id, tokenizer, dl, counts) VALUES (%s, %s, %s, %s)",
                    (chunk_id, TOKENIZER, dl, json.dumps(counts)),
                )
                ids.append(chunk_id)
            seeded.chunks[(role, layout)] = ids

    for layout, values in dls.items():
        conn.execute(
            "INSERT INTO public.corpus_versions (name, layout, tokenizer, avgdl) VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (name, layout, tokenizer) DO UPDATE SET avgdl = EXCLUDED.avgdl",
            (version, layout, TOKENIZER, sum(values) / len(values)),
        )
    return seeded


def purge(conn: psycopg.Connection, law_id_prefix: str) -> None:
    """Delete the fixture documents (chunks and chunk_terms cascade); does not commit."""
    conn.execute("DELETE FROM public.documents WHERE starts_with(law_id, %s)", (law_id_prefix + "-",))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("seed", "purge"))
    parser.add_argument("--prefix", required=True)
    parser.add_argument("--version", default="test")
    args = parser.parse_args(argv)
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        purge(conn, args.prefix)
        if args.command == "seed":
            seed(conn, version=args.version, law_id_prefix=args.prefix)
    return 0


if __name__ == "__main__":
    sys.exit(main())
