"""Verify stage: article-count check, AD-5 search checks, rows/event replacement (AC 6-10)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import date

import psycopg
import pytest

from adapters.embed.fake import FakeEmbedder
from config.models import load_models_config
from rag.ingest.article_index import Article, ArticleIndex
from rag.ingest.expectations import ArticleCount, load_expectations
from rag.ingest.parse import IngestFailure
from rag.ingest.stages import (
    ARTICLE_COUNT_MISMATCH,
    DOCUMENT_NOT_FOUND,
    EXPECTATION_MISSING,
    SEARCH_INDEX_UNAVAILABLE,
    VERIFY_FAILED,
    EmbedCache,
    IngestDocument,
    run_ready,
    run_verify,
    validate_test_questions,
)
from rag.ports import SearchIndexUnavailable

from test_worker_smoke import (  # noqa: F401 - fixtures
    COLLECTION,
    DATABASE_URL,
    conn,
    doc_event_rows,
    document_row,
    index,
    make_pdf_bytes,
    point_count,
    prepare_indexed,
    public_schema,
    search_checks,
    seed_point,
    world,
)

DIMENSION = load_models_config().dimension
QUESTIONS = [
    {"question": "Điều 1 quy định gì?", "expected_article": "1"},
    {"question": "Điều 2 quy định gì?", "expected_article": "2"},
]


def synthetic_index(count: int, *, ids: Sequence[str] | None = None) -> ArticleIndex:
    article_ids = list(ids) if ids is not None else [str(i) for i in range(1, count + 1)]
    return ArticleIndex(
        file="synthetic.pdf",
        n_pages=1,
        articles=[Article(article_id=str(i), title="", start_page=1, end_page=1) for i in article_ids],
    )


def run_stage_verify(
    document: IngestDocument,
    article_index: ArticleIndex,
    index,
    *,
    questions: object = None,
    expectations=None,
    embedder=None,
    cache: EmbedCache | None = None,
    succeeds_law_id: str | None = None,
    succeeds_expiry_date=None,
) -> None:
    if expectations is None:
        expectations = {
            document.law_id: ArticleCount(
                len(article_index.articles), len(article_index.articles), None
            )
        }
    with psycopg.connect(DATABASE_URL) as db:
        run_verify(
            db,
            index,
            embedder if embedder is not None else FakeEmbedder(DIMENSION),
            cache if cache is not None else EmbedCache(),
            COLLECTION,
            document,
            article_index,
            expectations,
            questions,
            succeeds_law_id=succeeds_law_id,
            succeeds_expiry_date=succeeds_expiry_date,
        )


def run_stage_ready(document: IngestDocument, index) -> None:
    with psycopg.connect(DATABASE_URL) as db:
        run_ready(db, index, COLLECTION, document)


class RecordingEmbedder(FakeEmbedder):
    def __init__(self) -> None:
        super().__init__(DIMENSION)
        self.batch_sizes: list[int] = []

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        self.batch_sizes.append(len(texts))
        return super().embed(texts)


class RecordingIndex:
    def __init__(self, inner) -> None:
        self.inner = inner
        self.queries: list = []

    def search(self, query):
        self.queries.append(query)
        return self.inner.search(query)

    def __getattr__(self, name):
        return getattr(self.inner, name)


class OutageIndex:
    def __init__(self, inner, fail_on: int) -> None:
        self.inner = inner
        self.fail_on = fail_on
        self.calls = 0

    def search(self, query):
        self.calls += 1
        if self.calls == self.fail_on:
            raise SearchIndexUnavailable("qdrant answered 503")
        return self.inner.search(query)

    def __getattr__(self, name):
        return getattr(self.inner, name)


# --------------------------------------------------------------------------- #
# HAPPY_PATH and the pin on the search query
# --------------------------------------------------------------------------- #
def test_the_happy_path_writes_one_event_and_two_stable_rows(index, world, monkeypatch) -> None:
    document, article_index = prepare_indexed(index, world, make_pdf_bytes("verify-happy"), monkeypatch)

    run_stage_verify(document, article_index, index, questions=QUESTIONS)

    events = doc_event_rows(document.doc_id, "article_count_check")
    assert len(events) == 1
    assert events[0]["actor"] == "system"
    assert events[0]["payload"] == {
        "law_id": document.law_id,
        "expected": 2,
        "actual": 2,
        "missing": [],
        "extra": [],
        "exception_reason": None,
        "result": "pass",
    }

    rows = search_checks(document.doc_id)
    assert [row["question"] for row in rows] == [item["question"] for item in QUESTIONS]
    assert [row["expected_article"] for row in rows] == ["1", "2"]
    for row in rows:
        assert (row["hit_before"], row["rank_before"]) == (False, None)
        assert row["hit_after"] is True
        assert row["rank_after"] in (1, 2)
        assert (row["status"], row["summary_hits"], row["summary_total"]) == ("stable", 2, 2)
        assert row["checked_at"] is not None
    assert document_row(document.doc_id)["status"] == "processing"


def test_search_checks_use_two_dense_top5_queries_per_question(index, world, monkeypatch) -> None:
    document, article_index = prepare_indexed(index, world, make_pdf_bytes("verify-queries"), monkeypatch)
    recording = RecordingIndex(index)
    embedder = RecordingEmbedder()

    run_stage_verify(document, article_index, recording, questions=QUESTIONS, embedder=embedder)

    assert embedder.batch_sizes == [2]  # one batch for every uncached question
    assert len(recording.queries) == 4
    for position, (before, after) in enumerate(
        zip(recording.queries[0::2], recording.queries[1::2], strict=True)
    ):
        for query in (before, after):
            assert query.fusion == "none"
            assert query.limit == 5
            assert query.dense_vec is not None and query.sparse_vec is None
            assert query.filter.doc_id is None and query.filter.domain is None
        assert before.filter.staging_doc_id is None
        assert after.filter.staging_doc_id == document.doc_id
        assert before.filter is not after.filter
        assert tuple(before.dense_vec) == tuple(
            FakeEmbedder(DIMENSION).embed([QUESTIONS[position]["question"]])[0]
        )


# --------------------------------------------------------------------------- #
# Law-id guard and ready hits
# --------------------------------------------------------------------------- #
def test_a_cross_law_top5_hit_is_excluded_by_the_law_id_guard(index, world, monkeypatch) -> None:
    document, article_index = prepare_indexed(index, world, make_pdf_bytes("verify-cross-law"), monkeypatch)
    question = {"question": "Điều 1 quy định gì?", "expected_article": "1"}
    vector = FakeEmbedder(DIMENSION).embed([question["question"]])[0]
    seed_point(
        index,
        doc_id=uuid.uuid4(),
        law_id="OTHER/LAW",
        article_ids=("1",),
        dense=vector,
    )

    run_stage_verify(document, article_index, index, questions=[question])

    row = search_checks(document.doc_id)[0]
    assert row["hit_before"] is False
    assert row["rank_before"] is None
    assert row["hit_after"] is True


def test_a_same_law_ready_hit_records_hit_before_and_rank(index, world, monkeypatch) -> None:
    document, article_index = prepare_indexed(index, world, make_pdf_bytes("verify-ready-hit"), monkeypatch)
    question = {"question": "Điều 1 quy định gì?", "expected_article": "1"}
    vector = FakeEmbedder(DIMENSION).embed([question["question"]])[0]
    seed_point(
        index,
        doc_id=uuid.uuid4(),
        law_id=document.law_id,
        article_ids=("1",),
        dense=vector,
    )

    run_stage_verify(document, article_index, index, questions=[question])

    row = search_checks(document.doc_id)[0]
    assert (row["hit_before"], row["rank_before"]) == (True, 1)
    assert row["hit_after"] is True
    assert (row["status"], row["summary_hits"], row["summary_total"]) == ("stable", 1, 1)


def test_expected_article_accepts_dieu_prefix_and_bare_number(index, world, monkeypatch) -> None:
    document, article_index = prepare_indexed(index, world, make_pdf_bytes("verify-article-alias"), monkeypatch)
    question = {"question": "Quy định về hợp đồng lao động?", "expected_article": "Điều 1"}
    vector = FakeEmbedder(DIMENSION).embed([question["question"]])[0]
    seed_point(
        index,
        doc_id=uuid.uuid4(),
        law_id=document.law_id,
        article_ids=("1",),
        dense=vector,
    )

    run_stage_verify(document, article_index, index, questions=[question])

    row = search_checks(document.doc_id)[0]
    assert (row["hit_before"], row["rank_before"]) == (True, 1)
    assert row["hit_after"] is True
    assert (row["status"], row["summary_hits"], row["summary_total"]) == ("stable", 1, 1)


# --------------------------------------------------------------------------- #
# Badges and empty question sets
# --------------------------------------------------------------------------- #
def test_zero_questions_writes_the_event_and_no_rows(index, world, monkeypatch) -> None:
    document, article_index = prepare_indexed(index, world, make_pdf_bytes("verify-empty"), monkeypatch)

    run_stage_verify(document, article_index, index, questions=[])

    assert len(doc_event_rows(document.doc_id, "article_count_check")) == 1
    assert search_checks(document.doc_id) == []
    assert validate_test_questions(None) == ()
    assert validate_test_questions([]) == ()


def test_one_miss_makes_every_row_warn(index, world, monkeypatch) -> None:
    document, article_index = prepare_indexed(index, world, make_pdf_bytes("verify-warn"), monkeypatch)
    questions = [
        {"question": "Điều 1 quy định gì?", "expected_article": "1"},
        {"question": "Điều 999 quy định gì?", "expected_article": "999"},
    ]

    run_stage_verify(document, article_index, index, questions=questions)

    rows = search_checks(document.doc_id)
    assert [(row["hit_after"], row["status"], row["summary_hits"], row["summary_total"]) for row in rows] == [
        (True, "warn", 1, 2),
        (False, "warn", 1, 2),
    ]


# --------------------------------------------------------------------------- #
# Article-count check
# --------------------------------------------------------------------------- #
def test_a_mismatch_without_an_exception_fails_with_the_diff(index, world, monkeypatch) -> None:
    document, article_index = prepare_indexed(index, world, make_pdf_bytes("verify-mismatch"), monkeypatch)

    with pytest.raises(IngestFailure) as info:
        run_stage_verify(
            document,
            synthetic_index(2),
            index,
            expectations={document.law_id: ArticleCount(3, 3, None)},
        )

    assert info.value.failure_code == ARTICLE_COUNT_MISMATCH
    assert info.value.detail == {
        "stage": "verify",
        "law_id": document.law_id,
        "expected": 3,
        "actual": 2,
        "missing": [3],
        "extra": [],
    }
    assert doc_event_rows(document.doc_id) == []
    assert search_checks(document.doc_id) == []


def test_non_numeric_article_ids_contribute_to_the_count_only(index, world, monkeypatch) -> None:
    document, article_index = prepare_indexed(index, world, make_pdf_bytes("verify-non-numeric"), monkeypatch)

    with pytest.raises(IngestFailure) as info:
        run_stage_verify(
            document,
            synthetic_index(3, ids=["1", "2", "phụ lục"]),
            index,
            expectations={document.law_id: ArticleCount(2, 2, None)},
        )

    assert info.value.failure_code == ARTICLE_COUNT_MISMATCH
    assert info.value.detail["expected"] == 2
    assert info.value.detail["actual"] == 3
    assert info.value.detail["missing"] == []
    assert info.value.detail["extra"] == []


def test_the_blds_exception_passes_and_records_its_diff(index, world, monkeypatch) -> None:
    document, _ = prepare_indexed(
        index,
        world,
        make_pdf_bytes("verify-blds"),
        monkeypatch,
        law_id="33/2005/QH11",
    )
    blds = synthetic_index(775)

    run_stage_verify(document, blds, index, expectations=load_expectations())

    event = doc_event_rows(document.doc_id, "article_count_check")[0]
    assert event["payload"] == {
        "law_id": "33/2005/QH11",
        "expected": 777,
        "actual": 775,
        "missing": [776, 777],
        "extra": [],
        "exception_reason": "source-PDF defect",
        "result": "exception",
    }
    assert document_row(document.doc_id)["status"] == "processing"


def test_the_283_exception_with_equal_counts_passes_and_records_its_reason(
    index, world, monkeypatch
) -> None:
    document, _ = prepare_indexed(
        index,
        world,
        make_pdf_bytes("verify-283"),
        monkeypatch,
        law_id="283/2026/NĐ-CP",
    )
    articles = synthetic_index(66)

    run_stage_verify(document, articles, index, expectations=load_expectations())

    event = doc_event_rows(document.doc_id, "article_count_check")[0]
    assert event["payload"] == {
        "law_id": "283/2026/NĐ-CP",
        "expected": 66,
        "actual": 66,
        "missing": [],
        "extra": [],
        "exception_reason": "Điều 17 and Điều 67 missing",
        "result": "pass",
    }
    assert document_row(document.doc_id)["status"] == "processing"


def test_a_law_id_absent_from_the_csv_fails_before_any_write(index, world, monkeypatch) -> None:
    document, article_index = prepare_indexed(index, world, make_pdf_bytes("verify-missing-expectation"), monkeypatch)

    with pytest.raises(IngestFailure) as info:
        run_stage_verify(document, article_index, index, expectations={})

    assert info.value.failure_code == EXPECTATION_MISSING
    assert info.value.detail["law_id"] == document.law_id
    assert info.value.detail["actual"] == 2
    assert doc_event_rows(document.doc_id) == []
    assert document_row(document.doc_id)["status"] == "processing"


# --------------------------------------------------------------------------- #
# Question validation and embedding
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "questions",
    [
        {"question": "q", "expected_article": "1"},
        ["not-an-object"],
        [{"question": "   ", "expected_article": "1"}],
        [{"question": 7, "expected_article": "1"}],
        [{"question": "q", "expected_article": ""}],
        [{"question": "q"}],
    ],
)
def test_malformed_test_questions_are_verify_failed(index, world, monkeypatch, questions) -> None:
    document, article_index = prepare_indexed(index, world, make_pdf_bytes("verify-malformed"), monkeypatch)

    with pytest.raises(IngestFailure) as info:
        run_stage_verify(document, article_index, index, questions=questions)

    assert info.value.failure_code == VERIFY_FAILED
    assert info.value.detail["stage"] == "verify"
    assert info.value.detail["phase"] == "test_questions"
    assert doc_event_rows(document.doc_id) == []


def test_a_question_embed_failure_is_verify_failed(index, world, monkeypatch) -> None:
    document, article_index = prepare_indexed(index, world, make_pdf_bytes("verify-embed"), monkeypatch)

    with pytest.raises(IngestFailure) as info:
        run_stage_verify(
            document,
            article_index,
            index,
            questions=QUESTIONS,
            embedder=FakeEmbedder(DIMENSION, fail=True),
        )

    assert info.value.failure_code == VERIFY_FAILED
    assert info.value.detail["phase"] == "embed"
    assert info.value.detail["questions"] == 2
    assert doc_event_rows(document.doc_id) == []


# --------------------------------------------------------------------------- #
# Outage, skip and replacement
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(("fail_on", "phase"), [(1, "before"), (2, "after")])
def test_a_search_outage_is_search_index_unavailable_for_both_phases(
    index, world, monkeypatch, fail_on, phase
) -> None:
    document, article_index = prepare_indexed(index, world, make_pdf_bytes(f"verify-outage-{phase}"), monkeypatch)
    outage = OutageIndex(index, fail_on)

    with pytest.raises(IngestFailure) as info:
        run_stage_verify(document, article_index, outage, questions=[QUESTIONS[0]])

    assert info.value.failure_code == SEARCH_INDEX_UNAVAILABLE
    assert info.value.detail["phase"] == phase
    assert info.value.detail["question_index"] == 1
    assert doc_event_rows(document.doc_id) == []
    assert search_checks(document.doc_id) == []


def test_a_verify_rerun_replaces_the_rows_and_the_event(index, world, monkeypatch) -> None:
    document, article_index = prepare_indexed(index, world, make_pdf_bytes("verify-rerun"), monkeypatch)
    run_stage_verify(document, article_index, index, questions=QUESTIONS)
    first_rows = search_checks(document.doc_id)
    first_events = doc_event_rows(document.doc_id, "article_count_check")

    run_stage_verify(document, article_index, index, questions=[QUESTIONS[0]])

    rows = search_checks(document.doc_id)
    assert len(rows) == 1 and rows[0]["question"] == QUESTIONS[0]["question"]
    assert rows[0]["check_id"] not in {row["check_id"] for row in first_rows}
    events = doc_event_rows(document.doc_id, "article_count_check")
    assert len(events) == 1
    assert events[0]["event_id"] not in {event["event_id"] for event in first_events}


def test_a_ready_document_skips_verify_and_preserves_the_committed_rows(index, world, monkeypatch) -> None:
    document, article_index = prepare_indexed(index, world, make_pdf_bytes("verify-skip"), monkeypatch)
    run_stage_verify(document, article_index, index, questions=QUESTIONS)
    run_stage_ready(document, index)
    before_rows = search_checks(document.doc_id)
    before_events = doc_event_rows(document.doc_id, "article_count_check")
    assert document_row(document.doc_id)["status"] == "ready"

    run_stage_verify(
        document,
        synthetic_index(999),
        index,
        questions=[{"question": "khác", "expected_article": "999"}],
        expectations={},
    )

    assert search_checks(document.doc_id) == before_rows
    assert doc_event_rows(document.doc_id, "article_count_check") == before_events
    assert point_count(index) == 2


def test_verify_on_a_missing_document_is_document_not_found(conn, index) -> None:
    document = IngestDocument(
        doc_id=uuid.uuid4(),
        title="Luật thử nghiệm",
        law_id="ING-missing",
        domain="dan_su",
        effective_date=date(2015, 7, 1),
        expiry_date=None,
        content_hash="",
    )

    with pytest.raises(IngestFailure) as info:
        run_stage_verify(document, synthetic_index(0), index, questions=[])

    assert info.value.failure_code == DOCUMENT_NOT_FOUND
    assert info.value.detail["stage"] == "verify"
