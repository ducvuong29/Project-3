"""Pure ``/v1/ask`` request gate: privilege matrix, resolved values and ignored fields.

The gate takes the raw JSON body, not a parsed ``AskRequest``. It checks the rung
against the preset names first, so an unknown rung is a 422 ``unknown_rung`` for
every caller before any privilege logic or field validation. It then validates
``AskRequest`` (other errors stay Pydantic ``ValidationError``) and applies AD-12:

- ``none``: always ``prod``/``live``/today in ICT with
  ``question_date_source=today``, and no debug or eval fields; any explicitly
  supplied value that had to be overridden is reported in ``ignored_fields``
  (names only, sorted).
- ``admin`` (JWT role ``editor`` or ``admin``): ``rung``, ``corpus_version``,
  ``question_date``, ``debug`` and ``eval_mode`` are honoured; ``stop_after`` and
  ``stage_cache`` are eval-key-only (AD-16).
- ``eval`` (``X-Eval-Key``, dominates): every field is honoured.

``question_id`` (Story 4.3, the stage-cache key part) is eval-key-only and required with
``stage_cache=true`` (standard 422 otherwise); every other caller has it ignored.

``eval_mode`` (Story 4.4a) reaches the pipeline only for a privileged caller; the
other callers have it ignored and listed in ``ignored_fields``. A blank or over-long
``question`` is 422 ``invalid_question`` instead of Pydantic's envelope.

``conversation_id`` (Story 3.9b) is orthogonal to the matrix: an optional
client-supplied UUID, else a server ``uuid4()``; it is honoured for every
privilege and never appears in ``ignored_fields``. Story 3.13a binds it to the owner:
the route 404s ``conversation_not_found`` for an id the caller does not own, and
``conversation_is_new`` marks a server-minted id (the append creates the conversation).
It reaches the pipeline, ``meta``, the conversation advisory-lock key, the
``pipeline_log`` row and the history append.

``B0``/``B_thr``/``B_prompt``/``V6_shadow`` are reachable only with the eval key (AD-19). The thesis
presets (V4, V5a_v4, V5b_v4, V6_v4) are rejected for admin and eval until Epic 5 with
409 ``rung_not_available``; unprivileged requests never reach them because they
fall back to ``prod``. The raw request is never retained on ``ResolvedAsk``, so
an ignored ``question_date`` cannot leak through the resolved object.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, ValidationError

from app.deps.auth import ADMIN_ROLES
from app.errors import ApiErrorResponse
from rag.config import PresetMeta, RungConfig
from rag.contracts import (
    ApiErrorCode,
    AskRequest,
    NfcStr,
    NonBlankStr,
    QuestionDateSource,
    EvalMode,
    Rung,
    StopAfter,
    Turn,
)
from rag.question_date import resolve_question_date


class Privilege(StrEnum):
    none = "none"
    admin = "admin"
    eval = "eval"


BASELINE_PRESETS = frozenset(
    {Rung.B0.value, Rung.B_thr.value, Rung.B_prompt.value, Rung.V6_shadow.value}
)
THESIS_PRESETS = frozenset(
    {Rung.V4.value, Rung.V5a_v4.value, Rung.V5b_v4.value, Rung.V6_v4.value}
)


def privilege_for(role: str | None, *, eval_key: bool) -> Privilege:
    """Map a JWT role plus eval-key presence to the gate privilege.

    The eval key dominates an admin JWT (AD-12); ``editor`` and ``admin`` share
    the same rights (``ADMIN_ROLES``).
    """
    if eval_key:
        return Privilege.eval
    if role in ADMIN_ROLES:
        return Privilege.admin
    return Privilege.none


class ResolvedAsk(BaseModel):
    """The honoured request values for the pipeline; the raw body is not kept."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    question: NonBlankStr
    history: list[Turn]
    conversation_id: UUID
    conversation_is_new: bool
    domain: NfcStr | None
    rung: Rung
    config: RungConfig
    corpus_version: NfcStr
    question_date: date
    question_date_source: QuestionDateSource
    debug: bool
    stop_after: StopAfter | None
    stage_cache: bool
    question_id: NfcStr | None = None
    eval_mode: EvalMode | None = None
    eval_privileged: bool = False
    ignored: bool
    ignored_fields: tuple[str, ...]


def _preset_meta(
    registry: Mapping[str, RungConfig], name: str
) -> PresetMeta | None:
    getter = getattr(registry, "meta", None)
    if not callable(getter):
        return None
    try:
        return getter(name)
    except KeyError:
        return None


_QUESTION_LENGTH_ERRORS = frozenset({"too_short", "too_long"})


def _invalid_question(exc: ValidationError) -> bool:
    """Whether the failure is the ``question`` blank or over-long rule."""
    return any(
        tuple(error.get("loc", ())) == ("question",)
        and error.get("type") in _QUESTION_LENGTH_ERRORS
        for error in exc.errors()
    )


def _ignored_fields(privilege: Privilege, request: AskRequest) -> tuple[str, ...]:
    supplied = request.model_fields_set
    ignored: set[str] = set()
    if privilege is Privilege.admin:
        if "stop_after" in supplied and request.stop_after is not None:
            ignored.add("stop_after")
        if "stage_cache" in supplied and request.stage_cache:
            ignored.add("stage_cache")
        if "question_id" in supplied and request.question_id is not None:
            ignored.add("question_id")
    elif privilege is Privilege.none:
        overridden = {
            "rung": request.rung != Rung.prod,
            "corpus_version": request.corpus_version != "live",
            "question_date": request.question_date is not None,
            "debug": request.debug is True,
            "eval_mode": request.eval_mode is not None,
            "stop_after": request.stop_after is not None,
            "stage_cache": request.stage_cache is True,
            "question_id": request.question_id is not None,
        }
        ignored.update(
            name
            for name, differs in overridden.items()
            if differs and name in supplied
        )
    return tuple(sorted(ignored))


def resolve_ask(
    body: Mapping[str, Any],
    privilege: Privilege,
    registry: Mapping[str, RungConfig],
    *,
    now: datetime | None = None,
) -> ResolvedAsk:
    """Apply the privilege matrix to a raw JSON body.

    Raises ``ApiErrorResponse`` for ``unknown_rung`` (422) and
    ``rung_not_available`` (409); Pydantic ``ValidationError`` for any other
    invalid field (the standard 422).
    """
    raw_rung = body.get("rung", Rung.prod.value)
    if not isinstance(raw_rung, str) or raw_rung not in registry:
        raise ApiErrorResponse(422, ApiErrorCode.unknown_rung)

    privilege = Privilege(privilege)
    try:
        request = AskRequest.model_validate(body)
    except ValidationError as exc:
        if _invalid_question(exc):
            raise ApiErrorResponse(422, ApiErrorCode.invalid_question) from None
        raise

    if privilege is not Privilege.none:
        meta = _preset_meta(registry, request.rung.value)
        thesis = request.rung.value in THESIS_PRESETS or (
            meta is not None and meta.thesis_phase
        )
        baseline_for_admin = (
            privilege is Privilege.admin and request.rung.value in BASELINE_PRESETS
        )
        if thesis or baseline_for_admin:
            raise ApiErrorResponse(409, ApiErrorCode.rung_not_available)

    if privilege is Privilege.eval and request.stage_cache and request.question_id is None:
        raise ValidationError.from_exception_data(
            "AskRequest",
            [{"type": "missing", "loc": ("question_id",), "input": dict(body)}],
        )

    if privilege is Privilege.eval:
        values: dict[str, Any] = {
            "rung": request.rung,
            "corpus_version": request.corpus_version,
            "question_date": request.question_date,
            "debug": request.debug,
            "stop_after": request.stop_after,
            "stage_cache": request.stage_cache,
            "question_id": request.question_id,
            "eval_mode": request.eval_mode,
        }
    elif privilege is Privilege.admin:
        values = {
            "rung": request.rung,
            "corpus_version": request.corpus_version,
            "question_date": request.question_date,
            "debug": request.debug,
            "stop_after": None,
            "stage_cache": False,
            "question_id": None,
            "eval_mode": request.eval_mode,
        }
    else:
        values = {
            "rung": Rung.prod,
            "corpus_version": "live",
            "question_date": None,
            "debug": False,
            "stop_after": None,
            "stage_cache": False,
            "question_id": None,
            "eval_mode": None,
        }

    ignored_fields = _ignored_fields(privilege, request)
    resolved_date = resolve_question_date(
        request.question_date, privileged=privilege is not Privilege.none, now=now
    )
    values["question_date"] = resolved_date.date
    return ResolvedAsk(
        question=request.question,
        history=request.history,
        conversation_id=request.conversation_id or uuid4(),
        conversation_is_new=request.conversation_id is None,
        domain=request.domain,
        config=registry[values["rung"].value],
        question_date_source=resolved_date.source,
        ignored=bool(ignored_fields),
        ignored_fields=ignored_fields,
        eval_privileged=privilege is Privilege.eval,
        **values,
    )
