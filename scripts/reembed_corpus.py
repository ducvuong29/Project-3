#!/usr/bin/env python3
"""Re-embed every chunk's `dense` in the target database with the pinned embedding model.

    uv run --project api python scripts/reembed_corpus.py [--dry-run]
        [--cache-file corpus/cache/embed-qwen3-embedding-8b-1024.json]
        [--seed-from corpus/cache/bakeoff/embed-qwen.json]

Reads every chunk (all layouts, all documents) from `public.chunks`, embeds
`Chunk.embedded_text` (breadcrumb + newline + text, no query prefix) through an
`EmbedCache` keyed to the pinned provider/model/dimension, then updates `chunks.dense`
one document per transaction. Nothing else is touched: no document, chunk text, term or
index change. Qdrant collections are rebuilt afterwards with `rebuild_index.py --recreate`.

The cache file is model-named, so it never mixes with `corpus/cache/embed_cache.json`
(the retired 3-large cache). `--seed-from` pre-fills the cache from a bake-off cache with the
same header; a mismatched header seeds nothing. A re-run with a full cache makes 0 API calls
and rewrites the same vectors. The cache is saved after every embedded document, so a
provider failure keeps all progress. `--dry-run` reads the database and the cache only: it
needs no API key and writes nothing.

Environment: DATABASE_URL, DEEPINFRA_API_KEY (names only; values never printed).
Exit codes: 0 ok, 2 invalid input or precondition, 4 provider or database unavailable.
Errors: one stderr line `reembed_corpus: <code>: <message>`. Stdout: one JSON summary.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from collections.abc import Callable, Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))

import psycopg  # noqa: E402

from adapters import registry  # noqa: E402
from config.models import load_models_config  # noqa: E402
from rag.ingest.chunk import Chunk  # noqa: E402
from rag.ingest.parse import IngestFailure  # noqa: E402
from rag.ingest.stages import EmbedCache, _dense_literal, _text_key, run_embed  # noqa: E402

SCRIPT = "reembed_corpus"
EXIT_OK, EXIT_PRECONDITION, EXIT_UNAVAILABLE = 0, 2, 4
DEFAULT_CACHE = ROOT / "corpus" / "cache" / "embed-qwen3-embedding-8b-1024.json"
DEFAULT_SEED = ROOT / "corpus" / "cache" / "bakeoff" / "embed-qwen.json"

_SELECT = (
    "SELECT chunk_id, doc_id, layout, ordinal, article_ids, breadcrumb, article_title, text, "
    "start_page, end_page FROM public.chunks ORDER BY doc_id, layout, ordinal"
)
_UPDATE = "UPDATE public.chunks SET dense = %s::extensions.halfvec WHERE chunk_id = %s"


class _Fail(Exception):
    def __init__(self, exit_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.exit_code, self.code = exit_code, code


def read_chunks(conn: psycopg.Connection) -> dict[object, list[Chunk]]:
    """Every chunk row grouped by document, in a stable order."""
    by_doc: dict[object, list[Chunk]] = defaultdict(list)
    for row in conn.execute(_SELECT).fetchall():
        (chunk_id, doc_id, layout, ordinal, article_ids, breadcrumb, article_title, text,
         start_page, end_page) = row
        by_doc[doc_id].append(
            Chunk(
                chunk_id=chunk_id, doc_id=doc_id, layout=layout, ordinal=ordinal,
                article_ids=list(article_ids), chapter_ids=[], breadcrumb=breadcrumb,
                article_title=article_title, text=text, start_page=start_page,
                end_page=end_page,
            )
        )
    conn.commit()
    return by_doc


def reembed(
    conn: psycopg.Connection,
    embedder,
    cache: EmbedCache,
    save_cache: Callable[[], None],
    *,
    batch_size: int,
    dry_run: bool,
) -> dict:
    """Embed every missing text, then update `chunks.dense` per document."""
    by_doc = read_chunks(conn)
    chunks = [piece for pieces in by_doc.values() for piece in pieces]
    texts = {_text_key(piece.embedded_text) for piece in chunks}
    missing = {key for key in texts if cache.get(key) is None}
    summary = {
        "documents": len(by_doc),
        "chunks": len(chunks),
        "unique_texts": len(texts),
        "cached_texts": len(texts) - len(missing),
        "to_embed": len(missing),
        "embedded_chars": 0,
        "updated": 0,
        "dry_run": dry_run,
    }
    if dry_run:
        return summary
    summary["embedded_chars"] = sum(
        len(piece.embedded_text) for piece in {_text_key(p.embedded_text): p for p in chunks}.values()
        if _text_key(piece.embedded_text) in missing
    )
    for pieces in by_doc.values():
        if any(cache.get(_text_key(piece.embedded_text)) is None for piece in pieces):
            run_embed(pieces, embedder, cache, batch_size)
            save_cache()
    for pieces in by_doc.values():
        dense = run_embed(pieces, embedder, cache, batch_size)  # cache is full: no API call
        with conn.transaction():
            conn.cursor().executemany(
                _UPDATE, [(_dense_literal(dense[piece.chunk_id]), piece.chunk_id) for piece in pieces]
            )
        summary["updated"] += len(pieces)
    return summary


def main(
    argv: list[str] | None = None,
    environ: Mapping[str, str] | None = None,
    *,
    open_db: Callable[[str], psycopg.Connection] | None = None,
    make_embedder: Callable[[Mapping[str, str]], object] | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cache-file", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--seed-from", type=Path, default=DEFAULT_SEED)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    env = os.environ if environ is None else environ
    try:
        models = load_models_config()
        dsn = (env.get("DATABASE_URL") or "").strip()
        if not dsn:
            raise _Fail(EXIT_PRECONDITION, "invalid_input", "DATABASE_URL is not set")
        header = {"provider": models.provider, "model": models.model, "dimension": models.dimension}
        cache = EmbedCache.load(args.cache_file, **header)
        seeded = 0
        if args.seed_from and Path(args.seed_from).is_file():
            seed = EmbedCache.load(args.seed_from, **header)
            for key, vector in seed._vectors.items():
                if cache.get(key) is None:
                    cache.put(key, vector)
                    seeded += 1
        embedder = None
        if not args.dry_run:
            embedder = (make_embedder or (lambda e: registry.resolve("embedding", e)))(env)
        with (open_db or psycopg.connect)(dsn) as conn:
            summary = reembed(
                conn,
                embedder,
                cache,
                lambda: cache.save(args.cache_file, **header),
                batch_size=models.batch_size,
                dry_run=args.dry_run,
            )
        if not args.dry_run:
            cache.save(args.cache_file, **header)
        summary["seeded_from_cache_file"] = seeded
        summary["model"] = models.model
        print(json.dumps(summary, ensure_ascii=False))
        return EXIT_OK
    except _Fail as exc:
        print(f"{SCRIPT}: {exc.code}: {exc}", file=sys.stderr)
        return exc.exit_code
    except IngestFailure as exc:
        print(f"{SCRIPT}: {exc.failure_code}: embedding provider unavailable (cache kept)", file=sys.stderr)
        return EXIT_UNAVAILABLE
    except ValueError as exc:
        # Only a missing-variable message ("NAME is not set") may be echoed: names only.
        message = " ".join(str(exc).split())
        detail = message if message.endswith(" is not set") else type(exc).__name__
        print(f"{SCRIPT}: invalid_input: {detail}", file=sys.stderr)
        return EXIT_PRECONDITION
    except Exception as exc:  # noqa: BLE001 - one line and an exit code, no traceback
        print(f"{SCRIPT}: error: {type(exc).__name__}", file=sys.stderr)
        return EXIT_UNAVAILABLE


if __name__ == "__main__":
    sys.exit(main())
