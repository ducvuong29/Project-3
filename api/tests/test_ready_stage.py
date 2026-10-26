"""Ready stage: order, replacement/succession transactions, retry idempotence (AC 11-14)."""

from __future__ import annotations

import uuid
from datetime import date

import psycopg
import pytest

from rag.ingest import stages
from rag.ingest.parse import IngestFailure
from rag.ingest.stages import (
    DOCUMENT_NOT_FOUND,
    READY_FAILED,
    REPLACEMENT_TARGET_INVALID,
    IngestDocument,
    run_ready,
)

from test_worker_smoke import (  # noqa: F401 - fixtures
    COLLECTION,
    DATABASE_URL,
    conn,
    doc_event_rows,
    document_row,
    index,
    make_pdf_bytes,
    prepare_indexed,
    public_schema,
    search_checks,
    seed_point,
    world,
)


def status_of(doc_id: uuid.UUID) -> str | None:
    with psycopg.connect(DATABASE_URL) as db:
        row = db.execute(
            "SELECT status FROM public.documents WHERE doc_id = %s", (doc_id,)
        ).fetchone()
    return row[0] if row is not None else None


def stage_ready(document: IngestDocument, index, **kwargs) -> None:
    with psycopg.connect(DATABASE_URL) as db:
        run_ready(db, index, COLLECTION, document, **kwargs)


def lifecycles(index, doc_id: uuid.UUID) -> set[str]:
    return {
        payload["lifecycle"]
        for payload in index.scan_payloads(COLLECTION, doc_id=doc_id).values()
    }


class ReadyOrderSpy:
    """Records each point operation and the committed status it observed."""

    def __init__(self, inner) -> None:
        self.inner = inner
        self.calls: list[tuple] = []

    def set_lifecycle(self, collection, lifecycle, *, doc_id=None, ids=None) -> None:
        self.calls.append(("set_lifecycle", lifecycle, doc_id, status_of(doc_id)))
        self.inner.set_lifecycle(collection, lifecycle, doc_id=doc_id, ids=ids)

    def delete(self, collection, *, ids=None, doc_id=None) -> None:
        self.calls.append(("delete", None, doc_id, status_of(doc_id)))
        self.inner.delete(collection, ids=ids, doc_id=doc_id)

    def __getattr__(self, name):
        return getattr(self.inner, name)


class BrokenPoints:
    def __init__(self, inner) -> None:
        self.inner = inner

    def set_lifecycle(self, collection, lifecycle, *, doc_id=None, ids=None) -> None:
        raise ValueError("scripted point failure")

    def __getattr__(self, name):
        return getattr(self.inner, name)


def prepare_plain(index, world, monkeypatch, marker: str = "ready", **document_kwargs):
    return prepare_indexed(
        index, world, make_pdf_bytes(marker), monkeypatch, **document_kwargs
    )


# --------------------------------------------------------------------------- #
# Plain upload
# --------------------------------------------------------------------------- #
def test_plain_ready_flips_points_before_the_status_transaction(index, world, monkeypatch) -> None:
    document, _ = prepare_plain(index, world, monkeypatch, uploaded_by="operator-7")
    before = document_row(document.doc_id)
    spy = ReadyOrderSpy(index)

    stage_ready(document, spy)

    assert spy.calls == [("set_lifecycle", "ready", document.doc_id, "processing")]
    after = document_row(document.doc_id)
    assert after["status"] == "ready"
    assert after["uploaded_at"] == before["uploaded_at"]
    assert after["uploaded_by"] == "operator-7"
    assert lifecycles(index, document.doc_id) == {"ready"}
    events = doc_event_rows(document.doc_id)
    assert [(event["event_type"], event["actor"]) for event in events] == [
        ("upload", "operator-7")
    ]
    assert events[0]["payload"] == {}


def test_the_upload_event_actor_falls_back_to_system(index, world, monkeypatch) -> None:
    document, _ = prepare_plain(index, world, monkeypatch, "ready-actor")

    stage_ready(document, index)

    assert [event["actor"] for event in doc_event_rows(document.doc_id)] == ["system"]


def test_ready_is_idempotent_on_an_already_ready_document(index, world, monkeypatch) -> None:
    document, _ = prepare_plain(index, world, monkeypatch, "ready-idempotent")
    stage_ready(document, index)

    stage_ready(document, index)

    assert document_row(document.doc_id)["status"] == "ready"
    assert len(doc_event_rows(document.doc_id, "upload")) == 1
    assert lifecycles(index, document.doc_id) == {"ready"}


def test_a_point_failure_is_ready_failed_and_leaves_the_status_processing(
    index, world, monkeypatch
) -> None:
    document, _ = prepare_plain(index, world, monkeypatch, "ready-points-fail")

    with pytest.raises(IngestFailure) as info:
        stage_ready(document, BrokenPoints(index))

    assert info.value.failure_code == READY_FAILED
    assert info.value.detail["phase"] == "points"
    assert document_row(document.doc_id)["status"] == "processing"
    assert doc_event_rows(document.doc_id) == []


# --------------------------------------------------------------------------- #
# Replacement
# --------------------------------------------------------------------------- #
def test_replacement_commits_then_retires_and_deletes_the_old_points(index, world, monkeypatch) -> None:
    law_id = f"REPL-{uuid.uuid4()}"
    old_doc = world.document(law_id=law_id, status="ready")
    document, _ = prepare_plain(index, world, monkeypatch, "ready-replacement", law_id=law_id)
    seed_point(index, doc_id=old_doc, law_id=law_id)
    seed_point(index, doc_id=old_doc, law_id=law_id)
    before = document_row(document.doc_id)
    spy = ReadyOrderSpy(index)

    stage_ready(document, spy, replaces_doc_id=old_doc)

    assert spy.calls == [
        ("set_lifecycle", "retired", old_doc, "replaced"),
        ("delete", None, old_doc, "replaced"),
        ("set_lifecycle", "ready", document.doc_id, "ready"),
    ]
    old = document_row(old_doc)
    assert old["status"] == "replaced"
    after = document_row(document.doc_id)
    assert after["status"] == "ready"
    assert after["uploaded_at"] == before["uploaded_at"]
    assert lifecycles(index, old_doc) == set()
    assert lifecycles(index, document.doc_id) == {"ready"}
    events = doc_event_rows(document.doc_id)
    assert [event["event_type"] for event in events] == ["upload", "replace"]
    assert events[1]["payload"] == {"replaces_doc_id": str(old_doc)}
    assert [event["actor"] for event in events] == ["system", "system"]


def test_a_replacement_transaction_error_leaves_the_old_document_intact(
    index, world, monkeypatch
) -> None:
    law_id = f"REPL-{uuid.uuid4()}"
    old_doc = world.document(law_id=law_id, status="ready")
    document, _ = prepare_plain(index, world, monkeypatch, "ready-replacement-rollback", law_id=law_id)
    seed_point(index, doc_id=old_doc, law_id=law_id)

    original = stages._insert_event

    def boom(conn, doc_id, event_type, actor, payload=None):
        if event_type == "replace":
            raise RuntimeError("injected before commit")
        return original(conn, doc_id, event_type, actor, payload)

    monkeypatch.setattr(stages, "_insert_event", boom)
    with pytest.raises(RuntimeError, match="injected before commit"):
        stage_ready(document, index, replaces_doc_id=old_doc)

    assert document_row(old_doc)["status"] == "ready"
    assert document_row(document.doc_id)["status"] == "processing"
    assert doc_event_rows(document.doc_id) == []
    assert lifecycles(index, old_doc) == {"ready"}
    assert lifecycles(index, document.doc_id) == {"staging"}


@pytest.mark.parametrize(
    "case", ["missing", "same_document", "law_id_mismatch", "not_ready", "deleted"]
)
def test_each_invalid_replacement_target_fails_without_touching_the_old_row(
    index, world, monkeypatch, conn, case
) -> None:
    law_id = f"REPL-{uuid.uuid4()}"
    document, _ = prepare_plain(index, world, monkeypatch, f"ready-invalid-{case}", law_id=law_id)
    other_doc = None
    if case == "missing":
        target = uuid.uuid4()
    elif case == "same_document":
        target = document.doc_id
    elif case == "law_id_mismatch":
        other_doc = world.document(status="ready")
        target = other_doc
    elif case == "not_ready":
        other_doc = world.document(law_id=law_id, status="processing")
        target = other_doc
    else:
        other_doc = world.document(law_id=law_id, status="ready")
        conn.execute(
            "UPDATE public.documents SET deleted_at = now() WHERE doc_id = %s", (other_doc,)
        )
        target = other_doc

    with pytest.raises(IngestFailure) as info:
        stage_ready(document, index, replaces_doc_id=target)

    assert info.value.failure_code == REPLACEMENT_TARGET_INVALID
    assert info.value.detail["cause"] == case
    assert info.value.detail["stage"] == "ready"
    assert document_row(document.doc_id)["status"] == "processing"
    assert doc_event_rows(document.doc_id) == []
    assert lifecycles(index, document.doc_id) == {"staging"}
    if other_doc is not None:
        row = document_row(other_doc)
        assert row["status"] == ("ready" if case in ("law_id_mismatch", "deleted") else "processing")
        if case == "deleted":
            assert row["deleted_at"] is not None


def test_a_replacement_retry_after_the_commit_skips_the_transaction(index, world, monkeypatch) -> None:
    law_id = f"REPL-{uuid.uuid4()}"
    old_doc = world.document(law_id=law_id, status="ready")
    document, _ = prepare_plain(index, world, monkeypatch, "ready-replacement-retry", law_id=law_id)
    seed_point(index, doc_id=old_doc, law_id=law_id)
    stage_ready(document, index, replaces_doc_id=old_doc)

    stage_ready(document, index, replaces_doc_id=old_doc)

    assert document_row(document.doc_id)["status"] == "ready"
    assert document_row(old_doc)["status"] == "replaced"
    assert [event["event_type"] for event in doc_event_rows(document.doc_id)] == [
        "upload",
        "replace",
    ]
    assert lifecycles(index, document.doc_id) == {"ready"}
    assert lifecycles(index, old_doc) == set()


# --------------------------------------------------------------------------- #
# Succession
# --------------------------------------------------------------------------- #
def test_succession_sets_replaced_by_and_expiry_and_keeps_both_ready(index, world, monkeypatch) -> None:
    old_doc = world.document(law_id="OLD/LAW", status="ready")
    document, _ = prepare_plain(index, world, monkeypatch, "ready-succession", law_id="NEW/LAW")
    expiry = date(2025, 12, 31)

    stage_ready(document, index, succeeds_law_id="OLD/LAW", succeeds_expiry_date=expiry)

    old = document_row(old_doc)
    assert (old["status"], old["replaced_by"], old["expiry_date"]) == (
        "ready",
        "NEW/LAW",
        expiry,
    )
    assert document_row(document.doc_id)["status"] == "ready"
    assert lifecycles(index, document.doc_id) == {"ready"}
    assert [event["event_type"] for event in doc_event_rows(document.doc_id)] == ["upload"]


def test_a_missing_succession_target_is_replacement_target_invalid(index, world, monkeypatch) -> None:
    document, _ = prepare_plain(index, world, monkeypatch, "ready-succession-missing", law_id="NEW/LAW")

    with pytest.raises(IngestFailure) as info:
        stage_ready(
            document,
            index,
            succeeds_law_id="ABSENT/LAW",
            succeeds_expiry_date=date(2025, 12, 31),
        )

    assert info.value.failure_code == REPLACEMENT_TARGET_INVALID
    assert info.value.detail["cause"] == "missing"
    assert info.value.detail["succeeds_law_id"] == "ABSENT/LAW"
    assert document_row(document.doc_id)["status"] == "processing"
    assert doc_event_rows(document.doc_id) == []


def test_a_soft_deleted_succession_target_is_replacement_target_invalid(
    index, world, monkeypatch, conn
) -> None:
    old_doc = world.document(law_id="OLD/LAW", status="ready")
    conn.execute(
        "UPDATE public.documents SET deleted_at = now() WHERE doc_id = %s", (old_doc,)
    )
    document, _ = prepare_plain(
        index, world, monkeypatch, "ready-succession-deleted", law_id="NEW/LAW"
    )

    with pytest.raises(IngestFailure) as info:
        stage_ready(
            document,
            index,
            succeeds_law_id="OLD/LAW",
            succeeds_expiry_date=date(2025, 12, 31),
        )

    assert info.value.failure_code == REPLACEMENT_TARGET_INVALID
    assert info.value.detail["cause"] == "missing"
    assert info.value.detail["succeeds_law_id"] == "OLD/LAW"
    old = document_row(old_doc)
    assert old["status"] == "ready"
    assert old["deleted_at"] is not None
    assert old["replaced_by"] is None
    assert old["expiry_date"] is None
    assert document_row(document.doc_id)["status"] == "processing"
    assert doc_event_rows(document.doc_id) == []
    assert lifecycles(index, document.doc_id) == {"staging"}


def test_a_succession_transaction_error_leaves_both_documents_intact(index, world, monkeypatch) -> None:
    old_doc = world.document(law_id="OLD/LAW", status="ready")
    document, _ = prepare_plain(index, world, monkeypatch, "ready-succession-rollback", law_id="NEW/LAW")

    def boom(*args, **kwargs):
        raise RuntimeError("injected before commit")

    monkeypatch.setattr(stages, "_insert_event", boom)
    with pytest.raises(RuntimeError, match="injected before commit"):
        stage_ready(
            document, index, succeeds_law_id="OLD/LAW", succeeds_expiry_date=date(2025, 12, 31)
        )

    old = document_row(old_doc)
    assert (old["status"], old["replaced_by"], old["expiry_date"]) == ("ready", None, None)
    assert document_row(document.doc_id)["status"] == "processing"
    assert doc_event_rows(document.doc_id) == []


# --------------------------------------------------------------------------- #
# Validation ordering
# --------------------------------------------------------------------------- #
def test_both_intents_fail_ready_failed_before_any_write(index, world, monkeypatch) -> None:
    document, _ = prepare_plain(index, world, monkeypatch, "ready-both-intents")

    with pytest.raises(IngestFailure) as info:
        stage_ready(
            document,
            index,
            replaces_doc_id=uuid.uuid4(),
            succeeds_law_id="OLD/LAW",
            succeeds_expiry_date=date(2025, 12, 31),
        )

    assert info.value.failure_code == READY_FAILED
    assert info.value.detail["cause"] == "conflicting_intent"
    assert document_row(document.doc_id)["status"] == "processing"
    assert doc_event_rows(document.doc_id) == []


@pytest.mark.parametrize(
    ("kwargs", "cause"),
    [
        ({"succeeds_law_id": "OLD/LAW"}, "incomplete_pair"),
        (
            {"succeeds_law_id": "OLD/LAW", "succeeds_expiry_date": date(2014, 1, 1)},
            "expiry_before_effective",
        ),
    ],
)
def test_incomplete_or_impossible_succession_is_ready_failed(
    index, world, monkeypatch, kwargs, cause
) -> None:
    document, _ = prepare_plain(index, world, monkeypatch, f"ready-succession-{cause}")

    with pytest.raises(IngestFailure) as info:
        stage_ready(document, index, **kwargs)

    assert info.value.failure_code == READY_FAILED
    assert info.value.detail["cause"] == cause
    assert document_row(document.doc_id)["status"] == "processing"


def test_ready_on_a_missing_document_is_document_not_found(conn, index) -> None:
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
        stage_ready(document, index)

    assert info.value.failure_code == DOCUMENT_NOT_FOUND
    assert info.value.detail["stage"] == "ready"
    assert search_checks(document.doc_id) == []
