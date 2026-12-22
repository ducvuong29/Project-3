"""The ``/v1/ask`` contract, defined once (AD-3).

Every request, shared and stream-event model lives here. ``scripts/export_openapi.py``
turns it into ``api/openapi.json`` and ``openapi-typescript`` turns that into
``web/lib/api-types.ts``; nothing else may declare these shapes. ``eval/`` imports
this module to validate streams (``validate_stream``).

Schema version
--------------
``SCHEMA_VERSION`` is an integer owned by this module. It is the only place the
number is written: every event carries ``schema_version: Literal[SCHEMA_VERSION]``
and the exported OpenAPI ``info.version`` is ``str(SCHEMA_VERSION)``. Any breaking
change (field or event removed, type changed, enum value removed, required field
added) must bump it; CI (``scripts/check_contract.py``) fails otherwise.

Bump procedure: change ``SCHEMA_VERSION`` (the ``Literal`` follows), run
``python scripts/export_openapi.py`` and ``npm run gen:types`` in ``web/``,
rebuild the ``eval/tests/fixtures/*.sse`` files with ``eval/scripts/make_fixture.py``,
and commit all of it together.

SSE parser rule (implemented in Epic 3): a client that receives an event whose
``schema_version`` differs from the version it was generated against must reject
the stream instead of guessing; it shows the generic failure state.

History: ``AskRequest.history`` is client-sent and authoritative (FR-19). Each turn
is ``{role: user|assistant, content}``; only ``role=user`` contents feed the retrieval
query, and no turn is ever a grounding source.

Stream grammar (AD-3, AD-4): ``meta``; then ``status``/``parts``; then
``retrieved``; then ``claim``/``gap``; then exactly one terminal event
(``final`` | ``clarify`` | ``error``), preceded immediately by ``debug`` if any.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Any, Final, Literal, Union
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    RootModel,
    StrictInt,
    TypeAdapter,
    ValidationError,
    field_validator,
    model_validator,
)

from .effective import EffectiveStatus
from .source_kind import SourceKind
from .text import nfc

# 6: ``ArticleResponse.source_kind`` is required and ``pdf_url`` is nullable (HTML-sourced documents).
SCHEMA_VERSION: Final = 6

MAX_HISTORY_TURNS: Final = 3
MAX_QUESTION_CHARS: Final = 2000
MAX_ANSWER_CHARS: Final = 8000

_ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _nfc(value: Any) -> Any:
    # Canonical normalization (AD-7): NFC + Ð/ð look-alikes + NBSP/ZWSP repair.
    # Delegated so ``api/rag/text.py`` remains the only module importing
    # ``unicodedata``; non-string values pass through unchanged.
    return nfc(value) if isinstance(value, str) else value


def _nfc_strip(value: Any) -> Any:
    return _nfc(value).strip() if isinstance(value, str) else value


# NFC on the fields aliased with ``NfcStr``/``NonBlankStr``; fields typed as a
# plain ``str`` (e.g. ``ApiError.message_vi``) are not normalized. ``NonBlankStr``
# also strips and rejects blank text.
NfcStr = Annotated[str, BeforeValidator(_nfc)]
NonBlankStr = Annotated[str, BeforeValidator(_nfc_strip), Field(min_length=1)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --------------------------------------------------------------------------- enums


class Rung(StrEnum):
    B0 = "B0"
    V0 = "V0"
    V3 = "V3"
    V4 = "V4"
    V5a = "V5a"
    V5b = "V5b"
    V5a_v4 = "V5a_v4"
    V5b_v4 = "V5b_v4"
    B_thr = "B_thr"
    B_prompt = "B_prompt"
    V6 = "V6"
    V6_shadow = "V6_shadow"
    V6_v4 = "V6_v4"
    prod = "prod"


class StopAfter(StrEnum):
    retrieve = "retrieve"
    rerank = "rerank"
    context = "context"


class Verdict(StrEnum):
    grounded = "grounded"
    unsupported = "unsupported"
    contradicted = "contradicted"
    unchecked = "unchecked"


class QuestionDateSource(StrEnum):
    request = "request"
    today = "today"


class Step(StrEnum):
    split = "split"
    retrieve = "retrieve"
    rerank = "rerank"
    generate = "generate"
    check = "check"


class AnswerStatus(StrEnum):
    fully = "fully"
    partial = "partial"
    refused = "refused"


class ClaimKind(StrEnum):
    answer = "answer"
    exception = "exception"


class GapKind(StrEnum):
    part_not_found = "part_not_found"
    claim_dropped = "claim_dropped"
    domain_limited = "domain_limited"
    pages_unindexed = "pages_unindexed"


class ErrorCode(StrEnum):
    grounding_unavailable = "grounding_unavailable"
    generation_failed = "generation_failed"
    corpus_mismatch = "corpus_mismatch"
    layout_unavailable = "layout_unavailable"
    internal = "internal"


class ApiErrorCode(StrEnum):
    """HTTP error codes (guards, non-SSE routes); separate from the SSE ``ErrorCode``."""

    unauthorized = "unauthorized"
    forbidden = "forbidden"
    internal = "internal"
    # Story 2.6a upload path (additive at the time; SCHEMA_VERSION was 1).
    missing_field = "missing_field"
    invalid_date = "invalid_date"
    expiry_before_effective = "expiry_before_effective"
    replaced_by_requires_expiry = "replaced_by_requires_expiry"
    succeeds_law_requires_expiry = "succeeds_law_requires_expiry"
    invalid_succeeds_pair = "invalid_succeeds_pair"
    conflicting_intent = "conflicting_intent"
    effective_status_not_allowed = "effective_status_not_allowed"
    invalid_doc_type = "invalid_doc_type"
    invalid_file_type = "invalid_file_type"
    invalid_file_size = "invalid_file_size"
    file_too_large = "file_too_large"
    file_size_mismatch = "file_size_mismatch"
    invalid_content_hash = "invalid_content_hash"
    upload_missing = "upload_missing"
    upload_url_consumed = "upload_url_consumed"
    content_hash_mismatch = "content_hash_mismatch"
    document_exists = "document_exists"
    invalid_replacement = "invalid_replacement"
    succeeds_law_not_found = "succeeds_law_not_found"
    storage_full = "storage_full"
    # Story 2.6b read/delete routes (additive at the time; SCHEMA_VERSION was 1).
    document_not_found = "document_not_found"
    job_not_found = "job_not_found"
    job_running = "job_running"
    # Story 3.2b ask gate (additive; SCHEMA_VERSION stays 2).
    unknown_rung = "unknown_rung"
    rung_not_available = "rung_not_available"
    # Story 3.9a ask gate (additive; SCHEMA_VERSION goes 3 for the history shape).
    invalid_question = "invalid_question"
    corpus_mismatch = "corpus_mismatch"
    # Story 3.9b conversation lock (additive; SCHEMA_VERSION stays 3).
    conversation_busy = "conversation_busy"
    # Story 3.12a article route (additive; SCHEMA_VERSION unchanged).
    article_not_found = "article_not_found"
    # Story 3.13a conversation routes (additive; SCHEMA_VERSION unchanged).
    conversation_not_found = "conversation_not_found"
    # Crawler review queue detail route (additive; SCHEMA_VERSION unchanged).
    candidate_not_found = "candidate_not_found"
    invalid_domain = "invalid_domain"


class ApiError(_Model):
    """Body of guard errors raised via ``ApiErrorResponse``: ``{code, message_vi, retryable}``."""

    code: ApiErrorCode
    message_vi: str
    retryable: bool


class CitationSource(StrEnum):
    checker = "checker"
    generator = "generator"


class DocType(StrEnum):
    """The four document types the upload API accepts (Story 2.6a)."""

    luat = "luat"
    nghi_dinh = "nghi_dinh"
    thong_tu = "thong_tu"
    other = "other"


# --------------------------------------------------------------- documents (2.6a)


class UploadUrlRequest(_Model):
    """What the browser declares before it uploads ``documents/{doc_id}.pdf``.

    Fields are optional so a missing one is a ``missing_field`` envelope error
    naming it (not FastAPI's ``{detail}`` shape)."""

    file_name: NfcStr | None = None
    file_size: int | None = None
    content_hash: NfcStr | None = None


class UploadUrlResponse(_Model):
    doc_id: UUID
    upload_url: NfcStr
    expires_at: AwareDatetime


class TestQuestion(_Model):
    question: NonBlankStr
    expected_article: NonBlankStr


class DocumentCreateRequest(_Model):
    """POST /v1/documents: metadata for the object uploaded at the signed URL.

    ``effective_status`` is declared only so the service can reject it explicitly
    (the status is always computed from the dates)."""

    doc_id: UUID | None = None
    law_id: NfcStr | None = None
    title_vi: NfcStr | None = None
    domain: NfcStr | None = None
    doc_type: NfcStr | None = None
    issued_date: NfcStr | None = None
    effective_date: NfcStr | None = None
    expiry_date: NfcStr | None = None
    replaced_by: NfcStr | None = None
    succeeds_law_id: NfcStr | None = None
    succeeds_expiry_date: NfcStr | None = None
    replaces_doc_id: UUID | None = None
    test_questions: list[TestQuestion] = Field(default_factory=list, max_length=2)
    effective_status: Any | None = None


class ExistingDocument(_Model):
    """A live document that already has a requested ``law_id`` or content."""

    doc_id: UUID
    title_vi: NfcStr
    status: NfcStr


class DocumentCreateResponse(_Model):
    job_id: UUID


class LawCheckResponse(_Model):
    existing: ExistingDocument | None = None


# ----------------------------------------------------------- documents admin (2.6b)


class SearchCheckSummary(_Model):
    """The worst-question status of a Document's latest verify run."""

    summary_hits: int
    summary_total: int
    status: Literal["stable", "warn"]
    checked_at: AwareDatetime


class DocumentSummary(_Model):
    """One row of ``GET /v1/documents``; ``effective_status`` is computed, never stored."""

    doc_id: UUID
    law_id: NfcStr
    title_vi: NfcStr
    domain: NfcStr
    effective_date: date
    expiry_date: date | None
    effective_status: EffectiveStatus
    status: NfcStr
    uploaded_by: NfcStr | None
    uploaded_at: AwareDatetime
    pages_unindexed: int
    latest_job_id: UUID | None = None
    # The latest ingest job's state, so the admin table can tell a queued or
    # failed job from a genuinely running one (delete is blocked only then).
    latest_job_status: Literal["queued", "running", "done", "failed"] | None = None
    search_check: SearchCheckSummary | None = None


class DocumentListResponse(_Model):
    documents: list[DocumentSummary]


class DocumentDetail(DocumentSummary):
    pages_unindexed_pages: list[int]
    doc_type: NfcStr
    issued_date: date
    replaced_by: NfcStr | None = None
    succeeds_law_id: NfcStr | None = None


class JobStatusResponse(_Model):
    job_id: UUID
    doc_id: UUID
    state: Literal["queued", "running", "done", "failed"]
    stage: NfcStr | None = None
    progress: int | None = None
    failure_code: NfcStr | None = None
    detail: dict[str, Any] | None = None


# ------------------------------------------------------- crawler review queue (B4)

CandidateStatus = Literal["pending", "approved", "rejected", "ingested", "failed"]


class CandidateItemError(StrEnum):
    """Per-item failure of a bulk approve/reject (the batch itself still answers 200)."""

    not_found = "not_found"
    not_pending = "not_pending"
    invalid_domain = "invalid_domain"
    invalid_dates = "invalid_dates"
    missing_content = "missing_content"
    content_hash_mismatch = "content_hash_mismatch"
    document_exists = "document_exists"
    duplicate_content = "duplicate_content"
    requires_replace = "requires_replace"  # a ready document has this law_id; approve needs replace=true
    file_too_large = "file_too_large"
    storage_unavailable = "storage_unavailable"
    internal = "internal"


class CrawlCandidateSummary(_Model):
    """One row of the review queue; the full text is never part of a list item."""

    candidate_id: UUID
    portal_id: NfcStr
    law_id: NfcStr
    title: NfcStr
    doc_type_name: NfcStr | None = None
    agency_name: NfcStr | None = None
    issue_date: date | None = None
    effective_date: date | None = None
    expiry_date: date | None = None
    eff_status: NfcStr | None = None
    suggested_domain: NfcStr
    n_articles: int | None = None
    status: CandidateStatus
    already_in_corpus: bool
    doc_id: UUID | None = None
    failure_code: NfcStr | None = None  # the ingest worker's failure code while status is "failed"
    portal_updated_at: AwareDatetime | None = None
    reviewed_by: NfcStr | None = None
    reviewed_at: AwareDatetime | None = None
    created_at: AwareDatetime
    reject_reason: NfcStr | None = None


class CrawlCandidateListResponse(_Model):
    items: list[CrawlCandidateSummary]
    total: int
    limit: int
    offset: int


class FacetValue(_Model):
    value: NfcStr | None
    count: int


class CrawlCandidateFacets(_Model):
    status: list[FacetValue]
    suggested_domain: list[FacetValue]
    doc_type_name: list[FacetValue]
    agency_name: list[FacetValue]


class RelationItem(_Model):
    id: NfcStr | None = None
    name: NfcStr | None = None
    issue_date: NfcStr | None = None


class RelationGroup(_Model):
    """Portal relation code (meaning unconfirmed) with its size and first few documents."""

    code: NfcStr
    count: int
    items: list[RelationItem]


class RelationsSummary(_Model):
    outgoing: list[RelationGroup]
    incoming: list[RelationGroup]


class CrawlCandidateDetail(CrawlCandidateSummary):
    portal_fields: list[Any]
    expected_source: Literal["provision_tree", "parsed"] | None = None
    content_sha256: NfcStr | None = None
    relations: RelationsSummary
    source_url: NfcStr
    # Plain text only (never raw HTML): the first ``preview_limit`` lines of the full text.
    preview_lines: list[NfcStr]
    preview_total_lines: int
    preview_available: bool


class CandidateApproveRequest(_Model):
    candidate_ids: list[UUID] = Field(min_length=1, max_length=50)
    domain: NfcStr | None = None
    # Replace the ready document that already has the candidate's law_id (else requires_replace).
    replace: bool = False


class CandidateRejectRequest(_Model):
    candidate_ids: list[UUID] = Field(min_length=1, max_length=50)
    reason: NfcStr | None = Field(default=None, max_length=500)


class CandidateResult(_Model):
    candidate_id: UUID
    ok: bool
    doc_id: UUID | None = None
    job_id: UUID | None = None
    error_code: CandidateItemError | None = None


class CandidateBatchResponse(_Model):
    results: list[CandidateResult]


class DomainOption(_Model):
    value: NfcStr
    label: NfcStr


class DomainsResponse(_Model):
    domains: list[DomainOption]
    corpus_as_of: date | None = None


# ------------------------------------------------------------------------- request


class Turn(_Model):
    """One earlier message, sent by the client (FR-19).

    Only ``role=user`` contents feed the retrieval query; assistant content is
    never read by any stage or port, and no turn is a grounding source.
    """

    role: Literal["user", "assistant"]
    content: Annotated[NonBlankStr, Field(max_length=MAX_ANSWER_CHARS)]


MAX_OPTION_KEY_CHARS: Final = 32


class EvalOption(_Model):
    """One answer option of an ALQAC item: MC keys ``A``..``D``; true/false keys ``Đúng``/``Sai``."""

    key: Annotated[NonBlankStr, Field(max_length=MAX_OPTION_KEY_CHARS)]
    text: Annotated[NonBlankStr, Field(max_length=MAX_QUESTION_CHARS)]


class EvalMode(_Model):
    """Story 4.4a: the closed option set the generation prompt is framed with."""

    options: Annotated[list[EvalOption], Field(min_length=2, max_length=8)]

    @model_validator(mode="after")
    def _unique_keys(self) -> EvalMode:
        keys = [option.key for option in self.options]
        if len(keys) != len(set(keys)):
            raise ValueError("option keys must be unique")
        return self


MAX_QUESTION_ID_CHARS = 128


class AskRequest(_Model):
    question: Annotated[NonBlankStr, Field(max_length=MAX_QUESTION_CHARS)]
    history: list[Turn] = Field(default_factory=list, max_length=MAX_HISTORY_TURNS)
    # Story 3.9b: server-generated when absent; echoed in ``meta``. Optional so the
    # additive field does not bump SCHEMA_VERSION (scripts/check_contract.py).
    conversation_id: UUID | None = None
    domain: NfcStr | None = None
    rung: Rung = Rung.prod
    corpus_version: NfcStr = "live"
    question_date: date | None = None
    debug: bool = False
    eval_mode: EvalMode | None = None
    stop_after: StopAfter | None = None
    stage_cache: bool = False
    # Story 4.3: the frozen eval item id, a stage-cache key part. Eval-only (honoured with
    # X-Eval-Key, required when stage_cache is true); optional, so no SCHEMA_VERSION bump.
    question_id: Annotated[NonBlankStr, Field(max_length=MAX_QUESTION_ID_CHARS)] | None = None

    @field_validator("question_date", mode="before")
    @classmethod
    def _strict_iso_date(cls, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, date) and not isinstance(value, datetime):
            return value
        if not isinstance(value, str) or not _ISO_DATE.fullmatch(value):
            raise ValueError("question_date must be an ISO date string YYYY-MM-DD")
        return date.fromisoformat(value)


# ------------------------------------------------------------------ shared models


class Part(_Model):
    part_id: NfcStr
    text: NfcStr


class RetrievedArticle(_Model):
    chunk_id: UUID
    law_id: NfcStr
    article_id: NfcStr
    title: NfcStr
    doc_number: NfcStr


class Citation(_Model):
    chunk_id: UUID
    doc_id: UUID
    law_id: NfcStr
    article_id: NfcStr
    clause: NfcStr | None = None
    doc_number: NfcStr
    effective_date: date
    expiry_date: date | None = None
    display: NfcStr
    display_accessible: NfcStr | None = None
    version_note: NfcStr | None = None
    source: CitationSource = CitationSource.checker


class ClauseSpan(_Model):
    """Where a Khoan sits in the returned Article ``text`` (Unicode code points, NFC)."""

    clause_id: NfcStr
    start_char: int = Field(ge=0)
    end_char: int

    @model_validator(mode="after")
    def _non_empty(self) -> "ClauseSpan":
        if self.end_char <= self.start_char:
            raise ValueError("end_char must be greater than start_char")
        return self


class ArticleResponse(_Model):
    """``GET /v1/articles/{chunk_id}``: the cited Article, its status today and the source PDF."""

    chunk_id: UUID
    doc_id: UUID
    law_id: NfcStr
    article_ids: list[NfcStr]
    article_title: NfcStr
    doc_number: NfcStr
    title_vi: NfcStr
    effective_date: date
    expiry_date: date | None = None
    effective_status: EffectiveStatus
    text: NfcStr
    clause_span: ClauseSpan | None = None
    source_kind: SourceKind
    source_url: str | None = None
    # Null for html documents (no stored PDF); open ``source_url`` instead.
    pdf_url: str | None = None


class TrustSummary(_Model):
    emoji: NfcStr
    label: NfcStr
    text: NfcStr


class StatusCounts(_Model):
    articles_checked: int
    claims_checked: int
    segments_retrieved: int
    docs_retrieved: int


class Interpretation(_Model):
    intro: NfcStr
    items: list[NfcStr]


# ------------------------------------------------------- conversations (Story 3.13a)


class MessageRole(StrEnum):
    user = "user"
    assistant = "assistant"


class StoredClaim(_Model):
    """A displayed Claim as stored with its assistant message (display-only snapshot)."""

    claim_id: NfcStr
    part_id: NfcStr
    text: NfcStr
    verdict: Verdict
    kind: ClaimKind = ClaimKind.answer
    citations: list[Citation]


class StoredGap(_Model):
    part_id: NfcStr | None = None
    kind: GapKind
    text: NfcStr


class AnswerPayload(_Model):
    """What the answer card needs to re-render a stored assistant message."""

    payload_version: Literal[1] = 1
    claims: list[StoredClaim]
    gaps: list[StoredGap]
    trust_summary: TrustSummary
    suggestions: list[NfcStr]
    follow_ups: list[NfcStr] = Field(default_factory=list)
    status_counts: StatusCounts | None = None
    interpretation: Interpretation | None = None
    reminders: list[NfcStr]


class ConversationSummary(_Model):
    conversation_id: UUID
    title: NfcStr
    created_at: AwareDatetime
    updated_at: AwareDatetime
    last_answer_status: AnswerStatus | None = None


class ConversationList(_Model):
    """``GET /v1/conversations``: the caller's conversations, newest ``updated_at`` first."""

    items: list[ConversationSummary]


class MessageItem(_Model):
    message_id: UUID
    role: MessageRole
    content: NfcStr
    answer_status: AnswerStatus | None = None
    error_code: NfcStr | None = None
    citations: list[Citation]
    answer_payload: AnswerPayload | None = None
    corpus_as_of: date | None = None
    created_at: AwareDatetime


class MessagePage(_Model):
    """``GET /v1/conversations/{id}/messages``: one oldest-first page.

    ``next_cursor`` is opaque (pass it back as ``cursor``) and set only when ``has_more``."""

    items: list[MessageItem]
    has_more: bool
    next_cursor: str | None = None


class Timings(_Model):
    """AD-17 stage timings in milliseconds; ``None`` for stages that did not run."""

    lang_check: int | None = None
    small_talk: int | None = None
    split: int | None = None
    tokenize: int | None = None
    embed: int | None = None
    qdrant: int | None = None
    hydrate: int | None = None
    xref: int | None = None
    rerank: int | None = None
    gate: int | None = None
    context: int | None = None
    generate_ttft: int | None = None
    generate: int | None = None
    ground: int | None = None
    compose: int | None = None
    total: int | None = None
    time_to_first_status_ms: int | None = None


class Usage(_Model):
    timings_ms: Timings
    tokens: dict[str, int] = Field(default_factory=dict)
    parse_failures: dict[str, int] = Field(default_factory=dict)
    cache_hits: dict[str, int] = Field(default_factory=dict)


class EvalResult(_Model):
    """``final.eval`` (Story 4.4a): exactly one of ``choice``, ``choice_invalid`` or ``reason``."""

    choice: NfcStr | None = None
    choice_invalid: Literal[True] | None = None
    reason: Literal["no_generation"] | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> EvalResult:
        if sum(v is not None for v in (self.choice, self.choice_invalid, self.reason)) != 1:
            raise ValueError("exactly one of choice, choice_invalid, reason must be set")
        return self


class DebugChunk(_Model):
    chunk_id: UUID
    file: NfcStr
    law_id: NfcStr
    article_ids: list[NfcStr]
    start_page: int
    end_page: int
    rank: int
    score: float
    stage: NfcStr


# ----------------------------------------------------------------- stream events


class _Event(_Model):
    schema_version: Literal[SCHEMA_VERSION]
    request_id: UUID
    seq: Annotated[StrictInt, Field(ge=1)]


class AskEventMeta(_Event):
    type: Literal["meta"] = "meta"
    rung: Rung
    config_hash: NfcStr
    git_commit: NfcStr
    corpus_version: NfcStr
    corpus_as_of: AwareDatetime
    question_date: date
    question_date_source: QuestionDateSource
    observe_only: bool
    conversation_id: UUID | None = None


class AskEventStatus(_Event):
    type: Literal["status"] = "status"
    step: Step


class AskEventParts(_Event):
    type: Literal["parts"] = "parts"
    parts: list[Part]
    split_fallback: bool = False


class AskEventRetrieved(_Event):
    type: Literal["retrieved"] = "retrieved"
    articles: list[RetrievedArticle]


class AskEventClaim(_Event):
    type: Literal["claim"] = "claim"
    claim_id: NfcStr
    part_id: NfcStr
    text: NfcStr
    verdict: Verdict
    kind: ClaimKind = ClaimKind.answer
    citations: list[Citation]


class AskEventGap(_Event):
    type: Literal["gap"] = "gap"
    part_id: NfcStr | None = None
    kind: GapKind
    text: NfcStr


class AskEventClarify(_Event):
    """Terminal: a clarification question; no claim, no answer status (FR-18)."""

    type: Literal["clarify"] = "clarify"
    question_vi: NfcStr


class AskEventFinal(_Event):
    type: Literal["final"] = "final"
    answer_status: AnswerStatus | None
    trust_summary: TrustSummary
    suggestions: list[NfcStr]
    follow_ups: list[NfcStr] = Field(default_factory=list)
    message_vi: NfcStr | None = None
    status_counts: StatusCounts | None = None
    interpretation: Interpretation | None = None
    documents_searched: list[NfcStr] | None = None
    corpus_as_of: AwareDatetime
    degraded: bool
    usage: Usage
    stopped_after: StopAfter | None = None
    eval: EvalResult | None = None


class AskEventDebug(_Event):
    type: Literal["debug"] = "debug"
    chunks: list[DebugChunk]
    rerank_top_score: float | None = None


class AskEventError(_Event):
    type: Literal["error"] = "error"
    code: ErrorCode
    message_vi: NfcStr
    retryable: bool


_EventUnion = Union[
    AskEventMeta,
    AskEventStatus,
    AskEventParts,
    AskEventRetrieved,
    AskEventClaim,
    AskEventGap,
    AskEventClarify,
    AskEventFinal,
    AskEventDebug,
    AskEventError,
]


class AskEvent(RootModel[Annotated[_EventUnion, Field(discriminator="type")]]):
    """Any stream event, discriminated on ``type``."""


# ------------------------------------------------------------- stream validation


class StreamError(ValueError):
    """A stream that breaks the grammar; the message names the broken rule."""


_EVENT_ADAPTER: TypeAdapter[AskEvent] = TypeAdapter(AskEvent)
_TERMINALS = frozenset({"final", "clarify", "error"})
_PRE_CLAIM = frozenset({"status", "parts", "retrieved"})
_ANSWER_BODY = frozenset({"claim", "gap"})


def _coerce(index: int, item: Any) -> _Event:
    if isinstance(item, AskEvent):
        return item.root
    if isinstance(item, _Event):
        return item
    try:
        return _EVENT_ADAPTER.validate_python(item).root
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(part) for part in first["loc"])
        raise StreamError(
            f"invalid event at position {index} ({first['type']}: {where}: {first['msg']})"
        ) from exc


def validate_stream(events: Iterable[Any]) -> list[_Event]:
    """Validate a whole ``/v1/ask`` stream; return its events as models.

    Accepts dicts or event models. Raises ``StreamError`` naming the broken rule.
    """
    stream = [_coerce(index, item) for index, item in enumerate(events, start=1)]
    if not stream:
        raise StreamError("empty stream: a stream has at least a meta and a terminal event")

    for index, event in enumerate(stream, start=1):
        if event.seq != index:
            raise StreamError(
                f"seq must run 1..n without gaps: event {index} has seq {event.seq}"
            )
    if len({event.request_id for event in stream}) != 1:
        raise StreamError("request_id must be identical across the stream")

    types = [event.type for event in stream]
    if types[0] != "meta":
        raise StreamError("meta must be the first event")
    if types.count("meta") != 1:
        raise StreamError("meta must appear exactly once")

    terminal_positions = [i for i, kind in enumerate(types) if kind in _TERMINALS]
    if len(terminal_positions) != 1:
        raise StreamError(
            f"exactly one terminal event (final|clarify|error) is required, found {len(terminal_positions)}"
        )
    if terminal_positions[0] != len(stream) - 1:
        raise StreamError("the terminal event must be last")
    terminal = types[-1]

    first_body = next((i for i, kind in enumerate(types) if kind in _ANSWER_BODY), None)
    if first_body is not None:
        late = [kind for kind in types[first_body:] if kind in _PRE_CLAIM]
        if late:
            raise StreamError(
                f"{late[0]} is only allowed before the first claim/gap"
            )

    if "retrieved" in types and "parts" in types[types.index("retrieved") :]:
        raise StreamError("parts must come before retrieved")
    if types.count("retrieved") > 1:
        raise StreamError("at most one retrieved event is allowed")
    if types.count("debug") > 1:
        raise StreamError("at most one debug event is allowed")
    if "debug" in types and types.index("debug") != len(types) - 2:
        raise StreamError("debug must come immediately before the terminal event")

    if terminal == "error" and "claim" in types:
        raise StreamError("error must not follow a claim (AD-4)")
    if terminal == "clarify" and (_ANSWER_BODY & set(types)):
        raise StreamError("a clarify stream must contain no claim or gap")
    last = stream[-1]
    if terminal == "final" and getattr(last, "stopped_after", None) is not None:
        if last.answer_status is not None:
            raise StreamError("a final with stopped_after must have answer_status=null")
        if _ANSWER_BODY & set(types):
            raise StreamError("a final with stopped_after must have no claim or gap")
    return stream
