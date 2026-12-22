"""The one config-driven ask pipeline (AD-1, AD-4, AD-7, AD-17).

``run_pipeline`` turns a resolved ask plus injected ports into a stream of
contract events and, once the stream is exhausted, a :class:`PipelineResult`.
Rungs are presets of the frozen ``RungConfig``, never code forks: V0 retrieves
densely from ``{index_version}__{layout}__{tokenizer}`` and hydrates from
Supabase; B0 (``layout="none"``) is closed book and never retrieves.

The stage order is ``lang_check, small_talk, split_parts, retrieve, hydrate, rerank, gate,
context, generate, ground, compose, emit``. ``small_talk`` (``rag.small_talk``) runs only
when the ports carry a router and the request is not eval-privileged; it is outside every
rung. Skipped stages are absent from ``PipelineResult.stages``
and their timings are 0. Every event sequence satisfies
``rag.contracts.validate_stream``; exactly one ``debug`` event is emitted
immediately before the terminal event when ``ask.debug`` is set.
"""
from __future__ import annotations

import logging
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
    EvalMode,
    EvalResult,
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
from rag.stages.ground import DroppedClaim, ResolvedClaim, check_verdicts, select_verdicts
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
from rag.stage_cache import StageCache, StageStore
from rag.stage_codecs import (
    EmbedCodec,
    GeneratedDrafts,
    GenerateCodec,
    GroundCodec,
    PartHitsCodec,
    RerankCodec,
    SplitCodec,
)
from rag.stage_keys import LEG_DEPTH, StageKeyer, input_sha256, prefix_hashes
from rag.structured import ParseFailure, generate_structured
from rag.small_talk import SmallTalkRouter
from rag.text import nfc
from rag.tokens import TokenCounter

logger = logging.getLogger(__name__)

_TIMING_FIELDS = (
    "lang_check",
    "small_talk",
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
_TOKEN_KEYS = (
    "split_prompt", "split_completion", "embed_prompt", "rerank_prompt",
    "generate_prompt", "generate_completion", "ground_prompt", "ground_completion",
)


def eval_options(eval_mode: EvalMode | None) -> list[tuple[str, str]] | None:
    """The request's eval-mode options as NFC ``(key, text)`` pairs; ``None`` when unframed."""
    if eval_mode is None:
        return None
    return [(nfc(option.key), nfc(option.text)) for option in eval_mode.options]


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
    question_id: str | None
    eval_privileged: bool
    eval_mode: EvalMode | None


@dataclass(frozen=True)
class PipelineEnv:
    """Run-level values that are not part of the ask request (3.3b builds this)."""

    config_hash: str
    git_commit: str
    today: date
    corpus_as_of: datetime
    index_version: str = "live"
    request_id: UUID = field(default_factory=uuid4)
    corpus_fingerprint: str | None = None  # None (the live corpus) disables the stage cache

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
    stage_store: StageStore | None = None  # eval-only stage cache (Story 4.3)
    # Product-only small-talk router; None (tests, scripts) skips the stage.
    small_talk: SmallTalkRouter | None = None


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
    shadow_verdicts: list[dict[str, Any]] | None = None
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

    def debug(
        self, chunks: list[DebugChunk], rerank_top_score: float | None = None
    ) -> AskEventDebug:
        return self._event(AskEventDebug, chunks=chunks, rerank_top_score=rerank_top_score)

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
    """Distinct Documents of the searched pool, in rank order, by short name.

    Must match ``StatusCounts.segments_retrieved``/``docs_retrieved`` so the
    refused status line ("Đã tra … trong … văn bản") and the corpus disclosure
    list the same documents.
    """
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


def _hydrated_leg(
    leg: dict[str, list[Hit]], fetched: dict[UUID, HydratedChunk], store: ChunkStore
) -> list[tuple[Hit, HydratedChunk]]:
    """One observation leg's union over Parts, hydrated for the debug event.

    Chunks the fused list did not fetch are read once more; a store failure only drops
    the leg from the debug event.
    """
    best: dict[UUID, Hit] = {}
    for found in leg.values():
        for hit in found:
            if hit.chunk_id not in best or hit.score > best[hit.chunk_id].score:
                best[hit.chunk_id] = hit
    chunks = dict(fetched)
    missing = [chunk_id for chunk_id in best if chunk_id not in chunks]
    if missing:
        try:
            chunks.update(store.fetch(missing))
        except Exception as exc:
            logger.warning("observation leg hydrate failed error=%s", type(exc).__name__)
    ranked = sorted(best.values(), key=lambda hit: (-hit.score, str(hit.chunk_id)))
    return [(hit, chunks[hit.chunk_id]) for hit in ranked if hit.chunk_id in chunks]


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

    def _stage_cache(self) -> StageCache:
        """An active cache only for an eval-key request on a named frozen corpus (AD-16)."""
        ask, env, ports = self._ask, self._env, self._ports
        if not (
            ask.eval_privileged
            and ask.stage_cache
            and ask.question_id
            and ports.stage_store is not None
            and env.corpus_fingerprint
            and ask.corpus_version != "live"
        ):
            return StageCache(False)
        keyer = StageKeyer(
            prefix_hashes(ask.config, options=eval_options(ask.eval_mode)),
            ask.question_id,
            env.corpus_fingerprint,
            ask.question_date,
        )
        digest = input_sha256(
            ask.question, [(turn.role, turn.content) for turn in ask.history], ask.domain
        )
        return StageCache(True, store=ports.stage_store, keyer=keyer, input_sha256=digest)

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
        rerank_top_score: float | None = None  # the gate's input; exposed in the eval-only debug event
        support_out_of_context = 0
        dropped_by_ground: list[DroppedClaim] = []
        verdicts: dict[str, str] = {}
        shadow_verdicts: list[dict[str, Any]] | None = None
        dropped_exceptions = 0
        composed = None
        topics: dict[str, str] = {}
        empty_parts: set[str] = set()
        insufficient: set[str] = set()
        context_chunks: list[HydratedChunk] = []
        retrieved_chunks: list[HydratedChunk] = []
        claims_checked = 0
        cache = self._stage_cache()
        options = eval_options(ask.eval_mode)
        generated_choice: list[str | None] = []  # one entry once the generate stage returned drafts
        generated_follow_ups: list[tuple[str, ...]] = []  # likewise: the primary call's next-question ideas
        observe_legs = (
            ask.eval_privileged and (ask.stage_cache or ask.debug) and config.layout != "none"
        )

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
                shadow_verdicts=shadow_verdicts,
                dropped_exceptions=dropped_exceptions,
                cache_hits=dict(cache.hits),
            )
            if ask.debug:
                yield emitter.debug(debug_chunks, rerank_top_score)
            yield build_event(usage)

        def eval_result() -> EvalResult | None:
            """``final.eval`` (Story 4.4a): only for a request that carries ``eval_mode``."""
            if ask.eval_mode is None:
                return None
            if not generated_choice:
                return EvalResult(reason="no_generation")
            raw = generated_choice[0]
            keys = {nfc(option.key) for option in ask.eval_mode.options}
            choice = nfc(raw).strip() if isinstance(raw, str) else None
            if choice in keys:
                return EvalResult(choice=choice)
            logger.warning("eval_mode choice is not one of the option keys")
            return EvalResult(choice_invalid=True)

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
                    # Next-question ideas only on an answer that cites something.
                    follow_ups=list(generated_follow_ups[0])
                    if generated_follow_ups
                    and answer_status in (AnswerStatus.fully, AnswerStatus.partial)
                    else [],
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
                    documents_searched=documents_searched(retrieved_chunks) if counted else None,
                    corpus_as_of=env.corpus_as_of,
                    degraded=degraded,
                    usage=usage,
                    # a gate refusal carries an answer_status; only stop-path finals report stopped_after
                    stopped_after=None if answer_status is not None else stopped_after(stages, ask.stop_after),
                    eval=eval_result(),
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

        # small_talk -----------------------------------------------------------
        # Product requests only: eval-key requests skip it so an eval run measures the
        # rung alone, and it is outside RungConfig, so no config_hash changes. Any router
        # error falls through to the rung (fail-open).
        if ports.small_talk is not None and not ask.eval_privileged:
            stages.append("small_talk")
            small_talk_start = clock()
            try:
                match = ports.small_talk.route(ask.question, model_key=config.models.embedding)
            except Exception:
                logger.exception("small_talk router failed; continuing with the rung")
                match = None
            marks["small_talk"] = _ms(clock() - small_talk_start)
            if match is not None:
                compose_start = clock()
                yield from finish(compose_start, final_event(None, message_vi=match.reply))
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
                    "split",
                    lambda: generate_structured(
                        ports.generator, SplitOutput, split_prompt, stage="split"
                    ),
                    payload_codec=SplitCodec(),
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
                cache.bypass_downstream()  # everything after this is computed from the fallback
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
        ) -> GeneratedDrafts | None:
            """Make the configured generator calls; ``None`` means the stage failed."""
            nonlocal first_ttft
            sufficiency: set[str] = set()
            if config.layout == "none":
                calls: list[tuple[str, ClaimKind | None]] = [("claims_closed_book", None)]
            else:
                calls = [("abstain" if config.abstain_prompt else "claims", None)]
                if config.features.exceptions_prompt:
                    calls.append(("exceptions", ClaimKind.exception))
            generate_start = clock()
            drafts: list[ClaimDraft] = []
            choice: str | None = None
            follow_ups: tuple[str, ...] = ()
            for index, (name, forced_kind) in enumerate(calls):
                template = load_prompt(name).body
                framed = options is not None and index == 0
                if framed:  # the primary call carries the eval framing; no extra call is made
                    template = template.rstrip() + "\n\n" + load_prompt("eval_choice").body
                prompt = build(
                    template,
                    question=ask.question,
                    documents=documents,
                    parts=[(part.part_id, part.text) for part in parts if part.part_id not in empty_parts],
                    options=options if framed else None,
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
                if framed:
                    choice = outcome.value.choice
                if index == 0:
                    follow_ups = tuple(outcome.value.follow_ups)
                if config.abstain_prompt:
                    sufficiency.update(part.part_id for part in outcome.value.parts if part.insufficient)
                drafts.extend(
                    claim
                    if forced_kind is None or claim.kind is forced_kind
                    else claim.model_copy(update={"kind": forced_kind})
                    for claim in outcome.value.claims
                )
            marks["generate"] = _ms(clock() - generate_start)
            marks["generate_ttft"] = int(round(first_ttft)) if first_ttft is not None else 0
            return GeneratedDrafts(drafts, frozenset(sufficiency), choice, follow_ups)

        def cached_drafts(documents: list[PromptDocument]) -> list[ClaimDraft] | None:
            """``generate`` through the stage cache; ``None`` means the stage failed."""
            generate_start = clock()
            generated = cache.run(
                "generate", lambda: generate_drafts(documents), payload_codec=GenerateCodec()
            )
            if generated is None:
                return None
            if cache.hit("generate"):
                marks["generate"] = _ms(clock() - generate_start)
            insufficient.update(generated.insufficient)
            generated_choice.append(generated.choice)
            generated_follow_ups.append(generated.follow_ups)
            return generated.drafts

        first_ttft: float | None = None

        def emit_claims(
            resolved: list[tuple[str, ClaimDraft, list[Citation], Verdict]],
            context: dict[UUID, HydratedChunk],
        ) -> Iterator[Any]:
            nonlocal composed, dropped_exceptions
            composed = cache.run("compose", lambda: compose(
                parts, [ComposedClaim(*row) for row in resolved], context,
                question_date=ask.question_date,
                mode="off" if config.grounding == "shadow" else config.grounding,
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
            drafts = cached_drafts([])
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
        part_ids = [part.part_id for part in parts]
        sparse_memo: list[list[Any]] = []

        def sparse_vectors() -> list[Any]:
            """Query term vectors, built on first use so a full cache hit never tokenizes."""
            if not sparse_memo:
                tokenize_start = clock()
                try:
                    sparse_memo.append(
                        sparse_query(texts, config.tokenizer, ports.terms, collection)
                        if config.sparse == "bm25" else [None] * len(parts)
                    )
                finally:
                    if config.sparse == "bm25":
                        marks["tokenize"] = _ms(clock() - tokenize_start)
            return sparse_memo[0]

        def embed_texts() -> list[list[float]]:
            prefixed = query_texts(config.models.embedding_query_prefix, texts)
            embedded = ports.embedder.embed(prefixed)
            # The Embedder port reports no usage, so embed tokens are a counter estimate.
            tokens["embed_prompt"] += sum(ports.counter.count(text) for text in prefixed)
            return embedded

        def internal_error() -> Iterator[Any]:
            compose_start = clock()
            yield from finish(
                compose_start,
                error_event(ErrorCode.internal, MESSAGES_VI[ApiErrorCode.internal], retryable=True),
                error_code=ErrorCode.internal,
                failed_stage="retrieve",
            )

        embed_start = clock()
        try:
            vectors = (
                cache.run("embed", embed_texts, payload_codec=EmbedCodec(len(parts)))
                if config.dense else [None] * len(parts)
            )
        except Exception:
            marks["embed"] = _ms(clock() - embed_start)
            yield from internal_error()
            return
        if config.dense:
            marks["embed"] = _ms(clock() - embed_start)

        retrieve_filter = build_filter(config, ask.question_date, ask.domain)
        qdrant_ms = marks["qdrant"]

        def fused_retrieve() -> dict[str, list[Hit]]:
            """The product path: one fused (or single-leg) query per Part, unchanged."""
            nonlocal qdrant_ms
            found_by_part: dict[str, list[Hit]] = {}
            # Materialized first: a vector-count mismatch must fail before any query is sent.
            for part, vector, sparse_vector in list(zip(parts, vectors, sparse_vectors(), strict=True)):
                if vector is None and sparse_vector is None:
                    continue
                query = SearchQuery(
                    collection=collection,
                    dense_vec=vector,
                    sparse_vec=sparse_vector,
                    fusion="rrf" if vector is not None and sparse_vector is not None else "none",
                    rrf_k=config.rrf_k,
                    filter=retrieve_filter,
                    limit_per_leg=config.retrieve_top_k,
                    limit=config.retrieve_top_k,
                )
                search_start = clock()
                try:
                    found = ports.search_index.search(query)
                finally:
                    qdrant_ms += _ms(clock() - search_start)
                ranked: list[Hit] = []
                for rank0, hit in enumerate(found):
                    # A missing leg still contributes one RRF rank score when the
                    # configured retrieval is hybrid; raw cosine is not comparable.
                    if config.fusion == "rrf" and query.fusion == "none":
                        hit = replace(hit, score=1 / (config.rrf_k + rank0))
                    ranked.append(hit)
                found_by_part[part.part_id] = ranked
            return found_by_part

        try:
            part_hits = cache.run("retrieve", fused_retrieve, payload_codec=PartHitsCodec(part_ids))
        except CollectionNotFound:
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
            marks["qdrant"] = qdrant_ms
            yield from internal_error()
            return
        marks["qdrant"] = qdrant_ms

        # Eval-only observation legs (dense and sparse top-LEG_DEPTH). They are cached and
        # shown in the debug event; they never feed rerank, and a failure is only logged.
        leg_hits: dict[str, dict[str, list[Hit]]] = {}

        def observe_leg(stage: str) -> None:
            def single_leg() -> dict[str, list[Hit]]:
                sparse = sparse_vectors() if stage == "retrieve_sparse" else None
                found_by_part: dict[str, list[Hit]] = {}
                for index, part in enumerate(parts):
                    dense_vec = vectors[index] if sparse is None else None
                    sparse_vec = sparse[index] if sparse is not None else None
                    if dense_vec is None and sparse_vec is None:
                        found_by_part[part.part_id] = []  # a Part with no known query term
                        continue
                    found_by_part[part.part_id] = ports.search_index.search_leg(SearchQuery(
                        collection=collection,
                        dense_vec=dense_vec,
                        sparse_vec=sparse_vec,
                        fusion="none",
                        filter=retrieve_filter,
                        limit_per_leg=LEG_DEPTH,
                        limit=LEG_DEPTH,
                    ))
                return found_by_part

            try:
                leg_hits[stage] = cache.run(
                    stage, single_leg, payload_codec=PartHitsCodec(part_ids)
                )
            except Exception as exc:
                logger.warning("observation leg failed stage=%s error=%s", stage, type(exc).__name__)

        if observe_legs:
            if config.dense:
                observe_leg("retrieve_dense")
            if config.sparse == "bm25":
                observe_leg("retrieve_sparse")

        union: dict[UUID, Hit] = {}
        for found in part_hits.values():
            for hit in found:
                existing = union.get(hit.chunk_id)
                if existing is None or hit.score > existing.score:
                    union[hit.chunk_id] = hit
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
        if ask.debug:
            for stage, leg in leg_hits.items():
                debug_chunks += _debug_chunks(
                    _hydrated_leg(leg, fetched, ports.chunks), stage.removeprefix("retrieve_")
                )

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
                "rerank", lambda: rerank_parts(parts, part_hits, fetched, config, ports.reranker),
                payload_codec=RerankCodec(fetched),
            )
            marks["rerank"] = _ms(clock() - rerank_start)
            tokens["rerank_prompt"] += outcome.usage.prompt_tokens
            hydrated_hits = outcome.ranked
            degraded = outcome.degraded
            rerank_top_score = outcome.top_score
            if degraded:
                cache.bypass_downstream()  # a fused-order fallback must not be stored as the real path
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
        drafts = cached_drafts(documents)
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
        if config.grounding == "shadow" and rows:
            # Shadow (eval only): rows and compose stay exactly as under "off"; the cached
            # checker pass only attaches verdicts to the log. Claims, gaps, status and meta
            # are unchanged; only final.usage reflects the checker (tokens, timings, parse failures).
            stages.append("ground")
            ground_start = clock()
            ground_claims = [ResolvedClaim(claim_id, draft) for claim_id, draft, _, _ in rows]
            ground_content = {
                "claims": [
                    [claim.claim_id, claim.draft.part_id, claim.draft.kind.value, claim.draft.text]
                    for claim in ground_claims
                ],
                "context": [str(chunk_id) for chunk_id in context],
            }
            try:
                raw_verdicts = cache.run(
                    "ground", lambda: check_verdicts(ground_claims, context, ports.checker),
                    payload_codec=GroundCodec([claim.claim_id for claim in ground_claims]),
                    content=ground_content,
                )
                shadow = select_verdicts(raw_verdicts, ground_claims, context, mode="observe")
            except Exception:
                logger.warning("shadow checker failed; verdicts not logged", exc_info=True)
                shadow = None
            marks["ground"] = _ms(clock() - ground_start)
            if shadow is not None:
                tokens["ground_prompt"] += shadow.usage.prompt_tokens
                tokens["ground_completion"] += shadow.usage.completion_tokens
                if shadow.parse_failure:
                    parse_failures["ground"] = 1
                else:
                    shadow_verdicts = [
                        {"claim_id": row.claim.claim_id, "verdict": row.verdict.value,
                         "support_ids": [str(key) for key in row.support_chunk_ids]}
                        for row in shadow.results
                    ]
        if config.grounding in ("observe", "enforce") and rows:
            stages.append("ground")
            yield status(Step.check)
            ground_start = clock()
            claims_checked = len(rows)
            ground_claims = [ResolvedClaim(claim_id, draft) for claim_id, draft, _, _ in rows]
            ground_content = {
                "claims": [
                    [claim.claim_id, claim.draft.part_id, claim.draft.kind.value, claim.draft.text]
                    for claim in ground_claims
                ],
                "context": [str(chunk_id) for chunk_id in context],
            }
            try:
                raw_verdicts = cache.run(
                    "ground", lambda: check_verdicts(ground_claims, context, ports.checker),
                    payload_codec=GroundCodec([claim.claim_id for claim in ground_claims]),
                    content=ground_content,
                )
                checked = select_verdicts(raw_verdicts, ground_claims, context, mode=config.grounding)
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
