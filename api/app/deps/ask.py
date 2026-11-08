"""Dependencies for the eval-only ``/v1/ask`` stream (Story 3.3b).

The route verifies the eval key itself, then resolves the request gate, and only
then calls the factory returned by :func:`get_ask_services`. Building the pipeline
ports is therefore after every auth/privilege error, and missing pipeline settings
surface as the ``misconfigured`` 500 envelope instead of an import-time crash.

The request's psycopg connection stays open for ``corpus_as_of`` and the stream;
the frame generator closes it in its ``finally`` (see ``app/routes/ask.py``).
"""

from __future__ import annotations

import hmac
import logging
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from functools import partial
from typing import Any, Literal, cast
from zoneinfo import ZoneInfo

import psycopg
from fastapi import Request

from adapters import registry
from adapters.rerank.unavailable import UnavailableReranker
from adapters.search_index import qdrant as qdrant_adapter
from app.ask_gate import ResolvedAsk
from app.errors import forbidden, misconfigured
from config.settings import Settings
from rag.chunks import PostgresChunkStore
from rag.config import config_hash
from rag.domains import corpus_as_of
from rag.pipeline import PipelineEnv, PipelinePorts
from rag.query_terms import PostgresTermLookup
from rag.tokens import TokenCounter

logger = logging.getLogger(__name__)

_ICT = ZoneInfo("Asia/Ho_Chi_Minh")
_EVAL_KEY_HEADER = "X-Eval-Key"


@dataclass(frozen=True)
class AskServices:
    """The pipeline ports plus the connection ``corpus_as_of`` and the stream use."""

    ports: PipelinePorts
    conn: Any


AskServicesFactory = Callable[[], AskServices]


def verify_eval_key(request: Request, settings: Settings) -> bool:
    """Return whether the request carries the configured eval key.

    No header means no eval privilege. A sent key is compared in constant time;
    a mismatch, including every key when ``EVAL_KEY`` is unset, is a 403.
    """
    sent = request.headers.get(_EVAL_KEY_HEADER)
    if sent is None:
        return False
    expected = settings.eval_key
    if expected is None:
        logger.warning("X-Eval-Key rejected: EVAL_KEY is not set")
        raise forbidden()
    if not hmac.compare_digest(sent.encode("utf-8"), expected.encode("utf-8")):
        logger.warning("X-Eval-Key rejected: key mismatch")
        raise forbidden()
    return True


def build_ask_services(
    settings: Settings, environ: Mapping[str, str], counter: TokenCounter
) -> AskServices:
    """Build the real pipeline ports; missing configuration is a 500 ``internal``."""
    if not settings.database_url or not settings.qdrant_url:
        logger.error("ask pipeline is not configured")
        raise misconfigured()
    try:
        conn = psycopg.connect(settings.database_url, connect_timeout=5)
    except Exception:
        logger.exception("ask pipeline is not configured: database connect failed")
        raise misconfigured() from None
    try:
        try:
            reranker = registry.resolve("reranker", environ)
        except Exception:
            logger.exception("ask reranker unavailable; continuing in degraded mode")
            reranker = UnavailableReranker("reranker configuration unavailable")
        ports = PipelinePorts(
            embedder=registry.resolve("embedding", environ),
            search_index=qdrant_adapter.QdrantIndex(
                qdrant_adapter.connect(settings.qdrant_url, settings.qdrant_api_key)
            ),
            generator=registry.resolve("generator", environ),
            checker=registry.resolve("checker", environ),
            chunks=PostgresChunkStore(conn),
            counter=counter,
            terms=PostgresTermLookup(conn),
            reranker=reranker,
        )
    except Exception:
        conn.close()
        logger.exception("ask pipeline is not configured: port construction failed")
        raise misconfigured() from None
    return AskServices(ports=ports, conn=conn)


def get_ask_services(request: Request) -> AskServicesFactory:
    """Return a factory; the handler calls it only after the gate passes."""
    return partial(
        build_ask_services,
        request.app.state.settings,
        os.environ,
        request.app.state.token_counter,
    )


def build_env(
    settings: Settings, ask: ResolvedAsk, conn: Any, today: date
) -> PipelineEnv:
    """Build the run-level values; no live corpus build is a 500 before streaming."""
    try:
        built = corpus_as_of(conn)
    except Exception as exc:
        logger.error("corpus version lookup failed: %s", type(exc).__name__)
        raise misconfigured() from None
    if built is None:
        logger.error("no corpus version built")
        raise misconfigured()
    index_version = "live" if settings.app_env == "prod" else settings.app_env
    return PipelineEnv(
        config_hash=config_hash(ask.config),
        git_commit=os.environ.get("GIT_COMMIT") or "unknown",
        today=today,
        corpus_as_of=datetime(built.year, built.month, built.day, tzinfo=_ICT),
        index_version=cast(Literal["live", "dev", "test"], index_version),
    )
