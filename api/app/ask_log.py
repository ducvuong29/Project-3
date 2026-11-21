"""One ``pipeline_log`` row per ``/v1/ask`` (Story 3.9b).

The writer is created by the route for every stream, observes every pipeline event,
and writes exactly one row on the per-request psycopg connection:

- ``write_completed`` inserts the full row from the ``PipelineResult`` and the
  buffered terminal, *before* ``logged_frames`` flushes the terminal frame.
- ``finalize`` is idempotent and always closes the connection (releasing the
  conversation advisory lock). For a stream that never completed it writes at most
  one row: ``error_code="client_disconnected"`` when the stream was abandoned
  before its terminal, or ``"internal"`` when the event iterator raised after
  buffering (``logged_frames`` calls :meth:`AskLogWriter.mark_internal`).
- ``write_completed`` also appends the turn to ``conversations``/``messages`` and
  backfills ``message_id`` (Story 3.13a), in one transaction with the INSERT; a vanished
  conversation skips the append only, any other failure rolls the row back too.
- A failed ``write_completed`` INSERT is terminal for the writer: the client
  already receives the synthetic ``error{internal,retryable:true}``, and
  ``finalize`` must not retry — it writes no row (the frozen "log write fails →
  no row" rule) and only closes the connection. Retrying could persist the
  buffered terminal's fields or overwrite a real pipeline ``error_code``.

The INSERT uses ``psycopg.types.json.Jsonb`` with JSON-mode model dumps, so UUID
keys and enum values are stringified. The connection must be autocommit (see
``app/deps/ask.py``): the row commits on ``close()`` and a failed read cannot
abort the INSERT's transaction.
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

from app.conversations import anonymize_request, append_turn, build_assistant_turn
from rag.contracts import _TERMINALS, SCHEMA_VERSION, ApiErrorCode, AskEventError, ErrorCode
from rag.messages_vi import MESSAGES_VI
from rag.pipeline import PipelineEnv, PipelineResult, PipelineRun

logger = logging.getLogger(__name__)

_INSERT_SQL = """
INSERT INTO public.pipeline_log (
    request_id, user_id, conversation_id, message_id, question, rung,
    config_hash, git_commit, corpus_version, corpus_as_of, question_date,
    question_date_source, domain, parts, claims, gaps, answer_status, degraded,
    observe_only, split_fallback, retrieval, usage, error_code, stopped_after,
    schema_version, ignored_fields, support_out_of_context, dropped_exceptions,
    gate_outcome, cited_effective_status, shadow_verdicts
) VALUES (
    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
)
"""

# The row can only be written once the terminal is known; claims/gaps/debug are
# withheld so a failed INSERT can replace them with an allowed error frame.
_BUFFER_FROM = frozenset({"debug", "claim", "gap"}) | _TERMINALS


def _user_uuid(user_id: str) -> UUID | None:
    """The caller id as a UUID, or NULL for a non-UUID subject (logged, never guessed)."""
    try:
        return UUID(user_id)
    except (TypeError, ValueError):
        logger.warning("pipeline_log: caller id is not a UUID; writing user_id NULL")
        return None


def _usage(result: PipelineResult) -> dict[str, Any]:
    """The full ``Usage`` JSONB: timings plus tokens, parse failures and cache hits."""
    return {
        "timings_ms": result.timings.model_dump(mode="json"),
        "tokens": dict(result.tokens),
        "parse_failures": dict(result.parse_failures),
        "cache_hits": dict(result.cache_hits),
    }


def _cited_status(result: PipelineResult | None) -> dict[str, str]:
    if result is None:
        return {}
    return {
        str(chunk_id): status.value
        for chunk_id, status in result.cited_effective_status.items()
    }


def _internal_error(env: PipelineEnv, seq: int) -> AskEventError:
    """The synthetic terminal replacing a dropped buffer when the row cannot be written."""
    return AskEventError(
        schema_version=SCHEMA_VERSION,
        request_id=env.request_id,
        seq=seq,
        code=ErrorCode.internal,
        message_vi=MESSAGES_VI[ApiErrorCode.internal],
        retryable=True,
    )


class AskLogWriter:
    """Buffers one ask's events and writes its single ``pipeline_log`` row."""

    def __init__(self, conn: Any, ask: Any, env: PipelineEnv, user_id: str) -> None:
        self._conn = conn
        self._ask = ask
        self._env = env
        self._user_id = user_id
        self._parts: dict[str, Any] | None = None
        self._retrieval: dict[str, Any] | None = None
        self._claims: list[dict[str, Any]] = []
        self._gaps: list[dict[str, Any]] = []
        self._terminal: dict[str, Any] | None = None
        self._settled = False
        self._failed = False
        self._closed = False

    def observe(self, event: Any) -> None:
        """Remember what the row needs from a pipeline event."""
        if event.type == "parts":
            self._parts = event.model_dump(mode="json")
        elif event.type == "retrieved":
            self._retrieval = event.model_dump(mode="json")
        elif event.type == "claim":
            self._claims.append(event.model_dump(mode="json"))
        elif event.type == "gap":
            self._gaps.append(event.model_dump(mode="json"))
        elif event.type in _TERMINALS:
            self._terminal = event.model_dump(mode="json")

    def write_completed(self, result: PipelineResult) -> None:
        """Insert the completed row; a failure settles the writer with no row."""
        try:
            with self._conn.transaction():
                self._insert(result, usage=_usage(result))
                self._append_turn()
        except BaseException:
            logger.exception("pipeline_log: insert failed; the ask is not logged")
            raise
        finally:
            self._settled = True

    def _append_turn(self) -> None:
        """Append the completed turn to the caller's history and backfill ``message_id``.

        A conversation deleted mid-ask is skipped (logged, never surfaced); any other
        failure propagates and fails the ask like a failed log write.
        """
        user_id = _user_uuid(self._user_id)
        if user_id is None or self._terminal is None:
            return
        ask = self._ask
        appended = append_turn(
            self._conn,
            user_id=user_id,
            conversation_id=ask.conversation_id,
            is_new=ask.conversation_is_new,
            title=ask.question,
            request_id=self._env.request_id,
            question=ask.question,
            assistant=build_assistant_turn(self._terminal, self._claims, self._gaps),
        )
        if not appended:
            logger.warning("ask append skipped: conversation_not_found")
            # The delete's anonymization already ran; this row was inserted after it.
            anonymize_request(self._conn, self._env.request_id)

    def mark_internal(self) -> None:
        """Record that the event iterator raised after buffering (an internal row)."""
        self._failed = True

    def finalize(self) -> None:
        """Write the aborted-stream row if needed, then close the connection (idempotent)."""
        if self._closed:
            return
        self._closed = True
        try:
            if not self._settled:
                code = "internal" if self._failed else "client_disconnected"
                self._insert(None, usage={}, error_code=code)
        except Exception:
            logger.exception("pipeline_log: finalize insert failed")
        finally:
            self._conn.close()

    def _insert(
        self,
        result: PipelineResult | None,
        *,
        usage: dict[str, Any],
        error_code: str | None = None,
    ) -> None:
        terminal = self._terminal or {}
        if result is not None and error_code is None and result.error_code is not None:
            error_code = result.error_code.value
        split_fallback = (
            result.split_fallback
            if result is not None
            else bool(self._parts and self._parts.get("split_fallback", False))
        )
        ask = self._ask
        env = self._env
        params = (
            env.request_id,
            _user_uuid(self._user_id),
            ask.conversation_id,
            None,  # message_id: backfilled by the history append (Story 3.13a)
            ask.question,
            ask.rung.value,
            env.config_hash,
            env.git_commit,
            ask.corpus_version,
            env.corpus_as_of,
            ask.question_date,
            ask.question_date_source.value,
            ask.domain,
            Jsonb(self._parts) if self._parts is not None else None,
            Jsonb(self._claims),
            Jsonb(self._gaps),
            terminal.get("answer_status"),
            result.degraded if result is not None else False,
            ask.config.grounding == "observe",
            split_fallback,
            Jsonb(self._retrieval) if self._retrieval is not None else None,
            Jsonb(usage),
            error_code,
            terminal.get("stopped_after"),
            SCHEMA_VERSION,
            list(ask.ignored_fields),
            result.support_out_of_context if result is not None else 0,
            result.dropped_exceptions if result is not None else 0,
            result.gate_outcome if result is not None else None,
            Jsonb(_cited_status(result)),
            Jsonb(result.shadow_verdicts)
            if result is not None and result.shadow_verdicts is not None
            else None,
        )
        self._conn.execute(_INSERT_SQL, params)


def logged_frames(
    run: PipelineRun, writer: AskLogWriter, env: PipelineEnv
) -> Any:
    """Forward ``run``'s events, buffering from the first claim/debug until the terminal.

    The row is written before the buffered terminal is yielded. A failed INSERT
    drops the buffer and yields one synthetic ``error{internal,retryable:true}``
    whose ``seq`` continues the delivered stream; no final ever follows it.
    """
    buffer: list[Any] | None = None
    last_seq = 0
    try:
        for event in run:
            writer.observe(event)
            if buffer is None and event.type not in _BUFFER_FROM:
                last_seq = event.seq
                yield event
                continue
            if buffer is None:
                buffer = []
            buffer.append(event)
            if event.type in _TERMINALS:
                try:
                    result = run.result
                except Exception:
                    # Unreachable while finish() assigns the result before the
                    # terminal; if it ever happens the run is an internal error.
                    writer.mark_internal()
                    yield _internal_error(env, last_seq + 1)
                    return
                try:
                    writer.write_completed(result)
                except Exception:
                    yield _internal_error(env, last_seq + 1)
                    return
                yield from buffer
                return
    except GeneratorExit:
        raise
    except BaseException:
        writer.mark_internal()
        raise
