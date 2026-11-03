"""Served eval-only ``POST /v1/ask`` SSE transport (Story 3.3b).

The route never edits pipeline events: each ``AskEvent`` becomes exactly one
``event:``/``data:`` frame. ``prod`` is rejected until Story 3.9 serves the
product path on this same route.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import StreamingResponse
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from app.ask_gate import privilege_for, resolve_ask
from app.deps.ask import (
    AskServicesFactory,
    build_env,
    get_ask_services,
    verify_eval_key,
)
from app.deps.auth import Caller, require_user
from app.errors import ApiErrorResponse, misconfigured
from rag.contracts import ApiErrorCode, Rung
from rag.effective import today_ict
from rag.pipeline import run_pipeline

router = APIRouter(prefix="/v1", tags=["ask"])
logger = logging.getLogger(__name__)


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

    if resolved.rung is Rung.prod:
        raise ApiErrorResponse(409, ApiErrorCode.rung_not_available)

    services = await run_in_threadpool(services_factory)
    try:
        env = await run_in_threadpool(
            build_env, settings, resolved, services.conn, today_ict(now)
        )
        events = run_pipeline(resolved, services.ports, env)
    except BaseException:
        services.conn.close()
        raise
    return StreamingResponse(
        sse_frames(events, close=services.conn.close),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )
