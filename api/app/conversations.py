"""Conversation history store (Story 3.13a): the only module that touches
``conversations`` / ``messages``.

Every function takes the caller's user id and scopes its SQL by it explicitly (the API
uses a direct ``DATABASE_URL`` connection, so RLS is defence in depth, not the guard):
another user's conversation is indistinguishable from a missing one. Stored assistant
replies are display-only; no pipeline stage reads these tables (FR-19).

Connections are psycopg connections; writes use ``conn.transaction()``.
"""

from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from rag.contracts import (
    AnswerPayload,
    AnswerStatus,
    ConversationList,
    ConversationSummary,
    MessageItem,
    MessagePage,
)
from rag.effective import today_ict
from rag.messages_vi import FR15_REMINDERS

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100

_CLAIM_KEYS = ("claim_id", "part_id", "text", "verdict", "kind", "citations")
_GAP_KEYS = ("part_id", "kind", "text")


class InvalidCursor(ValueError):
    """The opaque message-page cursor could not be decoded."""


# ------------------------------------------------------------------ cursor codec


def encode_cursor(created_at: datetime, message_id: UUID) -> str:
    raw = json.dumps(
        {"created_at": created_at.isoformat(), "message_id": str(message_id)},
        separators=(",", ":"),
    )
    return base64.urlsafe_b64encode(raw.encode("ascii")).decode("ascii").rstrip("=")


def decode_cursor(cursor: str) -> tuple[datetime, UUID]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        data = json.loads(base64.b64decode(padded, altchars=b"-_", validate=True))
        created_at = datetime.fromisoformat(data["created_at"])
        message_id = UUID(data["message_id"])
    except (binascii.Error, ValueError, KeyError, TypeError, AttributeError, UnicodeError) as exc:
        raise InvalidCursor("malformed cursor") from exc
    if created_at.tzinfo is None:
        raise InvalidCursor("cursor timestamp has no zone")
    return created_at, message_id


# ------------------------------------------------------------- the assistant row


@dataclass(frozen=True)
class AssistantTurn:
    """The assistant ``messages`` row derived from one ask's terminal and events."""

    content: str
    answer_status: str | None
    error_code: str | None
    citations: list[dict[str, Any]]
    answer_payload: dict[str, Any] | None
    corpus_as_of: date | None


def _union_citations(claims: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Claim-event citations in first-seen order, one per (chunk, clause)."""
    seen: set[tuple[Any, Any]] = set()
    union: list[dict[str, Any]] = []
    for claim in claims:
        for citation in claim.get("citations", []):
            key = (citation["chunk_id"], citation.get("clause"))
            if key not in seen:
                seen.add(key)
                union.append(citation)
    return union


def build_assistant_turn(
    terminal: dict[str, Any],
    claims: list[dict[str, Any]],
    gaps: list[dict[str, Any]],
) -> AssistantTurn:
    """Map a terminal event dump plus the claim/gap event dumps to the assistant row.

    A ``final`` without ``message_vi`` is an answer: status, citations, ``corpus_as_of``
    and the display payload are stored. ``error``, ``clarify`` and a ``final`` carrying
    ``message_vi`` (non-Vietnamese) store the shown text with a null ``answer_status``.
    """
    kind = terminal["type"]
    if kind == "error":
        return AssistantTurn(terminal["message_vi"], None, terminal["code"], [], None, None)
    if kind == "clarify":
        return AssistantTurn(terminal["question_vi"], None, None, [], None, None)
    corpus_as_of = today_ict(datetime.fromisoformat(terminal["corpus_as_of"]))
    if terminal.get("message_vi") is not None:
        return AssistantTurn(terminal["message_vi"], None, None, [], None, corpus_as_of)
    payload = AnswerPayload(
        claims=[{key: claim[key] for key in _CLAIM_KEYS} for claim in claims],
        gaps=[{key: gap[key] for key in _GAP_KEYS} for gap in gaps],
        trust_summary=terminal["trust_summary"],
        suggestions=terminal["suggestions"],
        follow_ups=terminal.get("follow_ups", []),
        status_counts=terminal.get("status_counts"),
        interpretation=terminal.get("interpretation"),
        reminders=list(FR15_REMINDERS),
    )
    texts = [claim["text"] for claim in claims]
    return AssistantTurn(
        content="\n".join(texts) if texts else terminal["trust_summary"]["text"],
        answer_status=terminal["answer_status"],
        error_code=None,
        citations=_union_citations(claims),
        answer_payload=payload.model_dump(mode="json"),
        corpus_as_of=corpus_as_of,
    )


# ----------------------------------------------------------------------- writes

_OWNS_SQL = (
    "SELECT 1 FROM public.conversations WHERE conversation_id = %s AND user_id = %s"
)
_CREATE_SQL = """
INSERT INTO public.conversations (conversation_id, user_id, title, created_at, updated_at)
VALUES (%s, %s, %s, %s, %s)
ON CONFLICT (conversation_id) DO UPDATE SET updated_at = EXCLUDED.updated_at
WHERE public.conversations.user_id = EXCLUDED.user_id
RETURNING conversation_id
"""
_BUMP_SQL = """
UPDATE public.conversations SET updated_at = %s
WHERE conversation_id = %s AND user_id = %s
RETURNING conversation_id
"""
_MESSAGE_SQL = """
INSERT INTO public.messages (
    message_id, conversation_id, user_id, role, content, answer_status, error_code,
    citations, answer_payload, corpus_as_of, created_at
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
"""
_BACKFILL_SQL = "UPDATE public.pipeline_log SET message_id = %s WHERE request_id = %s"


def owns_conversation(conn: Any, user_id: UUID, conversation_id: UUID) -> bool:
    return conn.execute(_OWNS_SQL, (conversation_id, user_id)).fetchone() is not None


def append_turn(
    conn: Any,
    *,
    user_id: UUID,
    conversation_id: UUID,
    is_new: bool,
    title: str,
    request_id: UUID,
    question: str,
    assistant: AssistantTurn,
    now: datetime | None = None,
) -> bool:
    """Append one completed turn in a single transaction and backfill the log row.

    Creates the conversation (title = the full first question) when ``is_new``, else bumps
    ``updated_at``. Returns ``False`` and writes nothing when the conversation no longer
    exists for this user (deleted mid-ask). The user message is stamped one microsecond
    before the assistant message so ``(created_at, message_id)`` order keeps them in turn.
    """
    asked_at = now or datetime.now(timezone.utc)
    answered_at = asked_at + timedelta(microseconds=1)
    with conn.transaction():
        if is_new:
            row = conn.execute(
                _CREATE_SQL, (conversation_id, user_id, title, asked_at, answered_at)
            ).fetchone()
        else:
            row = conn.execute(_BUMP_SQL, (answered_at, conversation_id, user_id)).fetchone()
        if row is None:
            return False
        conn.execute(
            _MESSAGE_SQL,
            (uuid4(), conversation_id, user_id, "user", question, None, None,
             Jsonb([]), None, None, asked_at),
        )
        assistant_id = uuid4()
        conn.execute(
            _MESSAGE_SQL,
            (assistant_id, conversation_id, user_id, "assistant", assistant.content,
             assistant.answer_status, assistant.error_code, Jsonb(assistant.citations),
             Jsonb(assistant.answer_payload) if assistant.answer_payload is not None else None,
             assistant.corpus_as_of, answered_at),
        )
        conn.execute(_BACKFILL_SQL, (assistant_id, request_id))
    return True


_ANONYMIZE_REQUEST_SQL = (
    "UPDATE public.pipeline_log SET question = NULL, user_id = NULL WHERE request_id = %s"
)
_ANONYMIZE_ONE_SQL = (
    "UPDATE public.pipeline_log SET question = NULL, user_id = NULL "
    "WHERE conversation_id = %s AND user_id = %s"
)
_ANONYMIZE_ALL_SQL = (
    "UPDATE public.pipeline_log SET question = NULL, user_id = NULL WHERE user_id = %s"
)
_DELETE_ONE_SQL = (
    "DELETE FROM public.conversations WHERE conversation_id = %s AND user_id = %s "
    "RETURNING conversation_id"
)
_DELETE_ALL_SQL = "DELETE FROM public.conversations WHERE user_id = %s"


def anonymize_request(conn: Any, request_id: UUID) -> None:
    """Anonymize one ask's log row (its conversation vanished mid-ask)."""
    conn.execute(_ANONYMIZE_REQUEST_SQL, (request_id,))


def delete_conversation(conn: Any, user_id: UUID, conversation_id: UUID) -> bool:
    """Delete one conversation (messages cascade) and anonymize its log rows.

    ``False`` when the caller has no such conversation. ``request_id`` is kept.
    """
    with conn.transaction():
        deleted = conn.execute(_DELETE_ONE_SQL, (conversation_id, user_id)).fetchone()
        if deleted is None:
            return False
        conn.execute(_ANONYMIZE_ONE_SQL, (conversation_id, user_id))
    return True


def delete_all_conversations(conn: Any, user_id: UUID) -> None:
    """Delete every conversation of the caller and anonymize all of the caller's log rows."""
    with conn.transaction():
        conn.execute(_DELETE_ALL_SQL, (user_id,))
        conn.execute(_ANONYMIZE_ALL_SQL, (user_id,))


# ------------------------------------------------------------------------ reads

_SUMMARY_SQL = """
SELECT c.conversation_id, c.title, c.created_at, c.updated_at,
       (SELECT m.answer_status FROM public.messages m
         WHERE m.conversation_id = c.conversation_id AND m.role = 'assistant'
         ORDER BY m.created_at DESC, m.message_id DESC LIMIT 1)
FROM public.conversations c
WHERE c.user_id = %s
"""
_LIST_SQL = _SUMMARY_SQL + " ORDER BY c.updated_at DESC, c.conversation_id"
_GET_SQL = _SUMMARY_SQL + " AND c.conversation_id = %s"
_MESSAGES_SQL = """
SELECT message_id, role, content, answer_status, error_code, citations, answer_payload,
       corpus_as_of, created_at
FROM public.messages
WHERE conversation_id = %s AND user_id = %s
"""
_AFTER_CURSOR = " AND (created_at, message_id) > (%s, %s)"
_MESSAGES_ORDER = " ORDER BY created_at, message_id LIMIT %s"


def _summary(row: tuple[Any, ...]) -> ConversationSummary:
    return ConversationSummary(
        conversation_id=row[0], title=row[1], created_at=row[2], updated_at=row[3],
        last_answer_status=AnswerStatus(row[4]) if row[4] is not None else None,
    )


def list_conversations(conn: Any, user_id: UUID) -> ConversationList:
    rows = conn.execute(_LIST_SQL, (user_id,)).fetchall()
    return ConversationList(items=[_summary(row) for row in rows])


def get_conversation(
    conn: Any, user_id: UUID, conversation_id: UUID
) -> ConversationSummary | None:
    row = conn.execute(_GET_SQL, (user_id, conversation_id)).fetchone()
    return _summary(row) if row is not None else None


def list_messages(
    conn: Any,
    user_id: UUID,
    conversation_id: UUID,
    *,
    after: tuple[datetime, UUID] | None = None,
    limit: int = DEFAULT_PAGE_SIZE,
) -> MessagePage | None:
    """One oldest-first page, or ``None`` when the caller has no such conversation."""
    if not owns_conversation(conn, user_id, conversation_id):
        return None
    sql, params = _MESSAGES_SQL, [conversation_id, user_id]
    if after is not None:
        sql += _AFTER_CURSOR
        params += [after[0], after[1]]
    rows = conn.execute(sql + _MESSAGES_ORDER, (*params, limit + 1)).fetchall()
    page = rows[:limit]
    items = [
        MessageItem(
            message_id=row[0], role=row[1], content=row[2], answer_status=row[3],
            error_code=row[4], citations=row[5], answer_payload=row[6],
            corpus_as_of=row[7], created_at=row[8],
        )
        for row in page
    ]
    has_more = len(rows) > limit
    next_cursor = encode_cursor(page[-1][8], page[-1][0]) if has_more else None
    return MessagePage(items=items, has_more=has_more, next_cursor=next_cursor)
