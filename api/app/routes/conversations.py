"""Signed-in conversation history routes (Story 3.13a).

Every query is scoped by ``Caller.user_id`` (see :mod:`app.conversations`); another
user's conversation answers exactly like a missing one (404 ``conversation_not_found``).
Conversations are created by asks, never by a route.
"""

from __future__ import annotations

from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, Query, Response
from fastapi.exceptions import RequestValidationError

from app import conversations as store
from app.deps.auth import Caller, require_user
from app.deps.conversations import get_conversations_conn
from app.errors import ApiErrorResponse, unauthorized
from rag.contracts import (
    ApiErrorCode,
    ConversationList,
    ConversationSummary,
    MessagePage,
)

router = APIRouter(prefix="/v1", tags=["conversations"])


def _user_id(caller: Caller) -> UUID:
    try:
        return UUID(caller.user_id)
    except ValueError:
        raise unauthorized() from None


def _not_found() -> ApiErrorResponse:
    return ApiErrorResponse(404, ApiErrorCode.conversation_not_found)


@router.get("/conversations", response_model=ConversationList)
def list_conversations(
    caller: Caller = Depends(require_user),
    conn: psycopg.Connection = Depends(get_conversations_conn),
) -> ConversationList:
    """The caller's conversations, newest ``updated_at`` first."""
    return store.list_conversations(conn, _user_id(caller))


@router.delete("/conversations", status_code=204)
def delete_all_conversations(
    caller: Caller = Depends(require_user),
    conn: psycopg.Connection = Depends(get_conversations_conn),
) -> Response:
    """Delete all of the caller's history and anonymize its ask-log rows."""
    store.delete_all_conversations(conn, _user_id(caller))
    return Response(status_code=204)


@router.get("/conversations/{conversation_id}", response_model=ConversationSummary)
def get_conversation(
    conversation_id: UUID,
    caller: Caller = Depends(require_user),
    conn: psycopg.Connection = Depends(get_conversations_conn),
) -> ConversationSummary:
    summary = store.get_conversation(conn, _user_id(caller), conversation_id)
    if summary is None:
        raise _not_found()
    return summary


@router.get("/conversations/{conversation_id}/messages", response_model=MessagePage)
def list_messages(
    conversation_id: UUID,
    cursor: str | None = None,
    limit: int = Query(store.DEFAULT_PAGE_SIZE, ge=1, le=store.MAX_PAGE_SIZE),
    caller: Caller = Depends(require_user),
    conn: psycopg.Connection = Depends(get_conversations_conn),
) -> MessagePage:
    """One oldest-first page of messages; pass ``next_cursor`` back as ``cursor``."""
    after = None
    if cursor is not None:
        try:
            after = store.decode_cursor(cursor)
        except store.InvalidCursor:
            raise RequestValidationError(
                [
                    {
                        "type": "value_error",
                        "loc": ("query", "cursor"),
                        "msg": "Invalid cursor",
                        "input": cursor,
                    }
                ]
            ) from None
    page = store.list_messages(conn, _user_id(caller), conversation_id, after=after, limit=limit)
    if page is None:
        raise _not_found()
    return page


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(
    conversation_id: UUID,
    caller: Caller = Depends(require_user),
    conn: psycopg.Connection = Depends(get_conversations_conn),
) -> Response:
    """Delete one conversation and its messages; anonymize its ask-log rows."""
    if not store.delete_conversation(conn, _user_id(caller), conversation_id):
        raise _not_found()
    return Response(status_code=204)
