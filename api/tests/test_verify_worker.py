"""Worker-level verify: outcomes, cleanup and the pinned failure codes (AC 5-10)."""

from __future__ import annotations

from datetime import date

import pytest

from adapters.object_store.fake import FakeObjectStore
from rag.ingest import worker
from rag.ingest.expectations import ArticleCount, load_expectations
from rag.ingest.parse import IngestFailure
from rag.ingest.stages import (
    ARTICLE_COUNT_MISMATCH,
    DOCUMENT_NOT_FOUND,
    EXPECTATION_MISSING,
    READY_FAILED,
    REPLACEMENT_TARGET_INVALID,
    SEARCH_INDEX_UNAVAILABLE,
    VERIFY_FAILED,
)
from rag.ports import SearchIndexUnavailable

from test_worker_smoke import (  # noqa: F401 - fixtures
    chunks,
    chunk_terms,
    conn,
    corpus_row,
    doc_event_rows,
    document_exists,
    document_row,
    index,
    job_row,
    make_pdf_bytes,
    point_count,
    public_schema,
    run_worker,
    search_checks,
    world,
)

QUESTIONS = [
    {"question": "Điều 1 quy định gì?", "expected_article": "1"},
    {"question": "Điều 2 quy định gì?", "expected_article": "2"},
]
WARN_QUESTIONS = [
    {"question": "Điều 1 quy định gì?", "expected_article": "1"},
    {"question": "Điều 999 quy định gì?", "expected_article": "999"},
]


class OutageIndex:
    """Delegating outage (V-1): works over both the in-memory fake and CI's real Qdrant."""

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


def make_store(doc_id, pdf) -> FakeObjectStore:
    return FakeObjectStore(contents={f"documents/{doc_id}.pdf": pdf})


def assert_cleaned(doc_id, store: FakeObjectStore, index) -> None:
    assert not document_exists(doc_id)
    assert chunks(doc_id) == []
    assert chunk_terms(doc_id) == []
    assert search_checks(doc_id) == []
    assert doc_event_rows(doc_id) == []
    assert point_count(index) == 0
    assert store.removed == [f"documents/{doc_id}.pdf"]


# --------------------------------------------------------------------------- #
# HAPPY_PATH / warn
# --------------------------------------------------------------------------- #
def test_a_two_question_job_reaches_ready_with_a_stable_badge(index, world) -> None:
    pdf = make_pdf_bytes("verify-worker-happy")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id, test_questions=QUESTIONS)

    assert run_worker(doc_id, pdf, index=index) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["progress"]) == ("done", "ready", 100)
    assert row["failure_code"] is None
    assert document_row(doc_id)["status"] == "ready"
    assert len(doc_event_rows(doc_id, "article_count_check")) == 1
    assert len(doc_event_rows(doc_id, "upload")) == 1
    rows = search_checks(doc_id)
    assert [(r["status"], r["summary_hits"], r["summary_total"], r["hit_after"]) for r in rows] == [
        ("stable", 2, 2, True),
        ("stable", 2, 2, True),
    ]


def test_verify_questions_are_embedded_with_the_configured_query_prefix(index, world) -> None:
    """run_job must hand models_config.query_prefix to run_verify (queries only, never chunks)."""
    from adapters.embed.fake import FakeEmbedder
    from config.models import load_models_config

    config = load_models_config()
    assert config.query_prefix  # the shipped pin carries the Qwen instruction prefix

    class Recording(FakeEmbedder):
        def __init__(self) -> None:
            super().__init__(config.dimension)
            self.texts: list[str] = []

        def embed(self, texts):
            self.texts.extend(texts)
            return super().embed(texts)

    pdf = make_pdf_bytes("verify-worker-prefix")
    doc_id = world.document(pdf=pdf)
    world.job(doc_id, test_questions=QUESTIONS)
    embedder = Recording()

    assert run_worker(doc_id, pdf, index=index, embedder=embedder) == 0

    asked = [q["question"] for q in QUESTIONS]
    prefixed = [t for t in embedder.texts if t.startswith(config.query_prefix)]
    assert prefixed == [config.query_prefix + q for q in asked]
    assert not any(t in asked for t in embedder.texts)


def test_a_warn_badge_does_not_block_ready(index, world) -> None:
    pdf = make_pdf_bytes("verify-worker-warn")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id, test_questions=WARN_QUESTIONS)

    assert run_worker(doc_id, pdf, index=index) == 0

    assert job_row(job_id)["state"] == "done"
    assert document_row(doc_id)["status"] == "ready"
    rows = search_checks(doc_id)
    assert [(r["status"], r["summary_hits"], r["summary_total"]) for r in rows] == [
        ("warn", 1, 2),
        ("warn", 1, 2),
    ]


# --------------------------------------------------------------------------- #
# Failure codes and cleanup
# --------------------------------------------------------------------------- #
def test_an_expectation_missing_job_fails_verify_and_cleans_up(index, world) -> None:
    pdf = make_pdf_bytes("verify-worker-expectation")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)
    store = make_store(doc_id, pdf)

    assert run_worker(doc_id, pdf, index=index, store=store, expectations={}) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == (
        "failed",
        "verify",
        EXPECTATION_MISSING,
    )
    assert row["detail"]["law_id"] == f"ING-{doc_id}"
    assert row["detail"]["actual"] == 2
    # Cleanup leaves corpus_versions untouched (2.3a fill-if-zero only, accepted).
    assert corpus_row("test", "article_bc", "word") is not None
    assert_cleaned(doc_id, store, index)


def test_an_article_count_mismatch_job_fails_with_the_diff_and_cleans_up(index, world) -> None:
    pdf = make_pdf_bytes("verify-worker-count")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)
    store = make_store(doc_id, pdf)

    assert (
        run_worker(
            doc_id,
            pdf,
            index=index,
            store=store,
            expectations={f"ING-{doc_id}": ArticleCount(3, 3, None)},
        )
        == 0
    )

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == (
        "failed",
        "verify",
        ARTICLE_COUNT_MISMATCH,
    )
    assert row["detail"]["expected"] == 3
    assert row["detail"]["actual"] == 2
    assert row["detail"]["missing"] == [3]
    assert row["detail"]["extra"] == []
    assert_cleaned(doc_id, store, index)


def test_a_real_format_law_id_joins_the_shipped_csv(index, world) -> None:
    """V-4: the CSV keys must match the 2.4/2.6a ``law_id`` format."""
    pdf = make_pdf_bytes("verify-worker-real-law-id")
    doc_id = world.document(pdf=pdf, law_id="91/2015/QH13")
    job_id = world.job(doc_id)
    store = make_store(doc_id, pdf)

    assert run_worker(doc_id, pdf, index=index, store=store, expectations=load_expectations()) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == (
        "failed",
        "verify",
        ARTICLE_COUNT_MISMATCH,
    )
    assert row["detail"]["law_id"] == "91/2015/QH13"
    assert row["detail"]["expected"] == 689
    assert row["detail"]["actual"] == 2
    assert_cleaned(doc_id, store, index)


def test_malformed_test_questions_fail_verify_and_clean_up(index, world) -> None:
    pdf = make_pdf_bytes("verify-worker-malformed")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id, test_questions=[{"question": "   ", "expected_article": "1"}])
    store = make_store(doc_id, pdf)

    assert run_worker(doc_id, pdf, index=index, store=store) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == (
        "failed",
        "verify",
        VERIFY_FAILED,
    )
    assert row["detail"]["phase"] == "test_questions"
    assert_cleaned(doc_id, store, index)


@pytest.mark.parametrize(("fail_on", "phase"), [(1, "before"), (2, "after")])
def test_a_search_outage_fails_search_index_unavailable_and_cleans_up(
    index, world, fail_on, phase
) -> None:
    pdf = make_pdf_bytes(f"verify-worker-outage-{phase}")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id, test_questions=[QUESTIONS[0]])
    store = make_store(doc_id, pdf)
    outage = OutageIndex(index, fail_on)

    assert run_worker(doc_id, pdf, index=outage, store=store) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == (
        "failed",
        "verify",
        SEARCH_INDEX_UNAVAILABLE,
    )
    assert row["detail"]["phase"] == phase
    assert_cleaned(doc_id, store, index)


def test_an_expiry_only_succession_pair_fails_verify(index, world) -> None:
    """BH-13/V-3: the DB CHECK permits the pair; code rejects it at verify entry."""
    pdf = make_pdf_bytes("verify-worker-incomplete-succession")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id, succeeds_expiry_date=date(2026, 1, 1))
    store = make_store(doc_id, pdf)

    assert run_worker(doc_id, pdf, index=index, store=store) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == (
        "failed",
        "verify",
        VERIFY_FAILED,
    )
    assert row["detail"]["phase"] == "succession"
    assert row["detail"]["cause"] == "incomplete_pair"
    assert_cleaned(doc_id, store, index)


def test_an_expiry_before_effective_succession_fails_verify(index, world) -> None:
    pdf = make_pdf_bytes("verify-worker-early-expiry")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(
        doc_id,
        succeeds_law_id="OLD/LAW",
        succeeds_expiry_date=date(2014, 1, 1),
    )
    store = make_store(doc_id, pdf)

    assert run_worker(doc_id, pdf, index=index, store=store) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == (
        "failed",
        "verify",
        VERIFY_FAILED,
    )
    assert row["detail"]["cause"] == "expiry_before_effective"
    assert_cleaned(doc_id, store, index)


def test_a_document_not_found_in_verify_keeps_the_verify_stage_and_cleans_up(
    index, world, monkeypatch
) -> None:
    pdf = make_pdf_bytes("verify-worker-document-not-found")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)
    store = make_store(doc_id, pdf)

    def gone(*args, **kwargs):
        raise IngestFailure(DOCUMENT_NOT_FOUND, "document vanished", {"stage": "verify"})

    monkeypatch.setattr(worker, "run_verify", gone)

    assert run_worker(doc_id, pdf, index=index, store=store) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == (
        "failed",
        "verify",
        DOCUMENT_NOT_FOUND,
    )
    assert row["detail"] == {"reason": "document vanished", "stage": "verify"}
    assert_cleaned(doc_id, store, index)


# --------------------------------------------------------------------------- #
# Progress and failure-stage mapping
# --------------------------------------------------------------------------- #
def test_the_progress_percentages_of_all_ten_stages_are_pinned() -> None:
    assert [(stage, worker._progress(stage)) for stage in worker.STAGES] == [
        ("fetch", 0),
        ("gate", 12),
        ("parse", 25),
        ("chunk", 37),
        ("tokenize", 50),
        ("embed", 62),
        ("persist", 75),
        ("index", 87),
        ("verify", 90),
        ("ready", 100),
    ]


@pytest.mark.parametrize(
    ("code", "detail", "stage"),
    [
        (DOCUMENT_NOT_FOUND, {"stage": "verify"}, "verify"),
        (DOCUMENT_NOT_FOUND, {"stage": "ready"}, "ready"),
        (DOCUMENT_NOT_FOUND, None, "fetch"),
        (DOCUMENT_NOT_FOUND, {"stage": "elsewhere"}, "fetch"),
        (EXPECTATION_MISSING, None, "verify"),
        (ARTICLE_COUNT_MISMATCH, None, "verify"),
        (SEARCH_INDEX_UNAVAILABLE, None, "verify"),
        (VERIFY_FAILED, None, "verify"),
        (READY_FAILED, None, "ready"),
        (REPLACEMENT_TARGET_INVALID, None, "ready"),
    ],
)
def test_failure_stage_mapping(code, detail, stage) -> None:
    assert worker._failure_stage(code, detail) == stage
