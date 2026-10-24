#!/usr/bin/env python3
"""Create a Qdrant collection if it is missing, or verify its configuration.

    uv run --project api python scripts/ensure_collection.py --version dev --layout article_bc --tokenizer word

Environment: ``QDRANT_URL`` (required), ``QDRANT_API_KEY``, ``APP_ENV`` (default dev; frozen
version names need prod). Exit 0 on success (created or already correct); exit 1 with a
one-line stderr diagnostic when Qdrant is unavailable, the collection config differs, or the
name is invalid. An existing collection is never dropped or recreated.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable, Mapping
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

from adapters.search_index.qdrant import QdrantIndex, connect  # noqa: E402
from config.models import load_models_config  # noqa: E402
from config.settings import load_settings  # noqa: E402
from rag.ports import (  # noqa: E402
    LAYOUTS,
    TOKENIZERS,
    CollectionConfigMismatch,
    CollectionSpec,
    SearchIndexUnavailable,
    collection_name,
)


def main(
    argv: list[str] | None = None,
    environ: Mapping[str, str] | None = None,
    make_index: Callable[[str, str | None], QdrantIndex] | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", required=True)
    parser.add_argument("--layout", required=True, choices=LAYOUTS)
    parser.add_argument("--tokenizer", required=True, choices=TOKENIZERS)
    args = parser.parse_args(argv)
    env = os.environ if environ is None else environ

    try:
        settings = load_settings(env)
        name = settings.validate_collection(collection_name(args.version, args.layout, args.tokenizer))
        dimension = load_models_config().dimension
        url = env.get("QDRANT_URL")
        if not url:
            raise ValueError("QDRANT_URL is not set")
        index = (make_index or (lambda u, k: QdrantIndex(connect(u, k))))(url, env.get("QDRANT_API_KEY"))
        created = index.ensure_collection(CollectionSpec(name=name, dimension=dimension))
    except (SearchIndexUnavailable, CollectionConfigMismatch) as exc:
        print(f"ensure_collection: {exc.code}: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"ensure_collection: invalid input: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # e.g. a Qdrant 4xx (bad API key, 429): one line, no traceback
        print(f"ensure_collection: error: {type(exc).__name__}: {' '.join(str(exc).split())}", file=sys.stderr)
        return 1
    print(f"{'created' if created else 'ok'} {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
