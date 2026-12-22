"""Dependencies for the ``/v1/ask`` stream (Story 3.3b; product path in 3.9a).

The route verifies the eval key itself, then resolves the request gate, and only
then calls the factory returned by :func:`get_ask_services`. Building the pipeline
ports is therefore after every auth/privilege error, and missing pipeline settings
surface as the ``misconfigured`` 500 envelope instead of an import-time crash.

The request's psycopg connection stays open for the corpus version lookup, the
conversation advisory lock and the stream; ``AskLogWriter.finalize`` closes it
(see ``app/routes/ask.py``). The connection is autocommit: each read commits, so a
failed read cannot abort the later log INSERT, and the row commits on ``close()``
without an explicit ``commit()``. Session advisory locks are unaffected.
"""

from __future__ import annotations

import hmac
import logging
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from functools import partial
from typing import Any
from zoneinfo import ZoneInfo

import psycopg
from fastapi import Request

from adapters import registry
from adapters.rerank.unavailable import UnavailableReranker
from adapters.search_index import qdrant as qdrant_adapter
from app.ask_gate import ResolvedAsk
from app.errors import ApiErrorResponse, forbidden, misconfigured
from app.provenance import git_commit
from config.settings import Settings
from rag.chunks import PostgresChunkStore
from rag.config import config_hash
from rag.contracts import ApiErrorCode
from rag.domains import corpus_as_of
from rag.pipeline import PipelineEnv, PipelinePorts
from rag.ports import CollectionNotFound, SearchIndex, collection_name
from rag.query_terms import PostgresTermLookup
from rag.small_talk import SmallTalkRouter
from rag.stage_cache import PostgresStageStore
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
    conn.autocommit = True
    try:
        try:
            reranker = registry.resolve("reranker", environ)
        except Exception:
            logger.exception("ask reranker unavailable; continuing in degraded mode")
            reranker = UnavailableReranker("reranker configuration unavailable")
        embedder = registry.resolve("embedding", environ)
        ports = PipelinePorts(
            embedder=embedder,
            search_index=qdrant_adapter.QdrantIndex(
                qdrant_adapter.connect(settings.qdrant_url, settings.qdrant_api_key)
            ),
            generator=registry.resolve("generator", environ),
            checker=registry.resolve("checker", environ),
            chunks=PostgresChunkStore(conn),
            counter=counter,
            terms=PostgresTermLookup(conn),
            reranker=reranker,
            stage_store=PostgresStageStore(conn),
            small_talk=SmallTalkRouter(embedder),
        )
    except Exception:
        conn.close()
        logger.exception("ask pipeline is not configured: port construction failed")
        raise misconfigured() from None
    return AskServices(ports=ports, conn=conn)


def open_ownership_conn(settings: Settings) -> Any:
    """A short-lived autocommit connection for the conversation ownership check.

    Needs only ``DATABASE_URL``, so the check can run before the pipeline ports are
    built and a misconfigured pipeline cannot mask a 404.
    """
    if not settings.database_url:
        logger.error("ask ownership check is not configured: DATABASE_URL is unset")
        raise misconfigured()
    try:
        return psycopg.connect(settings.database_url, connect_timeout=5, autocommit=True)
    except Exception:
        logger.exception("ask ownership check: database connect failed")
        raise misconfigured() from None


def get_ownership_conn_factory(request: Request) -> Callable[[], Any]:
    """Return a factory; the handler calls it only for a supplied conversation id."""
    return partial(open_ownership_conn, request.app.state.settings)


def get_ask_services(request: Request) -> AskServicesFactory:
    """Return a factory; the handler calls it only after the gate passes."""
    return partial(
        build_ask_services,
        request.app.state.settings,
        os.environ,
        request.app.state.token_counter,
    )


_VERSION_SQL = (
    "SELECT fingerprint, built_at FROM public.corpus_versions "
    "WHERE name = %s AND layout = %s AND tokenizer = %s"
)
_VERSION_LATEST_SQL = (
    "SELECT fingerprint, built_at FROM public.corpus_versions "
    "WHERE name = %s ORDER BY built_at DESC LIMIT 1"
)


def _named_version(conn: Any, ask: ResolvedAsk) -> tuple[str | None, datetime]:
    """The ``(fingerprint, built_at)`` row for a named version, or 409 ``corpus_mismatch``.

    A rung with no layout needs no collection, so any row of the name supplies
    ``built_at``; every other rung needs its own ``(layout, tokenizer)`` row.
    """
    config = ask.config
    try:
        if config.layout == "none":
            row = conn.execute(_VERSION_LATEST_SQL, (ask.corpus_version,)).fetchone()
        else:
            row = conn.execute(
                _VERSION_SQL, (ask.corpus_version, config.layout, config.tokenizer)
            ).fetchone()
    except Exception as exc:
        logger.error("corpus version lookup failed: %s", type(exc).__name__)
        raise misconfigured() from None
    if row is None:
        raise ApiErrorResponse(409, ApiErrorCode.corpus_mismatch)
    return row[0], row[1]


def _verify_fingerprint(
    search_index: SearchIndex, ask: ResolvedAsk, expected: str | None
) -> None:
    """409 ``corpus_mismatch`` unless the rung's collection carries the version fingerprint.

    Runs before streaming starts. A missing layout collection is left to the
    pipeline's terminal ``error{layout_unavailable}`` path, and a request never
    restores a version.
    """
    config = ask.config
    if config.layout == "none":
        return
    try:
        collection = collection_name(ask.corpus_version, config.layout, config.tokenizer)
    except ValueError:
        raise ApiErrorResponse(409, ApiErrorCode.corpus_mismatch) from None
    try:
        exists = search_index.collection_exists(collection)
    except Exception:
        logger.exception("corpus fingerprint check failed: collection lookup error")
        raise misconfigured() from None
    if not exists:
        return
    try:
        metadata = search_index.collection_metadata(collection)
    except CollectionNotFound:
        return
    except Exception:
        logger.exception("corpus fingerprint check failed: metadata lookup error")
        raise misconfigured() from None
    if expected is None or metadata.get("fingerprint") != expected:
        raise ApiErrorResponse(409, ApiErrorCode.corpus_mismatch)


def build_env(
    settings: Settings, ask: ResolvedAsk, services: AskServices, today: date
) -> PipelineEnv:
    """Build the run-level values; no live build is a 500 and a bad version a 409."""
    if ask.corpus_version == "live":
        try:
            built = corpus_as_of(services.conn)
        except Exception as exc:
            logger.error("corpus version lookup failed: %s", type(exc).__name__)
            raise misconfigured() from None
        if built is None:
            logger.error("no corpus version built")
            raise misconfigured()
        corpus_built_at = datetime(built.year, built.month, built.day, tzinfo=_ICT)
        index_version = "live" if settings.app_env == "prod" else settings.app_env
        corpus_fingerprint = None  # the live corpus changes, so nothing is cacheable on it
    else:
        fingerprint, built_at = _named_version(services.conn, ask)
        _verify_fingerprint(services.ports.search_index, ask, fingerprint)
        corpus_built_at = built_at.astimezone(_ICT)
        index_version = ask.corpus_version
        corpus_fingerprint = fingerprint
    return PipelineEnv(
        config_hash=config_hash(ask.config),
        git_commit=git_commit(os.environ),
        today=today,
        corpus_as_of=corpus_built_at,
        index_version=index_version,
        corpus_fingerprint=corpus_fingerprint,
    )
