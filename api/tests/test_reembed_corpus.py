"""Offline tests for scripts/reembed_corpus.py: fake embedder, fake connection."""
from __future__ import annotations

import contextlib
import importlib.util
import json
import sys
import uuid
from pathlib import Path

import pytest

from adapters.embed.fake import FakeEmbedder
from config.models import load_models_config
from rag.ingest.chunk import Chunk
from rag.ingest.stages import EmbedCache, _text_key

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "reembed_corpus.py"
_spec = importlib.util.spec_from_file_location("reembed_corpus_under_test", SCRIPT)
cli = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = cli
_spec.loader.exec_module(cli)

DIM = load_models_config().dimension
DOC_A, DOC_B = uuid.uuid4(), uuid.uuid4()


def _row(doc, ordinal, breadcrumb, text):
    return (uuid.uuid4(), doc, "article_bc", ordinal, ["1"], breadcrumb, "t", text, 1, 1)


ROWS = [
    _row(DOC_A, 0, "Luật A > Điều 1", "nội dung một"),
    _row(DOC_A, 1, "", "nội dung hai"),
    _row(DOC_B, 0, "Luật B > Điều 1", "nội dung một"),
]


class _Result:
    def __init__(self, rows):
        self._rows = rows

    def fetchall(self):
        return self._rows


class FakeConn:
    def __init__(self, rows):
        self.rows, self.updates, self.transactions = rows, [], 0

    def execute(self, sql):
        assert sql.lstrip().startswith("SELECT")
        return _Result(self.rows)

    def commit(self):
        pass

    @contextlib.contextmanager
    def transaction(self):
        self.transactions += 1
        yield

    def cursor(self):
        return self

    def executemany(self, sql, params):
        assert "extensions.halfvec" in sql
        self.updates.extend(params)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class CountingEmbedder(FakeEmbedder):
    def __init__(self):
        super().__init__(DIM)
        self.texts = []

    def embed(self, texts):
        self.texts.extend(texts)
        return super().embed(texts)


def _run(tmp_path, *args, conn=None, embedder=None, env=None):
    conn = conn or FakeConn(ROWS)
    embedder = embedder or CountingEmbedder()
    code = cli.main(
        ["--cache-file", str(tmp_path / "c.json"), "--seed-from", "", *args],
        env if env is not None else {"DATABASE_URL": "postgresql://x"},
        open_db=lambda dsn: conn,
        make_embedder=lambda e: embedder,
    )
    return code, conn, embedder


def test_embedded_text_matches_chunk_property(tmp_path):
    code, conn, embedder = _run(tmp_path)
    assert code == 0
    # breadcrumb + newline + text; no breadcrumb -> text only; no query prefix
    assert set(embedder.texts) == {"Luật A > Điều 1\nnội dung một", "nội dung hai", "Luật B > Điều 1\nnội dung một"}
    chunk = Chunk(uuid.uuid4(), DOC_A, "article_bc", 0, ["1"], [], "B", "t", "x", 1, 1)
    assert chunk.embedded_text == "B\nx"


def test_updates_every_chunk_one_transaction_per_document(tmp_path, capsys):
    code, conn, _ = _run(tmp_path)
    summary = json.loads(capsys.readouterr().out)
    assert code == 0 and conn.transactions == 2 and len(conn.updates) == 3
    assert summary["chunks"] == summary["updated"] == 3 and summary["unique_texts"] == 3
    assert all(literal.startswith("[") and chunk_id for literal, chunk_id in conn.updates)


def test_rerun_with_full_cache_makes_no_api_calls_and_writes_same_vectors(tmp_path):
    _, first, _ = _run(tmp_path)
    code, second, embedder = _run(tmp_path)
    assert code == 0 and embedder.texts == []
    assert [u[0] for u in second.updates] == [u[0] for u in first.updates]


def test_dry_run_needs_no_key_and_writes_nothing(tmp_path, capsys):
    code, conn, embedder = _run(tmp_path, "--dry-run")
    summary = json.loads(capsys.readouterr().out)
    assert code == 0 and conn.updates == [] and embedder.texts == []
    assert summary["to_embed"] == 3 and summary["dry_run"] is True
    assert not (tmp_path / "c.json").exists()


def test_provider_failure_exits_4_keeps_cache_and_updates_nothing(tmp_path, capsys):
    code, conn, _ = _run(tmp_path, embedder=FakeEmbedder(DIM, fail=True))
    assert code == 4 and conn.updates == []
    assert "reembed_corpus:" in capsys.readouterr().err


def test_missing_database_url_exits_2_naming_the_variable(tmp_path, capsys):
    code, _, _ = _run(tmp_path, env={})
    assert code == 2
    assert "DATABASE_URL" in capsys.readouterr().err


def test_seed_cache_with_matching_header_avoids_api_calls(tmp_path):
    models = load_models_config()
    seed = EmbedCache()
    for row in ROWS:
        text = f"{row[5]}\n{row[7]}" if row[5] else row[7]
        seed.put(_text_key(text), [1.0] + [0.0] * (DIM - 1))
    seed_path = tmp_path / "seed.json"
    seed.save(seed_path, provider=models.provider, model=models.model, dimension=models.dimension)
    conn, embedder = FakeConn(ROWS), CountingEmbedder()
    code = cli.main(
        ["--cache-file", str(tmp_path / "c.json"), "--seed-from", str(seed_path)],
        {"DATABASE_URL": "postgresql://x"},
        open_db=lambda dsn: conn,
        make_embedder=lambda e: embedder,
    )
    assert code == 0 and embedder.texts == [] and len(conn.updates) == 3


def test_value_error_detail_is_echoed_only_for_a_missing_variable(tmp_path, capsys):
    def boom(dsn):
        raise ValueError("postgresql://user:hunter2@host/db refused")

    argv = ["--cache-file", str(tmp_path / "c.json"), "--seed-from", ""]
    settings = {"DATABASE_URL": "postgresql://x"}
    code = cli.main(argv, settings, open_db=boom, make_embedder=lambda e: CountingEmbedder())
    err = capsys.readouterr().err
    assert code == 2 and "hunter2" not in err and "ValueError" in err

    def no_key(e):
        raise ValueError("DEEPINFRA_API_KEY is not set")

    code = cli.main(argv, settings, open_db=lambda dsn: FakeConn(ROWS), make_embedder=no_key)
    assert code == 2 and "DEEPINFRA_API_KEY is not set" in capsys.readouterr().err
