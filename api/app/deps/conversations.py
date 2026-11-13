"""Request-scoped connection for the conversation routes (Story 3.13a).

One short-lived autocommit psycopg connection per request on ``DATABASE_URL``; missing
configuration is a 500 ``internal`` (never a startup crash). Routes scope every query by
``Caller.user_id``; they need no storage, quota or search adapters.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator

import psycopg
from fastapi import Request

from app.errors import misconfigured

logger = logging.getLogger(__name__)


def get_conversations_conn(request: Request) -> Iterator[psycopg.Connection]:
    settings = request.app.state.settings
    if not settings.database_url:
        logger.error("conversation routes are not configured: DATABASE_URL is unset")
        raise misconfigured()
    try:
        conn = psycopg.connect(settings.database_url, connect_timeout=5, autocommit=True)
    except Exception:
        logger.exception("conversation routes: database connect failed")
        raise misconfigured() from None
    try:
        yield conn
    finally:
        conn.close()
