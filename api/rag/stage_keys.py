"""Stage-cache keys: a prefix-hash chain over the config fields each stage consumes (AD-16).

``prefix_hashes`` gives one SHA-256 hex per stage. Each hash covers only the stage's own
``RungConfig`` fields, prompt hashes and model ids, chained with the hashes of the stages it
depends on, so a change reaches the stages downstream of it and nothing else. The global
``config_hash`` is never used: it would invalidate every row on any change.

``stage_key`` turns a prefix into the table key by adding the question id, the corpus
fingerprint and, from the retrieval stages on, the resolved ``question_date``.

Dependency graph (an arrow reads "feeds"):

    split -> embed -> retrieve_dense
    split -> retrieve_sparse            (not embed: the sparse leg needs no vectors)
    embed -> retrieve -> rerank -> gate (a key only: gate is a pure function of the score)
                         rerank -> generate -> ground

``retrieve`` is the product's fused list. The two legs are observation data and feed nothing.
"""
from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import rfc8785

from rag.config import RungConfig
from rag.prompts import DEFAULT_PROMPTS_DIR, prompt_sha256
from rag.text import nfc

KEY_VERSION = 1
LEG_DEPTH = 100  # fixed depth of the observation legs; offline RRF sweeps read these rows

CACHED_STAGES = (
    "split",
    "embed",
    "retrieve",
    "retrieve_dense",
    "retrieve_sparse",
    "rerank",
    "generate",
    "ground",
)
KEY_STAGES = (*CACHED_STAGES, "gate")  # gate has a key and no row
DATE_STAGES = frozenset(
    {"retrieve", "retrieve_dense", "retrieve_sparse", "rerank", "gate", "generate", "ground"}
)

# Every RungConfig field is either consumed by one or more stages or excluded with a reason.
# ``test_stage_keys`` fails when a field is added to RungConfig and not classified here.
# Nested ``features.*`` and ``models.*`` fields are listed as ``features.<name>`` / ``models.<name>``.
EXCLUDED = "excluded"
FIELD_USE: dict[str, tuple[str, ...]] = {
    "layout": ("retrieve", "retrieve_dense", "retrieve_sparse"),
    "dense": ("retrieve",),
    "sparse": ("retrieve", "retrieve_sparse"),
    "tokenizer": ("retrieve", "retrieve_sparse"),
    "fusion": ("retrieve",),
    "rerank": ("rerank",),
    "rewrite": (EXCLUDED,),  # V4 is thesis-phase; Story 5.1 adds the rewrite hash to the chain
    "grounding": (EXCLUDED,),  # selects observe/enforce after the lookup; V5b replays V5a
    "refusal_gate": ("gate",),
    "refusal_threshold": ("gate",),
    "abstain_prompt": ("generate",),
    "features.split_parts": ("split",),
    "features.exceptions_prompt": ("generate",),
    "features.xref": ("rerank",),  # xref adds Articles to the rerank pool
    "features.version_select": ("retrieve", "retrieve_dense", "retrieve_sparse"),
    "xref_cap": ("rerank",),
    "retrieve_top_k": ("retrieve",),
    "rerank_pool_size": ("rerank",),
    "top_k": ("rerank",),
    "context_token_budget": ("generate",),
    "rrf_k": ("retrieve",),
    "models.embedding": ("embed",),
    "models.embedding_provider": (EXCLUDED,),  # routing only; the model id is what changes vectors
    "models.embedding_query_prefix": ("embed",),
    "models.generator": ("split", "generate"),
    "models.generator_thinking": ("split", "generate"),
    "models.checker": ("ground",),
    "models.reranker": ("rerank",),
    "temperature": (EXCLUDED,),  # the literal 0
    "prompt_set_hash": (EXCLUDED,),  # replaced by one hash per consumed prompt file
}


def canonical_json(value: Any) -> bytes:
    """RFC 8785 bytes of ``value`` after NFC-normalizing every string."""
    return rfc8785.dumps(_nfc(value))


def _nfc(value: Any) -> Any:
    if isinstance(value, str):
        return nfc(value)
    if isinstance(value, Mapping):
        return {nfc(str(key)): _nfc(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_nfc(item) for item in value]
    return value


def sha256_hex(value: Any) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def _chain(stage: str, fields: Mapping[str, Any], **upstream: str) -> str:
    return sha256_hex({"v": KEY_VERSION, "stage": stage, "fields": dict(fields), "up": upstream})


def generation_prompt_names(config: RungConfig) -> tuple[str, ...]:
    """The prompt files the generate stage actually reads for this config."""
    if config.layout == "none":
        return ("claims_closed_book",)
    names = ["abstain" if config.abstain_prompt else "claims"]
    if config.features.exceptions_prompt:
        names.append("exceptions")
    return tuple(names)


def prompt_hashes(config: RungConfig, prompts_dir: str | Path = DEFAULT_PROMPTS_DIR) -> dict[str, str]:
    """Hash of each prompt file the cached stages consume."""
    names = {"ground", *generation_prompt_names(config)}
    if config.features.split_parts:
        names.add("split")
    return {name: prompt_sha256(name, directory=prompts_dir) for name in sorted(names)}


def eval_framing(
    options: Sequence[tuple[str, str]], prompts_dir: str | Path = DEFAULT_PROMPTS_DIR
) -> dict[str, Any]:
    """The eval-mode framing of the generate prompt: the framing file hash plus the options (4.4a)."""
    return {
        "prompt": prompt_sha256("eval_choice", directory=prompts_dir),
        "options": [[key, text] for key, text in options],
    }


def prefix_hashes_from(
    config: RungConfig,
    hashes: Mapping[str, str],
    framing: Mapping[str, Any] | None = None,
) -> dict[str, str]:
    """Chained prefix hashes from a config and already computed per-prompt hashes.

    ``framing`` (Story 4.4a) enters the ``generate`` hash only when present, so every unframed
    hash is unchanged. ``ground`` stays chained to the unframed generate hash: its own key
    already carries a content hash of the drafts, and the framing changes no verdict input.
    """
    models = config.models
    generator = {"generator": models.generator, "thinking": models.generator_thinking}
    split = _chain(
        "split",
        {
            **generator,
            "split_parts": config.features.split_parts,
            "prompt": hashes.get("split"),
        },
    )
    embed = _chain(
        "embed",
        {"embedding": models.embedding, "query_prefix": models.embedding_query_prefix},
        split=split,
    )
    version_select = config.features.version_select
    retrieve_dense = _chain(
        "retrieve_dense",
        {"layout": config.layout, "version_select": version_select, "depth": LEG_DEPTH},
        embed=embed,
    )
    retrieve_sparse = _chain(
        "retrieve_sparse",
        {
            "tokenizer": config.tokenizer,
            "sparse": config.sparse,
            "layout": config.layout,
            "version_select": version_select,
            "depth": LEG_DEPTH,
        },
        split=split,
    )
    retrieve = _chain(
        "retrieve",
        {
            "dense": config.dense,
            "tokenizer": config.tokenizer,
            "sparse": config.sparse,
            "layout": config.layout,
            "retrieve_top_k": config.retrieve_top_k,
            "version_select": version_select,
            "fusion": config.fusion,
            "rrf_k": config.rrf_k,
        },
        embed=embed,
    )
    rerank = _chain(
        "rerank",
        {
            "rerank": config.rerank,
            "rerank_pool_size": config.rerank_pool_size,
            "top_k": config.top_k,
            "xref": config.features.xref,
            "xref_cap": config.xref_cap,
            "reranker": models.reranker,
        },
        retrieve=retrieve,
    )
    gate = _chain(
        "gate",
        {"refusal_gate": config.refusal_gate, "refusal_threshold": config.refusal_threshold},
        rerank=rerank,
    )
    generate_fields = {
        "context_token_budget": config.context_token_budget,
        "abstain_prompt": config.abstain_prompt,
        "exceptions_prompt": config.features.exceptions_prompt,
        "prompts": {name: hashes.get(name) for name in generation_prompt_names(config)},
        **generator,
    }
    generate = _chain("generate", generate_fields, rerank=rerank)
    framed_generate = (
        generate
        if framing is None
        else _chain("generate", {**generate_fields, "eval_framing": dict(framing)}, rerank=rerank)
    )
    ground = _chain(
        "ground",
        {"checker": models.checker, "prompt": hashes.get("ground")},
        generate=generate,
    )
    return {
        "split": split,
        "embed": embed,
        "retrieve_dense": retrieve_dense,
        "retrieve_sparse": retrieve_sparse,
        "retrieve": retrieve,
        "rerank": rerank,
        "gate": gate,
        "generate": framed_generate,
        "ground": ground,
    }


def prefix_hashes(
    config: RungConfig,
    prompts_dir: str | Path = DEFAULT_PROMPTS_DIR,
    options: Sequence[tuple[str, str]] | None = None,
) -> dict[str, str]:
    """The prefix hash of every key stage for ``config`` (prompt files read from ``prompts_dir``).

    ``options`` are the eval-mode options of the request, ``None`` for an unframed request.
    """
    framing = None if options is None else eval_framing(options, prompts_dir)
    return prefix_hashes_from(config, prompt_hashes(config, prompts_dir), framing)


def stage_key(
    stage: str,
    prefix: str,
    question_id: str,
    fingerprint: str,
    question_date: date | None,
) -> str:
    """SHA-256 hex table key. ``split`` and ``embed`` ignore the date; every later stage needs it."""
    if stage not in KEY_STAGES:
        raise ValueError(f"unknown stage {stage!r}")
    if not question_id:
        raise ValueError("a stage key needs a question id")
    if not fingerprint:
        raise ValueError("a stage key needs a corpus fingerprint")
    if stage in DATE_STAGES:
        if question_date is None:
            raise ValueError(f"stage {stage!r} needs the question date")
        day: str | None = question_date.isoformat()
    else:
        day = None
    return sha256_hex(
        {
            "v": KEY_VERSION,
            "stage": stage,
            "prefix": prefix,
            "question_id": question_id,
            "corpus_fingerprint": fingerprint,
            "question_date": day,
        }
    )


def ground_prefix(prefix: str, content: Any) -> str:
    """The ground prefix plus the content hash of (drafts, ordered context chunk ids)."""
    return sha256_hex({"v": KEY_VERSION, "stage": "ground", "prefix": prefix, "content": content})


def input_sha256(question: str, history: list[tuple[str, str]], domain: str | None) -> str:
    """Hash of the request inputs a stored row was computed from (the id-collision guard)."""
    return sha256_hex({"question": question, "history": [list(turn) for turn in history], "domain": domain})


@dataclass(frozen=True)
class StageKeyer:
    """Everything needed to key one request's stages."""

    prefixes: Mapping[str, str]
    question_id: str
    fingerprint: str
    question_date: date

    def key(self, stage: str, content: Any = None) -> str:
        prefix = self.prefixes[stage]
        if stage == "ground":
            prefix = ground_prefix(prefix, content)
        return stage_key(stage, prefix, self.question_id, self.fingerprint, self.question_date)
