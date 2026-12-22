"""Composition root of the ingest worker: the real adapters from process variables.

``python -m app.ingest_deps`` runs the worker once with them; ``scripts/ingest_loop.py`` reuses
:func:`build_default_deps`. It lives under ``app/`` because ``rag/ingest`` may import ports
only, never adapters.
"""
from __future__ import annotations

import sys
from collections.abc import Callable, Mapping

from adapters import registry
from adapters.object_store.supabase import connect as connect_store
from adapters.search_index.qdrant import QdrantIndex, connect as connect_qdrant
from config.models import load_models_config
from rag.ingest import worker
from rag.ingest.stages import SEED_LAYOUTS, EmbedCache
from rag.ports import Embedder, ObjectStore, SearchIndex

_EMBEDDING_KEY_VARS = {"deepinfra": "DEEPINFRA_API_KEY", "openai": "OPENAI_API_KEY"}


def build_default_deps(
    source: Mapping[str, str],
    *,
    make_index: Callable[[str, str | None], SearchIndex] | None = None,
    make_store: Callable[[str, str, str], ObjectStore] | None = None,
    make_embedder: Callable[[Mapping[str, str]], Embedder] | None = None,
) -> worker.WorkerDeps:
    """The real adapters from the given variables (same names as the API and the seed).

    Embeddings use the seeded corpus' pinned model/dimension (``models.yaml``); chunks carry no
    prefix (the query prefix is query-side only), exactly as ``seed_corpus.py`` embeds them.
    Layouts are the seed's; the index target is left to ``worker.main``, which resolves
    ``live__article_bc__word`` under ``APP_ENV=prod``, the collection the API reads. A missing
    variable raises ``ValueError`` naming the variable only, never a value.
    """

    def required(name: str) -> str:
        value = (source.get(name) or "").strip()
        if not value:
            raise ValueError(f"{name} is not set")
        return value

    models = load_models_config()
    required("DATABASE_URL")
    qdrant_url = required("QDRANT_URL")
    qdrant_key = (source.get("QDRANT_API_KEY") or "").strip() or None
    supabase_url = required("SUPABASE_URL")
    service_key = required("SUPABASE_SERVICE_ROLE_KEY")
    bucket = (source.get("STORAGE_BUCKET") or "").strip() or "rag-corpus-store"
    required(_EMBEDDING_KEY_VARS.get(models.provider, "OPENAI_API_KEY"))
    make_index = make_index or (lambda url, key: QdrantIndex(connect_qdrant(url, key)))
    make_store = make_store or (lambda url, key, name: connect_store(url, key, name))
    make_embedder = make_embedder or (lambda values: registry.resolve("embedding", values))
    return worker.WorkerDeps(
        embedder=make_embedder(source),
        index=make_index(qdrant_url, qdrant_key),
        store=make_store(supabase_url, service_key, bucket),
        embed_cache=EmbedCache(),
        layouts=SEED_LAYOUTS,
        models_config=models,
    )


def main(argv: list[str] | None = None) -> int:
    return worker.main(argv, deps_factory=build_default_deps)


if __name__ == "__main__":
    sys.exit(main())
