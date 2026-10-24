"""Strict loader for ``models.yaml``: the embedder pin (provider, model, dimension)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

DEFAULT_MODELS_PATH = Path(__file__).resolve().parent / "models.yaml"

_STR_KEYS = ("provider", "model")
_INT_KEYS = ("dimension", "batch_size")
_BOOL_KEYS = ("normalize",)
_KEYS = (*_STR_KEYS, *_INT_KEYS, *_BOOL_KEYS)


@dataclass(frozen=True)
class EmbeddingConfig:
    provider: str
    model: str
    dimension: int
    normalize: bool
    batch_size: int


def load_models_config(path: str | Path = DEFAULT_MODELS_PATH) -> EmbeddingConfig:
    """Load the ``embedding:`` mapping; every problem is a ``ValueError`` naming the key."""
    try:
        with open(path, encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    except (OSError, yaml.YAMLError) as exc:
        raise ValueError(f"cannot read models config {str(path)!r}: {exc}") from exc
    section = data.get("embedding") if isinstance(data, dict) else None
    if not isinstance(section, dict):
        raise ValueError(f"models config {str(path)!r} needs an 'embedding:' mapping")
    missing = [key for key in _KEYS if key not in section]
    if missing:
        raise ValueError(f"models config {str(path)!r} is missing key(s): {', '.join(missing)}")
    unknown = sorted(str(key) for key in section if key not in _KEYS)
    if unknown:
        raise ValueError(f"models config {str(path)!r} has unknown key(s): {', '.join(unknown)}")
    for key in _STR_KEYS:
        value = section[key]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"models config {key!r} must be a non-empty string, got {value!r}")
    for key in _INT_KEYS:
        value = section[key]
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"models config {key!r} must be a positive integer, got {value!r}")
    for key in _BOOL_KEYS:
        if not isinstance(section[key], bool):
            raise ValueError(f"models config {key!r} must be a boolean, got {section[key]!r}")
    return EmbeddingConfig(**{key: section[key] for key in _KEYS})
