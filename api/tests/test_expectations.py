"""The strict expectations loader and the shipped frozen CSV (Story 2.3b)."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest

from adapters.embed.fake import FakeEmbedder
from adapters.object_store.fake import FakeObjectStore
from adapters.search_index.fake import FakeSearchIndex
from config.models import load_models_config
from rag.ingest import worker
from rag.ingest.expectations import (
    COLUMNS,
    DEFAULT_EXPECTATIONS_PATH,
    ArticleCount,
    load_expectations,
)
from rag.ingest.stages import EmbedCache
from rag.ingest.worker import Job, WorkerDeps

DIMENSION = load_models_config().dimension
HEADER = ",".join(COLUMNS)


def write_csv(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "article_counts.csv"
    path.write_text(text, encoding="utf-8")
    return path


def deps_without_expectations() -> WorkerDeps:
    return WorkerDeps(
        embedder=FakeEmbedder(DIMENSION),
        index=FakeSearchIndex(),
        store=FakeObjectStore(),
        embed_cache=EmbedCache(),
        index_target="test__article_bc__word",
        expectations=None,
    )


# --------------------------------------------------------------------------- #
# The shipped CSV
# --------------------------------------------------------------------------- #
def test_the_shipped_csv_has_49_rows_and_the_pinned_totals() -> None:
    rows = load_expectations()

    assert len(rows) == 49
    assert sum(row.expected for row in rows.values()) == 4_887
    assert sum(row.actual for row in rows.values()) == 4_885
    exceptions = {law_id: row for law_id, row in rows.items() if row.exception_reason}
    assert set(exceptions) == {"33/2005/QH11", "283/2026/NĐ-CP"}
    assert exceptions["33/2005/QH11"] == ArticleCount(
        expected=777, actual=775, exception_reason="source-PDF defect"
    )
    assert exceptions["283/2026/NĐ-CP"] == ArticleCount(
        expected=66, actual=66, exception_reason="Điều 17 and Điều 67 missing"
    )


def test_the_shipped_csv_is_the_default_path() -> None:
    assert DEFAULT_EXPECTATIONS_PATH == Path(
        __file__
    ).resolve().parents[2] / "corpus" / "expectations" / "article_counts.csv"
    assert DEFAULT_EXPECTATIONS_PATH.is_file()
    assert load_expectations() == load_expectations(DEFAULT_EXPECTATIONS_PATH)


def test_the_shipped_csv_contains_the_real_format_law_ids() -> None:
    rows = load_expectations()
    assert rows["91/2015/QH13"] == ArticleCount(689, 689, None)
    assert rows["45/2019/QH14"] == ArticleCount(220, 220, None)


# --------------------------------------------------------------------------- #
# Strict loader branches
# --------------------------------------------------------------------------- #
def test_a_valid_file_with_a_bom_and_whitespace_loads(tmp_path) -> None:
    path = write_csv(
        tmp_path,
        "﻿" + HEADER + "\n  91/2015/QH13 , 689 ,689,  \n",
    )

    assert load_expectations(path) == {"91/2015/QH13": ArticleCount(689, 689, None)}


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "is empty"),
        (HEADER + "\n", "has no data rows"),
        ("law_id,expected,actual\n91/2015/QH13,1,1\n", "header"),
        ("case_id,expected,actual,exception_reason\n", "header"),
    ],
)
def test_a_bad_header_or_empty_file_is_a_value_error(tmp_path, text, message) -> None:
    with pytest.raises(ValueError, match=message):
        load_expectations(write_csv(tmp_path, text))


@pytest.mark.parametrize(
    ("row", "message"),
    [
        ("91/2015/QH13,1,1\n", "expected 4 columns"),
        ("91/2015/QH13,1,1,reason,extra\n", "expected 4 columns"),
        (",1,1,\n", "empty law_id"),
        ("91/2015/QH13,x,1,\n", "expected must be an integer"),
        ("91/2015/QH13,1,1.5,\n", "actual must be an integer"),
        ("91/2015/QH13,-1,1,\n", "expected must not be negative"),
        ("91/2015/QH13,1,-1,\n", "actual must not be negative"),
    ],
)
def test_each_malformed_row_branch_is_a_value_error(tmp_path, row, message) -> None:
    with pytest.raises(ValueError, match=message):
        load_expectations(write_csv(tmp_path, HEADER + "\n" + row))


def test_a_duplicate_law_id_is_a_value_error(tmp_path) -> None:
    path = write_csv(
        tmp_path,
        HEADER + "\n91/2015/QH13,1,1,\n91/2015/QH13,1,1,\n",
    )

    with pytest.raises(ValueError, match="duplicate law_id"):
        load_expectations(path)


def test_an_unreadable_path_is_a_value_error(tmp_path) -> None:
    with pytest.raises(ValueError, match="cannot read expectations CSV"):
        load_expectations(tmp_path / "missing.csv")
    with pytest.raises(ValueError, match="cannot read expectations CSV"):
        load_expectations(tmp_path)  # a directory is an OSError too


# --------------------------------------------------------------------------- #
# Entrypoint integration
# --------------------------------------------------------------------------- #
def test_a_loader_error_exits_one_before_the_claim(monkeypatch, capsys) -> None:
    def broken() -> None:
        raise ValueError("bad expectations artifact")

    monkeypatch.setattr(worker, "load_expectations", broken)
    env = {"APP_ENV": "test", "DATABASE_URL": "postgresql://unused"}

    assert worker.main([], environ=env, deps=deps_without_expectations()) == 1

    assert "bad expectations artifact" in capsys.readouterr().err


def test_the_run_job_fallback_loads_before_the_heartbeat_starts(monkeypatch) -> None:
    """BH-4: a fallback load error must not leak a live heartbeat thread."""
    constructed: list[tuple] = []

    class HeartbeatSpy:
        def __init__(self, *args, **kwargs) -> None:
            constructed.append((args, kwargs))

    def broken() -> None:
        raise ValueError("bad expectations artifact")

    monkeypatch.setattr(worker, "load_expectations", broken)
    monkeypatch.setattr(worker, "Heartbeat", HeartbeatSpy)

    with pytest.raises(ValueError, match="bad expectations artifact"):
        worker.run_job(
            Job(uuid.uuid4(), uuid.uuid4(), 1),
            "postgresql://unused",
            deps_without_expectations(),
            "test__article_bc__word",
            "test",
        )

    assert constructed == []
