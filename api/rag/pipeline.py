"""The one config-driven ask pipeline (AD-1, AD-4, AD-7, AD-17).

``run_pipeline`` turns a resolved ask plus injected ports into a stream of
contract events and, once the stream is exhausted, a :class:`PipelineResult`.
Rungs are presets of the frozen ``RungConfig``, never code forks: V0 retrieves
densely from ``{index_version}__{layout}__{tokenizer}`` and hydrates from
Supabase; B0 (``layout="none"``) is closed book and never retrieves.

The stage order is ``lang_check, split_parts, retrieve, hydrate, rerank, gate,
context, generate, ground, compose, emit``. Skipped stages are absent from ``PipelineResult.stages``
and their timings are 0. Every event sequence satisfies
``rag.contracts.validate_stream``; exactly one ``debug`` event is emitted
immediately before the terminal event when ``ask.debug`` is set.
"""
from __future__ import annotations

import time
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from typing import Any, Protocol
from uuid import UUID, uuid4

from config.models import query_texts
from rag.chunks import ChunkStore, HydratedChunk
from rag.citations import format_citation, short_name
from rag.config import RungConfig
from rag.contracts import (
    AnswerStatus,
    ApiErrorCode,
    AskEventClaim,
    AskEventDebug,
    AskEventError,
    AskEventFinal,
    AskEventGap,
    AskEventMeta,
    AskEventParts,
    AskEventRetrieved,
    AskEventStatus,
    Citation,
    CitationSource,
    ClaimKind,
    DebugChunk,
    ErrorCode,
    GapKind,
    Interpretation,
    MAX_HISTORY_TURNS,
    Part,
    RetrievedArticle,
    Rung,
    SCHEMA_VERSION,
    StatusCounts,
    Step,
    StopAfter,
    Timings,
    Turn,
    Usage,
    Verdict,
)
from rag.effective import EffectiveStatus, effective_status_at
from rag.lang import is_vietnamese
from rag.messages_vi import MESSAGES_VI, PIPELINE_VI, trust_summary
from rag.model_ports import Checker, Generator, Reranker
from rag.stages.rerank import rerank_parts, RerankOutcome
from rag.stages.gate import gate
from rag.stages.ground import DroppedClaim, ResolvedClaim, ground
from rag.stages.compose import ComposedClaim, compose
from rag.pipeline_schemas import ClaimDraft, ClaimsOutput, SplitOutput
from rag.ports import (
    CollectionNotFound,
    Embedder,
    Hit,
    SearchIndex,
    SearchQuery,
    collection_name,
)
from rag.prompts import PromptDocument, build, document_block, load_prompt
from rag.retrieval_filter import build_filter
from rag.query_terms import TermLookup, sparse_query
from rag.stage_cache import StageCache
from rag.structured import ParseFailure, generate_structured
from rag.text import nfc
from rag.tokens import TokenCounter

_TIMING_FIELDS = (
    "lang_check",
    "split",
    "tokenize",
    "embed",
    "qdrant",
    "hydrate",
    "xref",
    "rerank",
    "gate",
    "context",
    "generate_ttft",
    "generate",
    "ground",
    "compose",
    "total",
)
_TOKEN_KEYS = ("split_prompt", "split_completion", "generate_prompt", "generate_completion", "ground_prompt", "ground_completion")


def _ms(seconds: float) -> int:
    return int(round(seconds * 1000))


class AskInput(Protocol):
    """What the pipeline reads from ``app.ask_gate.ResolvedAsk`` (never imported here)."""

    question: str
    history: Sequence[Turn]
    conversation_id: UUID
    rung: Rung
    config: RungConfig
    corpus_version: str
    question_date: date
    domain: str | None
    question_date_source: Any
    debug: bool
    stop_after: StopAfter | None
    stage_cache: bool


@dataclass(frozen=True)
class PipelineEnv:
    """Run-level values that are not part of the ask request (3.3b builds this)."""

    config_hash: str
    git_commit: str
    today: date
    corpus_as_of: datetime
    index_version: str = "live"
    request_id: UUID = field(default_factory=uuid4)

    def __post_init__(self) -> None:
        if self.corpus_as_of.tzinfo is None or self.corpus_as_of.utcoffset() is None:
            raise ValueError("corpus_as_of must be a timezone-aware datetime")


@dataclass(frozen=True)
class PipelinePorts:
    """Every outside dependency of the pipeline (fakes in tests, adapters in 3.3b)."""

    embedder: Embedder
    search_index: SearchIndex
    generator: Generator
    chunks: ChunkStore
    counter: TokenCounter
    terms: TermLookup
    reranker: Reranker
    checker: Checker


@dataclass(frozen=True)
class PipelineResult:
    """The end state 3.3b streams and 3.9 logs.

    ``finish()`` assigns the result before yielding the terminal event, so the log
    writer can read it exactly when the terminal is produced.
    """

    parts: list[Part]
    split_fallback: bool
    hits: list[Hit]
    sync_faults: list[UUID]
    context_chunk_ids: list[UUID]
    context_overflow: bool
    timings: Timings
    tokens: dict[str, int]
    parse_failures: dict[str, int]
    dropped_claims: int
    stages: list[str]
    cited_effective_status: dict[UUID, EffectiveStatus] = field(default_factory=dict)
    error_code: ErrorCode | None = None
    failed_stage: str | None = None
    degraded: bool = False
    gate_outcome: str | None = None
    support_out_of_context: int = 0
    dropped_by_ground: list[DroppedClaim] = field(default_factory=list)
    verdicts: dict[str, str] = field(default_factory=dict)
    dropped_exceptions: int = 0
    cache_hits: dict[str, int] = field(default_factory=dict)


class _Emitter:
    """Builds contract events with one ``request_id`` and a global 1-based ``seq``."""

    def __init__(self, request_id: UUID) -> None:
        self._request_id = request_id
        self._seq = 0

    def _event(self, model: type, **fields: Any) -> Any:
        self._seq += 1
        return model(
            schema_version=SCHEMA_VERSION,
            request_id=self._request_id,
            seq=self._seq,
            **fields,
        )

    def meta(self, **fields: Any) -> AskEventMeta:
        return self._event(AskEventMeta, **fields)

    def status(self, step: Step) -> AskEventStatus:
        return self._event(AskEventStatus, step=step)

    def parts(self, parts: list[Part], split_fallback: bool) -> AskEventParts:
        return self._event(AskEventParts, parts=parts, split_fallback=split_fallback)

    def retrieved(self, articles: list[RetrievedArticle]) -> AskEventRetrieved:
        return self._event(AskEventRetrieved, articles=articles)

    def claim(
        self,
        *,
        claim_id: str,
        part_id: str,
        text: str,
        kind: ClaimKind,
        citations: list[Citation],
        verdict: Verdict,
    ) -> AskEventClaim:
        return self._event(
            AskEventClaim,
            claim_id=claim_id,
            part_id=part_id,
            text=text,
            kind=kind,
            citations=citations,
            verdict=verdict,
        )

    def gap(self, *, part_id: str | None, kind: GapKind, text: str) -> AskEventGap:
        return self._event(AskEventGap, part_id=part_id, kind=kind, text=text)

    def final(self, **fields: Any) -> AskEventFinal:
        return self._event(AskEventFinal, **fields)

    def debug(self, chunks: list[DebugChunk]) -> AskEventDebug:
        return self._event(AskEventDebug, chunks=chunks)

    def error(self, **fields: Any) -> AskEventError:
        return self._event(AskEventError, **fields)


def retrieval_texts(history: Iterable[Turn], parts: Iterable[Part]) -> list[str]:
    """Per-Part retrieval text: the previous ``role=user`` contents then the Part.

    Assistant content is never read. The prefix applies only to the retrieval
    query (dense and BM25); split, generate and ground never see history (FR-19).
    """
    prefix = [turn.content for turn in history if turn.role == "user"][-MAX_HISTORY_TURNS:]
    return ["\n".join([*prefix, part.text]) for part in parts]


_STOP_STAGES = {
    StopAfter.retrieve.value: StopAfter.retrieve,
    StopAfter.rerank.value: StopAfter.rerank,
    StopAfter.context.value: StopAfter.context,
}


def stopped_after(stages: Iterable[str], requested: StopAfter | None) -> StopAfter | None:
    """The last of retrieve/rerank/context that actually ran (``None`` if none did)."""
    if requested is None:
        return None
    for stage in reversed(list(stages)):
        if stage in _STOP_STAGES:
            return _STOP_STAGES[stage]
    return None


def documents_searched(chunks: Iterable[HydratedChunk]) -> list[str]:
    """Distinct Documents of the final context, in rank order, by short name."""
    seen: set[UUID] = set()
    names: list[str] = []
    for chunk in chunks:
        if chunk.doc_id in seen:
            continue
        seen.add(chunk.doc_id)
        names.append(short_name(chunk))
    return names


def _retrieved_articles(chunks: Iterable[HydratedChunk]) -> list[RetrievedArticle]:
    return [
        RetrievedArticle(
            chunk_id=chunk.chunk_id,
            law_id=chunk.law_id,
            article_id=chunk.article_ids[0] if chunk.article_ids else "",
            title=chunk.article_title or chunk.title_vi,
            doc_number=chunk.law_id,
        )
        for chunk in chunks
    ]


DEBUG_STAGE_LIMIT = 20  # rerank and context debug lists are capped; retrieve stays full


def _debug_chunks(hydrated_hits: Iterable[tuple[Hit, HydratedChunk]], stage: str = "retrieve") -> list[DebugChunk]:
    return [
        DebugChunk(
            chunk_id=chunk.chunk_id,
            file=chunk.source_file,
            law_id=chunk.law_id,
            article_ids=list(chunk.article_ids),
            start_page=chunk.start_page,
            end_page=chunk.end_page,
            rank=rank,
            score=hit.score,
            stage=stage,
        )
        for rank, (hit, chunk) in enumerate(hydrated_hits, start=1)
    ]


def _citation(chunk: HydratedChunk, clause: str | None = None, source: CitationSource = CitationSource.generator) -> Citation | None:
    if not chunk.article_ids:
        return None
    article_id = chunk.article_ids[0]
    short, accessible = format_citation(chunk, chunk, clause)
    return Citation(
        chunk_id=chunk.chunk_id,
        doc_id=chunk.doc_id,
        law_id=chunk.law_id,
        article_id=article_id,
        doc_number=chunk.law_id,
        effective_date=chunk.effective_date,
        expiry_date=chunk.expiry_date,
        display=short,
        display_accessible=accessible,
        clause=clause,
        source=source,
    )


def _resolve_claims(
    drafts: Iterable[ClaimDraft],
    parts: list[Part],
    context: dict[UUID, HydratedChunk],
) -> tuple[list[tuple[ClaimDraft, list[Citation]]], int]:
    """Validate drafts against the Parts and the built context.

    Unknown ``part_id`` values are dropped and counted; exact duplicates on
    ``(part_id, NFC text)`` are dropped silently. Citations are built only from
    cited ids present in the context (AD-4 pass-through), and a chunk without an
    article id cannot back a citation.
    """
    part_ids = {part.part_id for part in parts}
    seen: set[tuple[str, str]] = set()
    resolved: list[tuple[ClaimDraft, list[Citation]]] = []
    dropped = 0
    for draft in drafts:
        key = (draft.part_id, nfc(draft.text))
        if key in seen:
            continue
        seen.add(key)
        if draft.part_id not in part_ids:
            dropped += 1
            continue
        citations: list[Citation] = []
        seen_chunks: set[UUID] = set()
        for raw in draft.cited_chunk_ids:
            try:
                chunk_id = UUID(raw)
            except (ValueError, AttributeError):
                continue
            if chunk_id in seen_chunks:
                continue
            chunk = context.get(chunk_id)
            if chunk is None:
                continue
            citation = _citation(chunk)
            if citation is None:
                continue
            seen_chunks.add(chunk_id)
            citations.append(citation)
        resolved.append((draft, citations))
    return resolved, dropped


class PipelineRun:
    """The event iterator plus the result that becomes readable once the terminal event is produced."""

    def __init__(
        self,
        ask: AskInput,
        ports: PipelinePorts,
        env: PipelineEnv,
        clock: Callable[[], float],
    ) -> None:
        self._ask = ask
        self._ports = ports
        self._env = env
        self._clock = clock
        self._events = self._run()
        self._result: PipelineResult | None = None

    def __iter__(self) -> PipelineRun:
        return self

    def __next__(self) -> Any:
        return next(self._events)

    @property
    def result(self) -> PipelineResult:
        if self._result is None:
            raise RuntimeError(
                "PipelineResult is available only after the terminal event is produced"
            )
        return self._result

    def _run(self) -> Iterator[Any]:
        ask = self._ask
        ports = self._ports
        env = self._env
        config = ask.config
        clock = self._clock
        start = clock()

        marks: dict[str, int] = {name: 0 for name in _TIMING_FIELDS}
        tokens: dict[str, int] = {name: 0 for name in _TOKEN_KEYS}
        parse_failures: dict[str, int] = {}
        stages: list[str] = []
        emitter = _Emitter(env.request_id)
        first_status: int | None = None

        parts: list[Part] = []
        split_fallback = False
        hits: list[Hit] = []
        sync_faults: list[UUID] = []
        context_ids: list[UUID] = []
        context_overflow = False
        dropped_claims = 0
        cited_effective_status: dict[UUID, EffectiveStatus] = {}
        debug_chunks: list[DebugChunk] = []
        degraded = False
        gate_outcome = None
        support_out_of_context = 0
        dropped_by_ground: list[DroppedClaim] = []
        verdicts: dict[str, str] = {}
        dropped_exceptions = 0
        composed = None
        topics: dict[str, str] = {}
        empty_parts: set[str] = set()
        insufficient: set[str] = set()
        context_chunks: list[HydratedChunk] = []
        retrieved_chunks: list[HydratedChunk] = []
        claims_checked = 0
        cache = StageCache(ask.stage_cache)

        def status(step: Step) -> AskEventStatus:
            nonlocal first_status
            event = emitter.status(step)
            if first_status is None:
                first_status = _ms(clock() - start)
            return event

        def finish(
            compose_start: float,
            build_event: Callable[[Usage], Any],
            *,
            error_code: ErrorCode | None = None,
            failed_stage: str | None = None,
        ) -> Iterator[Any]:
            marks["compose"] = _ms(clock() - compose_start)
            marks["total"] = _ms(clock() - start)
            stages.append("compose")
            stages.append("emit")
            timings = Timings(**marks, time_to_first_status_ms=first_status or 0)
            usage = Usage(
                timings_ms=timings,
                tokens=dict(tokens),
                parse_failures=dict(parse_failures),
                cache_hits=dict(cache.hits),
            )
            self._result = PipelineResult(
                parts=parts,
                split_fallback=split_fallback,
                hits=hits,
                sync_faults=sync_faults,
                context_chunk_ids=context_ids,
                context_overflow=context_overflow,
                timings=timings,
                tokens=dict(tokens),
                parse_failures=dict(parse_failures),
                dropped_claims=dropped_claims,
                cited_effective_status=dict(cited_effective_status),
                stages=stages,
                error_code=error_code,
                failed_stage=failed_stage,
                degraded=degraded,
                gate_outcome=gate_outcome,
                support_out_of_context=support_out_of_context,
                dropped_by_ground=list(dropped_by_ground),
                verdicts=dict(verdicts),
                dropped_exceptions=dropped_exceptions,
                cache_hits=dict(cache.hits),
            )
            if ask.debug:
                yield emitter.debug(debug_chunks)
            yield build_event(usage)

        def final_event(
            answer_status: AnswerStatus | None,
            *,
            message_vi: str | None = None,
        ) -> Callable[[Usage], AskEventFinal]:
            def build_event(usage: Usage) -> AskEventFinal:
                counted = answer_status is not None
                return emitter.final(
                    answer_status=answer_status,
                    trust_summary=(composed.trust_summary if composed is not None else trust_summary(
                        answer_status, closed_book=config.layout == "none"
                    )),
                    suggestions=composed.suggestions if composed is not None else [],
                    message_vi=message_vi,
                    status_counts=StatusCounts(
                        articles_checked=len({
                            (chunk.law_id, article_id)
                            for chunk in context_chunks
                            for article_id in chunk.article_ids
                        }),
                        claims_checked=claims_checked,
                        segments_retrieved=len({chunk.chunk_id for chunk in retrieved_chunks}),
                        docs_retrieved=len({chunk.doc_id for chunk in retrieved_chunks}),
                    ) if counted else None,
                    interpretation=Interpretation(
                        intro=PIPELINE_VI["interpretation_intro"],
                        items=[part.text for part in parts],
                    ) if counted and len(parts) >= 2 else None,
                    documents_searched=documents_searched(context_chunks) if counted else None,
                    corpus_as_of=env.corpus_as_of,
                    degraded=degraded,
                    usage=usage,
                    stopped_after=stopped_after(stages, ask.stop_after),
                )

            return build_event

        def error_event(
            code: ErrorCode, message_vi: str, *, retryable: bool
        ) -> Callable[[Usage], AskEventError]:
            def build_event(usage: Usage) -> AskEventError:
                return emitter.error(code=code, message_vi=message_vi, retryable=retryable)

            return build_event

        yield emitter.meta(
            rung=ask.rung,
            config_hash=env.config_hash,
            git_commit=env.git_commit,
            corpus_version=ask.corpus_version or "live",
            corpus_as_of=env.corpus_as_of,
            question_date=ask.question_date,
            question_date_source=ask.question_date_source,
            observe_only=config.grounding == "observe",
            conversation_id=ask.conversation_id,
        )

        # lang_check -----------------------------------------------------------
        stages.append("lang_check")
        lang_start = clock()
        vietnamese = cache.run("lang_check", lambda: is_vietnamese(ask.question))
        marks["lang_check"] = _ms(clock() - lang_start)
        if not vietnamese:
            compose_start = clock()
            yield from finish(
                compose_start,
                final_event(None, message_vi=PIPELINE_VI["non_vietnamese"]),
            )
            return

        # Check the requested layout before any split/generation call. A search
        # still catches CollectionNotFound if the collection disappears later.
        if config.layout != "none":
            yield status(Step.split if config.features.split_parts else Step.retrieve)
            collection = collection_name(env.index_version, config.layout, config.tokenizer)
            check_start = clock()
            try:
                exists = ports.search_index.collection_exists(collection)
            except Exception:
                marks["qdrant"] = _ms(clock() - check_start)
                stages.append("retrieve")
                compose_start = clock()
                yield from finish(
                    compose_start,
                    error_event(
                        ErrorCode.internal,
                        MESSAGES_VI[ApiErrorCode.internal],
                        retryable=True,
                    ),
                    error_code=ErrorCode.internal,
                    failed_stage="retrieve",
                )
                return
            marks["qdrant"] = _ms(clock() - check_start)
            if not exists:
                stages.append("retrieve")
                compose_start = clock()
                yield from finish(
                    compose_start,
                    error_event(
                        ErrorCode.layout_unavailable,
                        PIPELINE_VI["layout_unavailable"],
                        retryable=False,
                    ),
                    error_code=ErrorCode.layout_unavailable,
                    failed_stage="retrieve",
                )
                return

        # split_parts ----------------------------------------------------------
        if config.features.split_parts:
            stages.append("split_parts")
            if config.layout == "none":
                yield status(Step.split)
            split_start = clock()
            split_prompt = build(
                load_prompt("split"),
                question=ask.question,
                documents=[],
            )
            try:
                split = cache.run(
                    "split_parts",
                    lambda: generate_structured(
                        ports.generator, SplitOutput, split_prompt, stage="split"
                    ),
                )
            except Exception:
                marks["split"] = _ms(clock() - split_start)
                compose_start = clock()
                yield from finish(
                    compose_start,
                    error_event(
                        ErrorCode.generation_failed,
                        PIPELINE_VI["generation_failed"],
                        retryable=True,
                    ),
                    error_code=ErrorCode.generation_failed,
                    failed_stage="split",
                )
                return
            marks["split"] = _ms(clock() - split_start)
            tokens["split_prompt"] += split.usage.prompt_tokens
            tokens["split_completion"] += split.usage.completion_tokens
            if isinstance(split, ParseFailure):
                parse_failures["split"] = 1
                parts = [Part(part_id="p1", text=ask.question)]
                split_fallback = True
            else:
                parts = [
                    Part(part_id=part.part_id, text=part.text)
                    for part in split.value.parts
                ]
                topics = {part.part_id: part.topic or "" for part in split.value.parts}
            yield emitter.parts(parts, split_fallback)
        else:
            parts = [Part(part_id="p1", text=ask.question)]

        def generate_drafts(
            documents: list[PromptDocument],
        ) -> list[ClaimDraft] | None:
            """Make the configured generator calls; ``None`` means the stage failed."""
            nonlocal first_ttft
            if config.layout == "none":
                calls: list[tuple[str, ClaimKind | None]] = [("claims_closed_book", None)]
            else:
                calls = [("abstain" if config.abstain_prompt else "claims", None)]
                if config.features.exceptions_prompt:
                    calls.append(("exceptions", ClaimKind.exception))
            generate_start = clock()
            drafts: list[ClaimDraft] = []
            for name, forced_kind in calls:
                prompt = build(
                    load_prompt(name),
                    question=ask.question,
                    documents=documents,
                    parts=[(part.part_id, part.text) for part in parts if part.part_id not in empty_parts],
                )
                try:
                    outcome = generate_structured(
                        ports.generator, ClaimsOutput, prompt, stage="generate"
                    )
                except Exception:
                    marks["generate"] = _ms(clock() - generate_start)
                    marks["generate_ttft"] = (
                        int(round(first_ttft)) if first_ttft is not None else 0
                    )
                    return None
                tokens["generate_prompt"] += outcome.usage.prompt_tokens
                tokens["generate_completion"] += outcome.usage.completion_tokens
                if first_ttft is None:
                    first_ttft = outcome.ttft_ms
                if isinstance(outcome, ParseFailure):
                    parse_failures["generate"] = 1
                    marks["generate"] = _ms(clock() - generate_start)
                    marks["generate_ttft"] = int(round(first_ttft))
                    return None
                if config.abstain_prompt:
                    insufficient.update(part.part_id for part in outcome.value.parts if part.insufficient)
                drafts.extend(
                    claim
                    if forced_kind is None or claim.kind is forced_kind
                    else claim.model_copy(update={"kind": forced_kind})
                    for claim in outcome.value.claims
                )
            marks["generate"] = _ms(clock() - generate_start)
            marks["generate_ttft"] = int(round(first_ttft)) if first_ttft is not None else 0
            return drafts

        first_ttft: float | None = None

        def emit_claims(
            resolved: list[tuple[str, ClaimDraft, list[Citation], Verdict]],
            context: dict[UUID, HydratedChunk],
        ) -> Iterator[Any]:
            nonlocal composed, dropped_exceptions
            composed = cache.run("compose", lambda: compose(
                parts, [ComposedClaim(*row) for row in resolved], context,
                question_date=ask.question_date, mode=config.grounding,
                dropped=dropped_by_ground, empty_parts=empty_parts,
                insufficient=insufficient, domain=ask.domain, topics=topics,
                closed_book=config.layout == "none"))
            dropped_exceptions = composed.dropped_exceptions
            for row in composed.claims:
                for citation in row.citations:
                    chunk = context[citation.chunk_id]
                    cited_effective_status[chunk.doc_id] = effective_status_at(
                        chunk.effective_date, chunk.expiry_date, ask.question_date)
                yield emitter.claim(claim_id=row.claim_id, part_id=row.part_id,
                                    text=row.draft.text, kind=row.kind,
                                    citations=row.citations, verdict=row.verdict)
            for gap in composed.gaps:
                yield emitter.gap(part_id=gap.part_id, kind=gap.kind, text=gap.text)
            return composed.answer_status

        # closed book (B0): no retrieve/hydrate/context ------------------------
        if config.layout == "none":
            if ask.stop_after is not None:
                compose_start = clock()
                yield from finish(compose_start, final_event(None))
                return
            stages.append("generate")
            yield status(Step.generate)
            drafts = cache.run("generate", lambda: generate_drafts([]))
            if drafts is None:
                compose_start = clock()
                yield from finish(
                    compose_start,
                    error_event(
                        ErrorCode.generation_failed,
                        PIPELINE_VI["generation_failed"],
                        retryable=True,
                    ),
                    error_code=ErrorCode.generation_failed,
                    failed_stage="generate",
                )
                return
            compose_start = clock()
            resolved, dropped_claims = _resolve_claims(drafts, parts, {})
            rows = [(f"c{index}", draft, citations, Verdict.unchecked)
                    for index, (draft, citations) in enumerate(resolved, start=1)]
            answer_status = yield from emit_claims(rows, {})
            yield from finish(compose_start, final_event(answer_status))
            return

        # retrieve -------------------------------------------------------------
        stages.append("retrieve")
        if config.features.split_parts:
            yield status(Step.retrieve)
        texts = retrieval_texts(ask.history, parts)
        tokenize_start = clock()
        try:
            sparse_vectors = (
                cache.run("retrieve", lambda: sparse_query(
                    texts, config.tokenizer, ports.terms, collection
                ))
                if config.sparse == "bm25" else [None] * len(parts)
            )
        except Exception:
            marks["tokenize"] = _ms(clock() - tokenize_start)
            compose_start = clock()
            yield from finish(
                compose_start,
                error_event(ErrorCode.internal, MESSAGES_VI[ApiErrorCode.internal], retryable=True),
                error_code=ErrorCode.internal,
                failed_stage="retrieve",
            )
            return
        if config.sparse == "bm25":
            marks["tokenize"] = _ms(clock() - tokenize_start)
        embed_start = clock()
        try:
            vectors = cache.run("retrieve", lambda: ports.embedder.embed(
                query_texts(config.models.embedding_query_prefix, texts)
            )) if config.dense else [None] * len(parts)
        except Exception:
            marks["embed"] = _ms(clock() - embed_start)
            compose_start = clock()
            yield from finish(
                compose_start,
                error_event(
                    ErrorCode.internal,
                    MESSAGES_VI[ApiErrorCode.internal],
                    retryable=True,
                ),
                error_code=ErrorCode.internal,
                failed_stage="retrieve",
            )
            return
        if config.dense:
            marks["embed"] = _ms(clock() - embed_start)
        try:
            pairs = list(zip(parts, vectors, sparse_vectors, strict=True))
        except Exception:
            compose_start = clock()
            yield from finish(
                compose_start,
                error_event(
                    ErrorCode.internal,
                    MESSAGES_VI[ApiErrorCode.internal],
                    retryable=True,
                ),
                error_code=ErrorCode.internal,
                failed_stage="retrieve",
            )
            return

        union: dict[UUID, Hit] = {}
        part_hits: dict[str, list[Hit]] = {}
        qdrant_ms = marks["qdrant"]
        for part, vector, sparse_vector in pairs:
            if vector is None and sparse_vector is None:
                continue
            query = SearchQuery(
                collection=collection,
                dense_vec=vector,
                sparse_vec=sparse_vector,
                fusion="rrf" if vector is not None and sparse_vector is not None else "none",
                rrf_k=config.rrf_k,
                filter=build_filter(config, ask.question_date, ask.domain),
                limit_per_leg=config.retrieve_top_k,
                limit=config.retrieve_top_k,
            )
            search_start = clock()
            try:
                found = cache.run("retrieve", lambda: ports.search_index.search(query))
            except CollectionNotFound:
                qdrant_ms += _ms(clock() - search_start)
                marks["qdrant"] = qdrant_ms
                compose_start = clock()
                yield from finish(
                    compose_start,
                    error_event(
                        ErrorCode.layout_unavailable,
                        PIPELINE_VI["layout_unavailable"],
                        retryable=False,
                    ),
                    error_code=ErrorCode.layout_unavailable,
                    failed_stage="retrieve",
                )
                return
            except Exception:
                qdrant_ms += _ms(clock() - search_start)
                marks["qdrant"] = qdrant_ms
                compose_start = clock()
                yield from finish(
                    compose_start,
                    error_event(
                        ErrorCode.internal,
                        MESSAGES_VI[ApiErrorCode.internal],
                        retryable=True,
                    ),
                    error_code=ErrorCode.internal,
                    failed_stage="retrieve",
                )
                return
            qdrant_ms += _ms(clock() - search_start)
            part_hits[part.part_id] = []
            for rank0, hit in enumerate(found):
                # A missing leg still contributes one RRF rank score when the
                # configured retrieval is hybrid; raw cosine is not comparable.
                if config.fusion == "rrf" and query.fusion == "none":
                    hit = replace(hit, score=1 / (config.rrf_k + rank0))
                part_hits[part.part_id].append(hit)
                existing = union.get(hit.chunk_id)
                if existing is None or hit.score > existing.score:
                    union[hit.chunk_id] = hit
        marks["qdrant"] = qdrant_ms
        hits = sorted(union.values(), key=lambda hit: (-hit.score, str(hit.chunk_id)))

        # hydrate --------------------------------------------------------------
        stages.append("hydrate")
        hydrate_start = clock()
        wanted = list(dict.fromkeys(hit.chunk_id for hit in hits))
        try:
            fetched = cache.run("hydrate", lambda: ports.chunks.fetch(wanted))
        except Exception:
            marks["hydrate"] = _ms(clock() - hydrate_start)
            compose_start = clock()
            yield from finish(
                compose_start,
                error_event(
                    ErrorCode.internal,
                    MESSAGES_VI[ApiErrorCode.internal],
                    retryable=True,
                ),
                error_code=ErrorCode.internal,
                failed_stage="hydrate",
            )
            return
        marks["hydrate"] = _ms(clock() - hydrate_start)
        sync_faults = [chunk_id for chunk_id in wanted if chunk_id not in fetched]
        retrieved_chunks = list(fetched.values())
        hydrated_hits = [
            (hit, fetched[hit.chunk_id]) for hit in hits if hit.chunk_id in fetched
        ]
        debug_chunks = _debug_chunks(hydrated_hits)

        empty_parts = {part.part_id for part in parts
                       if not any(hit.chunk_id in fetched for hit in part_hits.get(part.part_id, []))}

        if ask.stop_after == StopAfter.retrieve:
            compose_start = clock()
            yield emitter.retrieved(_retrieved_articles(chunk for _, chunk in hydrated_hits))
            yield from finish(compose_start, final_event(None))
            return

        outcome = RerankOutcome(hydrated_hits)
        if config.rerank:
            stages.append("rerank")
            rerank_start = clock()
            outcome = cache.run(
                "rerank", lambda: rerank_parts(parts, part_hits, fetched, config, ports.reranker)
            )
            marks["rerank"] = _ms(clock() - rerank_start)
            hydrated_hits = outcome.ranked
            degraded = outcome.degraded
            debug_chunks += _debug_chunks(hydrated_hits[:DEBUG_STAGE_LIMIT], "rerank")
        if ask.stop_after == StopAfter.rerank:
            compose_start = clock()
            yield emitter.retrieved(_retrieved_articles(chunk for _, chunk in hydrated_hits))
            yield from finish(compose_start, final_event(None))
            return
        if config.refusal_gate == "score_threshold":
            stages.append("gate")
            gate_start = clock()
            gate_outcome = cache.run("gate", lambda: gate(config, outcome))
            marks["gate"] = _ms(clock() - gate_start)
            if gate_outcome == "refused":
                compose_start = clock()
                answer_status = yield from emit_claims([], {})
                yield from finish(compose_start, final_event(answer_status))
                return

        # context --------------------------------------------------------------
        stages.append("context")
        context_start = clock()

        def select_context() -> tuple[list[HydratedChunk], bool]:
            selected: list[HydratedChunk] = []
            used = 0
            overflow = False
            for _, chunk in hydrated_hits:
                block = document_block(PromptDocument(id=str(chunk.chunk_id), text=chunk.text))
                count = ports.counter.count(block)
                if used + count <= config.context_token_budget:
                    selected.append(chunk)
                    used += count
                else:
                    overflow = True
            return selected, overflow

        context_chunks, context_overflow = cache.run("context", select_context)
        marks["context"] = _ms(clock() - context_start)
        context_ids = [chunk.chunk_id for chunk in context_chunks]
        selected_ids = set(context_ids)
        debug_chunks += _debug_chunks(
            [(hit, chunk) for hit, chunk in hydrated_hits if chunk.chunk_id in selected_ids][:DEBUG_STAGE_LIMIT],
            "context",
        )
        yield emitter.retrieved(_retrieved_articles(context_chunks))

        if ask.stop_after == StopAfter.context:
            compose_start = clock()
            yield from finish(compose_start, final_event(None))
            return

        if not context_chunks:
            compose_start = clock()
            answer_status = yield from emit_claims([], {})
            yield from finish(compose_start, final_event(answer_status))
            return

        # generate -------------------------------------------------------------
        stages.append("generate")
        yield status(Step.generate)
        documents = [
            PromptDocument(id=str(chunk.chunk_id), text=chunk.text)
            for chunk in context_chunks
        ]
        drafts = cache.run("generate", lambda: generate_drafts(documents))
        if drafts is None:
            compose_start = clock()
            yield from finish(
                compose_start,
                error_event(
                    ErrorCode.generation_failed,
                    PIPELINE_VI["generation_failed"],
                    retryable=True,
                ),
                error_code=ErrorCode.generation_failed,
                failed_stage="generate",
            )
            return
        context = {chunk.chunk_id: chunk for chunk in context_chunks}
        resolved, dropped_claims = _resolve_claims(drafts, parts, context)
        rows = [(f"c{index}", draft, citations, Verdict.unchecked)
                for index, (draft, citations) in enumerate(resolved, start=1)]
        rows = [row for row in rows if row[1].part_id not in empty_parts]
        if config.grounding != "off" and rows:
            stages.append("ground")
            yield status(Step.check)
            ground_start = clock()
            claims_checked = len(rows)
            try:
                checked = cache.run("ground", lambda: ground(
                    [ResolvedClaim(claim_id, draft) for claim_id, draft, _, _ in rows],
                    context, ports.checker, mode=config.grounding,
                ))
            except Exception:
                checked = None
            marks["ground"] = _ms(clock() - ground_start)
            if checked is not None:
                tokens["ground_prompt"] += checked.usage.prompt_tokens
                tokens["ground_completion"] += checked.usage.completion_tokens
                if checked.parse_failure:
                    parse_failures["ground"] = 1
            if checked is None or checked.parse_failure:
                yield from finish(
                    clock(), error_event(ErrorCode.grounding_unavailable,
                                         PIPELINE_VI["grounding_unavailable"], retryable=True),
                    error_code=ErrorCode.grounding_unavailable, failed_stage="ground",
                )
                return
            support_out_of_context = checked.support_out_of_context
            dropped_by_ground = checked.dropped
            verdicts = {row.claim.claim_id: row.verdict.value for row in checked.results}
            selected = checked.results
            rows = []
            for row in selected:
                citations = [citation for key in row.support_chunk_ids
                             if (citation := _citation(context[key], row.clause, CitationSource.checker)) is not None]
                rows.append((row.claim.claim_id, row.claim.draft, citations, row.verdict))
        compose_start = clock()
        answer_status = yield from emit_claims(rows, context)
        yield from finish(compose_start, final_event(answer_status))


def run_pipeline(
    ask: AskInput,
    ports: PipelinePorts,
    env: PipelineEnv,
    *,
    clock: Callable[[], float] = time.perf_counter,
) -> PipelineRun:
    """Start a pipeline run; iterate the returned object for events."""
    return PipelineRun(ask, ports, env, clock)
