"""Cleanup on failure: every stage, the ownership guard and crash-safety (AC 10, 15)."""

from __future__ import annotations

from contextlib import contextmanager

import psycopg
import pytest

from adapters.object_store.fake import FakeObjectStore
from rag.ingest import stages, worker
from rag.ingest.parse import NO_TEXT_LAYER, IngestFailure
from rag.ingest.stages import (
    CHUNK_FAILED,
    DOCUMENT_NOT_FOUND,
    EMBED_FAILED,
    INDEX_FAILED,
    OBJECT_STORE_UNAVAILABLE,
    PARSE_ERROR,
    PERSIST_FAILED,
    READY_FAILED,
    TOKENIZE_FAILED,
    VERIFY_FAILED,
)

from test_worker_smoke import (  # noqa: F401 - fixtures
    COLLECTION,
    DATABASE_URL,
    chunks,
    chunk_terms,
    conn,
    doc_event_rows,
    document_exists,
    index,
    job_row,
    job_rows,
    make_pdf_bytes,
    point_count,
    public_schema,
    run_worker,
    search_checks,
    seed_point,
    world,
)

STAGE_CASES = [
    ("fetch", "run_fetch", OBJECT_STORE_UNAVAILABLE, "fetch"),
    ("gate", "run_parse", NO_TEXT_LAYER, "gate"),
    ("parse", "run_parse", PARSE_ERROR, "parse"),
    ("chunk", "run_chunk", CHUNK_FAILED, "chunk"),
    ("tokenize", "run_tokenize", TOKENIZE_FAILED, "tokenize"),
    ("embed", "run_embed", EMBED_FAILED, "embed"),
    ("persist", "run_persist", PERSIST_FAILED, "persist"),
    ("index", "run_index", INDEX_FAILED, "index"),
    ("verify", "run_verify", VERIFY_FAILED, "verify"),
    ("ready", "run_ready", READY_FAILED, "ready"),
]


def make_store(doc_id, pdf) -> FakeObjectStore:
    return FakeObjectStore(contents={f"documents/{doc_id}.pdf": pdf})


def raise_failure(code: str):
    def boom(*args, **kwargs):
        raise IngestFailure(code, "cleanup test failure", {})

    return boom


# --------------------------------------------------------------------------- #
# Every handled stage failure cleans the document away before the terminal mark
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("case", "patched", "code", "stage"),
    STAGE_CASES,
    ids=[case for case, *_ in STAGE_CASES],
)
def test_a_handled_failure_at_every_stage_leaves_only_the_failed_job(
    index, world, monkeypatch, case, patched, code, stage
) -> None:
    pdf = make_pdf_bytes(f"cleanup-{case}")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)
    store = make_store(doc_id, pdf)
    monkeypatch.setattr(worker, patched, raise_failure(code))

    assert run_worker(doc_id, pdf, index=index, store=store) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == ("failed", stage, code)
    assert row["detail"]["reason"] == "cleanup test failure"
    assert len(job_rows(doc_id)) == 1

    assert not document_exists(doc_id)
    assert chunks(doc_id) == []
    assert chunk_terms(doc_id) == []
    assert search_checks(doc_id) == []
    assert doc_event_rows(doc_id) == []
    assert point_count(index) == 0
    assert store.removed == [f"documents/{doc_id}.pdf"]


# --------------------------------------------------------------------------- #
# Ownership guard: a zombie or a committed document deletes nothing
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("job_state", "job_attempts", "doc_status", "call_attempts", "reason"),
    [
        ("done", 1, "processing", 1, "completed row"),
        ("running", 2, "processing", 1, "stale attempts"),
        ("running", 1, "ready", 1, "committed document"),
    ],
    ids=["completed_row", "stale_attempts", "ready_document"],
)
def test_cleanup_skips_work_it_does_not_own(
    index, world, job_state, job_attempts, doc_status, call_attempts, reason
) -> None:
    pdf = make_pdf_bytes(f"cleanup-guard-{reason}")
    doc_id = world.document(pdf=pdf, status=doc_status)
    job_id = world.job(doc_id, state=job_state, attempts=job_attempts)
    store = make_store(doc_id, pdf)
    seed_point(index, doc_id=doc_id, law_id=f"ING-{doc_id}")

    stages.run_cleanup(
        psycopg.connect, DATABASE_URL, job_id, call_attempts, index, store, COLLECTION
    )

    assert document_exists(doc_id)
    assert point_count(index) == 1
    assert store.removed == []
    assert job_row(job_id)["state"] == job_state


# --------------------------------------------------------------------------- #
# BH-9: a DB-block failure must keep the Storage object for the retry
# --------------------------------------------------------------------------- #
class FailOnSecondOpen:
    """The state read succeeds; the row-delete transaction cannot open."""

    def __init__(self) -> None:
        self.calls = 0

    @contextmanager
    def __call__(self, dsn):
        self.calls += 1
        if self.calls == 2:
            raise RuntimeError("injected: database gone after the point delete")
        with psycopg.connect(dsn) as db:
            yield db


def test_a_row_delete_failure_keeps_the_storage_object(index, world, capsys) -> None:
    pdf = make_pdf_bytes("cleanup-bh9")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id, state="running", attempts=1)
    store = make_store(doc_id, pdf)
    seed_point(index, doc_id=doc_id, law_id=f"ING-{doc_id}")

    stages.run_cleanup(
        FailOnSecondOpen(), DATABASE_URL, job_id, 1, index, store, COLLECTION
    )

    assert point_count(index) == 0
    assert document_exists(doc_id)
    assert store.removed == []
    assert "cleanup: cannot delete rows for" in capsys.readouterr().err


# --------------------------------------------------------------------------- #
# CLEANUP_FAILURE: a Storage error never changes the original failure code
# --------------------------------------------------------------------------- #
class BrokenStorage(FakeObjectStore):
    def remove(self, paths) -> None:
        raise RuntimeError("storage outage")


def test_a_storage_removal_error_keeps_the_original_failure_code(
    index, world, monkeypatch, capsys
) -> None:
    pdf = make_pdf_bytes("cleanup-storage-error")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)
    store = BrokenStorage(contents={f"documents/{doc_id}.pdf": pdf})
    monkeypatch.setattr(worker, "run_verify", raise_failure(VERIFY_FAILED))

    assert run_worker(doc_id, pdf, index=index, store=store) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == (
        "failed",
        "verify",
        VERIFY_FAILED,
    )
    assert not document_exists(doc_id)
    assert store.removed == []
    assert "cleanup: cannot remove stored object" in capsys.readouterr().err


# --------------------------------------------------------------------------- #
# INFRA_ERROR: an unexpected exception cleans up, then exits 1 with the row running
# --------------------------------------------------------------------------- #
def test_an_infrastructure_error_mid_stage_exits_one_and_still_cleans_up(
    index, world, monkeypatch
) -> None:
    pdf = make_pdf_bytes("cleanup-infrastructure")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)
    store = make_store(doc_id, pdf)

    def boom(*args, **kwargs):
        raise RuntimeError("injected infrastructure failure")

    monkeypatch.setattr(worker, "run_verify", boom)

    assert run_worker(doc_id, pdf, index=index, store=store) == 1

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == ("running", "verify", None)
    assert row["attempts"] == 1
    assert not document_exists(doc_id)
    assert chunks(doc_id) == []
    assert chunk_terms(doc_id) == []
    assert search_checks(doc_id) == []
    assert doc_event_rows(doc_id) == []
    assert point_count(index) == 0
    assert store.removed == [f"documents/{doc_id}.pdf"]


# --------------------------------------------------------------------------- #
# CLEANUP_BEFORE_MARK: cleanup observes the row still running, and a crash in it
# must leave the row running (reclaimable) rather than failed
# --------------------------------------------------------------------------- #
def test_cleanup_runs_before_the_failed_mark_and_a_crash_leaves_the_row_running(
    index, world, monkeypatch
) -> None:
    pdf = make_pdf_bytes("cleanup-before-mark")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)
    store = make_store(doc_id, pdf)
    observed: list[str] = []

    def spy(*args, **kwargs):
        observed.append(job_row(job_id)["state"])
        raise RuntimeError("injected cleanup crash")

    monkeypatch.setattr(worker, "run_verify", raise_failure(VERIFY_FAILED))
    monkeypatch.setattr(worker, "run_cleanup", spy)

    assert run_worker(doc_id, pdf, index=index, store=store) == 1

    assert observed == ["running"]
    row = job_row(job_id)
    assert (row["state"], row["failure_code"]) == ("running", None)
    assert document_exists(doc_id)


# --------------------------------------------------------------------------- #
# RECLAIM_AFTER_CLEANUP: a mid-cleanup crash leaves a reclaimable row
# --------------------------------------------------------------------------- #
def test_a_row_reclaimed_after_a_mid_cleanup_crash_fails_document_not_found(index, world) -> None:
    pdf = make_pdf_bytes("cleanup-reclaim")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id, state="running", attempts=1)
    store = make_store(doc_id, pdf)
    seed_point(index, doc_id=doc_id, law_id=f"ING-{doc_id}")

    stages.run_cleanup(psycopg.connect, DATABASE_URL, job_id, 1, index, store, COLLECTION)
    assert not document_exists(doc_id)
    with psycopg.connect(DATABASE_URL, autocommit=True) as db:
        db.execute(
            "UPDATE public.ingest_jobs SET lease_expires_at = now() - interval '1 second' "
            "WHERE job_id = %s",
            (job_id,),
        )

    assert run_worker(doc_id, pdf, index=index, store=store) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"], row["attempts"]) == (
        "failed",
        "fetch",
        DOCUMENT_NOT_FOUND,
        2,
    )
    assert store.removed == [f"documents/{doc_id}.pdf"]
