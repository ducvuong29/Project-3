"""Claim, lease reclaim, heartbeat and attempts fence against real Postgres (AC 1-2)."""

from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone

import psycopg
import pytest

from adapters.object_store.fake import FakeObjectStore
from adapters.search_index.fake import FakeSearchIndex
from config.ingest import IngestConfig
from rag.ingest import worker

from test_worker_smoke import (  # noqa: F401 - fixtures
    APP_ENV,
    COLLECTION,
    DATABASE_URL,
    TITLE,
    conn,
    index,
    job_row,
    job_rows,
    make_deps,
    make_pdf_bytes,
    public_schema,
    run_worker,
    world,
)


def wait_until(predicate, *, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.02)
    pytest.fail("condition was not met before the deadline")


def test_two_concurrent_claimers_get_different_rows_and_both_finish(world) -> None:
    pdf_a = make_pdf_bytes("claim-concurrent-a")
    pdf_b = make_pdf_bytes("claim-concurrent-b")
    doc_a = world.document(pdf=pdf_a)
    doc_b = world.document(pdf=pdf_b)
    pdfs = {doc_a: pdf_a, doc_b: pdf_b}
    queued = {world.job(doc_a), world.job(doc_b)}
    barrier = threading.Barrier(2)
    lock = threading.Lock()
    claimed: list[worker.Job] = []
    errors: list[BaseException] = []

    def claim() -> None:
        try:
            with psycopg.connect(DATABASE_URL, autocommit=True) as db:
                barrier.wait(timeout=10)
                job = worker.claim_next(db, 300)
            assert job is not None
            with lock:
                claimed.append(job)
        except BaseException as exc:  # noqa: BLE001 - surfaced in the main thread
            with lock:
                errors.append(exc)

    threads = [threading.Thread(target=claim) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    assert not errors, errors
    assert {job.job_id for job in claimed} == queued
    assert {job.doc_id for job in claimed} == {doc_a, doc_b}
    # Each claimed job runs to completion (run_job is sequential: local Qdrant is not
    # thread-safe, and the concurrency under test is the claim).
    for job in claimed:
        deps = make_deps(job.doc_id, pdfs[job.doc_id], index=FakeSearchIndex())
        worker.run_job(job, DATABASE_URL, deps, COLLECTION, APP_ENV)
    for job_id in queued:
        row = job_row(job_id)
        assert (row["state"], row["attempts"]) == ("done", 1)
    assert [row["state"] for row in job_rows(doc_a)] == ["done"]
    assert [row["state"] for row in job_rows(doc_b)] == ["done"]


def test_the_oldest_queued_row_is_claimed_first(conn, world) -> None:
    older = datetime(2024, 6, 1, tzinfo=timezone.utc)
    newer = datetime(2024, 6, 2, tzinfo=timezone.utc)
    doc_new = world.document()
    doc_old = world.document()
    job_new = world.job(doc_new, created_at=newer)
    job_old = world.job(doc_old, created_at=older)

    with psycopg.connect(DATABASE_URL, autocommit=True) as db:
        job = worker.claim_next(db, 300)

    assert job is not None
    assert job.job_id == job_old
    assert job.job_id != job_new
    assert job_row(job_old)["state"] == "running"


def test_a_stale_lease_is_reclaimed_and_attempts_increments(conn, world) -> None:
    doc_id = world.document()
    job_id = world.job(
        doc_id,
        state="running",
        attempts=1,
        lease_expires_at=datetime.now(timezone.utc) - timedelta(seconds=1),
    )

    with psycopg.connect(DATABASE_URL, autocommit=True) as db:
        job = worker.claim_next(db, 300)

    assert job is not None
    assert (job.job_id, job.attempts) == (job_id, 2)
    row = job_row(job_id)
    assert (row["state"], row["attempts"]) == ("running", 2)
    assert row["lease_expires_at"] > row["heartbeat_at"]


def test_a_live_lease_is_not_reclaimed(conn, world) -> None:
    doc_id = world.document()
    running = world.job(
        doc_id,
        state="running",
        attempts=1,
        lease_expires_at=datetime.now(timezone.utc) + timedelta(seconds=300),
    )

    with psycopg.connect(DATABASE_URL, autocommit=True) as db:
        job = worker.claim_next(db, 300)

    assert job is None
    assert job_row(running)["attempts"] == 1


def test_a_row_locked_by_another_transaction_is_skipped(conn, world) -> None:
    older = datetime(2024, 6, 1, tzinfo=timezone.utc)
    newer = datetime(2024, 6, 2, tzinfo=timezone.utc)
    doc_old = world.document()
    doc_new = world.document()
    world.job(doc_old, created_at=older)
    job_new = world.job(doc_new, created_at=newer)

    with psycopg.connect(DATABASE_URL) as holder, holder.transaction():
        holder.execute(
            "SELECT job_id FROM public.ingest_jobs WHERE state = 'queued' "
            "ORDER BY created_at LIMIT 1 FOR UPDATE"
        )
        with psycopg.connect(DATABASE_URL, autocommit=True) as claimer:
            claimer.execute("SET statement_timeout = '2s'")
            job = worker.claim_next(claimer, 300)

    assert job is not None
    assert job.job_id == job_new


def test_the_heartbeat_commits_while_a_stage_transaction_is_open(conn, world) -> None:
    doc_id = world.document()
    job_id = world.job(
        doc_id,
        state="running",
        attempts=1,
        lease_expires_at=datetime.now(timezone.utc) + timedelta(seconds=300),
    )
    before = job_row(job_id)
    heartbeat = worker.Heartbeat(psycopg.connect, DATABASE_URL, job_id, 0.05, 300, 1)

    with psycopg.connect(DATABASE_URL) as stage:
        # The stage connection holds an open, uncommitted write (a blocked stage).
        stage.execute(
            "UPDATE public.documents SET title_vi = 'HELD' WHERE doc_id = %s", (doc_id,)
        )
        with psycopg.connect(DATABASE_URL) as other:
            assert other.execute(
                "SELECT title_vi FROM public.documents WHERE doc_id = %s", (doc_id,)
            ).fetchone()[0] == TITLE
        heartbeat.start()
        try:
            wait_until(
                lambda: (row := job_row(job_id))["heartbeat_at"] is not None
                and row["updated_at"] > before["updated_at"]
            )
        finally:
            heartbeat.stop()
        assert heartbeat.last_error is None
        assert not heartbeat.is_alive()
        row = job_row(job_id)
        assert row["lease_expires_at"] > row["heartbeat_at"]
        stage.rollback()


def test_a_zombie_heartbeat_and_mark_with_the_old_attempts_value_are_rejected(conn, world) -> None:
    doc_id = world.document()
    job_id = world.job(
        doc_id,
        state="running",
        attempts=1,
        lease_expires_at=datetime.now(timezone.utc) - timedelta(seconds=1),
    )
    with psycopg.connect(DATABASE_URL, autocommit=True) as db:
        job = worker.claim_next(db, 300)
    assert job is not None and (job.job_id, job.attempts) == (job_id, 2)
    before = job_row(job_id)

    zombie = worker.Heartbeat(psycopg.connect, DATABASE_URL, job_id, 0.05, 300, 1)
    zombie.beat()
    assert zombie.last_error is None
    assert job_row(job_id) == before

    with psycopg.connect(DATABASE_URL, autocommit=True) as db:
        assert worker._mark(db, job_id, {"progress": 50}, 1) is False
    assert job_row(job_id)["progress"] == before["progress"]

    with psycopg.connect(DATABASE_URL, autocommit=True) as db:
        assert worker._mark(db, job_id, {"progress": 50}, 2) is True
    assert job_row(job_id)["progress"] == 50


class SlowStore(FakeObjectStore):
    def __init__(self, delay: float, **kwargs) -> None:
        super().__init__(**kwargs)
        self.delay = delay

    def download(self, path: str) -> bytes:
        time.sleep(self.delay)
        return super().download(path)


def test_run_job_beats_and_publishes_intermediate_progress(index, world) -> None:
    pdf = make_pdf_bytes("heartbeat-run")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)
    deps = make_deps(
        doc_id,
        pdf,
        index=index,
        store=SlowStore(3.0, contents={f"documents/{doc_id}.pdf": pdf}),
        # IngestConfig requires integer timings (the strict YAML contract); the store is
        # slowed past one beat period so the heartbeat thread must fire mid-job.
        ingest_config=IngestConfig(heartbeat_seconds=1, lease_seconds=2),
    )
    results: list[int] = []
    errors: list[BaseException] = []

    def run() -> None:
        try:
            results.append(
                worker.main([], environ={"APP_ENV": APP_ENV, "DATABASE_URL": DATABASE_URL}, deps=deps)
            )
        except BaseException as exc:  # noqa: BLE001 - surfaced in the main thread
            errors.append(exc)

    thread = threading.Thread(target=run)
    thread.start()
    try:
        wait_until(lambda: job_row(job_id)["state"] == "running")
        claimed_heartbeat = job_row(job_id)["heartbeat_at"]
        wait_until(lambda: job_row(job_id)["progress"] == 0)
        wait_until(lambda: job_row(job_id)["heartbeat_at"] > claimed_heartbeat)
        row = job_row(job_id)
    finally:
        thread.join(timeout=60)

    assert not thread.is_alive(), "the worker did not return"
    assert not errors, errors
    assert results == [0]
    # The fetch stage is blocked in the store: the heartbeat renewed the lease and the
    # intermediate fetch/progress-0 mark was visible while the job was still running.
    assert (row["state"], row["stage"], row["progress"]) == ("running", "fetch", 0)
    assert row["heartbeat_at"] > claimed_heartbeat
    assert row["lease_expires_at"] > row["heartbeat_at"]
    assert job_row(job_id)["state"] == "done"


def test_a_killed_workers_row_is_reclaimed_and_run_to_done(index, world) -> None:
    pdf = make_pdf_bytes("claim-kill")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(
        doc_id,
        state="running",
        attempts=1,
        lease_expires_at=datetime.now(timezone.utc) - timedelta(seconds=1),
    )

    assert run_worker(doc_id, pdf, index=index) == 0

    rows = job_rows(doc_id)
    assert len(rows) == 1
    assert (rows[0]["state"], rows[0]["attempts"]) == ("done", 2)
    assert job_row(job_id)["state"] == "done"
