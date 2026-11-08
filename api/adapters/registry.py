"""Role registry: map ``models.yaml`` roles/providers to adapter connectors.

This is the only place that knows which providers exist; the pipeline only sees ports.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

from adapters.embed import openai as embed_openai
from adapters.llm import deepseek, openai_checker
from adapters.rerank import deepinfra
from config.models import (
    DEFAULT_MODELS_PATH,
    ROLE_NAMES,
    ConfigError,
    EmbeddingConfig,
    RoleConfig,
    load_model_roles,
    load_models_config,
)

_CONNECTORS: dict[str, dict[str, Callable[..., object]]] = {
    "embedding": {
        "openai": embed_openai.connect,
        "deepinfra": embed_openai.connect_deepinfra,
    },
    "generator": {"deepseek": deepseek.connect},
    "checker": {
        "openai": openai_checker.connect,
        "deepinfra": openai_checker.connect_deepinfra,
    },
    "reranker": {"deepinfra": deepinfra.connect},
}


def _check_role(role: str) -> None:
    if role not in ROLE_NAMES:
        raise ConfigError(
            f"unknown model role {role!r}; expected one of {', '.join(ROLE_NAMES)}"
        )


def _connector(role: str, provider: str) -> Callable[..., object]:
    connector = _CONNECTORS[role].get(provider)
    if connector is None:
        known = ", ".join(sorted(_CONNECTORS[role]))
        raise ConfigError(
            f"models config role {role!r} uses unknown provider {provider!r}; "
            f"known providers: {known}"
        )
    return connector


@lru_cache(maxsize=1)
def _default_roles() -> ModelRoles:
    """The shipped ``models.yaml``, parsed once per process instead of per request."""
    return load_model_roles()


@lru_cache(maxsize=1)
def _default_embedding() -> EmbeddingConfig:
    """The shipped embedding section, parsed once per process."""
    return load_models_config()


def resolve(
    role: str,
    environ: Mapping[str, str],
    *,
    path: str | Path = DEFAULT_MODELS_PATH,
) -> object:
    """Load the pinned role from ``path`` and build its adapter.

    The default path is memoized (the API reads it on every ask request); an explicit
    path always re-reads, so tests and bake-off can rewrite a file and reload it.
    """
    _check_role(role)
    if Path(path) == DEFAULT_MODELS_PATH:
        roles = _default_roles()
        embedding_params: EmbeddingConfig | None = _default_embedding()
    else:
        roles = load_model_roles(path)
        embedding_params = None
    return build(
        role,
        getattr(roles, role),
        environ,
        path=path,
        embedding_params=embedding_params,
    )


def build(
    role: str,
    config: RoleConfig,
    environ: Mapping[str, str],
    *,
    path: str | Path = DEFAULT_MODELS_PATH,
    embedding_params: EmbeddingConfig | None = None,
) -> object:
    """Build an adapter for an explicit role config (tests and bake-off reuse this)."""
    _check_role(role)
    connector = _connector(role, config.provider)
    if role != "embedding":
        return connector(environ, config)
    params = embedding_params if embedding_params is not None else load_models_config(path)
    params = replace(params, provider=config.provider, model=config.model)
    return connector(environ, params)
