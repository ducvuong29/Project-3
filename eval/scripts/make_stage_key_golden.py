#!/usr/bin/env python3
"""Write ``eval/fixtures/cache/key.golden.json``: the pinned stage-cache keys (Story 4.3).

    PYTHONPATH=api python eval/scripts/make_stage_key_golden.py [--check]

The file holds synthetic inputs (a literal ``RungConfig`` and literal prompt hashes, so a
prompt edit never moves it) and the hex keys they must produce, for the base case and for
each acceptance-criteria delta. Run it once when the key scheme changes, review the diff by
hand, and commit. ``--check`` exits 1 when the file on disk differs from a fresh render.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from datetime import date
from pathlib import Path

from rag.config import RungConfig
from rag.stage_keys import KEY_STAGES, StageKeyer, prefix_hashes_from

TARGET = Path(__file__).resolve().parents[1] / "fixtures" / "cache" / "key.golden.json"

BASE = {
    "config": {
        "layout": "article_bc",
        "dense": True,
        "sparse": "bm25",
        "tokenizer": "word",
        "fusion": "rrf",
        "rerank": True,
        "rewrite": False,
        "grounding": "enforce",
        "refusal_gate": "score_threshold",
        "refusal_threshold": 0.5,
        "abstain_prompt": False,
        "features": {
            "split_parts": True,
            "exceptions_prompt": True,
            "xref": True,
            "version_select": True,
        },
        "xref_cap": 3,
        "retrieve_top_k": 50,
        "rerank_pool_size": 30,
        "top_k": 8,
        "context_token_budget": 6000,
        "rrf_k": 60,
        "models": {
            "embedding": "embed-model",
            "embedding_provider": "embed-provider",
            "embedding_query_prefix": "Query:",
            "generator": "generator-model",
            "checker": "checker-model",
            "reranker": "reranker-model",
            "generator_thinking": "disabled",
        },
        "temperature": 0,
        "prompt_set_hash": "0" * 64,
    },
    "prompt_hashes": {
        "split": "1" * 64,
        "claims": "2" * 64,
        "exceptions": "3" * 64,
        "ground": "4" * 64,
    },
    "question_id": "golden-001",
    "corpus_fingerprint": "f" * 64,
    "question_date": "2025-06-01",
    "ground_content": {"claims": [["c1", "p1", "answer", "Nội dung."]], "context": ["00000000-0000-4000-8000-000000000001"]},
}

# Each variant patches the base; "stages" is the exact set of keys that must change.
VARIANTS = (
    {"name": "generation_prompt_changed", "patch": {"prompt_hashes": {"claims": "5" * 64}},
     "changed": ["generate", "ground"]},
    {"name": "refusal_threshold_changed", "patch": {"config": {"refusal_threshold": 0.6}},
     "changed": ["gate"]},
    {"name": "rrf_k_changed", "patch": {"config": {"rrf_k": 30}},
     "changed": ["retrieve", "rerank", "gate", "generate", "ground"]},
    {"name": "question_date_changed", "patch": {"question_date": "2025-07-01"},
     "changed": ["retrieve_dense", "retrieve_sparse", "retrieve", "rerank", "gate", "generate", "ground"]},
)


def apply_patch(base: dict, patch: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in patch.items():
        if isinstance(value, dict):
            out[key].update(value)
        else:
            out[key] = value
    return out


def keys_for(inputs: dict) -> dict[str, str]:
    config = RungConfig.model_validate(inputs["config"])
    keyer = StageKeyer(
        prefix_hashes_from(config, inputs["prompt_hashes"]),
        inputs["question_id"],
        inputs["corpus_fingerprint"],
        date.fromisoformat(inputs["question_date"]),
    )
    return {stage: keyer.key(stage, inputs["ground_content"]) for stage in KEY_STAGES}


def render() -> str:
    document = {"inputs": BASE, "keys": keys_for(BASE), "variants": []}
    for variant in VARIANTS:
        document["variants"].append({
            "name": variant["name"],
            "patch": variant["patch"],
            "changed": variant["changed"],
            "keys": keys_for(apply_patch(BASE, variant["patch"])),
        })
    return json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    text = render()
    if args.check:
        current = TARGET.read_text(encoding="utf-8") if TARGET.is_file() else None
        if current != text:
            print("key.golden.json differs from a fresh render", file=sys.stderr)
            return 1
        return 0
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {TARGET}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
