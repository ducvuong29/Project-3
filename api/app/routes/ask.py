"""``POST /v1/ask`` SSE transport (Story 3.3b; product path in 3.9a; log in 3.9b).

Both the citizen ``prod`` path and the eval rungs are served here; the gate decides
which values reach the pipeline. The route also takes the conversation's session
advisory lock on the per-request connection before building the run (409
``conversation_busy`` when another ask holds it) and wraps the pipeline events in
``logged_frames``: ``claim``/``gap``/``debug``/terminal events are buffered until
the writer has inserted the ``pipeline_log`` row, and a failed INSERT replaces the
buffered terminal with one synthetic ``error{internal,retryable:true}``. The
response subclass runs ``AskLogWriter.finalize`` from its ASGI ``finally`` so an
abandoned stream still writes its ``client_disconnected`` row and releases the lock.
A supplied ``conversation_id`` must belong to the caller (404 ``conversation_not_found``
before anything streams); the completed turn is appended to history by the writer.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import StreamingResponse
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.types import Receive, Scope, Send

from app.ask_gate import privilege_for, resolve_ask
from app.ask_log import AskLogWriter, _user_uuid, logged_frames
from app.conversations import owns_conversation
from app.deps.ask import (
    AskServicesFactory,
    build_env,
    get_ask_services,
    get_ownership_conn_factory,
    verify_eval_key,
)
from app.deps.auth import Caller, require_user
from app.errors import ApiErrorResponse, misconfigured
from rag.contracts import ApiErrorCode
from rag.effective import today_ict
from rag.pipeline import run_pipeline

router = APIRouter(prefix="/v1", tags=["ask"])
logger = logging.getLogger(__name__)

_LOCK_SQL = "SELECT pg_try_advisory_lock(hashtextextended(%s::text, 0))"


def _lock_conversation(conn: Any, conversation_id: UUID) -> bool:
    """Take the conversation's session advisory lock; ``False`` when another ask holds it."""
    row = conn.execute(_LOCK_SQL, (conversation_id,)).fetchone()
    return bool(row and row[0])


async def _require_owned(conn: Any, caller: Caller, conversation_id: UUID) -> None:
    """404 ``conversation_not_found`` unless the caller owns the supplied conversation id."""
    user_id = _user_uuid(caller.user_id)
    try:
        owned = user_id is not None and await run_in_threadpool(
            owns_conversation, conn, user_id, conversation_id
        )
    except Exception as exc:
        logger.error("conversation ownership check failed: %s", type(exc).__name__)
        raise misconfigured() from None
    if not owned:
        raise ApiErrorResponse(404, ApiErrorCode.conversation_not_found)


class _AskStreamingResponse(StreamingResponse):
    """Finalizes the ask log even when ASGI-2.3 abandons the sync frame generator.

    With ``spec_version`` 2.3 Starlette cancels ``stream_response`` on disconnect
    and returns normally, so ``sse_frames``' own ``finally`` is not deterministic;
    this ASGI-level ``finally`` always runs, and ``finalize`` is idempotent.
    """

    def __init__(
        self,
        content: Iterable[str],
        *,
        finalize: Callable[[], None],
        headers: dict[str, str],
    ) -> None:
        super().__init__(
            content, media_type="text/event-stream", headers=headers
        )
        self._finalize = finalize

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            await run_in_threadpool(self._finalize)


async def _json_body(request: Request) -> dict[str, Any]:
    try:
        body = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError, RecursionError) as exc:
        raise RequestValidationError(
            [
                {
                    "type": "json_invalid",
                    "loc": ("body",),
                    "msg": "Invalid JSON body",
                    "input": {},
                }
            ]
        ) from exc
    if not isinstance(body, dict):
        raise RequestValidationError(
            [
                {
                    "type": "dict_type",
                    "loc": ("body",),
                    "msg": "Input should be a valid dictionary",
                    "input": body,
                }
            ]
        )
    return body


def sse_frames(
    events: Iterable[Any], *, close: Callable[[], None]
) -> Iterator[str]:
    """Frame each event as SSE and run ``close`` when iteration ends or stops."""
    last_type: str | None = None
    try:
        for event in events:
            last_type = event.type
            yield f"event: {event.type}\ndata: {event.model_dump_json()}\n\n"
    finally:
        logger.info("ask stream ended: last event %s", last_type or "none")
        close()


@router.post("/ask", include_in_schema=False)
async def ask(
    request: Request,
    caller: Caller = Depends(require_user),
    services_factory: AskServicesFactory = Depends(get_ask_services),
    ownership_conn_factory: Callable[[], Any] = Depends(get_ownership_conn_factory),
) -> StreamingResponse:
    """Stream the pipeline's events; the gate runs before any port is built."""
    settings = request.app.state.settings
    eval_key = verify_eval_key(request, settings)
    privilege = privilege_for(caller.role, eval_key=eval_key)

    body = await _json_body(request)
    rungs = request.app.state.rungs
    if rungs is None:
        logger.error("rung registry is unavailable")
        raise misconfigured()
    try:
        now = datetime.now(timezone.utc)
        resolved = resolve_ask(body, privilege, rungs, now=now)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors(), body=body) from exc

    if not resolved.conversation_is_new:
        # Authorization first: a misconfigured pipeline must not mask a 404, and the
        # existence of another user's conversation must not leak through a 500.
        owner_conn = await run_in_threadpool(ownership_conn_factory)
        try:
            await _require_owned(owner_conn, caller, resolved.conversation_id)
        finally:
            owner_conn.close()

    services = await run_in_threadpool(services_factory)
    try:
        try:
            locked = await run_in_threadpool(
                _lock_conversation, services.conn, resolved.conversation_id
            )
        except Exception as exc:
            logger.error("conversation lock failed: %s", type(exc).__name__)
            raise misconfigured() from None
        if not locked:
            logger.info("ask conversation is busy")
            raise ApiErrorResponse(409, ApiErrorCode.conversation_busy)
        env = await run_in_threadpool(
            build_env, settings, resolved, services, today_ict(now)
        )
        writer = AskLogWriter(services.conn, resolved, env, caller.user_id)
        events = run_pipeline(resolved, services.ports, env)
    except BaseException:
        services.conn.close()
        raise
    return _AskStreamingResponse(
        sse_frames(logged_frames(events, writer, env), close=writer.finalize),
        finalize=writer.finalize,
        headers={"Cache-Control": "no-cache"},
    )
