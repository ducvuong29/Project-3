"""Story 3.3a: V0/B0 pipeline core, the matrix and the review-triage patches."""

from __future__ import annotations

from adapters.llm.fake import FakeChecker

from adapters.rerank.fake import FakeReranker

import json
from dataclasses import replace
from datetime import date, datetime, timezone
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from adapters.embed.fake import FakeEmbedder
from rag.chunks import HydratedChunk, InMemoryChunkStore
from rag.config import load_rungs
from rag.contracts import (
    AnswerStatus,
    ApiErrorCode,
    CitationSource,
    ClaimKind,
    ErrorCode,
    GapKind,
    QuestionDateSource,
    Rung,
    Step,
    StopAfter,
    Turn,
    Verdict,
    validate_stream,
)
from rag.messages_vi import COMPOSE_VI, MESSAGES_VI, PIPELINE_VI
from rag.stages.compose import topic_for
from rag.model_ports import GenerateResult
from rag.query_terms import InMemoryTermLookup
from rag.pipeline import PipelineEnv, PipelinePorts, run_pipeline
from rag.prompts import PromptDocument, document_block
from rag.ports import Hit, PointPayload
from rag.text import nfc

REGISTRY = load_rungs()
VI_QUESTION = "Người lao động được nghỉ phép bao nhiêu ngày?"
VI_QUESTION_2 = "Người sử dụng lao động phải trả lương thế nào?"
NON_VIETNAMESE = "What is the inheritance law?"
ENV = PipelineEnv(
    config_hash="config-hash",
    git_commit="abc1234",
    today=date(2026, 11, 2),
    corpus_as_of=datetime(2026, 11, 1, tzinfo=timezone.utc),
    request_id=UUID("00000000-0000-4000-8000-000000000001"),
)


def split_json(*pairs: tuple[str, str]) -> str:
    return json.dumps(
        {"parts": [{"part_id": part_id, "text": text} for part_id, text in pairs]},
        ensure_ascii=False,
    )


def claims_json(*claims: tuple[str, str, str, list[UUID]]) -> str:
    return json.dumps(
        {
            "claims": [
                {
                    "part_id": part_id,
                    "kind": kind,
                    "text": text,
                    "cited_chunk_ids": [str(chunk_id) for chunk_id in cited],
                }
                for part_id, kind, text, cited in claims
            ]
        },
        ensure_ascii=False,
    )


SPLIT_ONE = split_json(("p1", VI_QUESTION))
SPLIT_TWO = split_json(("p1", VI_QUESTION), ("p2", VI_QUESTION_2))
EMPTY_CLAIMS = claims_json()


class ScriptedGenerator:
    """A Generator fake with queued raw answers (or exceptions) and call recording."""

    def __init__(self, results: list[object] | None = None) -> None:
        self._results = list(results or [])
        self.calls = 0
        self.requests = []

    def generate_stream(self, request):
        self.calls += 1
        self.requests.append(request)
        if not self._results:
            return GenerateResult(text="", ttft_ms=0.0)
        item = self._results.pop(0)
        if isinstance(item, Exception):
            raise item
        if isinstance(item, GenerateResult):
            return item
        return GenerateResult(text=str(item), ttft_ms=0.0)


class RecordingIndex:
    def __init__(
        self,
        responses: list[object] | None = None,
        *,
        fail: bool = False,
        leg_responses: list[object] | None = None,
    ) -> None:
        self._responses = list(responses or [])
        self._leg_responses = list(leg_responses or [])
        self.fail = fail
        self.queries = []
        self.leg_queries = []

    def search_leg(self, query):
        self.leg_queries.append(query)
        if not self._leg_responses:
            return []
        item = self._leg_responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return list(item)

    def collection_exists(self, name):
        return True

    def search(self, query):
        self.queries.append(query)
        if self.fail:
            raise RuntimeError("index down")
        if not self._responses:
            return []
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return list(item)


class FailingStore:
    def __init__(self) -> None:
        self.calls = 0

    def fetch(self, chunk_ids):
        self.calls += 1
        raise RuntimeError("store down")


class ConstantCounter:
    def __init__(self, value: int) -> None:
        self.value = value

    def count(self, text: str) -> int:
        return self.value


class MarkerCounter:
    """Counts a block by a marker in the chunk text; a fixture word/syllable counter."""

    def __init__(self, values: dict[str, int]) -> None:
        self.values = values

    def count(self, text: str) -> int:
        for marker, value in self.values.items():
            if marker in text:
                return value
        return 1


class RecordingCounter:
    """A marker counter that records every string the pipeline asks it to count."""

    def __init__(self, values: dict[str, int] | None = None, value: int = 1) -> None:
        self.values = values or {}
        self.value = value
        self.inputs: list[str] = []

    def count(self, text: str) -> int:
        self.inputs.append(text)
        for marker, value in self.values.items():
            if marker in text:
                return value
        return self.value


def make_chunk(
    *,
    text: str = "Điều 1. Nội dung quy định.",
    article_ids: tuple[str, ...] = ("1",),
    article_title: str = "Phạm vi điều chỉnh",
    law_id: str = "01/2020/QH14",
    title_vi: str = "Luật thử nghiệm",
    source_file: str = "luat-thu-nghiem.pdf",
    effective_date: date = date(2020, 1, 1),
) -> HydratedChunk:
    return HydratedChunk(
        chunk_id=uuid4(),
        doc_id=uuid4(),
        text=text,
        article_ids=article_ids,
        article_title=article_title,
        start_page=1,
        end_page=2,
        law_id=law_id,
        title_vi=title_vi,
        source_file=source_file,
        effective_date=effective_date,
        expiry_date=None,
    )


def make_hit(chunk: HydratedChunk, score: float = 0.9) -> Hit:
    return Hit(
        chunk_id=chunk.chunk_id,
        score=score,
        payload=PointPayload(
            doc_id=chunk.doc_id,
            law_id=chunk.law_id,
            article_ids=chunk.article_ids,
            domain="dan_su",
            lifecycle="ready",
            effective_date=chunk.effective_date,
            expiry_date=None,
        ),
    )


def make_config(name: str = "V0", **updates):
    config = REGISTRY[name]
    if updates:
        config = config.model_copy(update=updates)
    return config


def make_ask(
    config,
    *,
    question: str = VI_QUESTION,
    debug: bool = False,
    stop_after: StopAfter | None = None,
    corpus_version: str = "live",
    history=(),
    stage_cache: bool = False,
    question_id: str | None = None,
    eval_privileged: bool = False,
    question_date: date | None = None,
    eval_mode=None,
):
    return SimpleNamespace(
        question=question,
        history=history,
        conversation_id=uuid4(),
        rung=Rung(config.layout == "none" and "B0" or "V0"),
        config=config,
        corpus_version=corpus_version,
        question_date=question_date or ENV.today,
        domain=None,
        question_date_source=QuestionDateSource.today,
        debug=debug,
        stop_after=stop_after,
        stage_cache=stage_cache,
        question_id=question_id,
        eval_privileged=eval_privileged,
        eval_mode=eval_mode,
    )


def run_case(
    *,
    config=None,
    generator: ScriptedGenerator | None = None,
    chunks: list[HydratedChunk] | None = None,
    index: RecordingIndex | None = None,
    store=None,
    counter=None,
    embedder=None,
    question: str = VI_QUESTION,
    debug: bool = False,
    stop_after: StopAfter | None = None,
    corpus_version: str = "live",
    index_version: str = "live",
    terms=None,
    reranker=None,
    checker=None,
    history=(),
    stage_cache: bool = False,
    question_id: str | None = None,
    eval_privileged: bool = False,
    stage_store=None,
    corpus_fingerprint: str | None = None,
    question_date: date | None = None,
    eval_mode=None,
    small_talk=None,
):
    config = config or make_config("V0")
    chunks = chunks or []
    generator = generator or ScriptedGenerator()
    index = index or RecordingIndex([[make_hit(chunk)] for chunk in chunks])
    store = store or InMemoryChunkStore(chunks)
    counter = counter or ConstantCounter(1)
    embedder = embedder or FakeEmbedder(4)
    ask = make_ask(
        config, question=question, debug=debug, stop_after=stop_after,
        corpus_version=corpus_version, history=history, stage_cache=stage_cache,
        question_id=question_id, eval_privileged=eval_privileged, question_date=question_date,
        eval_mode=eval_mode,
    )
    env = PipelineEnv(
        config_hash=ENV.config_hash,
        git_commit=ENV.git_commit,
        today=ENV.today,
        corpus_as_of=ENV.corpus_as_of,
        index_version=index_version,
        request_id=ENV.request_id,
        corpus_fingerprint=corpus_fingerprint,
    )
    ports = PipelinePorts(
        embedder=embedder,
        search_index=index,
        generator=generator,
        chunks=store,
        counter=counter,
        terms=terms if terms is not None else InMemoryTermLookup(),
        reranker=reranker or FakeReranker(),
        checker=checker or FakeChecker(),
        stage_store=stage_store,
        small_talk=small_talk,
    )
    clock = _clock()
    run = run_pipeline(ask, ports, env, clock=lambda: next(clock))
    events = list(run)
    validate_stream(events)
    return SimpleNamespace(
        events=events,
        ask=ask,
        result=run.result,
        generator=generator,
        index=index,
        store=store,
        embedder=embedder,
        ports=ports,
        types=[event.type for event in events],
    )


def _clock():
    value = 0.0
    while True:
        value += 0.001
        yield value


def claims_of(events):
    return [event for event in events if event.type == "claim"]


def gaps_of(events):
    return [event for event in events if event.type == "gap"]


def final_of(events):
    return next(event for event in events if event.type == "final")


def error_of(events):
    return next(event for event in events if event.type == "error")


def generate_calls(generator: ScriptedGenerator) -> int:
    """Calls after the split call (the split is an LLM call too)."""
    return generator.calls - 1


def test_v0_stage_order_collection_and_event_grammar() -> None:
    chunk = make_chunk()
    config = make_config("V0")
    generator = ScriptedGenerator(
        [
            SPLIT_TWO,
            claims_json(
                ("p1", "answer", "Câu trả lời một.", [chunk.chunk_id]),
                ("p2", "answer", "Câu trả lời hai.", [chunk.chunk_id]),
            ),
            EMPTY_CLAIMS,
        ]
    )
    case = run_case(
        config=config,
        generator=generator,
        chunks=[chunk],
        index=RecordingIndex([[make_hit(chunk)], [make_hit(chunk)]]),
    )

    assert case.result.stages == [
        "lang_check",
        "split_parts",
        "retrieve",
        "hydrate",
        "context",
        "generate",
        "compose",
        "emit",
    ]
    assert {query.collection for query in case.index.queries} == {"live__fixed__word"}
    assert len(case.index.queries) == 2
    assert case.embedder.calls == 1
    assert case.generator.calls == 3

    assert case.types == [
        "meta",
        "status",
        "parts",
        "status",
        "retrieved",
        "status",
        "claim",
        "claim",
        "final",
    ]
    statuses = [event.step for event in case.events if event.type == "status"]
    assert statuses == [Step.split, Step.retrieve, Step.generate]
    assert final_of(case.events).answer_status is AnswerStatus.fully
    assert final_of(case.events).message_vi is None
    assert [event.claim_id for event in claims_of(case.events)] == ["c1", "c2"]
    assert all(event.verdict is Verdict.unchecked for event in claims_of(case.events))
    assert all(event.kind is ClaimKind.answer for event in claims_of(case.events))
    citations = claims_of(case.events)[0].citations
    assert len(citations) == 1
    assert citations[0].source is CitationSource.generator
    assert citations[0].display == "Điều 1 · Luật TN 2020"
    assert not gaps_of(case.events)


def test_v0_exceptions_call_is_forced_to_exception_kind() -> None:
    chunk = make_chunk()
    generator = ScriptedGenerator(
        [
            SPLIT_ONE,
            claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
            claims_json(("p1", "answer", "Trường hợp ngoại lệ.", [chunk.chunk_id])),
        ]
    )
    case = run_case(generator=generator, chunks=[chunk])

    claims = claims_of(case.events)
    assert [claim.kind for claim in claims] == [ClaimKind.answer, ClaimKind.exception]
    assert final_of(case.events).answer_status is AnswerStatus.fully
    # generate_ttft is the first (claims) call's ttft; the exceptions call adds none.
    assert case.result.timings.generate_ttft == 0


def test_generate_retry_then_success_is_not_a_parse_failure() -> None:
    chunk = make_chunk()
    generator = ScriptedGenerator(
        [
            SPLIT_ONE,
            "not json",
            claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
            EMPTY_CLAIMS,
        ]
    )
    case = run_case(generator=generator, chunks=[chunk])

    assert case.result.parse_failures == {}
    assert case.generator.calls == 4
    assert final_of(case.events).answer_status is AnswerStatus.fully


def test_split_broken_twice_falls_back_to_one_part() -> None:
    chunk = make_chunk()
    generator = ScriptedGenerator(
        [
            "not json",
            "still not json",
            claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
            EMPTY_CLAIMS,
        ]
    )
    case = run_case(generator=generator, chunks=[chunk])

    parts_event = next(event for event in case.events if event.type == "parts")
    assert parts_event.split_fallback is True
    assert parts_event.parts[0].part_id == "p1"
    assert parts_event.parts[0].text == VI_QUESTION
    assert case.result.split_fallback is True
    assert case.result.parse_failures == {"split": 1}
    assert case.result.parts[0].text == VI_QUESTION


def test_duplicate_split_part_ids_are_a_parse_failure_and_fall_back() -> None:
    duplicate = split_json(("p1", VI_QUESTION), ("p1", VI_QUESTION_2))
    chunk = make_chunk()
    generator = ScriptedGenerator(
        [
            duplicate,
            duplicate,
            claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
            EMPTY_CLAIMS,
        ]
    )
    case = run_case(generator=generator, chunks=[chunk])

    parts_event = next(event for event in case.events if event.type == "parts")
    assert parts_event.split_fallback is True
    assert [part.part_id for part in parts_event.parts] == ["p1"]
    assert case.result.parse_failures == {"split": 1}


def test_unknown_part_id_is_dropped_and_counted() -> None:
    chunk = make_chunk()
    generator = ScriptedGenerator(
        [
            SPLIT_ONE,
            claims_json(
                ("p1", "answer", "Câu trả lời.", [chunk.chunk_id]),
                ("p9", "answer", "Bịa.", [chunk.chunk_id]),
            ),
            EMPTY_CLAIMS,
        ]
    )
    case = run_case(generator=generator, chunks=[chunk])

    assert case.result.dropped_claims == 1
    assert [claim.part_id for claim in claims_of(case.events)] == ["p1"]


def test_duplicate_claims_are_dropped_silently() -> None:
    chunk = make_chunk()
    generator = ScriptedGenerator(
        [
            SPLIT_ONE,
            claims_json(
                ("p1", "answer", "Câu trả lời.", [chunk.chunk_id]),
                ("p1", "answer", "Câu trả lời.", [chunk.chunk_id]),
            ),
            EMPTY_CLAIMS,
        ]
    )
    case = run_case(generator=generator, chunks=[chunk])

    assert len(claims_of(case.events)) == 1
    assert case.result.dropped_claims == 0


@pytest.mark.parametrize(
    "second_claim",
    [
        ("p2", "answer", "Không có căn cứ.", []),
        ("p2", "exception", "Trường hợp ngoại lệ.", "cite"),
    ],
)
def test_coverage_requires_an_answer_claim_with_a_context_citation(second_claim) -> None:
    chunk = make_chunk()
    part_id, kind, text, cited = second_claim
    citations = [chunk.chunk_id] if cited == "cite" else cited
    generator = ScriptedGenerator(
        [
            SPLIT_TWO,
            claims_json(
                ("p1", "answer", "Câu trả lời một.", [chunk.chunk_id]),
                (part_id, kind, text, citations),
            ),
            EMPTY_CLAIMS,
        ]
    )
    case = run_case(generator=generator, chunks=[chunk])

    final = final_of(case.events)
    assert final.answer_status is AnswerStatus.partial
    gaps = gaps_of(case.events)
    assert [(gap.part_id, gap.kind) for gap in gaps] == [("p2", GapKind.part_not_found)]
    assert gaps[0].text == COMPOSE_VI["gap_about_topic"].format(topic=VI_QUESTION_2[:-1].lower())


def test_zero_covered_parts_is_refused_with_a_gap_per_part() -> None:
    chunk = make_chunk()
    generator = ScriptedGenerator(
        [
            SPLIT_TWO,
            claims_json(
                ("p1", "answer", "Không có căn cứ.", []),
                ("p2", "answer", "Cũng không.", []),
            ),
            EMPTY_CLAIMS,
        ]
    )
    case = run_case(generator=generator, chunks=[chunk])

    assert final_of(case.events).answer_status is AnswerStatus.refused
    assert [gap.part_id for gap in gaps_of(case.events)] == ["p1", "p2"]


def test_citations_to_budget_dropped_chunks_are_not_context_citations() -> None:
    big = make_chunk(text="BIG")
    small = make_chunk(text="SMALL")
    hit_big, hit_small = make_hit(big, 0.95), make_hit(small, 0.5)
    generator = ScriptedGenerator(
        [
            SPLIT_ONE,
            claims_json(("p1", "answer", "Chỉ trích dẫn ngoài ngữ cảnh.", [big.chunk_id])),
            EMPTY_CLAIMS,
        ]
    )
    case = run_case(
        generator=generator,
        chunks=[big, small],
        index=RecordingIndex([[hit_big, hit_small]]),
        counter=MarkerCounter({"BIG": 10, "SMALL": 2}),
        config=make_config("V0", context_token_budget=5),
    )

    assert case.result.context_chunk_ids == [small.chunk_id]
    assert case.result.context_overflow is True
    claims = claims_of(case.events)
    assert claims == []
    assert final_of(case.events).answer_status is AnswerStatus.refused
    assert [gap.part_id for gap in gaps_of(case.events)] == ["p1"]


def test_budget_skips_an_oversized_first_chunk_and_keeps_the_next() -> None:
    big = make_chunk(text="BIG")
    small = make_chunk(text="SMALL")
    generator = ScriptedGenerator(
        [
            SPLIT_ONE,
            claims_json(("p1", "answer", "Câu trả lời.", [small.chunk_id])),
            EMPTY_CLAIMS,
        ]
    )
    counter = RecordingCounter({"BIG": 10, "SMALL": 2})
    case = run_case(
        generator=generator,
        chunks=[big, small],
        index=RecordingIndex([[make_hit(big, 0.9), make_hit(small, 0.5)]]),
        counter=counter,
        config=make_config("V0", context_token_budget=5),
    )

    retrieved = next(event for event in case.events if event.type == "retrieved")
    assert [article.chunk_id for article in retrieved.articles] == [small.chunk_id]
    assert case.result.context_chunk_ids == [small.chunk_id]
    assert case.result.context_overflow is True
    final = final_of(case.events)
    assert final.answer_status is AnswerStatus.fully
    # Both chunks were hydrated before the budget dropped the first one.
    assert final.status_counts.segments_retrieved == 2
    assert final.status_counts.docs_retrieved == 2
    # The first count is the query text sent to the embedder (the embed token estimate).
    assert counter.inputs[1:] == [
        document_block(PromptDocument(id=str(big.chunk_id), text="BIG")),
        document_block(PromptDocument(id=str(small.chunk_id), text="SMALL")),
    ]


def test_word_and_syllable_fixture_counters_build_different_contexts() -> None:
    first = make_chunk(text="FIRST")
    second = make_chunk(text="SECOND")
    hits = [make_hit(first, 0.9), make_hit(second, 0.8)]

    def build(counter):
        generator = ScriptedGenerator(
            [
                SPLIT_ONE,
                claims_json(("p1", "answer", "Câu trả lời.", [first.chunk_id])),
                EMPTY_CLAIMS,
            ]
        )
        return run_case(
            generator=generator,
            chunks=[first, second],
            index=RecordingIndex([hits]),
            counter=counter,
            config=make_config("V0", context_token_budget=7),
        )

    word = build(MarkerCounter({"FIRST": 3, "SECOND": 4}))
    syllable = build(MarkerCounter({"FIRST": 6, "SECOND": 2}))

    assert word.result.context_chunk_ids == [first.chunk_id, second.chunk_id]
    assert syllable.result.context_chunk_ids == [first.chunk_id]
    assert word.result.context_overflow is False
    assert syllable.result.context_overflow is True


def test_union_keeps_one_entry_with_the_max_score() -> None:
    first = make_chunk(text="FIRST")
    second = make_chunk(text="SECOND")
    generator = ScriptedGenerator(
        [
            SPLIT_TWO,
            claims_json(
                ("p1", "answer", "Một.", [first.chunk_id]),
                ("p2", "answer", "Hai.", [second.chunk_id]),
            ),
            EMPTY_CLAIMS,
        ]
    )
    case = run_case(
        generator=generator,
        chunks=[first, second],
        index=RecordingIndex(
            [
                [make_hit(first, 0.5), make_hit(second, 0.7)],
                [make_hit(first, 0.9), make_hit(second, 0.7)],
            ]
        ),
        counter=ConstantCounter(1),
    )

    scores = {hit.chunk_id: hit.score for hit in case.result.hits}
    assert scores[first.chunk_id] == 0.9
    assert scores[second.chunk_id] == 0.7
    assert len(case.result.hits) == 2


def test_union_breaks_equal_scores_by_chunk_id() -> None:
    first = make_chunk(text="FIRST")
    second = make_chunk(text="SECOND")
    generator = ScriptedGenerator(
        [
            SPLIT_TWO,
            claims_json(
                ("p1", "answer", "Một.", [first.chunk_id]),
                ("p2", "answer", "Hai.", [second.chunk_id]),
            ),
            EMPTY_CLAIMS,
        ]
    )
    case = run_case(
        generator=generator,
        chunks=[first, second],
        index=RecordingIndex(
            [
                [make_hit(second, 0.5), make_hit(first, 0.5)],
                [make_hit(first, 0.5), make_hit(second, 0.5)],
            ]
        ),
        counter=ConstantCounter(1),
    )

    assert [hit.chunk_id for hit in case.result.hits] == sorted(
        [first.chunk_id, second.chunk_id], key=str
    )


def test_sync_fault_drops_the_hit_and_lists_its_id() -> None:
    present = make_chunk(text="PRESENT")
    missing = make_chunk(text="MISSING")
    generator = ScriptedGenerator(
        [
            SPLIT_ONE,
            claims_json(("p1", "answer", "Câu trả lời.", [present.chunk_id])),
            EMPTY_CLAIMS,
        ]
    )
    case = run_case(
        generator=generator,
        chunks=[present],
        index=RecordingIndex([[make_hit(present, 0.9), make_hit(missing, 0.8)]]),
    )

    assert case.result.sync_faults == [missing.chunk_id]
    retrieved = next(event for event in case.events if event.type == "retrieved")
    assert [article.chunk_id for article in retrieved.articles] == [present.chunk_id]


def test_debug_chunk_fields_and_one_debug_before_the_terminal() -> None:
    chunk = make_chunk()
    case = run_case(
        generator=ScriptedGenerator(
            [
                SPLIT_ONE,
                claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
                EMPTY_CLAIMS,
            ]
        ),
        chunks=[chunk],
        debug=True,
    )

    debug = [event for event in case.events if event.type == "debug"]
    assert len(debug) == 1
    assert case.events[-2].type == "debug"
    assert case.events[-1].type == "final"
    item = debug[0].chunks[0]
    assert item.file == chunk.source_file
    assert item.law_id == chunk.law_id
    assert item.article_ids == list(chunk.article_ids)
    assert (item.start_page, item.end_page) == (chunk.start_page, chunk.end_page)
    assert item.rank == 1
    assert item.score == 0.9
    assert item.stage == "retrieve"


def test_retrieved_article_uses_the_first_article_id_and_title_fallback() -> None:
    titled = make_chunk(article_ids=("15a", "16"), article_title="Thừa kế")
    untitled = make_chunk(article_ids=("2",), article_title="", title_vi="Luật Dân sự")
    case = run_case(
        generator=ScriptedGenerator(
            [
                SPLIT_ONE,
                claims_json(("p1", "answer", "Câu trả lời.", [titled.chunk_id])),
                EMPTY_CLAIMS,
            ]
        ),
        chunks=[titled, untitled],
        index=RecordingIndex([[make_hit(titled, 0.9), make_hit(untitled, 0.8)]]),
    )

    retrieved = next(event for event in case.events if event.type == "retrieved")
    assert retrieved.articles[0].article_id == "15a"
    assert retrieved.articles[0].title == "Thừa kế"
    assert retrieved.articles[0].doc_number == titled.law_id
    assert retrieved.articles[1].title == "Luật Dân sự"


def test_non_uuid_and_unknown_citation_ids_are_dropped() -> None:
    chunk = make_chunk()
    raw = json.dumps(
        {
            "claims": [
                {
                    "part_id": "p1",
                    "kind": "answer",
                    "text": "Câu trả lời.",
                    "cited_chunk_ids": ["not-a-uuid", str(uuid4()), str(chunk.chunk_id)],
                }
            ]
        },
        ensure_ascii=False,
    )
    case = run_case(
        generator=ScriptedGenerator([SPLIT_ONE, raw, EMPTY_CLAIMS]),
        chunks=[chunk],
    )

    citations = claims_of(case.events)[0].citations
    assert [citation.chunk_id for citation in citations] == [chunk.chunk_id]
    assert final_of(case.events).answer_status is AnswerStatus.fully


def test_empty_article_ids_do_not_break_retrieved_or_citations() -> None:
    chunk = make_chunk(article_ids=())
    case = run_case(
        generator=ScriptedGenerator(
            [
                SPLIT_ONE,
                claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
                EMPTY_CLAIMS,
            ]
        ),
        chunks=[chunk],
        debug=True,
    )

    retrieved = next(event for event in case.events if event.type == "retrieved")
    assert retrieved.articles[0].article_id == ""
    assert claims_of(case.events) == []
    debug = next(event for event in case.events if event.type == "debug")
    assert debug.chunks[0].article_ids == []


@pytest.mark.parametrize(
    "stop_after, expected",
    [
        (StopAfter.retrieve, StopAfter.retrieve),
        # V0 has no rerank stage, so it stops right after hydration.
        (StopAfter.rerank, StopAfter.retrieve),
        (StopAfter.context, StopAfter.context),
    ],
)
def test_stop_after_on_a_retrieved_rung_ends_before_generate(stop_after, expected) -> None:
    chunk = make_chunk()
    generator = ScriptedGenerator([SPLIT_ONE])
    case = run_case(
        generator=generator,
        chunks=[chunk],
        debug=True,
        stop_after=stop_after,
    )

    assert case.types == ["meta", "status", "parts", "status", "retrieved", "debug", "final"]
    debug = next(event for event in case.events if event.type == "debug")
    # V0 has no rerank: the debug stages are retrieve, then context only when it ran.
    assert [c.stage for c in debug.chunks] == (
        ["retrieve", "context"] if expected is StopAfter.context else ["retrieve"])
    assert [c.rank for c in debug.chunks] == [1] * len(debug.chunks)
    final = final_of(case.events)
    assert final.stopped_after is expected
    assert final.answer_status is None
    assert final.trust_summary.label == "Chưa có kết quả"
    assert claims_of(case.events) == []
    assert gaps_of(case.events) == []
    assert "generate" not in case.result.stages
    assert generate_calls(generator) == 0
    assert case.result.timings.generate == 0
    assert case.result.timings.generate_ttft == 0


@pytest.mark.parametrize(
    "stop_after", [StopAfter.retrieve, StopAfter.rerank, StopAfter.context]
)
def test_stop_after_on_b0_ends_right_after_split(stop_after) -> None:
    generator = ScriptedGenerator([SPLIT_ONE])
    case = run_case(
        config=make_config("B0"),
        generator=generator,
        chunks=[make_chunk()],
        debug=True,
        stop_after=stop_after,
    )

    assert case.types == ["meta", "status", "parts", "debug", "final"]
    final = final_of(case.events)
    assert final.stopped_after is None
    assert final.answer_status is None
    assert claims_of(case.events) == []
    assert gaps_of(case.events) == []
    assert case.result.stages == ["lang_check", "split_parts", "compose", "emit"]
    assert generate_calls(generator) == 0


def test_non_vietnamese_turn_ends_after_meta_with_a_fixed_message() -> None:
    generator = ScriptedGenerator()
    case = run_case(generator=generator, question=NON_VIETNAMESE, debug=True)

    assert case.types == ["meta", "debug", "final"]
    final = final_of(case.events)
    assert final.answer_status is None
    assert final.message_vi == PIPELINE_VI["non_vietnamese"]
    assert final.trust_summary.label == "Chưa có kết quả"
    assert case.result.timings.time_to_first_status_ms == 0
    assert case.result.stages == ["lang_check", "compose", "emit"]
    assert generator.calls == 0


def test_a_named_corpus_version_reaches_meta_and_selects_its_collection() -> None:
    chunk = make_chunk()
    case = run_case(
        generator=ScriptedGenerator(
            [
                SPLIT_ONE,
                claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
                EMPTY_CLAIMS,
            ]
        ),
        chunks=[chunk],
        corpus_version="v1.0",
        index_version="v1.0",
    )

    meta = case.events[0]
    assert meta.corpus_version == "v1.0"
    assert {query.collection for query in case.index.queries} == {"v1.0__fixed__word"}
    assert case.result.error_code is None


@pytest.mark.parametrize(
    "fault, failed_stage",
    [("embedder", "retrieve"), ("index", "retrieve"), ("store", "hydrate")],
)
def test_port_outage_ends_with_a_valid_internal_error(fault, failed_stage) -> None:
    chunk = make_chunk()
    generator = ScriptedGenerator([SPLIT_ONE])
    kwargs = {
        "embedder": FakeEmbedder(4, fail=fault == "embedder"),
        "index": RecordingIndex([[make_hit(chunk)]], fail=fault == "index"),
        "store": FailingStore() if fault == "store" else InMemoryChunkStore([chunk]),
    }
    case = run_case(
        generator=generator,
        chunks=[chunk],
        debug=True,
        **kwargs,
    )

    assert case.types[-2:] == ["debug", "error"]
    error = error_of(case.events)
    assert error.code is ErrorCode.internal
    assert error.message_vi == MESSAGES_VI[ApiErrorCode.internal]
    assert error.retryable is True
    assert case.result.error_code is ErrorCode.internal
    assert case.result.failed_stage == failed_stage
    assert generate_calls(generator) == 0
    assert not claims_of(case.events)


def test_generator_outage_during_split_is_generation_failed() -> None:
    case = run_case(generator=ScriptedGenerator([RuntimeError("provider down")]))

    assert case.types[-1] == "error"
    error = error_of(case.events)
    assert error.code is ErrorCode.generation_failed
    assert error.message_vi == PIPELINE_VI["generation_failed"]
    assert error.retryable is True
    assert case.result.failed_stage == "split"
    assert case.result.parts == []


def test_generator_outage_during_generate_is_generation_failed_without_claims() -> None:
    chunk = make_chunk()
    generator = ScriptedGenerator(
        [SPLIT_ONE, claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])), RuntimeError("down")]
    )
    case = run_case(generator=generator, chunks=[chunk])

    assert error_of(case.events).code is ErrorCode.generation_failed
    assert case.result.failed_stage == "generate"
    assert not claims_of(case.events)
    assert case.result.parse_failures == {}


def test_generate_broken_twice_is_generation_failed_with_no_claim() -> None:
    chunk = make_chunk()
    generator = ScriptedGenerator([SPLIT_ONE, "bad", "still bad"])
    case = run_case(generator=generator, chunks=[chunk], debug=True)

    assert case.types[-2:] == ["debug", "error"]
    error = error_of(case.events)
    assert error.code is ErrorCode.generation_failed
    assert error.retryable is True
    assert case.result.error_code is ErrorCode.generation_failed
    assert case.result.failed_stage == "generate"
    assert case.result.parse_failures == {"generate": 1}
    assert not claims_of(case.events)
    assert case.generator.calls == 3


def test_zero_hits_refuses_without_calling_generate() -> None:
    generator = ScriptedGenerator([SPLIT_TWO])
    case = run_case(
        generator=generator,
        chunks=[],
        index=RecordingIndex([[], []]),
    )

    assert final_of(case.events).answer_status is AnswerStatus.refused
    retrieved = next(event for event in case.events if event.type == "retrieved")
    assert retrieved.articles == []
    assert [gap.part_id for gap in gaps_of(case.events)] == ["p1", "p2"]
    assert [gap.text for gap in gaps_of(case.events)] == [
        COMPOSE_VI["gap_about_topic"].format(topic=topic_for(part, {})) for part in case.result.parts]
    assert generate_calls(generator) == 0
    assert "generate" not in case.result.stages


def test_zero_budget_refuses_but_still_runs_split_and_retrieve() -> None:
    chunk = make_chunk()
    generator = ScriptedGenerator([SPLIT_ONE])
    case = run_case(
        generator=generator,
        chunks=[chunk],
        config=make_config("V0", context_token_budget=0),
        counter=ConstantCounter(1),
    )

    assert final_of(case.events).answer_status is AnswerStatus.refused
    assert case.result.context_overflow is True
    assert case.result.context_chunk_ids == []
    assert generate_calls(generator) == 0


def test_b0_is_closed_book_with_no_document_block_and_no_retrieval() -> None:
    generator = ScriptedGenerator(
        [
            SPLIT_ONE,
            claims_json(("p1", "answer", "Câu trả lời từ mô hình.", [])),
        ]
    )
    case = run_case(config=make_config("B0"), generator=generator, chunks=[make_chunk()])

    assert case.result.stages == ["lang_check", "split_parts", "generate", "compose", "emit"]
    assert "retrieved" not in case.types
    assert not [event for event in case.events if event.type == "status" and event.step is Step.retrieve]
    assert case.generator.calls == 2
    prompt = case.generator.requests[1].messages[0].content
    assert "<document" not in prompt
    assert "your own legal knowledge" in prompt
    assert "<part id=\"p1\">" in prompt
    claims = claims_of(case.events)
    assert len(claims) == 1
    assert claims[0].citations == []
    # Closed book: a citation-less claim still covers its Part (layout=none).
    final = final_of(case.events)
    assert final.answer_status is AnswerStatus.fully
    assert gaps_of(case.events) == []
    assert final.trust_summary.emoji == "✅"
    assert final.trust_summary.label == "Đã trả lời"
    assert "chưa được đối chiếu" in final.trust_summary.text


def test_b0_is_partial_when_a_part_has_no_claim() -> None:
    generator = ScriptedGenerator(
        [
            SPLIT_TWO,
            claims_json(("p1", "answer", "Câu trả lời từ mô hình.", [])),
        ]
    )
    case = run_case(config=make_config("B0"), generator=generator, chunks=[make_chunk()])

    final = final_of(case.events)
    assert final.answer_status is AnswerStatus.partial
    assert [(gap.part_id, gap.kind) for gap in gaps_of(case.events)] == [
        ("p2", GapKind.part_not_found)
    ]
    assert final.trust_summary.emoji == "⚠️"
    assert "chưa được đối chiếu" in final.trust_summary.text


@pytest.mark.parametrize(
    "claims",
    [
        EMPTY_CLAIMS,
        claims_json(("p1", "exception", "Trường hợp ngoại lệ.", [])),
    ],
    ids=["empty-claims", "exception-only"],
)
def test_b0_is_refused_without_an_answer_claim(claims) -> None:
    case = run_case(
        config=make_config("B0"),
        generator=ScriptedGenerator([SPLIT_ONE, claims]),
        chunks=[make_chunk()],
    )

    final = final_of(case.events)
    assert final.answer_status is AnswerStatus.refused
    assert [(gap.part_id, gap.kind) for gap in gaps_of(case.events)] == [
        ("p1", GapKind.part_not_found)
    ]
    assert final.trust_summary.emoji == "❌"
    assert final.trust_summary.label == "Chưa trả lời"
    assert final.trust_summary.text == "Mô hình chưa tạo câu trả lời cho câu hỏi."


def test_v0_uses_the_claims_prompt_with_document_and_part_blocks() -> None:
    chunk = make_chunk()
    generator = ScriptedGenerator(
        [
            SPLIT_ONE,
            claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
            EMPTY_CLAIMS,
        ]
    )
    case = run_case(generator=generator, chunks=[chunk])

    claims_prompt = case.generator.requests[1].messages[0].content
    exceptions_prompt = case.generator.requests[2].messages[0].content
    assert '<document id="' in claims_prompt
    assert '<part id="p1">' in claims_prompt
    assert "at least one document" in claims_prompt
    assert "Return claims with kind \"exception\" only" in exceptions_prompt
    assert '<document id="' in exceptions_prompt


def test_final_trust_summary_mapping_is_pinned() -> None:
    chunk = make_chunk()
    generator = ScriptedGenerator(
        [
            SPLIT_ONE,
            claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
            EMPTY_CLAIMS,
        ]
    )
    fully = run_case(generator=generator, chunks=[chunk])
    assert final_of(fully.events).trust_summary.emoji == "✅"
    assert final_of(fully.events).trust_summary.label == "Đủ căn cứ"
    assert final_of(fully.events).trust_summary.text == "Mỗi ý dưới đây kèm điều luật được trích để bạn tự đối chiếu."

    partial = run_case(
        generator=ScriptedGenerator(
            [
                SPLIT_TWO,
                claims_json(("p1", "answer", "Câu trả lời một.", [chunk.chunk_id])),
                EMPTY_CLAIMS,
            ]
        ),
        chunks=[chunk],
    )
    summary = final_of(partial.events).trust_summary
    assert summary.emoji == "⚠️"
    assert summary.label == "Một phần"
    assert summary.text == (
        f"Có căn cứ về {VI_QUESTION[:-1].lower()}. Chưa tìm thấy quy định về {VI_QUESTION_2[:-1].lower()}."
    )

    refused = run_case(
        generator=ScriptedGenerator([SPLIT_ONE, claims_json(("p1", "answer", "Không.", [])), EMPTY_CLAIMS]),
        chunks=[chunk],
    )
    assert final_of(refused.events).trust_summary.emoji == "❌"
    assert final_of(refused.events).trust_summary.text == PIPELINE_VI["refusal"]

    closed = run_case(
        config=make_config("B0"),
        generator=ScriptedGenerator([SPLIT_ONE, EMPTY_CLAIMS]),
        chunks=[chunk],
    )
    summary = final_of(closed.events).trust_summary
    assert summary.emoji == "❌"
    assert summary.label == "Chưa trả lời"
    assert summary.text == "Mô hình chưa tạo câu trả lời cho câu hỏi."

    neutral = run_case(generator=ScriptedGenerator([SPLIT_ONE]), question=NON_VIETNAMESE)
    assert final_of(neutral.events).trust_summary.emoji == "ℹ️"
    assert final_of(neutral.events).trust_summary.label == "Chưa có kết quả"


def test_timings_are_all_integers_and_generate_ttft_is_the_stream_ttft() -> None:
    chunk = make_chunk()
    generator = ScriptedGenerator(
        [
            GenerateResult(text=SPLIT_ONE, ttft_ms=12.0),
            GenerateResult(
                text=claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
                ttft_ms=34.0,
            ),
            GenerateResult(text=EMPTY_CLAIMS, ttft_ms=56.0),
        ]
    )
    case = run_case(generator=generator, chunks=[chunk])

    timings = case.result.timings
    for name in type(timings).model_fields:
        assert isinstance(getattr(timings, name), int), name
    assert timings.generate_ttft == 34
    assert timings.tokenize == 0
    assert timings.xref == 0
    assert timings.rerank == 0
    assert timings.gate == 0
    assert timings.ground == 0
    assert timings.time_to_first_status_ms > 0
    assert case.result.tokens["generate_prompt"] == 0


@pytest.mark.parametrize(
    "path", ["normal", "non_vietnamese", "stop_retrieve", "stop_context", "b0"]
)
def test_every_path_has_integer_timings(path: str) -> None:
    chunk = make_chunk()
    if path == "non_vietnamese":
        case = run_case(generator=ScriptedGenerator(), question=NON_VIETNAMESE)
    elif path == "b0":
        case = run_case(
            config=make_config("B0"),
            generator=ScriptedGenerator(
                [SPLIT_ONE, claims_json(("p1", "answer", "Câu trả lời.", []))]
            ),
            chunks=[chunk],
        )
    else:
        stop_after = {
            "stop_retrieve": StopAfter.retrieve,
            "stop_context": StopAfter.context,
        }.get(path)
        case = run_case(
            generator=ScriptedGenerator(
                [
                    SPLIT_ONE,
                    claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
                    EMPTY_CLAIMS,
                ]
            ),
            chunks=[chunk],
            stop_after=stop_after,
        )

    status_emitted = any(event.type == "status" for event in case.events)
    timings = case.result.timings
    for name in type(timings).model_fields:
        value = getattr(timings, name)
        assert isinstance(value, int), name
        assert value >= 0, name
    assert (timings.time_to_first_status_ms == 0) is (not status_emitted)
    assert set(case.result.tokens) == {
        "split_prompt",
        "split_completion",
        "embed_prompt",
        "rerank_prompt",
        "generate_prompt",
        "generate_completion",
        "ground_prompt",
        "ground_completion",
    }


def test_index_version_selects_the_collection() -> None:
    for version in ("dev", "test"):
        chunk = make_chunk()
        case = run_case(
            generator=ScriptedGenerator(
                [
                    SPLIT_ONE,
                    claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
                    EMPTY_CLAIMS,
                ]
            ),
            chunks=[chunk],
            index_version=version,
        )
        assert {query.collection for query in case.index.queries} == {
            f"{version}__fixed__word"
        }
        assert all(query.fusion == "none" for query in case.index.queries)
        assert all(query.sparse_vec is None for query in case.index.queries)
        assert all(query.limit == query.limit_per_leg == 100 for query in case.index.queries)


def test_embed_count_mismatch_is_an_internal_error_not_a_partial_search() -> None:
    class ShortEmbedder:
        dimension = 4
        calls = 0

        def embed(self, texts):
            self.calls += 1
            return [[0.0, 0.0, 0.0, 0.0]]

    case = run_case(
        generator=ScriptedGenerator([SPLIT_TWO]),
        chunks=[make_chunk()],
        embedder=ShortEmbedder(),
    )

    assert error_of(case.events).code is ErrorCode.internal
    assert case.result.failed_stage == "retrieve"
    assert case.index.queries == []


def test_result_is_available_once_the_terminal_is_produced() -> None:
    chunk = make_chunk()
    ask = make_ask(make_config("V0"))
    ports = PipelinePorts(
        embedder=FakeEmbedder(4),
        search_index=RecordingIndex([[make_hit(chunk)]]),
        generator=ScriptedGenerator(
            [
                SPLIT_ONE,
                claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
                EMPTY_CLAIMS,
            ]
        ),
        chunks=InMemoryChunkStore([chunk]),
        counter=ConstantCounter(1),
        terms=InMemoryTermLookup(),
        reranker=FakeReranker(),
        checker=FakeChecker(),
    )
    clock = _clock()
    run = run_pipeline(ask, ports, ENV, clock=lambda: next(clock))
    events = [next(run)]  # meta
    with pytest.raises(RuntimeError, match="terminal event"):
        run.result
    while events[-1].type != "final":
        events.append(next(run))
    # finish() assigns the result before yielding the terminal, so the writer can
    # read it without exhausting the stream.
    assert run.result.parts[0].part_id == "p1"


def test_meta_echoes_the_ask_conversation_id() -> None:
    chunk = make_chunk()
    case = run_case(
        generator=ScriptedGenerator(
            [
                SPLIT_ONE,
                claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
                EMPTY_CLAIMS,
            ]
        ),
        chunks=[chunk],
    )
    assert case.events[0].type == "meta"
    assert case.events[0].conversation_id == case.ask.conversation_id


def test_claim_text_is_nfc_normalized_from_the_model() -> None:
    chunk = make_chunk()
    decomposed = "Câu trả lời."
    generator = ScriptedGenerator(
        [
            SPLIT_ONE,
            claims_json(("p1", "answer", decomposed, [chunk.chunk_id])),
            EMPTY_CLAIMS,
        ]
    )
    case = run_case(generator=generator, chunks=[chunk])

    assert claims_of(case.events)[0].text == nfc(decomposed)


def test_pipeline_env_rejects_a_naive_corpus_as_of() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        PipelineEnv(
            config_hash="h",
            git_commit="c",
            today=date(2026, 11, 2),
            corpus_as_of=datetime(2026, 11, 1),
        )

# Story 3.4 retrieval windows and collection layout selection use the real local index.
@pytest.mark.parametrize('name', ['V0', 'V3'])
def test_each_layout_searches_only_its_collection(name):
    from adapters.search_index.fake import FakeSearchIndex
    from rag.ports import CollectionSpec
    from unittest.mock import Mock
    idx = FakeSearchIndex()
    try:
        for layout in ('fixed', 'article_bc'):
            idx.ensure_collection(CollectionSpec(f'live__{layout}__word', 4))
        idx.search = Mock(wraps=idx.search)
        case = run_case(config=make_config(name), index=idx,
                        generator=ScriptedGenerator([SPLIT_ONE]))
        assert case.result.error_code is None
        assert {call.args[0].collection for call in idx.search.call_args_list} == {
            f'live__{REGISTRY[name].layout}__word'}
    finally:
        idx._client.close()


@pytest.mark.parametrize('excluded', ['window', 'domain'])
def test_pipeline_filters_highest_cosine_before_top_k(excluded):
    from adapters.search_index.fake import FakeSearchIndex
    from dataclasses import replace
    from rag.ports import CollectionSpec, IndexPoint
    from unittest.mock import Mock
    idx = FakeSearchIndex()
    good = make_chunk()
    bad = make_chunk(effective_date=date(2099, 1, 1) if excluded == 'window' else date(2020, 1, 1))
    good_payload = make_hit(good).payload
    bad_payload = replace(make_hit(bad).payload, domain='hinh_su' if excluded == 'domain' else 'dan_su')
    try:
        idx.ensure_collection(CollectionSpec('live__article_bc__word', 4))
        idx.upsert('live__article_bc__word', [
            IndexPoint(bad.chunk_id, (1.0, 0.0, 0.0, 0.0), None, bad_payload),
            IndexPoint(good.chunk_id, (0.8, 0.2, 0.0, 0.0), None, good_payload),
        ])
        idx.search = Mock(wraps=idx.search)
        config = make_config('V3', retrieve_top_k=1)
        ask = make_ask(config, debug=True, stop_after=StopAfter.retrieve)
        ask.domain = 'dan_su'
        embedder = Mock()
        embedder.embed.return_value = [[1.0, 0.0, 0.0, 0.0]]
        run = run_pipeline(ask, PipelinePorts(embedder, idx, ScriptedGenerator([SPLIT_ONE]),
            InMemoryChunkStore([good, bad]), ConstantCounter(1), InMemoryTermLookup(), reranker=FakeReranker(), checker=FakeChecker()), ENV)
        events = list(run)
        validate_stream(events)
        assert [hit.chunk_id for hit in run.result.hits] == [good.chunk_id]
        assert [chunk.chunk_id for event in events if event.type == 'debug'
                for chunk in event.chunks] == [good.chunk_id]
        assert idx.search.call_count == 1
        assert idx.search.call_args.args[0].sparse_vec is None
        assert idx.search.call_args.args[0].fusion == 'none'
    finally:
        idx._client.close()


@pytest.mark.parametrize('name', ['V0', 'V3'])
def test_missing_layout_is_terminal_before_any_claim(name):
    from adapters.search_index.fake import FakeSearchIndex
    idx = FakeSearchIndex()
    try:
        generator = ScriptedGenerator([SPLIT_ONE])
        case = run_case(config=make_config(name), generator=generator, index=idx)
        assert case.events[-1].type == 'error'
        assert case.events[-1].code is ErrorCode.layout_unavailable
        assert case.events[-1].retryable is False
        assert claims_of(case.events) == []
        assert case.result.error_code is ErrorCode.layout_unavailable
        assert case.result.failed_stage == 'retrieve'
        assert 'retrieve' in case.result.stages
        assert 'generate' not in case.result.stages
        assert generator.calls == 0
        assert generator.requests == []
        assert case.embedder.calls == 0
        assert case.result.timings.qdrant > 0
    finally:
        idx._client.close()


def test_local_bad_query_keeps_internal_terminal():
    case = run_case(index=RecordingIndex([ValueError('bad query')]),
                    generator=ScriptedGenerator([SPLIT_ONE]))
    assert error_of(case.events).code is ErrorCode.internal


def test_cited_status_contains_only_surviving_claim_citations():
    from dataclasses import replace
    from rag.effective import EffectiveStatus
    expired = replace(make_chunk(), expiry_date=date(2020, 12, 31))
    dropped = make_chunk()
    generator = ScriptedGenerator([SPLIT_ONE, claims_json(
        ('p1', 'answer', 'Được hưởng quyền.', [expired.chunk_id]),
        ('unknown_part', 'answer', 'Bị loại.', [dropped.chunk_id]),
    ), EMPTY_CLAIMS])
    case = run_case(chunks=[expired, dropped],
        index=RecordingIndex([[make_hit(expired), make_hit(dropped)]]), generator=generator)
    assert case.result.cited_effective_status == {}
    assert claims_of(case.events) == []
    assert case.result.dropped_claims == 1


def test_invalid_cited_dates_skip_status_without_aborting_stream():
    from dataclasses import replace
    invalid = replace(make_chunk(), expiry_date=date(2010, 1, 1))
    generator = ScriptedGenerator([SPLIT_ONE, claims_json(
        ('p1', 'answer', 'Được hưởng quyền.', [invalid.chunk_id])), EMPTY_CLAIMS])
    case = run_case(chunks=[invalid], generator=generator)
    assert case.result.cited_effective_status == {}
    assert len(claims_of(case.events)) == 0
    assert case.events[-1].type == 'final'


def test_closed_book_has_no_cited_status():
    case = run_case(config=make_config('B0'), generator=ScriptedGenerator([
        SPLIT_ONE, claims_json(('p1', 'answer', 'Nội dung.', []))]))
    assert case.result.cited_effective_status == {}


def test_collection_removed_after_readiness_check_is_still_layout_unavailable():
    from rag.ports import CollectionNotFound
    generator = ScriptedGenerator([SPLIT_ONE])
    case = run_case(index=RecordingIndex([CollectionNotFound('live__fixed__word')]),
                    generator=generator)
    assert error_of(case.events).code is ErrorCode.layout_unavailable
    assert error_of(case.events).retryable is False
    assert claims_of(case.events) == []
    assert 'generate' not in case.result.stages


def test_collection_readiness_failure_is_internal_before_generator():
    from unittest.mock import Mock
    index = RecordingIndex()
    index.collection_exists = Mock(side_effect=RuntimeError('index unavailable'))
    generator = ScriptedGenerator()
    case = run_case(index=index, generator=generator)
    assert error_of(case.events).code is ErrorCode.internal
    assert error_of(case.events).retryable is True
    assert generator.calls == 0
    assert index.queries == []
    assert case.result.failed_stage == 'retrieve'
    assert 'retrieve' in case.result.stages


def test_b0_skips_collection_readiness_check():
    from unittest.mock import Mock
    index = RecordingIndex()
    index.collection_exists = Mock(side_effect=AssertionError('B0 must not inspect collections'))
    case = run_case(config=make_config('B0'), index=index,
                    generator=ScriptedGenerator([SPLIT_ONE, EMPTY_CLAIMS]))
    assert case.events[-1].type == 'final'
    index.collection_exists.assert_not_called()

@pytest.mark.parametrize('split_parts', [True, False])
def test_first_status_precedes_slow_collection_readiness(split_parts):
    from unittest.mock import Mock
    config = make_config('V0')
    config = make_config('V0', features=config.features.model_copy(update={'split_parts': split_parts}))
    generator = ScriptedGenerator()
    index = RecordingIndex()
    elapsed = [0.0]
    def slow_missing_collection(name):
        elapsed[0] += 30
        return False
    index.collection_exists = Mock(side_effect=slow_missing_collection)
    run = run_pipeline(make_ask(config), PipelinePorts(FakeEmbedder(4), index, generator,
        InMemoryChunkStore(), ConstantCounter(1), InMemoryTermLookup(), reranker=FakeReranker(), checker=FakeChecker()), ENV, clock=lambda: elapsed[0])
    meta = next(run)
    first_status = next(run)
    assert first_status.type == 'status'
    assert first_status.step is (Step.split if split_parts else Step.retrieve)
    index.collection_exists.assert_not_called()
    assert elapsed[0] == 0
    events = [meta, first_status, *run]
    validate_stream(events)
    index.collection_exists.assert_called_once_with('live__fixed__word')
    assert run.result.timings.time_to_first_status_ms == 0
    assert run.result.timings.qdrant == 30000
    assert generator.calls == 0


@pytest.mark.parametrize('split_parts', [True, False])
def test_readiness_preserves_successful_status_order(split_parts):
    chunk = make_chunk()
    config = make_config('V0')
    config = make_config('V0', features=config.features.model_copy(update={'split_parts': split_parts}))
    responses = ([SPLIT_ONE] if split_parts else []) + [
        claims_json(('p1', 'answer', 'Nội dung.', [chunk.chunk_id])), EMPTY_CLAIMS]
    case = run_case(config=config, chunks=[chunk], generator=ScriptedGenerator(responses))
    assert [event.step for event in case.events if event.type == 'status'] == (
        ([Step.split] if split_parts else []) + [Step.retrieve, Step.generate])


def test_v3_retrieval_uses_historical_question_date_instead_of_env_today():
    from adapters.search_index.fake import FakeSearchIndex
    from dataclasses import replace
    from rag.ports import CollectionSpec, IndexPoint
    from unittest.mock import Mock
    historical_date = date(2025, 6, 1)
    historical = replace(make_chunk(), expiry_date=date(2025, 12, 31))
    current = make_chunk(effective_date=date(2026, 1, 1))
    index = FakeSearchIndex()
    try:
        index.ensure_collection(CollectionSpec('live__article_bc__word', 4))
        index.upsert('live__article_bc__word', [
            IndexPoint(historical.chunk_id, (0.8, 0.2, 0.0, 0.0), None,
                replace(make_hit(historical).payload, expiry_date=historical.expiry_date)),
            IndexPoint(current.chunk_id, (1.0, 0.0, 0.0, 0.0), None, make_hit(current).payload),
        ])
        ask = make_ask(make_config('V3', retrieve_top_k=1), debug=True, stop_after=StopAfter.retrieve)
        ask.question_date = historical_date
        assert ask.question_date != ENV.today
        embedder = Mock()
        embedder.embed.return_value = [[1.0, 0.0, 0.0, 0.0]]
        run = run_pipeline(ask, PipelinePorts(embedder, index, ScriptedGenerator([SPLIT_ONE]),
            InMemoryChunkStore([historical, current]), ConstantCounter(1), InMemoryTermLookup(), reranker=FakeReranker(), checker=FakeChecker()), ENV)
        events = list(run)
        validate_stream(events)
        assert events[0].question_date == historical_date
        assert [hit.chunk_id for hit in run.result.hits] == [historical.chunk_id]
        assert [chunk.chunk_id for event in events if event.type == 'debug'
                for chunk in event.chunks] == [historical.chunk_id]
    finally:
        index._client.close()


def test_v0_domain_filter_retains_expired_and_future_documents():
    from adapters.search_index.fake import FakeSearchIndex
    from dataclasses import replace
    from rag.ports import CollectionSpec, IndexPoint
    from unittest.mock import Mock
    expired = replace(make_chunk(), expiry_date=date(2020, 12, 31))
    future = make_chunk(effective_date=date(2099, 1, 1))
    other_domain = make_chunk()
    index = FakeSearchIndex()
    try:
        index.ensure_collection(CollectionSpec('live__fixed__word', 4))
        index.upsert('live__fixed__word', [
            IndexPoint(expired.chunk_id, (0.8, 0.2, 0.0, 0.0), None,
                replace(make_hit(expired).payload, expiry_date=expired.expiry_date)),
            IndexPoint(future.chunk_id, (0.9, 0.1, 0.0, 0.0), None, make_hit(future).payload),
            IndexPoint(other_domain.chunk_id, (1.0, 0.0, 0.0, 0.0), None,
                replace(make_hit(other_domain).payload, domain='hinh_su')),
        ])
        ask = make_ask(make_config('V0', retrieve_top_k=2), debug=True, stop_after=StopAfter.retrieve)
        ask.domain = 'dan_su'
        embedder = Mock()
        embedder.embed.return_value = [[1.0, 0.0, 0.0, 0.0]]
        run = run_pipeline(ask, PipelinePorts(embedder, index, ScriptedGenerator([SPLIT_ONE]),
            InMemoryChunkStore([expired, future, other_domain]), ConstantCounter(1), InMemoryTermLookup(), reranker=FakeReranker(), checker=FakeChecker()), ENV)
        events = list(run)
        validate_stream(events)
        expected = {expired.chunk_id, future.chunk_id}
        assert {hit.chunk_id for hit in run.result.hits} == expected
        assert {chunk.chunk_id for event in events if event.type == 'debug'
                for chunk in event.chunks} == expected
    finally:
        index._client.close()


@pytest.mark.parametrize("name", ["V0", "V3"])
def test_hybrid_config_uses_one_query_api_call_per_part_on_its_collection(name):
    from unittest.mock import Mock
    from qdrant_client import models
    from adapters.search_index.fake import FakeSearchIndex
    from rag.ports import CollectionSpec, IndexPoint, SparseVector
    from rag.text import tokenize

    chunk = make_chunk()
    vocab = {term: num for num, term in enumerate(sorted(set(
        tokenize(VI_QUESTION, "word") + tokenize(VI_QUESTION_2, "word"))))}
    terms = Mock(wraps=InMemoryTermLookup({"word": vocab}))
    index = FakeSearchIndex()
    try:
        for layout in ("fixed", "article_bc"):
            collection = f"live__{layout}__word"
            index.ensure_collection(CollectionSpec(collection, 4))
            index.upsert(collection, [IndexPoint(chunk.chunk_id, (1., 0., 0., 0.),
                SparseVector(tuple(vocab.values()), (1.,) * len(vocab)), make_hit(chunk).payload)])
        index.search = Mock(wraps=index.search)
        index._client.query_points = Mock(wraps=index._client.query_points)
        config = make_config(name)
        # The request label intentionally differs from V3's config: legs use fields only.
        ask = make_ask(config, stop_after=StopAfter.retrieve)
        assert ask.rung is Rung.V0
        run = run_pipeline(ask, PipelinePorts(FakeEmbedder(4), index,
            ScriptedGenerator([SPLIT_TWO]), InMemoryChunkStore([chunk]), ConstantCounter(1), terms, reranker=FakeReranker(), checker=FakeChecker()), ENV)
        events = list(run)
        validate_stream(events)
        assert events[-1].type == "final"
        assert index.search.call_count == index._client.query_points.call_count == 2
        for call in index._client.query_points.call_args_list:
            assert call.args == (f"live__{config.layout}__word",)
            if name == "V3":
                legs = call.kwargs["prefetch"]
                assert [leg.using for leg in legs] == ["dense", "sparse_bm25"]
                assert legs[0].filter == legs[1].filter == call.kwargs["query_filter"]
                assert isinstance(call.kwargs["query"], models.RrfQuery)
                assert call.kwargs["query"].rrf.k == 60
            else:
                assert "prefetch" not in call.kwargs
                assert call.kwargs["using"] == "dense"
        if name == "V3":
            terms.lookup.assert_called_once_with("word", set(vocab))
        else:
            terms.lookup.assert_not_called()
            terms.stats.assert_not_called()
    finally:
        index._client.close()


def test_sparse_lookup_failure_is_internal_retrieve_before_any_search():
    from unittest.mock import Mock
    terms = Mock()
    terms.lookup.side_effect = RuntimeError("database down")
    case = run_case(config=make_config("V3"), generator=ScriptedGenerator([SPLIT_ONE]), terms=terms)
    terminal = case.events[-1]
    assert terminal.type == "error" and terminal.code is ErrorCode.internal and terminal.retryable
    assert "claim" not in case.types
    assert case.result.failed_stage == "retrieve"
    assert case.result.timings.tokenize > 0
    assert case.index.queries == []


def test_all_oov_falls_back_to_dense_without_an_error_or_extra_frame():
    case = run_case(config=make_config("V3"), generator=ScriptedGenerator([SPLIT_ONE]),
                    stop_after=StopAfter.retrieve)
    assert case.events[-1].type == "final" and "error" not in case.types
    assert len(case.index.queries) == 1
    query = case.index.queries[0]
    assert query.dense_vec is not None and query.sparse_vec is None and query.fusion == "none"
    assert case.result.timings.tokenize > 0


def test_sparse_only_config_never_calls_embedder():
    from unittest.mock import Mock
    embedder = Mock()
    terms = InMemoryTermLookup({"syllable": {"người": 7}})
    case = run_case(config=make_config("V3", dense=False, fusion="none", tokenizer="syllable"),
        generator=ScriptedGenerator([SPLIT_ONE]), terms=terms, embedder=embedder,
        stop_after=StopAfter.retrieve)
    embedder.embed.assert_not_called()
    query = case.index.queries[0]
    assert query.dense_vec is None and query.sparse_vec.indices == (7,) and query.fusion == "none"
    assert case.result.timings.embed == 0


@pytest.mark.parametrize("rrf_k", [10, 60])
def test_mixed_known_and_oov_parts_merge_in_rrf_units(rrf_k):
    known, other = make_chunk(), make_chunk()
    index = RecordingIndex([
        [make_hit(known, 2 / rrf_k)],
        [make_hit(other, .99), make_hit(known, .8)],
    ])
    case = run_case(config=make_config("V3", tokenizer="syllable", rrf_k=rrf_k),
        generator=ScriptedGenerator([split_json(("p1", "đã biết"), ("p2", "xa lạ"))]),
        chunks=[known, other], index=index,
        terms=InMemoryTermLookup({"syllable": {"đã": 7}}), stop_after=StopAfter.retrieve)
    assert [query.fusion for query in index.queries] == ["rrf", "none"]
    assert index.queries[1].sparse_vec is None
    assert [hit.chunk_id for hit in case.result.hits] == [known.chunk_id, other.chunk_id]
    assert [hit.score for hit in case.result.hits] == pytest.approx([2 / rrf_k, 1 / rrf_k])


def test_each_parts_sparse_vector_recovers_distinct_evidence_outside_dense_pool():
    from unittest.mock import Mock
    from adapters.search_index.fake import FakeSearchIndex
    from rag.ports import CollectionSpec, IndexPoint, SearchQuery, SparseVector

    first, second, distractor, runner_up = [make_chunk() for _ in range(4)]
    index = FakeSearchIndex()
    collection = "live__article_bc__word"
    vector = [1., 0., 0., 0.]
    try:
        index.ensure_collection(CollectionSpec(collection, 4))
        index.upsert(collection, [
            IndexPoint(first.chunk_id, (-1., 0., 0., 0.), SparseVector((7,), (1.,)), make_hit(first).payload),
            IndexPoint(second.chunk_id, (-.9, .1, 0., 0.), SparseVector((3,), (1.,)), make_hit(second).payload),
            IndexPoint(distractor.chunk_id, tuple(vector), None, make_hit(distractor).payload),
            IndexPoint(runner_up.chunk_id, (.9, .1, 0., 0.), None, make_hit(runner_up).payload),
        ])
        dense = index.search(SearchQuery(collection, dense_vec=vector, fusion="none", limit=2))
        assert {hit.chunk_id for hit in dense} == {distractor.chunk_id, runner_up.chunk_id}
        embedder = Mock()
        embedder.embed.return_value = [vector, vector]
        ask = make_ask(make_config("V3", retrieve_top_k=2), stop_after=StopAfter.retrieve)
        run = run_pipeline(ask, PipelinePorts(embedder, index,
            ScriptedGenerator([split_json(("p1", "thuế"), ("p2", "lương"))]),
            InMemoryChunkStore([first, second, distractor, runner_up]), ConstantCounter(1),
            InMemoryTermLookup({"word": {"thuế": 7, "lương": 3}}), reranker=FakeReranker(), checker=FakeChecker()), ENV)
        events = list(run)
        validate_stream(events)
        assert {hit.chunk_id for hit in run.result.hits} == {first.chunk_id, second.chunk_id, distractor.chunk_id}
    finally:
        index._client.close()


def test_query_weights_are_lucene_idf_from_the_searched_collections_statistics():
    import math
    from rag.query_terms import TermStats
    terms = InMemoryTermLookup(
        {"syllable": {"người": 7, "lao": 3}},
        {"live__article_bc__syllable": TermStats(20, {7: 4, 3: 1}), "live__fixed__syllable": TermStats(99, {7: 99})})
    case = run_case(config=make_config("V3", dense=False, fusion="none", tokenizer="syllable"),
        generator=ScriptedGenerator([split_json(("p1", "người lao"))]), terms=terms,
        stop_after=StopAfter.retrieve)
    vector = case.index.queries[0].sparse_vec
    assert vector.indices == (3, 7)
    assert vector.values == pytest.approx((math.log(1 + 19.5 / 1.5), math.log(1 + 16.5 / 4.5)))


def test_statistics_failure_is_internal_retrieve_before_any_search():
    from unittest.mock import Mock
    terms = Mock(wraps=InMemoryTermLookup({"word": {"người": 7}}))
    terms.stats.side_effect = RuntimeError("database down")
    case = run_case(config=make_config("V3", tokenizer="word"), generator=ScriptedGenerator([split_json(("p1", "người"))]),
                    terms=terms)
    terminal = case.events[-1]
    assert terminal.type == "error" and terminal.code is ErrorCode.internal and terminal.retryable
    assert "claim" not in case.types and case.result.failed_stage == "retrieve"
    assert case.index.queries == []


def test_collection_still_on_qdrant_idf_is_internal_retrieve_and_sends_no_search():
    from unittest.mock import Mock
    from qdrant_client import models
    from adapters.search_index.fake import FakeSearchIndex
    chunk = make_chunk()
    index = FakeSearchIndex()
    try:
        index._client.create_collection(
            "live__article_bc__word",
            vectors_config={"dense": models.VectorParams(size=4, distance=models.Distance.COSINE)},
            sparse_vectors_config={"sparse_bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)})
        index._client.query_points = Mock(wraps=index._client.query_points)
        ask = make_ask(make_config("V3"), stop_after=StopAfter.retrieve)
        run = run_pipeline(ask, PipelinePorts(FakeEmbedder(4), index, ScriptedGenerator([split_json(("p1", "người"))]),
            InMemoryChunkStore([chunk]), ConstantCounter(1), InMemoryTermLookup({"word": {"người": 7}}), reranker=FakeReranker(), checker=FakeChecker()), ENV)
        events = list(run)
        assert events[-1].type == "error" and events[-1].code is ErrorCode.internal
        assert run.result.failed_stage == "retrieve"
        index._client.query_points.assert_not_called()
    finally:
        index._client.close()


@pytest.mark.parametrize("reranker,expected,degraded", [
    (FakeReranker([.3]), "refused", False),
    (FakeReranker([.5]), "passed", False),
    (FakeReranker(fail=True), "gate_skipped_degraded", True),
    (FakeReranker(nan_at=0), "gate_skipped_nonfinite", True),
])
def test_score_gate_pipeline_matrix(reranker, expected, degraded):
    chunk = make_chunk()
    config = make_config("B_thr", refusal_threshold=.5)
    config = config.model_copy(update={"features": config.features.model_copy(update={"split_parts": False})})
    generator = ScriptedGenerator([claims_json(("p1", "answer", "claim", [chunk.chunk_id])), EMPTY_CLAIMS])
    run = run_case(config=config, chunks=[chunk], reranker=reranker, generator=generator, debug=True)
    assert run.result.degraded == degraded
    assert final_of(run.events).degraded == degraded
    assert run.result.gate_outcome == expected
    assert run.result.timings.rerank > 0 and run.result.timings.gate > 0
    assert run.result.tokens["rerank_prompt"] == 0  # the fake reranker reports no usage
    if expected == "refused":
        assert generator.calls == 0
        assert claims_of(run.events) == []
        assert len(gaps_of(run.events)) == 1
        assert final_of(run.events).answer_status == AnswerStatus.refused
    else:
        assert generator.calls > 0


def test_rerank_stop_is_after_cut_with_reranked_debug_scores():
    chunks = [make_chunk() for _ in range(8)]
    reranker = FakeReranker([.1, .8, .2, .7, .3, .6, .4, .5])
    run = run_case(config=make_config("V3", top_k=3), chunks=chunks,
        index=RecordingIndex([[make_hit(chunk, 1 - i / 10) for i, chunk in enumerate(chunks)]]),
        generator=ScriptedGenerator([SPLIT_ONE]), reranker=reranker,
        debug=True, stop_after=StopAfter.rerank)
    debug = next(event for event in run.events if event.type == "debug")
    retrieve = [chunk for chunk in debug.chunks if chunk.stage == "retrieve"]
    rerank = [chunk for chunk in debug.chunks if chunk.stage == "rerank"]
    assert [chunk.stage for chunk in debug.chunks] == ["retrieve"] * len(retrieve) + ["rerank"] * len(rerank)
    assert len(retrieve) == 8
    assert [chunk.score for chunk in rerank] == [.8, .7, .6]
    assert [chunk.rank for chunk in rerank] == [1, 2, 3]
    assert run.result.timings.gate == 0
    assert run.result.gate_outcome is None
    final = final_of(run.events)
    assert final.stopped_after is StopAfter.rerank
    assert final.answer_status is None


def test_gate_refusal_debug_has_retrieve_and_rerank_only():
    run = run_case(config=make_config("B_thr", refusal_threshold=.5), chunks=[make_chunk()],
        reranker=FakeReranker([.3]), generator=ScriptedGenerator([SPLIT_ONE]), debug=True)
    assert run.result.gate_outcome == "refused"
    debug = next(event for event in run.events if event.type == "debug")
    assert [chunk.stage for chunk in debug.chunks] == ["retrieve", "rerank"]


def test_debug_rerank_and_context_lists_are_capped_at_20():
    chunks = [make_chunk() for _ in range(25)]
    run = run_case(config=make_config("V3", top_k=25), chunks=chunks,
        index=RecordingIndex([[make_hit(chunk, 1 - i / 100) for i, chunk in enumerate(chunks)]]),
        generator=ScriptedGenerator([SPLIT_ONE, EMPTY_CLAIMS]),
        reranker=FakeReranker([i / 100 for i in range(25)]), debug=True)
    debug = next(event for event in run.events if event.type == "debug")
    counts = {stage: sum(c.stage == stage for c in debug.chunks) for stage in ("retrieve", "rerank", "context")}
    assert counts == {"retrieve": 25, "rerank": 20, "context": 20}
    reranked = [chunk.chunk_id for chunk in reversed(chunks)][:20]  # scores rise with index
    for stage in ("rerank", "context"):
        kept = [c for c in debug.chunks if c.stage == stage]
        assert [c.chunk_id for c in kept] == reranked
        assert [c.rank for c in kept] == list(range(1, 21))


def test_b_thr_gate_off_matches_v3_stream():
    chunk = make_chunk()
    def execute(config):
        return run_case(config=config, chunks=[chunk],
            generator=ScriptedGenerator([SPLIT_ONE, claims_json(("p1", "answer", "claim", [chunk.chunk_id])), EMPTY_CLAIMS]))
    v3 = execute(make_config("V3"))
    baseline = execute(make_config("B_thr", refusal_gate="off", refusal_threshold=None))
    def without_times(run):
        events = [e.model_dump(mode="json") for e in run.events]
        for event in events:
            if event.get("usage"):
                event["usage"]["timings_ms"] = {}
            event.pop("conversation_id", None)  # server-generated per ask
        return events
    assert without_times(v3) == without_times(baseline)
    assert baseline.result.timings.gate == 0


def test_v3_two_parts_reranks_own_fifty_chunk_pools_then_cuts_context():
    chunks = [make_chunk(text=f"chunk {i}") for i in range(100)]
    reranker = FakeReranker()
    first = [make_hit(chunk) for chunk in chunks[:50]]
    second = [make_hit(chunk) for chunk in chunks[50:]]
    run = run_case(config=make_config("V3"), chunks=chunks,
        index=RecordingIndex([first, second]), reranker=reranker,
        generator=ScriptedGenerator([SPLIT_TWO, EMPTY_CLAIMS, EMPTY_CLAIMS]))
    assert [request.query for request in reranker.requests] == [VI_QUESTION, VI_QUESTION_2]
    assert [request.documents for request in reranker.requests] == [
        [chunk.text for chunk in chunks[:50]], [chunk.text for chunk in chunks[50:]]]
    assert all(request.top_n == 50 for request in reranker.requests)
    assert len(run.result.context_chunk_ids) == 5
    assert run.result.timings.rerank > 0
    assert not run.result.degraded


@pytest.mark.parametrize("error_type", ["unavailable", "timeout"])
def test_second_part_rerank_failure_uses_whole_fused_union_and_finishes(error_type):
    from rag.model_ports import RerankUnavailable

    chunks = [make_chunk(text=f"chunk {i}") for i in range(6)]
    hits = [make_hit(chunk, score) for chunk, score in zip(chunks, [.9, .6, .3, .8, .5, .2])]

    class SecondPartFailure(FakeReranker):
        def rerank(self, request):
            result = super().rerank(request)
            if self.calls == 2:
                error = RerankUnavailable if error_type == "unavailable" else TimeoutError
                raise error("second Part failed")
            return result

    # Part 1's successful ranking would put its lowest fused hit first.
    reranker = SecondPartFailure([.1, .2, .99])
    run = run_case(config=make_config("V3", sparse="off", fusion="none", top_k=3),
        chunks=chunks, index=RecordingIndex([hits[:3], hits[3:]]), reranker=reranker,
        generator=ScriptedGenerator([SPLIT_TWO, EMPTY_CLAIMS, EMPTY_CLAIMS]), debug=True)
    expected = [hits[0], hits[3], hits[1]]
    assert [request.query for request in reranker.requests] == [VI_QUESTION, VI_QUESTION_2]
    assert run.result.context_chunk_ids == [hit.chunk_id for hit in expected]
    debug = next(event for event in run.events if event.type == "debug")
    stages = [chunk.stage for chunk in debug.chunks]
    assert stages == ["retrieve"] * 6 + ["rerank"] * 3 + ["context"] * 3
    assert [(chunk.chunk_id, chunk.score) for chunk in debug.chunks if chunk.stage == "rerank"] == [
        (hit.chunk_id, hit.score) for hit in expected]
    assert [(chunk.chunk_id, chunk.score) for chunk in debug.chunks if chunk.stage == "context"] == [
        (hit.chunk_id, hit.score) for hit in expected]
    for stage in ("retrieve", "rerank", "context"):
        assert [c.rank for c in debug.chunks if c.stage == stage] == list(
            range(1, stages.count(stage) + 1))
    assert run.result.degraded and final_of(run.events).degraded
    assert run.events[-1].type == "final"
    assert "error" not in run.types


@pytest.mark.parametrize("reverse_parts", [False, True])
def test_refusal_gate_uses_global_maximum_across_parts(reverse_parts):
    from rag.model_ports import RerankHit, RerankResult
    chunks = [make_chunk(), make_chunk()]
    class PerPartScores(FakeReranker):
        def rerank(self, request):
            super().rerank(request)
            score = .9 if request.query == VI_QUESTION else .2
            return RerankResult(results=[RerankHit(index=0, relevance_score=score)])
    pairs = [("p1", VI_QUESTION), ("p2", VI_QUESTION_2)]
    if reverse_parts:
        pairs.reverse()
    reranker = PerPartScores()
    generator = ScriptedGenerator([split_json(*pairs), EMPTY_CLAIMS, EMPTY_CLAIMS])
    run = run_case(config=make_config("B_thr", refusal_threshold=.5), chunks=chunks,
        index=RecordingIndex([[make_hit(chunk)] for chunk in chunks]),
        reranker=reranker, generator=generator)
    assert [request.query for request in reranker.requests] == [text for _, text in pairs]
    assert run.result.gate_outcome == "passed"
    assert not run.result.degraded
    assert "generate" in run.result.stages and generator.calls == 3
    assert run.events[-1].type == "final" and "error" not in run.types


class _RecordingEmbedder(FakeEmbedder):
    def __init__(self) -> None:
        super().__init__(4)
        self.texts: list[str] = []

    def embed(self, texts):
        self.texts.extend(texts)
        return super().embed(texts)


@pytest.mark.parametrize("prefix", ["Q:", ""])
def test_query_embed_receives_the_configured_prefix(prefix):
    config = make_config("V0")
    config = config.model_copy(
        update={"models": config.models.model_copy(update={"embedding_query_prefix": prefix})}
    )
    embedder = _RecordingEmbedder()
    run_case(config=config, embedder=embedder, stop_after=StopAfter.retrieve)
    assert embedder.texts == [prefix + VI_QUESTION]
    assert all(text.startswith(prefix) for text in embedder.texts)


class _RecordingTerms(InMemoryTermLookup):
    def __init__(self) -> None:
        super().__init__()
        self.looked_up: set[str] = set()

    def lookup(self, tokenizer, terms):
        self.looked_up |= set(terms)
        return super().lookup(tokenizer, terms)


def test_history_user_prefix_feeds_only_the_retrieval_query() -> None:
    chunk = make_chunk()
    embedder = _RecordingEmbedder()
    terms = _RecordingTerms()
    reranker = FakeReranker()
    generator = ScriptedGenerator(
        [
            SPLIT_ONE,
            claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
            EMPTY_CLAIMS,
        ]
    )
    history = (
        Turn(role="user", content="xyzhistoryfirst"),
        Turn(role="assistant", content="xyzassistantreply"),
        Turn(role="user", content="xyzhistorysecond"),
    )
    config = make_config("V3")
    case = run_case(
        config=config,
        generator=generator,
        chunks=[chunk],
        embedder=embedder,
        terms=terms,
        reranker=reranker,
        history=history,
    )

    expected = "xyzhistoryfirst\nxyzhistorysecond\n" + VI_QUESTION
    assert embedder.texts == [config.models.embedding_query_prefix + expected]
    assert {"xyzhistoryfirst", "xyzhistorysecond"} <= terms.looked_up
    assert "xyzassistantreply" not in terms.looked_up
    assert "xyzassistantreply" not in "".join(embedder.texts)
    assert all(
        "xyzassistantreply" not in "".join(message.content for message in request.messages)
        and "xyzhistoryfirst" not in "".join(message.content for message in request.messages)
        for request in generator.requests
    )
    assert all("xyzassistantreply" not in request.query for request in reranker.requests)
    assert case.result.error_code is None


def test_history_is_capped_at_three_user_turns_oldest_first() -> None:
    chunk = make_chunk()
    embedder = _RecordingEmbedder()
    history = tuple(Turn(role="user", content=f"turn{index}") for index in range(1, 5))
    run_case(chunks=[chunk], embedder=embedder, history=history, stop_after=StopAfter.retrieve)
    prefix = make_config("V0").models.embedding_query_prefix
    assert embedder.texts == [f"{prefix}turn2\nturn3\nturn4\n{VI_QUESTION}"]


def test_final_carries_status_counts_documents_searched_and_interpretation() -> None:
    first = make_chunk(
        text="Điều 81. Nội dung.",
        law_id="52/2014/QH13",
        title_vi="Luật Hôn nhân và gia đình",
        article_ids=("81",),
    )
    second = make_chunk(
        text="Điều 1. Phạm vi.",
        law_id="01/2020/QH14",
        title_vi="Luật thử nghiệm",
        article_ids=("1", "2"),
    )
    third = replace(first, chunk_id=uuid4(), text="Điều 82. Nội dung khác.")
    generator = ScriptedGenerator(
        [
            SPLIT_TWO,
            claims_json(
                ("p1", "answer", "Ý thứ nhất.", [first.chunk_id]),
                ("p2", "answer", "Ý thứ hai.", [second.chunk_id]),
            ),
            EMPTY_CLAIMS,
        ]
    )
    checker = FakeChecker([
        json.dumps({"verdicts": [
            {"claim_id": "c1", "verdict": "grounded",
             "support_chunk_ids": [str(first.chunk_id)], "clause": None},
            {"claim_id": "c2", "verdict": "grounded",
             "support_chunk_ids": [str(second.chunk_id)], "clause": None},
        ]})
    ])
    case = run_case(
        config=make_config("V3", grounding="enforce"),
        generator=generator,
        chunks=[first, second, third],
        index=RecordingIndex([[make_hit(first), make_hit(third)], [make_hit(second)]]),
        checker=checker,
    )

    final = final_of(case.events)
    assert final.answer_status is AnswerStatus.fully
    assert final.status_counts.model_dump() == {
        "articles_checked": 3,  # (52/2014, 81) + (01/2020, 1) + (01/2020, 2)
        "claims_checked": 2,
        "segments_retrieved": 3,
        "docs_retrieved": 2,
    }
    # The third chunk shares the first document: it is reported once, first.
    assert final.documents_searched == ["Luật HNGĐ 2014", "Luật TN 2020"]
    assert final.documents_searched.count("Luật HNGĐ 2014") == 1
    assert final.interpretation.model_dump() == {
        "intro": "Hiểu câu hỏi là:",
        "items": [VI_QUESTION, VI_QUESTION_2],
    }


def test_documents_searched_covers_the_whole_retrieved_pool() -> None:
    # F1 regression (QA 2026-12-12): the refused disclosure must list every
    # document the system searched, not only the ones that fit the context
    # budget — otherwise it contradicts "Đã tra … trong … văn bản".
    big = make_chunk(
        text="BIG Điều 81.",
        law_id="52/2014/QH13",
        title_vi="Luật Hôn nhân và gia đình",
        article_ids=("81",),
    )
    small = make_chunk(
        text="SMALL Điều 1.",
        law_id="01/2020/QH14",
        title_vi="Luật thử nghiệm",
        article_ids=("1",),
    )
    generator = ScriptedGenerator(
        [
            SPLIT_TWO,
            claims_json(
                ("p1", "answer", "Không có căn cứ.", []),
                ("p2", "answer", "Cũng không.", []),
            ),
            EMPTY_CLAIMS,
        ]
    )
    case = run_case(
        config=make_config("V0", context_token_budget=5),
        counter=MarkerCounter({"BIG": 10, "SMALL": 2}),
        generator=generator,
        chunks=[big, small],
        index=RecordingIndex([[make_hit(big, 0.9)], [make_hit(small, 0.5)]]),
    )

    final = final_of(case.events)
    assert final.answer_status is AnswerStatus.refused
    # The big chunk overflows the budget: it is searched but not in context.
    assert case.result.context_overflow is True
    assert final.status_counts.segments_retrieved == 2
    assert final.status_counts.docs_retrieved == 2
    assert final.documents_searched == ["Luật HNGĐ 2014", "Luật TN 2020"]


def test_single_part_final_has_no_interpretation() -> None:
    chunk = make_chunk()
    case = run_case(
        generator=ScriptedGenerator(
            [
                SPLIT_ONE,
                claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
                EMPTY_CLAIMS,
            ]
        ),
        chunks=[chunk],
    )
    final = final_of(case.events)
    assert final.answer_status is not None
    assert final.interpretation is None
    assert final.status_counts.claims_checked == 0  # V0 grounding is off
    assert final.documents_searched == ["Luật TN 2020"]


# Story 4.4b: gate score in the eval-only debug event, gate-refusal stream, baselines -------


@pytest.mark.parametrize("reverse_parts", [False, True])
def test_debug_rerank_top_score_is_the_max_over_parts_and_equals_the_gate_input(reverse_parts):
    from rag.model_ports import RerankHit, RerankResult
    chunks = [make_chunk(), make_chunk()]

    class PerPartScores(FakeReranker):
        def rerank(self, request):
            super().rerank(request)
            score = .9 if request.query == VI_QUESTION else .2
            return RerankResult(results=[RerankHit(index=0, relevance_score=score)])

    pairs = [("p1", VI_QUESTION), ("p2", VI_QUESTION_2)]
    if reverse_parts:
        pairs.reverse()
    # threshold just below / above the max: passes at .9, refuses above it
    for threshold, outcome in ((.9, "passed"), (.91, "refused")):
        run = run_case(config=make_config("B_thr", refusal_threshold=threshold), chunks=chunks,
            index=RecordingIndex([[make_hit(chunk)] for chunk in chunks]), reranker=PerPartScores(),
            generator=ScriptedGenerator([split_json(*pairs), EMPTY_CLAIMS, EMPTY_CLAIMS]), debug=True)
        debug = next(event for event in run.events if event.type == "debug")
        assert debug.rerank_top_score == .9
        assert run.result.gate_outcome == outcome


def test_debug_rerank_top_score_is_null_when_rerank_degrades_and_before_rerank():
    degraded = run_case(config=make_config("V3"), chunks=[make_chunk()], reranker=FakeReranker(fail=True),
        generator=ScriptedGenerator([SPLIT_ONE, EMPTY_CLAIMS]), debug=True)
    assert next(e for e in degraded.events if e.type == "debug").rerank_top_score is None
    retrieve = run_case(config=make_config("V3"), chunks=[make_chunk()], generator=ScriptedGenerator([SPLIT_ONE]),
        debug=True, stop_after=StopAfter.retrieve)
    assert next(e for e in retrieve.events if e.type == "debug").rerank_top_score is None


def test_debug_rerank_top_score_with_stop_after_rerank():
    run = run_case(config=make_config("V3"), chunks=[make_chunk()], reranker=FakeReranker([.42]),
        generator=ScriptedGenerator([SPLIT_ONE]), debug=True, stop_after=StopAfter.rerank)
    assert next(e for e in run.events if e.type == "debug").rerank_top_score == .42


def test_b_thr_gate_refusal_with_stop_after_context_is_a_valid_refused_final():
    run = run_case(config=make_config("B_thr", refusal_threshold=.5), chunks=[make_chunk()],
        reranker=FakeReranker([.3]), generator=ScriptedGenerator([SPLIT_ONE]), debug=True,
        stop_after=StopAfter.context)  # run_case validates the stream
    final = final_of(run.events)
    assert final.answer_status == AnswerStatus.refused
    assert final.stopped_after is None


@pytest.mark.parametrize("threshold", [.6, .5, .3, .25, .1])  # .3 and .6 equal a score: must generate
def test_b_thr_generates_only_for_items_with_score_at_or_above_threshold(threshold):
    scores = [.1, .3, .6]
    generated = 0
    for score in scores:
        chunk = make_chunk()
        generator = ScriptedGenerator([SPLIT_ONE, claims_json(("p1", "answer", "claim", [chunk.chunk_id])), EMPTY_CLAIMS])
        run_case(config=make_config("B_thr", refusal_threshold=threshold), chunks=[chunk],
            reranker=FakeReranker([score]), generator=generator)
        generated += generator.calls > 1  # call 1 is the split; call 2 is generate
    assert generated == sum(score >= threshold for score in scores)


def test_b_prompt_generates_for_every_item_whatever_the_rerank_score():
    for score in (.0, .99):
        generator = ScriptedGenerator([SPLIT_ONE, claims_json(), EMPTY_CLAIMS])
        run_case(config=make_config("B_prompt"), chunks=[make_chunk()], reranker=FakeReranker([score]),
            generator=generator)
        assert generator.calls >= 2


def test_b_prompt_insufficient_part_gives_one_part_not_found_gap_and_never_calls_the_checker():
    chunk = make_chunk()
    raw = json.loads(claims_json(("p1", "answer", "Có căn cứ.", [chunk.chunk_id])))
    raw["parts"] = [{"part_id": "p1", "insufficient": True}]
    checker = FakeChecker(fail=True)
    run = run_case(config=make_config("B_prompt"), chunks=[chunk], checker=checker,
        generator=ScriptedGenerator([SPLIT_ONE, json.dumps(raw), EMPTY_CLAIMS]))
    assert [(g.part_id, g.kind.value) for g in gaps_of(run.events)] == [("p1", "part_not_found")]
    assert all(c.verdict.value == "unchecked" for c in claims_of(run.events))
    assert checker.calls == 0


class StubRouter:
    """Small-talk router fake: a fixed decision (or exception) and call recording."""

    def __init__(self, decision=None) -> None:
        self.decision = decision
        self.calls: list[tuple[str, str]] = []

    def route(self, question: str, *, model_key: str):
        self.calls.append((question, model_key))
        if isinstance(self.decision, Exception):
            raise self.decision
        return self.decision


SMALL_TALK_MATCH = SimpleNamespace(intent="identity", score=0.93, reply="Mình là Căn Cứ.")


def _legal_generator(chunk: HydratedChunk) -> ScriptedGenerator:
    return ScriptedGenerator(
        [SPLIT_ONE, claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])), EMPTY_CLAIMS]
    )


def test_small_talk_match_ends_with_the_reply_before_any_split_or_retrieval() -> None:
    router = StubRouter(SMALL_TALK_MATCH)
    generator = ScriptedGenerator()
    embedder = FakeEmbedder(4)

    case = run_case(generator=generator, embedder=embedder, question="Bạn là ai?", small_talk=router)

    assert case.types == ["meta", "final"]
    final = final_of(case.events)
    assert final.answer_status is None
    assert final.message_vi == "Mình là Căn Cứ."
    assert case.result.stages == ["lang_check", "small_talk", "compose", "emit"]
    assert isinstance(case.result.timings.small_talk, int)
    assert generator.calls == 0
    assert embedder.calls == 0  # the router owns its embed call; retrieval never ran
    assert router.calls == [("Bạn là ai?", make_config("V0").models.embedding)]


def test_no_small_talk_match_runs_the_rung_unchanged() -> None:
    chunk = make_chunk()
    router = StubRouter(None)
    baseline = run_case(generator=_legal_generator(chunk), chunks=[chunk])

    case = run_case(generator=_legal_generator(chunk), chunks=[chunk], small_talk=router)

    assert len(router.calls) == 1
    assert case.result.stages == ["lang_check", "small_talk", *baseline.result.stages[1:]]
    assert claims_of(case.events) == claims_of(baseline.events)
    assert final_of(case.events).answer_status == final_of(baseline.events).answer_status


def test_eval_privileged_requests_skip_the_small_talk_router() -> None:
    router = StubRouter(SMALL_TALK_MATCH)
    chunk = make_chunk()

    case = run_case(
        generator=_legal_generator(chunk), chunks=[chunk], question="Bạn là ai?",
        small_talk=router, eval_privileged=True,
    )

    assert router.calls == []
    assert "small_talk" not in case.result.stages
    assert case.result.timings.small_talk == 0
    assert final_of(case.events).message_vi is None


def test_small_talk_router_error_falls_through_to_the_rung() -> None:
    router = StubRouter(RuntimeError("embedder down"))
    chunk = make_chunk()

    case = run_case(generator=_legal_generator(chunk), chunks=[chunk], small_talk=router)

    assert "small_talk" in case.result.stages
    assert "split_parts" in case.result.stages
    assert final_of(case.events).answer_status == AnswerStatus.fully


def test_non_vietnamese_question_never_reaches_the_small_talk_router() -> None:
    router = StubRouter(SMALL_TALK_MATCH)

    case = run_case(question=NON_VIETNAMESE, small_talk=router)

    assert router.calls == []
    assert final_of(case.events).message_vi == PIPELINE_VI["non_vietnamese"]
