"""Strict loader for ``models.yaml``: the four selected roles and their pins.

The embedding role keeps its vector keys (``dimension``, ``normalize``, ``batch_size``);
every role carries ``provider``, ``model``, ``family``, ``price_ref`` and ``selection_id``.
``load_models_config`` keeps its historical signature and ``EmbeddingConfig`` return value,
so the five existing callers are unaffected. Every problem is a :class:`ConfigError`, a
``ValueError`` subclass, naming the role/key.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import yaml

DEFAULT_MODELS_PATH = Path(__file__).resolve().parent / "models.yaml"

ROLE_NAMES = ("embedding", "generator", "checker", "reranker")
_SELECTION_KEYS = ("provider", "model", "family", "price_ref", "selection_id")
_EMBEDDING_KEYS = ("dimension", "normalize", "batch_size")
_EMBEDDING_OPTIONAL_KEYS = ("query_prefix",)
_THINKING_VALUES = ("enabled", "disabled")
_LEGACY_EMBEDDING_KEYS = ("provider", "model", *_EMBEDDING_KEYS)


class ConfigError(ValueError):
    """A ``models.yaml`` problem; ``ValueError`` keeps existing callers working."""


@dataclass(frozen=True)
class EmbeddingConfig:
    provider: str
    model: str
    dimension: int
    normalize: bool
    batch_size: int
    query_prefix: str = ""  # prepended to query-side texts only; "" embeds queries raw


@dataclass(frozen=True)
class RoleConfig:
    provider: str
    model: str
    family: str
    price_ref: str
    selection_id: str
    thinking: str | None = None  # generator only: "enabled" | "disabled"; None = send nothing


@dataclass(frozen=True)
class ModelRoles:
    embedding: RoleConfig
    generator: RoleConfig
    checker: RoleConfig
    reranker: RoleConfig


def _read(path: str | Path) -> dict:
    try:
        with open(path, encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"cannot read models config {str(path)!r}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"models config {str(path)!r} is not a mapping")
    return data


def _section(data: dict, role: str, path: str | Path) -> dict:
    section = data.get(role)
    if not isinstance(section, dict):
        raise ConfigError(f"models config {str(path)!r} needs a '{role}:' mapping")
    return section


def _check_strings(section: dict, keys: tuple[str, ...], role: str) -> None:
    for key in keys:
        value = section[key]
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(
                f"models config role {role!r} key {key!r} must be a non-empty string, "
                f"got {value!r}"
            )


def _embedding_config(data: dict, path: str | Path) -> EmbeddingConfig:
    section = _section(data, "embedding", path)
    missing = [key for key in _LEGACY_EMBEDDING_KEYS if key not in section]
    if missing:
        raise ConfigError(
            f"models config {str(path)!r} role 'embedding' is missing key(s): "
            f"{', '.join(missing)}"
        )
    allowed = (*_SELECTION_KEYS, *_EMBEDDING_KEYS, *_EMBEDDING_OPTIONAL_KEYS)
    unknown = sorted(str(key) for key in section if key not in allowed)
    if unknown:
        raise ConfigError(
            f"models config {str(path)!r} role 'embedding' has unknown key(s): "
            f"{', '.join(unknown)}"
        )
    _check_strings(section, ("provider", "model"), "embedding")
    for key in ("dimension", "batch_size"):
        value = section[key]
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ConfigError(
                f"models config role 'embedding' key {key!r} must be a positive integer, "
                f"got {value!r}"
            )
    if not isinstance(section["normalize"], bool):
        raise ConfigError(
            f"models config role 'embedding' key 'normalize' must be a boolean, "
            f"got {section['normalize']!r}"
        )
    query_prefix = section.get("query_prefix", "")
    if not isinstance(query_prefix, str):
        raise ConfigError(
            f"models config role 'embedding' key 'query_prefix' must be a string, "
            f"got {query_prefix!r}"
        )
    return EmbeddingConfig(
        provider=section["provider"],
        model=section["model"],
        dimension=section["dimension"],
        normalize=section["normalize"],
        batch_size=section["batch_size"],
        query_prefix=query_prefix,
    )


def query_texts(query_prefix: str, texts: Sequence[str]) -> list[str]:
    """Query-side embed input: the configured prefix + each text. Never used for chunks."""
    return [query_prefix + text for text in texts]


def load_models_config(path: str | Path = DEFAULT_MODELS_PATH) -> EmbeddingConfig:
    """Load the ``embedding:`` mapping; every problem is a ``ConfigError`` naming the key."""
    return _embedding_config(_read(path), path)


def load_model_roles(path: str | Path = DEFAULT_MODELS_PATH) -> ModelRoles:
    """Load all four roles; missing keys, unknown keys and a same-family pair are errors."""
    data = _read(path)
    _embedding_config(data, path)
    roles: dict[str, RoleConfig] = {}
    for role in ROLE_NAMES:
        section = _section(data, role, path)
        missing = [key for key in _SELECTION_KEYS if key not in section]
        if missing:
            raise ConfigError(
                f"models config {str(path)!r} role {role!r} is missing key(s): "
                f"{', '.join(missing)}"
            )
        allowed = (
            (*_SELECTION_KEYS, *_EMBEDDING_KEYS, *_EMBEDDING_OPTIONAL_KEYS)
            if role == "embedding"
            else _SELECTION_KEYS
        )
        if role == "generator":
            allowed = (*allowed, "thinking")
        unknown = sorted(str(key) for key in section if key not in allowed)
        if unknown:
            raise ConfigError(
                f"models config {str(path)!r} role {role!r} has unknown key(s): "
                f"{', '.join(unknown)}"
            )
        _check_strings(section, _SELECTION_KEYS, role)
        fields = {key: section[key] for key in _SELECTION_KEYS}
        if "thinking" in section:
            if section["thinking"] not in _THINKING_VALUES:
                raise ConfigError(
                    f"models config role {role!r} key 'thinking' must be one of "
                    f"{', '.join(_THINKING_VALUES)}, got {section['thinking']!r}"
                )
            fields["thinking"] = section["thinking"]
        roles[role] = RoleConfig(**fields)
    if (
        roles["checker"].family.strip().casefold()
        == roles["generator"].family.strip().casefold()
    ):
        raise ConfigError(
            f"models config {str(path)!r} has checker.family == generator.family "
            f"({roles['checker'].family!r}); the grounding checker must come from a "
            f"different model family than the generator"
        )
    return ModelRoles(**roles)
