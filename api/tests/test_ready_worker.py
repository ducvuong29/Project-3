"""Worker-level ready: crash convergence, committed replacements, sync check (AC 11-16)."""

from __future__ import annotations

import importlib.util
import json
import uuid
from contextlib import nullcontext
from datetime import date
from pathlib import Path

import psycopg

from adapters.object_store.fake import FakeObjectStore
from rag.ingest import stages, worker
from rag.ingest.stages import READY_FAILED, REPLACEMENT_TARGET_INVALID

from test_worker_smoke import (  # noqa: F401 - fixtures
    COLLECTION,
    DATABASE_URL,
    chunks,
    chunk_terms,
    conn,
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
    seed_point,
    world,
)

ROOT = Path(__file__).resolve().parents[2]
QUESTIONS = [
    {"question": "Điều 1 quy định gì?", "expected_article": "1"},
    {"question": "Điều 2 quy định gì?", "expected_article": "2"},
]


class FlakyDeleteIndex:
    def __init__(self, inner) -> None:
        self.inner = inner
        self.fail_delete = True

    def delete(self, collection, *, ids=None, doc_id=None) -> None:
        if self.fail_delete and ids is None:
            self.fail_delete = False
            raise RuntimeError("injected after the replacement commit")
        self.inner.delete(collection, ids=ids, doc_id=doc_id)

    def __getattr__(self, name):
        return getattr(self.inner, name)


def make_store(doc_id, pdf) -> FakeObjectStore:
    return FakeObjectStore(contents={f"documents/{doc_id}.pdf": pdf})


def expire_lease(job_id: uuid.UUID) -> None:
    with psycopg.connect(DATABASE_URL, autocommit=True) as db:
        db.execute(
            "UPDATE public.ingest_jobs SET lease_expires_at = now() - interval '1 second' "
            "WHERE job_id = %s",
            (job_id,),
        )


def load_cli(name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_cli", ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --------------------------------------------------------------------------- #
# Plain upload
# --------------------------------------------------------------------------- #
def test_plain_ready_records_the_upload_actor_and_keeps_uploaded_at(index, world) -> None:
    pdf = make_pdf_bytes("ready-worker-plain")
    doc_id = world.document(pdf=pdf, uploaded_by="operator-9")
    job_id = world.job(doc_id)
    before = document_row(doc_id)

    assert run_worker(doc_id, pdf, index=index) == 0

    assert job_row(job_id)["state"] == "done"
    after = document_row(doc_id)
    assert (after["status"], after["uploaded_by"]) == ("ready", "operator-9")
    assert after["uploaded_at"] == before["uploaded_at"]
    events = doc_event_rows(doc_id, "upload")
    assert [(event["actor"], event["payload"]) for event in events] == [("operator-9", {})]


def test_a_crash_before_the_plain_status_transaction_converges_on_retry(index, world, monkeypatch) -> None:
    """FAILURE_BEFORE_READY_TX: points flipped, process died before the transaction."""
    pdf = make_pdf_bytes("ready-worker-before-tx")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id, test_questions=QUESTIONS)
    store = make_store(doc_id, pdf)
    real_insert = stages._insert_event
    real_cleanup = worker.run_cleanup

    def boom(conn, doc_id, event_type, actor, payload=None):
        if event_type == "upload":
            raise RuntimeError("simulated process death before the status transaction")
        return real_insert(conn, doc_id, event_type, actor, payload)

    monkeypatch.setattr(stages, "_insert_event", boom)
    monkeypatch.setattr(worker, "run_cleanup", lambda *args, **kwargs: None)  # the process died

    assert run_worker(doc_id, pdf, index=index, store=store) == 1

    failed = job_row(job_id)
    # The row keeps the last committed mark ("verify": the ready mark is the final done mark).
    assert (failed["state"], failed["stage"], failed["attempts"]) == ("running", "verify", 1)
    assert document_row(doc_id)["status"] == "processing"
    assert doc_event_rows(doc_id, "upload") == []
    assert point_count(index) == 2

    monkeypatch.setattr(stages, "_insert_event", real_insert)
    monkeypatch.setattr(worker, "run_cleanup", real_cleanup)
    expire_lease(job_id)

    assert run_worker(doc_id, pdf, index=index, store=store) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["attempts"]) == ("done", "ready", 2)
    assert document_row(doc_id)["status"] == "ready"
    assert len(doc_event_rows(doc_id, "upload")) == 1
    assert len(doc_event_rows(doc_id, "article_count_check")) == 1
    assert len(search_checks(doc_id)) == 2
    assert point_count(index) == 2


# --------------------------------------------------------------------------- #
# Replacement
# --------------------------------------------------------------------------- #
def test_a_post_commit_replacement_failure_converges_without_duplicates(index, world) -> None:
    """POST_COMMIT_FAILURE: the transaction landed; cleanup must not delete the new doc."""
    law_id = f"REPL-{uuid.uuid4()}"
    old_doc = world.document(law_id=law_id, status="ready")
    pdf = make_pdf_bytes("ready-worker-post-commit")
    doc_id = world.document(pdf=pdf, law_id=law_id)
    job_id = world.job(doc_id, replaces_doc_id=old_doc, test_questions=QUESTIONS)
    store = make_store(doc_id, pdf)
    seed_point(index, doc_id=old_doc, law_id=law_id)
    flaky = FlakyDeleteIndex(index)

    assert run_worker(doc_id, pdf, index=flaky, store=store) == 1

    assert job_row(job_id)["state"] == "running"
    after_crash = document_row(doc_id)
    assert after_crash["status"] == "ready"  # the committed replacement survived cleanup
    assert document_row(old_doc)["status"] == "replaced"
    assert [event["event_type"] for event in doc_event_rows(doc_id)] == [
        "article_count_check",
        "upload",
        "replace",
    ]
    assert point_count(index) == 3  # two new points + the old retired point

    expire_lease(job_id)
    assert run_worker(doc_id, pdf, index=flaky, store=store) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["attempts"]) == ("done", "ready", 2)
    assert document_row(doc_id)["status"] == "ready"
    assert document_row(old_doc)["status"] == "replaced"
    assert [event["event_type"] for event in doc_event_rows(doc_id)] == [
        "article_count_check",
        "upload",
        "replace",
    ]
    assert len(doc_event_rows(doc_id, "article_count_check")) == 1
    assert len(search_checks(doc_id)) == 2
    assert point_count(index) == 2
    assert {payload["lifecycle"] for payload in index.scan_payloads(COLLECTION, doc_id=doc_id).values()} == {
        "ready"
    }
    assert index.scan_payloads(COLLECTION, doc_id=old_doc) == {}


def test_a_soft_deleted_replacement_target_fails_and_leaves_the_old_row(index, world, conn) -> None:
    law_id = f"REPL-{uuid.uuid4()}"
    old_doc = world.document(law_id=law_id, status="ready")
    conn.execute(
        "UPDATE public.documents SET deleted_at = now() WHERE doc_id = %s", (old_doc,)
    )
    pdf = make_pdf_bytes("ready-worker-soft-deleted")
    doc_id = world.document(pdf=pdf, law_id=law_id)
    job_id = world.job(doc_id, replaces_doc_id=old_doc)
    store = make_store(doc_id, pdf)

    assert run_worker(doc_id, pdf, index=index, store=store) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == (
        "failed",
        "ready",
        REPLACEMENT_TARGET_INVALID,
    )
    assert row["detail"]["cause"] == "deleted"
    old = document_row(old_doc)
    assert old["status"] == "ready" and old["deleted_at"] is not None
    assert not document_exists(doc_id)
    assert chunks(doc_id) == [] and chunk_terms(doc_id) == []
    assert point_count(index) == 0
    assert store.removed == [f"documents/{doc_id}.pdf"]


def test_a_replacement_job_reaching_ready_records_the_replace_event(index, world) -> None:
    law_id = f"REPL-{uuid.uuid4()}"
    old_doc = world.document(law_id=law_id, status="ready", uploaded_by="operator-1")
    pdf = make_pdf_bytes("ready-worker-replacement")
    doc_id = world.document(pdf=pdf, law_id=law_id, uploaded_by="operator-2")
    job_id = world.job(doc_id, replaces_doc_id=old_doc)

    assert run_worker(doc_id, pdf, index=index) == 0

    assert job_row(job_id)["state"] == "done"
    assert document_row(old_doc)["status"] == "replaced"
    assert document_row(doc_id)["status"] == "ready"
    assert document_row(old_doc)["uploaded_by"] == "operator-1"
    events = [event for event in doc_event_rows(doc_id) if event["event_type"] != "article_count_check"]
    assert [(event["event_type"], event["actor"]) for event in events] == [
        ("upload", "operator-2"),
        ("replace", "operator-2"),
    ]
    assert events[1]["payload"] == {"replaces_doc_id": str(old_doc)}


# --------------------------------------------------------------------------- #
# Succession and conflicting intent
# --------------------------------------------------------------------------- #
def test_a_succession_job_updates_the_old_document_and_keeps_both_ready(index, world) -> None:
    old_doc = world.document(law_id="OLD/LAW", status="ready")
    pdf = make_pdf_bytes("ready-worker-succession")
    doc_id = world.document(pdf=pdf, law_id="NEW/LAW")
    job_id = world.job(
        doc_id, succeeds_law_id="OLD/LAW", succeeds_expiry_date=date(2025, 12, 31)
    )

    assert run_worker(doc_id, pdf, index=index) == 0

    assert job_row(job_id)["state"] == "done"
    old = document_row(old_doc)
    assert (old["status"], old["replaced_by"], old["expiry_date"]) == (
        "ready",
        "NEW/LAW",
        date(2025, 12, 31),
    )
    assert document_row(doc_id)["status"] == "ready"
    assert len(doc_event_rows(doc_id, "upload")) == 1


def test_conflicting_replacement_and_succession_intents_fail_ready_and_clean_up(index, world) -> None:
    old_doc = world.document(law_id="OLD/LAW", status="ready")
    pdf = make_pdf_bytes("ready-worker-conflict")
    doc_id = world.document(pdf=pdf, law_id="NEW/LAW")
    job_id = world.job(
        doc_id,
        replaces_doc_id=old_doc,
        succeeds_law_id="OLD/LAW",
        succeeds_expiry_date=date(2025, 12, 31),
    )
    store = make_store(doc_id, pdf)

    assert run_worker(doc_id, pdf, index=index, store=store) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == (
        "failed",
        "ready",
        READY_FAILED,
    )
    assert row["detail"]["cause"] == "conflicting_intent"
    assert document_row(old_doc)["status"] == "ready"
    assert not document_exists(doc_id)
    assert store.removed == [f"documents/{doc_id}.pdf"]


# --------------------------------------------------------------------------- #
# Sync check after ready
# --------------------------------------------------------------------------- #
def test_sync_check_doc_id_exits_zero_after_ready(index, world, conn, capsys) -> None:
    pdf = make_pdf_bytes("ready-worker-sync")
    doc_id = world.document(pdf=pdf)
    world.job(doc_id)
    assert run_worker(doc_id, pdf, index=index) == 0

    cli = load_cli("sync_check")
    env = {
        "QDRANT_URL": "http://qdrant.invalid",
        "DATABASE_URL": DATABASE_URL,
        "APP_ENV": "test",
    }
    code = cli.main(
        ["--version", "test", "--doc-id", str(doc_id)],
        env,
        make_index=lambda url, key: index,
        open_db=lambda dsn: nullcontext(conn),
    )

    assert code == 0
    assert json.loads(capsys.readouterr().out) == {
        "missing_in_index": [],
        "missing_in_supabase": [],
        "payload_mismatches": [],
        "count_delta": 0,
    }
