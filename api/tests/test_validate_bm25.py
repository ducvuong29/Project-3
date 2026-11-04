"""Offline rank validation against real bm25s and run_index's local-Qdrant weights."""
from __future__ import annotations

import json
import sys
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import UUID

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import validate_bm25 as bm

from adapters.search_index.fake import FakeSearchIndex
from rag.ingest.chunk import Chunk
from rag.ingest.stages import ChunkTerms, IngestDocument, run_index
from rag.query_terms import InMemoryTermLookup, TermStats

COLLECTION = "live__article_bc__word"


def lookup_for(rows, vocab):
    """Vocabulary plus true N/df of the toy corpus, as Supabase would report them."""
    df = {}
    for _, _, counts in rows:
        for term in counts:
            df[int(term)] = df.get(int(term), 0) + 1
    return InMemoryTermLookup({"word": vocab}, {COLLECTION: TermStats(len(rows), df)})


class CorpusDB:
    def __init__(self, rows):
        self.rows = rows
        self.avgdl = sum(row[1] for row in rows) / len(rows)
        self.calls = []
        self.read_only = False

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        if self.read_only:
            assert sql.startswith("SELECT "), "validation attempted a DB mutation"
        if sql.startswith("SELECT avg("):
            result = [(self.avgdl,)]
        elif sql.startswith("SELECT k1"):
            result = [(1.2, .75, self.avgdl)]
        elif sql == bm.CHUNKS_SQL:
            result = self.rows
        else:
            result = []
        return SimpleNamespace(fetchone=lambda: result[0] if result else None, fetchall=lambda: result)

    def commit(self):
        assert not self.read_only

    def rollback(self):
        assert not self.read_only

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


@contextmanager
def indexed_corpus(rows):
    conn = CorpusDB(rows)
    doc = IngestDocument(UUID(int=99), "Toy corpus", "TOY", "dan_su", date(2020, 1, 1), None, "sha")
    chunks = [Chunk(cid, doc.doc_id, "article_bc", n, [str(n)], [], "", "", "", 1, 1)
              for n, (cid, _, _) in enumerate(rows)]
    terms = [ChunkTerms(cid, "word", dl, counts) for cid, dl, counts in rows]
    index = FakeSearchIndex()
    run_index(conn, index, COLLECTION, "prod", doc, chunks, terms,
              {chunk.chunk_id: (1., 0.) for chunk in chunks}, 2)
    index.set_lifecycle(COLLECTION, "ready", doc_id=doc.doc_id)
    conn.calls.clear()
    conn.read_only = True
    for method in ("upsert", "delete", "set_lifecycle", "drop_collection", "ensure_collection"):
        setattr(index, method, Mock(side_effect=AssertionError(f"validation called {method}")))
    try:
        yield conn, index
    finally:
        index._client.close()


@pytest.fixture
def corpus():
    rows = [(UUID(int=n), 41, {"7": n, "3": 41 - n}) for n in range(1, 21)]
    with indexed_corpus(rows) as state:
        yield state


def run(corpus, tmp_path, **overrides):
    conn, index = corpus
    kwargs = dict(conn=conn, index=index, collection=COLLECTION, date="2026-11-04",
        items=[{"id": "q", "question": "a a"}, {"id": "oov", "question": "unknown"}],
        lookup=lookup_for(corpus[0].rows, {"a": 7}), out_path=tmp_path / "report.json")
    kwargs.update(overrides)
    return bm.validate(**kwargs)


def test_local_qdrant_agrees_with_real_bm25s_and_validation_never_writes(corpus, tmp_path):
    report = run(corpus, tmp_path)
    assert report["overall_agreement"] == 1.0 and report["pass"]
    assert report["per_query"][0]["agreement"] == 1.0 and report["diffs"] == []
    assert report["n_skipped_oov"] == 1 and report["n_scored"] == 1
    assert report["stored_avgdl"] == report["recomputed_avgdl"] == 41
    assert report["k1"] == 1.2 and report["b"] == .75 and report["method"] == "lucene"
    assert report["criterion"] == bm.CRITERION
    assert json.loads((tmp_path / "report.json").read_text(encoding="utf-8")) == report
    conn, index = corpus
    assert all(sql.startswith("SELECT ") for sql, _ in conn.calls)
    for method in ("upsert", "delete", "set_lifecycle", "drop_collection", "ensure_collection"):
        getattr(index, method).assert_not_called()


def test_varied_lengths_multiterm_accumulation_and_stored_b_control_ranking(tmp_path, monkeypatch):
    import bm25s
    rows = []
    for n in range(1, 21):
        counts = {"7": n, "3": (n * 7) % 11 + 1, "11": n * n + 1}
        rows.append((UUID(int=n), sum(counts.values()), counts))
    items = [{"id": "a", "question": "a"}, {"id": "b", "question": "b"},
             {"id": "both", "question": "a b"}, {"id": "repeated", "question": "a a b b"}]
    lookup = lookup_for(rows, {"a": 7, "b": 3})
    with indexed_corpus(rows) as state:
        conn, index = state
        rankings = []
        original_search = index.search
        def record(query):
            hits = original_search(query)
            rankings.append([hit.chunk_id for hit in hits])
            return hits
        index.search = record
        report = run(state, tmp_path, items=items, lookup=lookup)
        assert report["overall_agreement"] == 1 and report["diffs"] == []
        assert report["stored_avgdl"] == report["recomputed_avgdl"] == conn.avgdl
        assert len({row[1] for row in rows}) > 1
        assert rankings[2] != rankings[0] and rankings[2] != rankings[1]
        assert rankings[2] == rankings[3]  # repeated query terms contribute once
        reference = bm25s.BM25
        def ignore_stored_b(**kwargs):
            return reference(**{**kwargs, "b": 0})
        monkeypatch.setattr(bm25s, "BM25", ignore_stored_b)
        wrong_normalization = run(state, tmp_path, items=items, lookup=lookup)
        assert wrong_normalization["overall_agreement"] < .95
        assert not wrong_normalization["pass"]


def test_divergence_writes_one_diff_row_with_ids_scores_and_tie_flags(corpus, tmp_path):
    _, index = corpus
    original = index.search

    def diverge(query):
        hits = original(query)
        hits[0], hits[1] = hits[1], hits[0]
        return hits

    index.search = Mock(side_effect=diverge)
    report = run(corpus, tmp_path)
    assert report["overall_agreement"] == .8 and not report["pass"]
    assert len(report["diffs"]) == 1
    diff = report["diffs"][0]
    assert diff["qdrant_ids"][:2] == list(reversed(diff["bm25s_ids"][:2]))
    assert len(diff["qdrant_scores"]) == len(diff["bm25s_scores"]) == 10
    assert diff["positions"] == [{"position": 1, "bm25s_score_tie": False},
                                 {"position": 2, "bm25s_score_tie": False}]


def test_exact_registered_boundary_passes_and_missing_position_disagrees(corpus, tmp_path):
    _, index = corpus
    original = index.search
    responses = [original, lambda query: original(query)[:9]]
    index.search = lambda query: responses.pop(0)(query)
    report = run(corpus, tmp_path, items=[{"id": "a", "question": "a"}, {"id": "b", "question": "a"}])
    assert [row["agreement"] for row in report["per_query"]] == [1, .9]
    assert report["overall_agreement"] == .95 and report["pass"]
    assert report["diffs"][0]["positions"] == [{"position": 10, "bm25s_score_tie": False}]


def test_score_ties_are_flagged_and_still_count_as_disagreement(corpus, tmp_path):
    conn, index = corpus
    # All chunks now have identical frequencies for the reference-only tie diagnostic.
    conn.rows = [(cid, 2, {"7": 1, "3": 1}) for cid, _, _ in conn.rows]
    original = index.search
    def diverge(query):
        hits = original(query)
        hits[0], hits[1] = hits[1], hits[0]
        return hits
    index.search = diverge
    report = run(corpus, tmp_path)
    assert report["overall_agreement"] < 1
    assert any(pos["bm25s_score_tie"] for diff in report["diffs"] for pos in diff["positions"])


@pytest.mark.parametrize("counts", [(21, 20), (20, 19), (19, 19)])
def test_point_row_mismatch_refuses_before_any_search(corpus, tmp_path, counts):
    _, index = corpus
    index.count = Mock(side_effect=counts)
    index.search = Mock(side_effect=AssertionError("must refuse before search"))
    with pytest.raises(bm._CliError, match="must match"):
        run(corpus, tmp_path)
    index.search.assert_not_called()
    assert not (tmp_path / "report.json").exists()


def test_all_oov_is_excluded_and_cannot_pass(corpus, tmp_path):
    report = run(corpus, tmp_path, lookup=InMemoryTermLookup())
    assert report["n_skipped_oov"] == 2 and report["overall_agreement"] is None
    assert not report["pass"]


def test_generated_fixture_is_exactly_100_distinct_dev_ids_and_reproducible(tmp_path):
    out = tmp_path / "fixture.json"
    bm.make_fixture(out_path=out)
    assert out.read_bytes() == bm.FIXTURE.read_bytes()
    items = bm.fixture_items(out, bm.DEV_QUESTIONS)
    assert len(items) == len({item["id"] for item in items}) == 100
    assert all(item["split"] == "dev" for item in items)
    assert "question" not in json.loads(out.read_text(encoding="utf-8"))


@pytest.mark.parametrize("passed, exit_code", [(True, 0), (False, 1)])
def test_cli_writes_pass_or_below_criterion_artifact(monkeypatch, tmp_path, passed, exit_code):
    monkeypatch.setattr(bm, "RUNS", tmp_path)
    monkeypatch.setattr(bm, "fixture_items", lambda *args: [])
    index = SimpleNamespace(_client=Mock())

    def validate(**kwargs):
        report = {"overall_agreement": 1 if passed else .9, "pass": passed}
        bm._write_json(kwargs["out_path"], report)
        return report

    monkeypatch.setattr(bm, "validate", validate)
    result = bm.main(["validate", "--collection", COLLECTION, "--date", "2026-11-04"],
        environ={"DATABASE_URL": "fake", "QDRANT_URL": "fake"},
        make_index=lambda *args: index, open_db=lambda dsn: CorpusDB([(UUID(int=1), 1, {"7": 1})]))
    assert result == exit_code
    assert (tmp_path / "bm25-validate-2026-11-04.json").exists()
    index._client.close.assert_called_once()


def test_cli_precondition_and_unavailable_exit_codes(monkeypatch):
    assert bm.main(["validate", "--collection", COLLECTION, "--date", "invalid"], environ={}) == 2
    assert bm.main(["validate", "--collection", COLLECTION, "--date", "2026-11-04"], environ={}) == 2
    def unavailable(*args):
        raise ConnectionError("offline")
    assert bm.main(["validate", "--collection", COLLECTION, "--date", "2026-11-04"],
        environ={"DATABASE_URL": "fake", "QDRANT_URL": "fake"}, make_index=unavailable) == 4
