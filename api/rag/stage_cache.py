"""The one pass-through that reports ``usage.cache_hits`` (Story 3.9a).

``stage_cache=true`` is observably a no-op in Epic 3: the real stage cache is
Epic 4. Every pipeline stage call goes through :meth:`StageCache.run`, which
records ``cache_hits[stage] = 0`` for each stage that actually ran (including a
stage whose call raised) and returns the call's result or exception unchanged.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


class StageCache:
    def __init__(self, enabled: bool) -> None:
        self._enabled = enabled
        self.hits: dict[str, int] = {}

    def run(self, stage: str, call: Callable[[], T]) -> T:
        try:
            return call()
        finally:
            if self._enabled:
                self.hits.setdefault(stage, 0)
