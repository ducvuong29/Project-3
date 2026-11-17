"""The eval-only stage cache behind the one ``cache.run`` seam (AD-16).

Every pipeline stage call goes through :meth:`StageCache.run`. The cache is *active* only
when the caller says so (an ``X-Eval-Key`` request with ``stage_cache=true`` on a named
frozen corpus; ``rag.pipeline`` decides) and a store and a key builder are present. An
inactive cache never touches the store and reports ``hits == {}``.

When active, the eight cacheable stages (``rag.stage_keys.CACHED_STAGES``) are looked up by
their prefix-chain key. A hit returns the decoded payload and records ``hits[stage] = 1``; a
miss runs the call, stores the encoded result and records ``0``. Any other stage name is a
plain pass-through. A store failure is a miss (read) or a skipped write, with a log line, and
never changes the response.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol, TypeVar

from rag.stage_keys import CACHED_STAGES, StageKeyer

logger = logging.getLogger(__name__)

T = TypeVar("T")
PAYLOAD_VERSION = 1
CACHEABLE = frozenset(CACHED_STAGES)


class PayloadCodec(Protocol[T]):
    """Maps a stage result to JSON and back.

    ``encode`` returns ``None`` for a result that must not be stored (a ``ParseFailure``,
    a degraded rerank, a failed generation). ``decode`` returns ``None`` for a stored payload
    that no longer fits the request, which the cache treats as a miss.
    """

    def encode(self, value: T) -> Any | None: ...

    def decode(self, data: Any) -> T | None: ...


class StageStore(Protocol):
    def get(self, key: str) -> dict | None:
        """The stored payload envelope, or ``None`` when the key is absent."""

    def put(self, key: str, stage: str, payload: dict) -> None:
        """Insert once; an existing key is left untouched (never overwritten)."""


_GET_SQL = "SELECT payload FROM public.stage_cache WHERE key = %s"
_PUT_SQL = (
    "INSERT INTO public.stage_cache (key, stage, payload) VALUES (%s, %s, %s) "
    "ON CONFLICT (key) DO NOTHING"
)


class PostgresStageStore:
    """``public.stage_cache`` over the request's autocommit connection (migration 0013)."""

    def __init__(self, conn: Any) -> None:
        self._conn = conn

    def get(self, key: str) -> dict | None:
        row = self._conn.execute(_GET_SQL, (key,)).fetchone()
        return row[0] if row else None

    def put(self, key: str, stage: str, payload: dict) -> None:
        from psycopg.types.json import Jsonb

        self._conn.execute(_PUT_SQL, (key, stage, Jsonb(payload)))


@dataclass
class InMemoryStageStore:
    """Test spy: a dict store that records every read and write."""

    rows: dict[str, tuple[str, dict]] = field(default_factory=dict)
    reads: list[str] = field(default_factory=list)
    writes: list[tuple[str, str]] = field(default_factory=list)
    fail_reads: bool = False
    fail_writes: bool = False

    def get(self, key: str) -> dict | None:
        self.reads.append(key)
        if self.fail_reads:
            raise RuntimeError("store read failed")
        row = self.rows.get(key)
        return row[1] if row else None

    def put(self, key: str, stage: str, payload: dict) -> None:
        if self.fail_writes:
            raise RuntimeError("store write failed")
        self.writes.append((key, stage))
        self.rows.setdefault(key, (stage, payload))

    def stages(self) -> list[str]:
        """The stage of every stored row, in insertion order."""
        return [stage for stage, _ in self.rows.values()]


class StageCache:
    def __init__(
        self,
        enabled: bool,
        *,
        store: StageStore | None = None,
        keyer: StageKeyer | None = None,
        input_sha256: str = "",
    ) -> None:
        self._active = bool(enabled and store is not None and keyer is not None)
        self._store = store
        self._keyer = keyer
        self._input = input_sha256
        self._bypass = False
        self.hits: dict[str, int] = {}

    @property
    def active(self) -> bool:
        return self._active

    def hit(self, stage: str) -> bool:
        return self.hits.get(stage) == 1

    def bypass_downstream(self) -> None:
        """Stop reading and writing from now on.

        Called when a stage result is a fallback (split parse failure, degraded rerank):
        later stages would otherwise store results computed from it under the key of the
        healthy path.
        """
        self._bypass = True

    def run(
        self,
        stage: str,
        call: Callable[[], T],
        *,
        payload_codec: PayloadCodec[T] | None = None,
        content: Any = None,
    ) -> T:
        if not self._active or stage not in CACHEABLE:
            return call()
        self.hits.setdefault(stage, 0)
        if self._bypass:
            return call()
        if payload_codec is None:
            raise ValueError(f"cacheable stage {stage!r} needs a payload codec")
        assert self._keyer is not None and self._store is not None
        key = self._keyer.key(stage, content)
        found, writable = self._read(key, stage, payload_codec)
        if found is not None:
            self.hits[stage] = 1
            return found
        value = call()
        if writable:
            self._write(key, stage, payload_codec.encode(value))
        return value

    def _read(self, key: str, stage: str, codec: PayloadCodec[T]) -> tuple[T | None, bool]:
        """``(decoded hit or None, whether a miss may be stored)``."""
        assert self._store is not None
        try:
            envelope = self._store.get(key)
        except Exception as exc:
            logger.warning("stage_cache_read_failed stage=%s error=%s", stage, type(exc).__name__)
            return None, False
        if envelope is None:
            return None, True
        if not isinstance(envelope, dict) or envelope.get("input_sha256") != self._input:
            logger.warning("stage_cache_input_mismatch stage=%s", stage)
            return None, False
        try:
            return codec.decode(envelope.get("data")), True
        except Exception as exc:
            logger.warning("stage_cache_decode_failed stage=%s error=%s", stage, type(exc).__name__)
            return None, False

    def _write(self, key: str, stage: str, data: Any | None) -> None:
        if data is None:
            return
        assert self._store is not None
        envelope = {"v": PAYLOAD_VERSION, "input_sha256": self._input, "data": data}
        try:
            self._store.put(key, stage, envelope)
        except Exception as exc:
            logger.warning("stage_cache_write_failed stage=%s error=%s", stage, type(exc).__name__)
