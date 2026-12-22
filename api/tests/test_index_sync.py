"""Story 2.2b: sync check, orphan purge, Storage purge and rebuild (every I/O-matrix row).

DB tests need DATABASE_URL (fail in CI when unset, like the other DB suites). Qdrant is the
real server when QDRANT_URL is set (CI) and the in-process local mode otherwise; vectors are
asserted through the raw QdrantClient because the port never reads them.
"""

from __future__ import annotations

import importlib.util
import json
import math
import os
import time
import uuid
from contextlib import nullcontext
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock

import httpx
import psycopg
import pytest
from qdrant_client import models

from adapters.embed.fake import FakeEmbedder
from adapters.object_store.fake import FakeObjectStore
from adapters.search_index.fake import FakeSearchIndex
from adapters.search_index.qdrant import QdrantIndex, connect
from config.models import load_models_config
from rag import freeze, index_sync
from rag.ingest.chunk import load_chunk_config
from rag.ingest.sparse import Bm25Params, document_vector
from rag.ports import (
    LAYOUTS,
    CollectionConfigMismatch,
    CollectionSpec,
    ObjectStoreUnavailable,
    SearchIndexUnavailable,
)
from testing import index_fixture

# Reused fixtures: DATABASE_URL guard, Supabase stub roles, throwaway schema, migrated DB, rolled-back conn.
from test_corpus_schema import conn, dimension, migrated  # noqa: F401
from test_migrations import _require_database, _supabase_stub, schema  # noqa: F401
from test_search_index import _Boom, _unexpected

ROOT = Path(__file__).resolve().parents[2]
COLL = "test__article_bc__word"
FIXED_COLL = "test__fixed__word"
TARGET = index_sync.Target("test", "article_bc", "word", COLL)
FROZEN = "v10frozen"
FROZEN_COLL = f"{FROZEN}__article_bc__word"
FROZEN_FIXED_COLL = f"{FROZEN}__fixed__word"
FROZEN_TARGET = index_sync.Target(FROZEN, "article_bc", "word", FROZEN_COLL)
QDRANT_URL = os.environ.get("QDRANT_URL")
ENV = {
    "QDRANT_URL": "http://qdrant.invalid",
    "DATABASE_URL": "postgresql://unused",
    "APP_ENV": "test",
    "SUPABASE_URL": "https://abc.supabase.co",
    "SUPABASE_SERVICE_ROLE_KEY": "service-key",
}
# Frozen collections are prod-only: outside prod `validate_collection` rejects the name.
FROZEN_ENV = {**ENV, "APP_ENV": "prod"}
NOW = datetime(2026, 10, 25, 12, 0, tzinfo=timezone.utc)


# --------------------------------------------------------------------------- #
# Fixtures and helpers
# --------------------------------------------------------------------------- #
def _ci_is_true() -> bool:
    return os.environ.get("CI", "").strip().lower() not in ("", "0", "false")


def _drop_test_collections(idx: QdrantIndex) -> None:
    for version in ("test", FROZEN):
        for layout in LAYOUTS:
            for tokenizer in ("word", "syllable"):
                name = f"{version}__{layout}__{tokenizer}"
                if idx._client.collection_exists(name):
                    idx._client.delete_collection(name)


@pytest.fixture()
def index():
    if QDRANT_URL:
        deadline = time.monotonic() + 60
        while True:
            try:
                if httpx.get(f"{QDRANT_URL.rstrip('/')}/readyz", timeout=2).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            if time.monotonic() > deadline:
                pytest.fail(f"Qdrant at {QDRANT_URL} not ready after 60 s")
            time.sleep(1)
        idx = QdrantIndex(connect(QDRANT_URL, os.environ.get("QDRANT_API_KEY")))
    elif _ci_is_true():
        pytest.fail("QDRANT_URL is not set in CI; the index-sync tests must not use local mode")
    else:
        idx = FakeSearchIndex()
    _drop_test_collections(idx)
    yield idx
    _drop_test_collections(idx)


@pytest.fixture()
def world(conn):  # noqa: F811
    prefix = f"t{uuid.uuid4().hex[:8]}"
    return index_fixture.seed(conn, version="test", law_id_prefix=prefix)


def rebuild(conn, index, target=TARGET):  # noqa: F811
    return index_sync.rebuild(conn, index, target, load_models_config().dimension)


def diff(conn, index, doc_id=None, layout="article_bc", collection=COLL):  # noqa: F811
    return index_sync.diff(conn, index, collection, layout, doc_id)


def ids(*groups) -> set[uuid.UUID]:
    return set().union(*groups)


def raw_point(chunk_id, payload: dict) -> models.PointStruct:
    dense = [1.0] + [0.0] * (load_models_config().dimension - 1)
    return models.PointStruct(
        id=str(chunk_id),
        vector={"dense": dense, "sparse_bm25": models.SparseVector(indices=[], values=[])},
        payload=payload,
    )


def good_payload(conn, chunk_id) -> dict:  # noqa: F811
    return index_sync.expected_points(conn, "article_bc")[chunk_id]


def add_replaced_doc_chunk(conn) -> uuid.UUID:  # noqa: F811
    """A `replaced` (not tombstoned) document with one article_bc chunk row; returns the chunk id."""
    doc_id, chunk_id = uuid.uuid4(), uuid.uuid4()
    conn.execute(
        "INSERT INTO public.documents (doc_id, law_id, title_vi, domain, doc_type, issued_date, effective_date, "
        "content_hash, status) VALUES (%s, %s, 't', 'dan_su', 'luat', '2014-01-01', '2015-01-01', %s, 'replaced')",
        (doc_id, f"replaced-{doc_id}", str(doc_id)),
    )
    dense = "[" + ",".join(["1"] + ["0"] * (load_models_config().dimension - 1)) + "]"
    conn.execute(
        "INSERT INTO public.chunks (chunk_id, doc_id, layout, ordinal, article_ids, text, start_page, end_page, dense) "
        "VALUES (%s, %s, 'article_bc', 0, ARRAY['1'], 'x', 1, 1, %s::extensions.halfvec)",
        (chunk_id, doc_id, dense),
    )
    return chunk_id


def load_cli(name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_cli", ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_sync(conn, index, *args, store=None, env=None, now=NOW):  # noqa: F811
    cli = load_cli("sync_check")
    argv = ["--version", "test", *args]
    code = cli.main(
        argv,
        env or ENV,
        make_index=lambda url, key: index,
        open_db=lambda dsn: nullcontext(conn),
        make_store=lambda e: store,
        now=lambda: now,
    )
    return code


def run_rebuild(conn, index, *args, env=None, version="test"):  # noqa: F811
    return load_cli("rebuild_index").main(
        ["--version", version, *args],
        env or ENV,
        make_index=lambda url, key: index,
        open_db=lambda dsn: nullcontext(conn),
    )


def freeze_rows(conn, doc_ids):  # noqa: F811
    """Freeze ``FROZEN`` over the given documents and return its stored fingerprint."""
    for doc_id in doc_ids:
        conn.execute(
            "INSERT INTO public.corpus_version_docs (name, doc_id) VALUES (%s, %s)",
            (FROZEN, doc_id),
        )
    fingerprint = freeze.compute_fingerprint(
        freeze.version_members(conn, FROZEN), load_chunk_config()
    )
    for layout in ("article_bc", "fixed"):
        conn.execute(
            "INSERT INTO public.corpus_versions "
            "(name, layout, tokenizer, fingerprint, avgdl, frozen_at) "
            "VALUES (%s, %s, 'word', %s, 3.0, now())",
            (FROZEN, layout, fingerprint),
        )
    return fingerprint


def freeze_world(conn, world, members=("ready_a", "ready_b", "tombstoned")):  # noqa: F811
    """A frozen version whose members are the fixture roles (``tombstoned`` included)."""
    return freeze_rows(conn, [world.docs[role] for role in members])


# --------------------------------------------------------------------------- #
# IN_SYNC / REBUILD
# --------------------------------------------------------------------------- #
def test_rebuild_makes_the_index_equal_the_expected_set_including_tombstones(conn, index, world, capsys, monkeypatch):
    def no_embedding(self, texts):
        pytest.fail("rebuild must not embed")

    monkeypatch.setattr(FakeEmbedder, "embed", no_embedding)
    result = rebuild(conn, index)
    expected = world.chunk_ids("article_bc", "ready_a", "ready_b", "tombstoned")
    payloads = index.scan_payloads(COLL)
    assert set(payloads) == expected and result.upserted == 6
    assert {payloads[c]["lifecycle"] for c in world.chunks[("tombstoned", "article_bc")]} == {"retired"}
    assert {payloads[c]["lifecycle"] for c in world.chunks[("ready_a", "article_bc")]} == {"ready"}
    assert not ids(payloads) & set(world.chunks[("processing", "article_bc")])
    assert diff(conn, index).is_clean()
    assert run_sync(conn, index) == 0
    assert json.loads(capsys.readouterr().out) == {
        "missing_in_index": [], "missing_in_supabase": [], "payload_mismatches": [], "count_delta": 0,
    }


def test_rebuilt_vectors_come_from_the_database_not_an_embedder(conn, index, world):
    rebuild(conn, index)
    params = conn.execute("SELECT k1, b, avgdl FROM public.corpus_versions "
                          "WHERE name = 'test' AND layout = 'article_bc' AND tokenizer = 'word'").fetchone()
    rows = conn.execute(
        "SELECT c.chunk_id, c.dense::real[], t.dl, t.counts FROM public.chunks c "
        "JOIN public.chunk_terms t ON t.chunk_id = c.chunk_id AND t.tokenizer = 'word' "
        "WHERE c.layout = 'article_bc' AND c.doc_id <> %s", (world.docs["processing"],)
    ).fetchall()
    assert len(rows) == 6
    for chunk_id, dense, dl, counts in rows:
        record = index._client.retrieve(COLL, [str(chunk_id)], with_vectors=True)[0]
        norm = math.sqrt(sum(x * x for x in dense))
        assert record.vector["dense"] == pytest.approx([x / norm for x in dense], abs=1e-5)
        weights = document_vector({int(k): v for k, v in counts.items()}, dl, Bm25Params(*params))
        sparse = record.vector["sparse_bm25"]
        got = sorted(zip(sparse.indices, sparse.values))
        assert [i for i, _ in got] == sorted(weights)
        assert [v for _, v in got] == pytest.approx([weights[i] for i, _ in got])


def test_rebuild_is_idempotent_and_removes_extra_points(conn, index, world):
    rebuild(conn, index)
    index._client.upsert(COLL, points=[raw_point(uuid.uuid4(), {"doc_id": str(uuid.uuid4())})])
    again = rebuild(conn, index)
    assert again.deleted == 1 and again.upserted == 6
    assert diff(conn, index).is_clean()


def test_rebuild_leaves_in_flight_processing_points_alone(conn, index, world):
    rebuild(conn, index)
    staging = world.chunks[("processing", "article_bc")][0]
    payload = {**good_payload(conn, staging), "lifecycle": "staging"}
    index._client.upsert(COLL, points=[raw_point(staging, payload)])
    again = rebuild(conn, index)
    assert again.deleted == 0 and staging in index.scan_payloads(COLL)


def test_rebuild_layout_fixed_only_has_fixed_chunks(conn, index, world):
    target = index_sync.Target("test", "fixed", "word", FIXED_COLL)
    rebuild(conn, index, target)
    assert set(index.scan_payloads(FIXED_COLL)) == world.chunk_ids("fixed", "ready_a", "ready_b", "tombstoned")
    assert not index._client.collection_exists(COLL)
    assert diff(conn, index, layout="fixed", collection=FIXED_COLL).is_clean()


def test_rebuild_cli_exit_0_and_prints_the_clean_diff(conn, index, world, capsys):
    assert run_rebuild(conn, index) == 0
    captured = capsys.readouterr()
    assert json.loads(captured.out)["count_delta"] == 0
    assert "event:" not in captured.out + captured.err and "data:" not in captured.out + captured.err
    assert run_sync(conn, index) == 0


# --------------------------------------------------------------------------- #
# DRIFT / MALFORMED / SCOPED / IN_FLIGHT / DELETED_DOC
# --------------------------------------------------------------------------- #
def test_drift_is_reported_in_each_key_and_exits_1(conn, index, world, capsys):
    rebuild(conn, index)
    gone = world.chunks[("ready_a", "article_bc")][0]
    changed = world.chunks[("ready_b", "article_bc")][0]
    index.delete(COLL, ids=[gone])
    index._client.set_payload(COLL, payload={"domain": "khac"}, points=[str(changed)])
    replaced = add_replaced_doc_chunk(conn)
    index._client.upsert(COLL, points=[raw_point(replaced, {**good_payload(conn, changed), "lifecycle": "ready"})])
    result = diff(conn, index)
    assert result.missing_in_index == (gone,)
    assert result.missing_in_supabase == (replaced,)
    assert result.count_delta == 0 and not result.is_clean()
    [mismatch] = result.payload_mismatches
    assert mismatch["chunk_id"] == str(changed)
    assert mismatch["fields"]["domain"]["actual"] == "khac"
    assert run_sync(conn, index) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["missing_in_index"] == [str(gone)] and out["missing_in_supabase"] == [str(replaced)]
    assert out["payload_mismatches"][0]["fields"]["domain"]["expected"] != "khac"


def test_malformed_payloads_never_abort_the_run(conn, index, world):
    rebuild(conn, index)
    extra = uuid.uuid4()
    index._client.upsert(COLL, points=[raw_point(extra, {"doc_id": str(uuid.uuid4()), "domain": "x"})])  # no law_id
    broken = world.chunks[("ready_a", "article_bc")][0]
    index._client.delete_payload(COLL, keys=["law_id"], points=[str(broken)])
    result = diff(conn, index)
    assert result.missing_in_supabase == (extra,)
    [mismatch] = result.payload_mismatches
    assert mismatch["chunk_id"] == str(broken) and mismatch["fields"]["law_id"]["actual"] is None
    assert run_sync(conn, index) == 1


def test_a_doc_id_check_compares_only_that_document(conn, index, world):
    rebuild(conn, index)
    index.delete(COLL, ids=[world.chunks[("ready_b", "article_bc")][0]])
    assert run_sync(conn, index, "--doc-id", str(world.docs["ready_a"])) == 0
    assert run_sync(conn, index, "--doc-id", str(world.docs["ready_b"])) == 1


def test_full_mode_ignores_processing_docs_but_doc_id_mode_expects_staging(conn, index, world):
    rebuild(conn, index)
    first, second = world.chunks[("processing", "article_bc")]
    index._client.upsert(COLL, points=[raw_point(first, {**good_payload(conn, first), "lifecycle": "staging"})])
    assert diff(conn, index).is_clean()
    assert run_sync(conn, index) == 0
    processing = world.docs["processing"]
    partial = diff(conn, index, doc_id=processing)
    assert partial.missing_in_index == (second,) and partial.missing_in_supabase == ()
    index._client.upsert(COLL, points=[raw_point(second, {**good_payload(conn, second), "lifecycle": "staging"})])
    assert run_sync(conn, index, "--doc-id", str(processing)) == 0


def test_doc_id_of_a_missing_row_expects_no_points(conn, index, world):
    rebuild(conn, index)
    ghost = uuid.uuid4()
    assert run_sync(conn, index, "--doc-id", str(ghost)) == 0
    leftover = uuid.uuid4()
    index._client.upsert(COLL, points=[raw_point(leftover, {"doc_id": str(ghost)})])
    assert diff(conn, index, doc_id=ghost).missing_in_supabase == (leftover,)
    assert run_sync(conn, index, "--doc-id", str(ghost)) == 1


def test_replaced_doc_expects_no_points(conn, index, world):
    rebuild(conn, index)
    replaced = add_replaced_doc_chunk(conn)
    (doc_id,) = conn.execute("SELECT doc_id FROM public.chunks WHERE chunk_id = %s", (replaced,)).fetchone()
    assert diff(conn, index, doc_id=doc_id).is_clean()
    index._client.upsert(COLL, points=[raw_point(replaced, {"doc_id": str(doc_id)})])
    assert diff(conn, index, doc_id=doc_id).missing_in_supabase == (replaced,)


# --------------------------------------------------------------------------- #
# ORPHAN_PURGE / STORAGE_PURGE
# --------------------------------------------------------------------------- #
def test_purge_deletes_only_chunkless_points_and_exits_by_the_remaining_drift(conn, index, world, capsys):
    rebuild(conn, index)
    orphan = uuid.uuid4()
    index._client.upsert(COLL, points=[raw_point(orphan, good_payload(conn, world.chunks[("ready_a", "article_bc")][0]))])
    replaced = add_replaced_doc_chunk(conn)
    index._client.upsert(COLL, points=[raw_point(replaced, {"doc_id": str(uuid.uuid4())})])
    assert run_sync(conn, index, "--purge-orphans", store=FakeObjectStore()) == 1
    payloads = index.scan_payloads(COLL)
    assert orphan not in payloads and replaced in payloads
    assert json.loads(capsys.readouterr().out)["missing_in_supabase"] == [str(replaced)]
    index.delete(COLL, ids=[replaced])
    other = uuid.uuid4()
    index._client.upsert(COLL, points=[raw_point(other, {"doc_id": str(uuid.uuid4())})])
    assert run_sync(conn, index, "--purge-orphans", store=FakeObjectStore()) == 0


def test_purge_skips_in_flight_processing_points_in_full_mode(conn, index, world):
    rebuild(conn, index)
    staging = world.chunks[("processing", "article_bc")][0]
    index._client.upsert(COLL, points=[raw_point(staging, {"doc_id": str(world.docs["processing"])})])
    assert index_sync.purge_orphan_points(conn, index, COLL) == []
    orphan = uuid.uuid4()
    index._client.upsert(COLL, points=[raw_point(orphan, {"doc_id": str(uuid.uuid4())})])
    assert index_sync.purge_orphan_points(conn, index, COLL, doc_id=None) == [orphan]


def test_doc_id_purge_only_considers_that_document_and_skips_storage(conn, index, world):
    rebuild(conn, index)
    ghost = uuid.uuid4()
    mine, theirs = uuid.uuid4(), uuid.uuid4()
    index._client.upsert(COLL, points=[raw_point(mine, {"doc_id": str(ghost)}), raw_point(theirs, {"doc_id": str(uuid.uuid4())})])
    store = FakeObjectStore({f"documents/{uuid.uuid4()}.pdf": NOW - timedelta(hours=48)})
    assert run_sync(conn, index, "--purge-orphans", "--doc-id", str(ghost), store=store) == 0  # `theirs` stays: out of scope
    payloads = index.scan_payloads(COLL)
    assert mine not in payloads and theirs in payloads
    assert store.removed == []


def test_storage_purge_deletes_only_old_unreferenced_document_files(conn, world):
    orphan_old, orphan_new = uuid.uuid4(), uuid.uuid4()
    upper = f"documents/{str(uuid.uuid4()).upper()}.pdf"
    snapshot = f"snapshots/{uuid.uuid4()}.pdf"
    store = FakeObjectStore({
        f"documents/{orphan_old}.pdf": NOW - timedelta(hours=25),
        f"documents/{orphan_new}.pdf": NOW - timedelta(hours=1),
        f"documents/{world.docs['tombstoned']}.pdf": NOW - timedelta(hours=25),
        f"documents/{world.docs['ready_a']}.pdf": NOW - timedelta(days=30),
        "documents/junk.txt": NOW - timedelta(days=9),
        upper: NOW - timedelta(days=9),
        snapshot: NOW - timedelta(days=9),
    })
    result = index_sync.purge_storage_orphans(conn, store, NOW)
    assert result.deleted == [f"documents/{orphan_old}.pdf"] == store.removed
    assert {name for name, _ in result.skipped} == {"documents/junk.txt", upper}
    assert {f"documents/{orphan_new}.pdf", snapshot, upper, "documents/junk.txt"} <= set(store.objects)


def test_storage_purge_accepts_html_objects_and_keeps_referenced_ones(conn, world):
    orphan = uuid.uuid4()
    store = FakeObjectStore({
        f"documents/{orphan}.html": NOW - timedelta(hours=25),
        f"documents/{world.docs['ready_a']}.html": NOW - timedelta(days=30),
    })
    result = index_sync.purge_storage_orphans(conn, store, NOW)
    assert result.deleted == [f"documents/{orphan}.html"]
    assert result.skipped == []


def test_cli_purge_runs_the_storage_purge_in_full_mode(conn, index, world, capsys):
    rebuild(conn, index)
    old = f"documents/{uuid.uuid4()}.pdf"
    store = FakeObjectStore({old: NOW - timedelta(hours=30), "documents/junk.txt": NOW - timedelta(hours=30)})
    assert run_sync(conn, index, "--purge-orphans", store=store) == 0
    assert store.removed == [old]
    err = capsys.readouterr().err
    assert "documents/junk.txt" in err and "unparseable" in err


# --------------------------------------------------------------------------- #
# Preconditions (exit 2) and availability (exit 4)
# --------------------------------------------------------------------------- #
def test_existing_collection_with_another_dimension_is_left_untouched(conn, index, world, capsys):
    index._client.create_collection(
        COLL,
        vectors_config={"dense": models.VectorParams(size=4, distance=models.Distance.COSINE)},
        sparse_vectors_config={"sparse_bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)},
    )
    before = index._client.get_collection(COLL).config.params
    with pytest.raises(CollectionConfigMismatch):
        rebuild(conn, index)
    assert run_rebuild(conn, index) == 2
    assert "rebuild_index: collection_config_mismatch:" in capsys.readouterr().err
    assert index._client.get_collection(COLL).config.params == before
    assert index.scan_payloads(COLL) == {}


_SCOPED_ARTICLE_BC_CHUNK = (
    "SELECT c.chunk_id FROM public.chunks c JOIN public.documents d ON d.doc_id = c.doc_id "
    "WHERE c.layout = 'article_bc' AND d.status = 'ready' ORDER BY c.chunk_id LIMIT 1"
)


@pytest.mark.parametrize(
    "setup, code",
    [
        ("DELETE FROM public.corpus_versions WHERE name = 'test'", "corpus_version_missing"),
        ("UPDATE public.corpus_versions SET avgdl = 0 WHERE name = 'test'", "avgdl_not_computed"),
        ("UPDATE public.chunk_terms SET counts = '{\"abc\": 1}'::jsonb "
         f"WHERE chunk_id = ({_SCOPED_ARTICLE_BC_CHUNK})", "chunk_terms_invalid"),
        ("UPDATE public.chunk_terms SET counts = '{\"1\": \"many\"}'::jsonb "
         f"WHERE chunk_id = ({_SCOPED_ARTICLE_BC_CHUNK})", "chunk_terms_invalid"),
        (f"DELETE FROM public.chunk_terms WHERE chunk_id = ({_SCOPED_ARTICLE_BC_CHUNK})",
         "chunk_terms_missing"),
    ],
    ids=["no_params", "avgdl_zero", "non_int_key", "non_number_tf", "missing_terms"],
)
def test_bad_preconditions_exit_2_before_anything_is_written(conn, index, world, capsys, setup, code):
    conn.execute(setup)
    assert run_rebuild(conn, index) == 2
    err = capsys.readouterr().err
    assert err.startswith(f"rebuild_index: {code}:") and len(err.strip().splitlines()) == 1
    assert not index._client.collection_exists(COLL)


def test_syllable_tokenizer_without_its_chunk_terms_exits_2(conn, index, world, capsys):
    assert run_rebuild(conn, index, "--tokenizer", "syllable") == 2
    assert "rebuild_index: chunk_terms_missing:" in capsys.readouterr().err
    assert not index._client.collection_exists("test__article_bc__syllable")


def _idf_collection(index, dimension):
    index._client.create_collection(
        COLL,
        vectors_config={"dense": models.VectorParams(size=dimension, distance=models.Distance.COSINE)},
        sparse_vectors_config={"sparse_bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)},
    )


def test_recreate_replaces_a_collection_that_still_uses_qdrant_idf(conn, index, world, dimension, capsys):
    _idf_collection(index, dimension)
    assert run_rebuild(conn, index) == 2  # without the flag the old config is refused
    assert run_rebuild(conn, index, "--recreate") == 0
    modifier = index._client.get_collection(COLL).config.params.sparse_vectors["sparse_bm25"].modifier
    assert modifier in (None, models.Modifier.NONE)
    assert diff(conn, index).is_clean()


def test_recreate_is_a_plain_rebuild_when_the_collection_is_missing(conn, index, world):
    assert run_rebuild(conn, index, "--recreate") == 0
    assert diff(conn, index).is_clean()


def test_recreate_never_drops_when_a_db_precondition_fails(conn, index, world, dimension, capsys):
    rebuild(conn, index)
    conn.execute("UPDATE public.corpus_versions SET avgdl = 0 WHERE name = 'test'")
    before = index.count(COLL)
    assert run_rebuild(conn, index, "--recreate") == 2
    assert index.count(COLL) == before > 0


def test_recreate_on_a_frozen_version_does_not_drop_before_the_fingerprint_gate(conn, index, world):
    freeze_world(conn, world)
    assert run_rebuild(conn, index, version=FROZEN, env=FROZEN_ENV) == 0
    before = index.count(FROZEN_COLL)
    conn.execute("UPDATE public.documents SET title_vi = 'changed' WHERE doc_id = %s", (world.docs["ready_a"],))
    assert run_rebuild(conn, index, "--recreate", env=FROZEN_ENV, version=FROZEN) == 5
    assert index.count(FROZEN_COLL) == before > 0


def test_query_term_statistics_count_only_ready_undeleted_chunks_of_the_layout(conn, world):
    from rag.query_terms import PostgresTermLookup, TermStats
    ready = world.chunk_ids("article_bc", "ready_a", "ready_b")
    stats = PostgresTermLookup(conn).stats(COLL, [7, 900, 901, 123456])
    # tombstoned and processing documents' chunks (and the fixed layout) never count
    assert stats == TermStats(len(ready), {7: len(ready), 900: len(ready) // 2, 901: len(ready) // 2})
    conn.execute("UPDATE public.documents SET deleted_at = now() WHERE doc_id = %s", (world.docs["ready_b"],))
    after = PostgresTermLookup(conn).stats(COLL, [7])
    assert after == TermStats(len(ready) // 2, {7: len(ready) // 2})
    assert PostgresTermLookup(conn).stats(COLL, []).n == after.n


def test_frozen_statistics_count_exactly_the_members(conn, world):
    from rag.query_terms import PostgresTermLookup, TermStats
    freeze_world(conn, world, members=("ready_a",))  # ready_b is a ready, undeleted non-member
    members = world.chunk_ids("article_bc", "ready_a")
    stats = PostgresTermLookup(conn).stats(FROZEN_COLL, [7, 900, 901])
    assert stats == TermStats(len(members), {7: len(members), 900: 1, 901: 1})


def test_frozen_statistics_still_count_a_tombstoned_member(conn, world):
    from rag.query_terms import PostgresTermLookup
    freeze_world(conn, world, members=("ready_a", "tombstoned"))  # frozen collections serve it as ready
    expected = len(world.chunk_ids("article_bc", "ready_a", "tombstoned"))
    stats = PostgresTermLookup(conn).stats(FROZEN_COLL, [7])
    assert stats.n == expected and stats.df == {7: expected}
    conn.execute("UPDATE public.documents SET deleted_at = now() WHERE doc_id = %s", (world.docs["ready_a"],))
    assert PostgresTermLookup(conn).stats(FROZEN_COLL, [7]).n == expected


def test_sync_check_still_rejects_a_frozen_version(conn, capsys):
    called = []
    code = load_cli("sync_check").main(
        ["--version", FROZEN, "--layout", "article_bc"], FROZEN_ENV,
        make_index=lambda url, key: called.append(url), open_db=lambda dsn: nullcontext(conn),
    )
    assert code == 2
    assert "sync_check: frozen_version_unsupported:" in capsys.readouterr().err
    assert called == []


def test_frozen_rebuild_is_member_scoped_and_forces_members_ready(conn, index, world):
    freeze_world(conn, world)
    index.ensure_collection(CollectionSpec(name=FROZEN_COLL, dimension=load_models_config().dimension))
    stale = world.chunks[("processing", "article_bc")][0]
    index._client.upsert(
        FROZEN_COLL,
        points=[raw_point(stale, {"doc_id": str(world.docs["processing"]), "lifecycle": "staging"})],
    )

    result = rebuild(conn, index, FROZEN_TARGET)

    members = world.chunk_ids("article_bc", "ready_a", "ready_b", "tombstoned")
    payloads = index.scan_payloads(FROZEN_COLL)
    assert set(payloads) == members
    assert result == index_sync.RebuildResult(upserted=len(members), deleted=1)
    # A member tombstoned after the freeze is rebuilt as part of the freeze-time state.
    assert {payload["lifecycle"] for payload in payloads.values()} == {"ready"}


def test_frozen_rebuild_exits_5_when_a_member_changes(conn, index, world, capsys):
    freeze_world(conn, world)
    conn.execute(
        "UPDATE public.documents SET title_vi = 'changed' WHERE doc_id = %s", (world.docs["ready_a"],)
    )
    assert run_rebuild(conn, index, env=FROZEN_ENV, version=FROZEN) == 5
    err = capsys.readouterr().err.strip()
    assert err.startswith("rebuild_index: fingerprint_mismatch:") and len(err.splitlines()) == 1
    assert not index._client.collection_exists(FROZEN_COLL)


def test_frozen_rebuild_exits_5_when_the_chunk_config_changes(conn, index, world, monkeypatch):
    freeze_world(conn, world)
    monkeypatch.setattr(
        index_sync, "load_chunk_config", lambda: replace(load_chunk_config(), fixed_window_tokens=600)
    )
    with pytest.raises(index_sync.SyncError) as raised:
        rebuild(conn, index, FROZEN_TARGET)
    assert (raised.value.code, raised.value.exit_code) == ("fingerprint_mismatch", 5)
    assert not index._client.collection_exists(FROZEN_COLL)


def test_frozen_rebuild_with_no_member_chunks_creates_an_empty_collection(conn, index, world):
    doc_id = uuid.uuid4()
    conn.execute(
        "INSERT INTO public.documents (doc_id, law_id, title_vi, domain, doc_type, issued_date, "
        "effective_date, content_hash, status) VALUES (%s, %s, 't', 'dan_su', 'luat', "
        "'2014-01-01', '2015-01-01', %s, 'ready')",
        (doc_id, f"empty-{doc_id}", str(doc_id)),
    )
    freeze_rows(conn, [doc_id])

    result = rebuild(conn, index, FROZEN_TARGET)

    assert result == index_sync.RebuildResult(upserted=0, deleted=0)
    assert index._client.collection_exists(FROZEN_COLL)
    assert index.scan_payloads(FROZEN_COLL) == {}


def test_frozen_rebuild_with_no_version_row_exits_2_before_any_write(conn, index):
    with pytest.raises(index_sync.SyncError) as raised:
        rebuild(conn, index, FROZEN_TARGET)
    assert (raised.value.code, raised.value.exit_code) == ("corpus_version_missing", 2)
    assert not index._client.collection_exists(FROZEN_COLL)


def test_frozen_cli_with_no_version_row_exits_2_without_claiming_verification(conn, index, capsys):
    assert run_rebuild(conn, index, env=FROZEN_ENV, version=FROZEN) == 2
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err.strip().splitlines() == [
        "rebuild_index: corpus_version_missing: "
        f"no corpus_versions row for frozen version {FROZEN!r} (article_bc/word)"
    ]
    assert not index._client.collection_exists(FROZEN_COLL)


def test_frozen_cli_reports_fingerprint_verified_and_skips_the_diff(conn, index, world, capsys):
    freeze_world(conn, world)
    assert run_rebuild(conn, index, env=FROZEN_ENV, version=FROZEN) == 0
    out = capsys.readouterr()
    assert json.loads(out.out) == {
        "collection": FROZEN_COLL,
        "upserted": 6,
        "deleted": 0,
        "fingerprint_verified": True,
    }
    assert out.err.strip().splitlines() == [
        f"rebuild_index: rebuilt {FROZEN_COLL}: upserted 6, deleted 0"
    ]


@pytest.mark.parametrize("script", ["sync_check", "rebuild_index"])
def test_invalid_input_exits_2_with_one_line(script, conn, capsys):
    cli = load_cli(script)
    kwargs = dict(make_index=lambda url, key: pytest.fail("must not connect"), open_db=lambda dsn: nullcontext(conn))
    assert cli.main(["--version", "live"], {**ENV, "APP_ENV": "dev"}, **kwargs) == 2  # live__ outside prod
    assert cli.main(["--version", "test"], {k: v for k, v in ENV.items() if k != "QDRANT_URL"}, **kwargs) == 2
    assert cli.main(["--version", "test"], {k: v for k, v in ENV.items() if k != "DATABASE_URL"}, **kwargs) == 2
    errs = capsys.readouterr().err.strip().splitlines()
    assert len(errs) == 3 and all(line.startswith(f"{script}: invalid_input:") for line in errs)


def test_sync_check_rejects_a_bad_doc_id_and_missing_storage_env(conn, index, capsys):
    assert run_sync(conn, index, "--doc-id", "nope") == 2
    no_storage = {k: v for k, v in ENV.items() if k != "SUPABASE_SERVICE_ROLE_KEY"}
    assert run_sync(conn, index, "--purge-orphans", env=no_storage) == 2
    errs = capsys.readouterr().err.strip().splitlines()
    assert len(errs) == 2 and all(line.startswith("sync_check: invalid_input:") for line in errs)


def test_unavailable_qdrant_database_and_storage_exit_4(conn, index, world, capsys):
    down = QdrantIndex(_Boom(_unexpected(503)))
    assert run_sync(conn, down) == 4
    assert run_rebuild(conn, down) == 4

    def refuse(dsn):
        raise psycopg.OperationalError("connection refused")

    cli = load_cli("sync_check")
    assert cli.main(["--version", "test"], ENV, make_index=lambda u, k: index, open_db=refuse) == 4
    rebuild(conn, index)

    class Broken:
        def list(self, prefix):
            raise ObjectStoreUnavailable("storage answered 503")

    assert run_sync(conn, index, "--purge-orphans", store=Broken()) == 4
    errs = capsys.readouterr().err.strip().splitlines()
    codes = [line.split(": ")[1] for line in errs if not line.startswith(("sync_check: purged", "rebuild_index: rebuilt"))]
    assert codes == ["search_index_unavailable", "search_index_unavailable", "database_unavailable", "object_store_unavailable"]
    assert all("event:" not in line and "data:" not in line for line in errs)


def test_an_unexpected_remote_error_is_one_line_exit_4(conn, capsys):
    broken = QdrantIndex(_Boom(_unexpected(401)))
    assert run_sync(conn, broken) == 4
    err = capsys.readouterr().err.strip()
    assert err.startswith("sync_check: error: UnexpectedResponse:") and len(err.splitlines()) == 1


# --------------------------------------------------------------------------- #
# Pure helpers
# --------------------------------------------------------------------------- #
def test_diff_json_is_sorted_strings():
    a, b = uuid.UUID(int=2), uuid.UUID(int=1)
    out = index_sync.SyncDiff(missing_in_index=(a, b), count_delta=-2).to_json()
    assert out == {
        "missing_in_index": [str(b), str(a)], "missing_in_supabase": [], "payload_mismatches": [], "count_delta": -2,
    }


@pytest.mark.parametrize(
    "exc, expected",
    [
        (index_sync.SyncError("x", "m"), (2, "x")),
        (SearchIndexUnavailable("m"), (4, "search_index_unavailable")),
        (ValueError("m"), (2, "invalid_input")),
        (RuntimeError("m"), (4, "error")),
    ],
)
def test_classify_maps_exceptions_to_exit_codes(exc, expected):
    code, name, _ = index_sync.classify(exc)
    assert (code, name) == expected


@pytest.mark.parametrize(
    "extra, bucket",
    [({"STORAGE_BUCKET": "my-bucket"}, "my-bucket"), ({}, "rag-corpus-store"), ({"STORAGE_BUCKET": ""}, "rag-corpus-store")],
)
def test_default_store_uses_the_configured_bucket_or_the_default(monkeypatch, extra, bucket):
    cli = load_cli("sync_check")
    calls = []
    monkeypatch.setattr(cli, "connect_store", lambda *args: calls.append(args) or "store")
    assert cli._default_store({"SUPABASE_URL": "https://abc.supabase.co", "SUPABASE_SERVICE_ROLE_KEY": "k", **extra}) == "store"
    assert calls == [("https://abc.supabase.co", "k", bucket)]


def test_open_readonly_pins_one_snapshot(monkeypatch):
    class FakeConn:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    fake = FakeConn()
    monkeypatch.setattr(psycopg, "connect", lambda dsn: fake)
    with index_sync.open_readonly("dsn") as conn:
        assert conn.read_only is True
        assert conn.isolation_level == psycopg.IsolationLevel.REPEATABLE_READ
