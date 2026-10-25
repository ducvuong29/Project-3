"""The entrypoint contract: exit codes and the row state it leaves behind (AC 3)."""

from __future__ import annotations

import pytest

from adapters.object_store.fake import FakeObjectStore
from rag.ingest import worker

from test_worker_smoke import (  # noqa: F401 - fixtures
    APP_ENV,
    DATABASE_URL,
    conn,
    index,
    job_row,
    make_deps,
    make_pdf_bytes,
    public_schema,
    world,
)

ENV = {"APP_ENV": APP_ENV, "DATABASE_URL": DATABASE_URL}


class BrokenStore(FakeObjectStore):
    def download(self, path: str) -> bytes:
        raise RuntimeError("storage infra down")


def test_main_without_a_database_url_returns_one(capsys) -> None:
    assert worker.main([], environ={"APP_ENV": APP_ENV}) == 1
    assert "DATABASE_URL is not set" in capsys.readouterr().err


def test_main_without_deps_refuses_before_claiming(conn, world, capsys) -> None:
    job_id = world.job(world.document())

    assert worker.main([], environ=ENV) == 1

    row = job_row(job_id)
    assert (row["state"], row["attempts"]) == ("queued", 0)
    assert "Story 3.1" in capsys.readouterr().err


def test_a_target_pair_absent_from_the_layouts_exits_one_before_the_claim(
    index, world, capsys
) -> None:
    pdf = make_pdf_bytes("entry-layouts")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)
    deps = make_deps(
        doc_id,
        pdf,
        index=index,
        layouts=(("fixed", "syllable"),),
        index_target="test__fixed__word",
    )

    assert worker.main([], environ=ENV, deps=deps) == 1

    row = job_row(job_id)
    assert (row["state"], row["attempts"]) == ("queued", 0)
    assert "index target tokenizer" in capsys.readouterr().err


def test_an_infrastructure_error_exits_one_and_leaves_the_row_running(index, world, capsys) -> None:
    pdf = make_pdf_bytes("entry-infra")
    doc_id = world.document(pdf=pdf)
    job_id = world.job(doc_id)
    deps = make_deps(doc_id, pdf, index=index, store=BrokenStore())

    assert worker.main([], environ=ENV, deps=deps) == 1

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["attempts"]) == ("running", "fetch", 1)
    assert row["failure_code"] is None
    assert row["lease_expires_at"] > row["heartbeat_at"]
    assert "RuntimeError" in capsys.readouterr().err


def test_failure_stage_raises_on_an_unknown_code() -> None:
    with pytest.raises(ValueError, match="unknown ingest failure code"):
        worker._failure_stage("weird")
