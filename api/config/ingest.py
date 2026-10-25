"""Strict loader for ``ingest.yaml``: the worker heartbeat and lease timings."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

DEFAULT_INGEST_PATH = Path(__file__).resolve().parent / "ingest.yaml"

_KEYS = ("heartbeat_seconds", "lease_seconds")


@dataclass(frozen=True)
class IngestConfig:
    heartbeat_seconds: int
    lease_seconds: int

    def __post_init__(self) -> None:
        for key in _KEYS:
            value = getattr(self, key)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"ingest config {key!r} must be a positive integer, got {value!r}")
        if self.heartbeat_seconds >= self.lease_seconds:
            raise ValueError("ingest config 'heartbeat_seconds' must be < 'lease_seconds'")


def load_ingest_config(path: str | Path = DEFAULT_INGEST_PATH) -> IngestConfig:
    """Load the strict ``worker:`` mapping; every problem is a ``ValueError`` naming the path/key."""
    try:
        with open(path, encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise ValueError(f"cannot read ingest config {str(path)!r}: {exc}") from exc
    if isinstance(data, dict):
        unknown_top = sorted(str(key) for key in data if key != "worker")
        if unknown_top:
            raise ValueError(
                f"ingest config {str(path)!r} has unknown top-level key(s): {', '.join(unknown_top)}"
            )
    section = data.get("worker") if isinstance(data, dict) else None
    if not isinstance(section, dict):
        raise ValueError(f"ingest config {str(path)!r} needs a 'worker:' mapping")
    missing = [key for key in _KEYS if key not in section]
    if missing:
        raise ValueError(f"ingest config {str(path)!r} is missing key(s): {', '.join(missing)}")
    unknown = sorted(str(key) for key in section if key not in _KEYS)
    if unknown:
        raise ValueError(f"ingest config {str(path)!r} has unknown key(s): {', '.join(unknown)}")
    return IngestConfig(**{key: section[key] for key in _KEYS})
