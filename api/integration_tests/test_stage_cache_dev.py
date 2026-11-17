"""Story 4.3 against dev: migration 0013, the Postgres stage store and a V5b item end to end.

Run after the owner applies 0013 to the dev project. The pipeline runs on fakes (no provider,
no Qdrant); only the store is real, so this proves the SQL, jsonb round trips and the
"8 rows, then 0 provider calls on replay" acceptance criteria. Every row the test creates is
removed in ``finally`` (keys are unique per run: the question id is a fresh uuid).
"""

from __future__ import annotations

import sys
import uuid
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest
from psycopg import errors

from conftest import DevEnv

_TESTS = Path(__file__).resolve().parents[1] / "tests"
if str(_TESTS) not in sys.path:
    sys.path.append(str(_TESTS))

from adapters.llm.fake import FakeChecker  # noqa: E402
from rag.stage_cache import PostgresStageStore  # noqa: E402
from rag.stage_keys import CACHED_STAGES  # noqa: E402
from test_ground_stage import batch  # noqa: E402
from test_pipeline import (  # noqa: E402
    EMPTY_CLAIMS,
    SPLIT_ONE,
    RecordingIndex,
    ScriptedGenerator,
    claims_json,
    final_of,
    make_chunk,
    make_config,
    make_hit,
    run_case,
)
from test_stage_cache import AnyTerms  # noqa: E402


@pytest.fixture()
def conn(dev_env: DevEnv) -> Iterator[psycopg.Connection]:
    with psycopg.connect(dev_env.database_url, autocommit=True) as c:
        if c.execute("SELECT to_regclass('public.stage_cache')").fetchone()[0] is None:
            pytest.fail("public.stage_cache is missing: the owner must apply migration 0013 to dev", pytrace=False)
        yield c


class RecordingStore(PostgresStageStore):
    """The real store that remembers the keys it wrote, so the test can remove exactly them."""

    def __init__(self, conn: psycopg.Connection) -> None:
        super().__init__(conn)
        self.written: list[str] = []

    def put(self, key: str, stage: str, payload: dict) -> None:
        super().put(key, stage, payload)
        self.written.append(key)


def _v5b_item(store: PostgresStageStore, question_id: str, chunk):
    generator = ScriptedGenerator([
        SPLIT_ONE, claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])), EMPTY_CLAIMS,
    ])
    checker = FakeChecker([batch(("c1", "grounded", [chunk.chunk_id]))])
    index = RecordingIndex(
        [[make_hit(chunk)]], leg_responses=[[make_hit(chunk)], [make_hit(chunk)]]
    )
    case = run_case(
        config=make_config("V5b"), chunks=[chunk], generator=generator, checker=checker, index=index,
        terms=AnyTerms(), stage_cache=True, eval_privileged=True, question_id=question_id,
        corpus_version="it-corpus", corpus_fingerprint="it-fingerprint", stage_store=store,
    )
    case.generator, case.checker = generator, checker
    return case


def test_client_roles_are_denied(conn: psycopg.Connection) -> None:
    for role in ("anon", "authenticated"):
        conn.execute(f"SET ROLE {role}")
        try:
            with pytest.raises(errors.InsufficientPrivilege):
                conn.execute("SELECT * FROM public.stage_cache")
        finally:
            conn.execute("RESET ROLE")


def test_a_v5b_item_writes_eight_rows_and_the_replay_calls_no_provider(conn: psycopg.Connection) -> None:
    question_id = f"it-{uuid.uuid4().hex}"
    store = RecordingStore(conn)
    chunk = make_chunk()  # one chunk for both runs: keys and cached ids must line up
    try:
        cold = _v5b_item(store, question_id, chunk)
        assert len(store.written) == len(set(store.written)) == len(CACHED_STAGES) == 8
        rows = conn.execute(
            "SELECT stage FROM public.stage_cache WHERE key = ANY(%s)", (store.written,)
        ).fetchall()
        assert sorted(stage for (stage,) in rows) == sorted(CACHED_STAGES)
        assert final_of(cold.events).usage.cache_hits == {stage: 0 for stage in CACHED_STAGES}

        replay = _v5b_item(store, question_id, chunk)
        assert replay.generator.calls == 0 and replay.checker.calls == 0
        assert replay.embedder.calls == 0 and replay.index.queries == [] and replay.index.leg_queries == []
        assert final_of(replay.events).usage.cache_hits == {stage: 1 for stage in CACHED_STAGES}
        assert len(store.written) == 8  # the replay wrote nothing
    finally:
        conn.execute("DELETE FROM public.stage_cache WHERE key = ANY(%s)", (store.written,))


def test_a_second_insert_of_the_same_key_never_overwrites(conn: psycopg.Connection) -> None:
    store = PostgresStageStore(conn)
    key = uuid.uuid4().hex + uuid.uuid4().hex
    try:
        store.put(key, "split", {"v": 1, "input_sha256": "a", "data": {"x": 1.5}})
        store.put(key, "split", {"v": 1, "input_sha256": "b", "data": {"x": 2}})
        assert store.get(key) == {"v": 1, "input_sha256": "a", "data": {"x": 1.5}}
        assert store.get("0" * 64) is None
    finally:
        conn.execute("DELETE FROM public.stage_cache WHERE key = %s", (key,))
