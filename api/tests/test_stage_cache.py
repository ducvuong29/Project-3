"""Story 4.3: the stage cache at the pipeline seam, the store and the eval-only legs."""
from __future__ import annotations

import json
import logging
from datetime import date
from types import SimpleNamespace

import pytest

from adapters.llm.fake import FakeChecker
from adapters.rerank.fake import FakeReranker
from rag.model_ports import RerankResult, TokenUsage
from rag.query_terms import TermStats
from rag.stage_cache import InMemoryStageStore, PostgresStageStore, StageCache
from rag.stage_codecs import PartHitsCodec, RerankCodec
from rag.stage_keys import CACHED_STAGES, StageKeyer
from rag.stages.rerank import RerankOutcome
from test_ground_stage import batch
from test_pipeline import (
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

CORPUS = "corpus-v1"
FINGERPRINT = "fp-1"
EIGHT = sorted(CACHED_STAGES)


class AnyTerms:
    """A term lookup that knows every term, so each Part gets a sparse query vector."""

    def lookup(self, tokenizer, terms):
        return {term: index for index, term in enumerate(sorted(set(terms)), start=1)}

    def stats(self, collection, term_ids):
        return TermStats(10, {term_id: 1 for term_id in term_ids})


class CountingReranker(FakeReranker):
    """A reranker that reports provider usage like the real adapter."""

    def rerank(self, request):
        result = super().rerank(request)
        return RerankResult(
            results=result.results, usage=TokenUsage(prompt_tokens=7, total_tokens=7)
        )


def _scenario(chunk, *, checker_verdict: str = "grounded"):
    """Fresh fakes (with call counters) for one V5b-shaped request."""
    return SimpleNamespace(
        generator=ScriptedGenerator([
            SPLIT_ONE,
            claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])),
            EMPTY_CLAIMS,
        ]),
        checker=FakeChecker([batch(("c1", checker_verdict, [chunk.chunk_id]))]),
        reranker=CountingReranker(),
        index=RecordingIndex([[make_hit(chunk)]], leg_responses=[[make_hit(chunk)], [make_hit(chunk)]]),
    )


def run(chunk, store, *, rung="V5b", scenario=None, **overrides):
    scenario = scenario or _scenario(chunk)
    options = dict(
        config=make_config(rung),
        chunks=[chunk],
        generator=scenario.generator,
        checker=scenario.checker,
        reranker=scenario.reranker,
        index=scenario.index,
        stage_cache=True,
        eval_privileged=True,
        question_id="q-001",
        corpus_version=CORPUS,
        corpus_fingerprint=FINGERPRINT,
        stage_store=store,
        terms=AnyTerms(),
    )
    options.update(overrides)
    case = run_case(**options)
    case.scenario = scenario
    return case


def _normalized(case):
    rows = []
    for event in case.events:
        data = event.model_dump(mode="json")
        data.pop("conversation_id", None)
        if event.type == "final":
            data["usage"] = {}
        rows.append(data)
    return rows


# -------------------------------------------------------------------- full item, cold and replay


def test_a_cold_v5b_item_writes_exactly_the_eight_stage_rows_and_reports_zero_hits() -> None:
    store = InMemoryStageStore()
    case = run(make_chunk(), store)

    assert sorted(store.stages()) == EIGHT
    assert len(store.rows) == 8
    assert final_of(case.events).usage.cache_hits == {stage: 0 for stage in EIGHT}


def test_a_replay_hits_every_stage_and_calls_no_provider_and_no_index() -> None:
    chunk = make_chunk()
    store = InMemoryStageStore()
    cold = run(chunk, store)
    replay = run(chunk, store, scenario=_scenario(chunk))
    scenario = replay.scenario

    usage = final_of(replay.events).usage
    assert usage.cache_hits == {stage: 1 for stage in EIGHT}
    assert scenario.generator.calls == 0
    assert scenario.checker.calls == 0
    assert scenario.reranker.calls == 0
    assert replay.embedder.calls == 0
    assert scenario.index.queries == [] and scenario.index.leg_queries == []
    assert all(count == 0 for count in usage.tokens.values())
    assert len(store.rows) == 8  # nothing new written
    assert _normalized(replay) == _normalized(cold)


def test_a_cold_run_reports_embed_and_rerank_tokens_and_a_hit_adds_none() -> None:
    chunk = make_chunk()
    store = InMemoryStageStore()
    cold = final_of(run(chunk, store).events).usage.tokens
    assert cold["embed_prompt"] > 0 and cold["rerank_prompt"] == 7
    replay = final_of(run(chunk, store).events).usage.tokens
    assert replay["embed_prompt"] == 0 and replay["rerank_prompt"] == 0


def test_cache_on_and_off_give_identical_events_except_usage() -> None:
    chunk = make_chunk()
    off = run(chunk, InMemoryStageStore(), stage_cache=False)
    on = run(chunk, InMemoryStageStore())
    assert final_of(off.events).usage.cache_hits == {}
    assert _normalized(on) == _normalized(off)


# -------------------------------------------------------------------- partial invalidation


def test_a_gate_only_change_recomputes_only_the_gate() -> None:
    chunk = make_chunk()
    store = InMemoryStageStore()
    run(chunk, store, rung="B_thr", config=make_config("B_thr", refusal_threshold=0.5))
    second = run(
        chunk, store, rung="B_thr", config=make_config("B_thr", refusal_threshold=0.4),
    )
    hits = final_of(second.events).usage.cache_hits
    assert hits and all(value == 1 for value in hits.values())
    assert "gate" not in hits and "ground" not in hits
    assert second.scenario.generator.calls == 0
    assert second.scenario.reranker.calls == 0
    assert second.result.gate_outcome == "passed"


def test_a_fusion_only_change_keeps_split_embed_and_both_legs() -> None:
    chunk = make_chunk()
    store = InMemoryStageStore()
    run(chunk, store, rung="V3")
    second = run(chunk, store, rung="V3", config=make_config("V3", rrf_k=30))
    hits = final_of(second.events).usage.cache_hits
    for stage in ("split", "embed", "retrieve_dense", "retrieve_sparse"):
        assert hits[stage] == 1, stage
    for stage in ("retrieve", "rerank", "generate"):
        assert hits[stage] == 0, stage
    assert second.scenario.index.leg_queries == []
    assert len(second.scenario.index.queries) == 1


def test_a_date_change_keeps_split_and_embed_only() -> None:
    chunk = make_chunk()
    store = InMemoryStageStore()
    run(chunk, store)
    second = run(chunk, store, question_date=date(2024, 1, 1))
    hits = final_of(second.events).usage.cache_hits
    assert {stage for stage, value in hits.items() if value} == {"split", "embed"}


def test_v5b_replays_v5a_verdicts_with_no_generator_or_checker_call() -> None:
    chunk = make_chunk()
    store = InMemoryStageStore()
    v5a = run(chunk, store, rung="V5a")
    v5b = run(chunk, store, rung="V5b")
    assert v5b.scenario.generator.calls == 0 and v5b.scenario.checker.calls == 0
    assert final_of(v5b.events).usage.cache_hits["ground"] == 1
    claims_a = [event for event in v5a.events if event.type == "claim"]
    claims_b = [event for event in v5b.events if event.type == "claim"]
    assert [c.verdict for c in claims_a] == [c.verdict for c in claims_b]
    assert [c.text for c in claims_a] == [c.text for c in claims_b]


def test_a_replayed_non_grounded_verdict_is_dropped_under_enforce_and_kept_under_observe() -> None:
    chunk = make_chunk()
    store = InMemoryStageStore()
    scenario = _scenario(chunk, checker_verdict="unsupported")
    observe = run(chunk, store, rung="V5a", scenario=scenario)
    enforce = run(chunk, store, rung="V5b")
    assert enforce.scenario.checker.calls == 0
    assert [e.verdict.value for e in observe.events if e.type == "claim"] == ["unsupported"]
    assert [e for e in enforce.events if e.type == "claim"] == []


# -------------------------------------------------------------------- stop_after and retrieval-only


def test_cached_split_with_stop_after_retrieve_makes_no_generation_or_checker_call() -> None:
    from rag.contracts import StopAfter

    chunk = make_chunk()
    store = InMemoryStageStore()
    run(chunk, store)
    second = run(chunk, store, stop_after=StopAfter.retrieve)
    tokens = final_of(second.events).usage.tokens
    assert second.scenario.generator.calls == 0 and second.scenario.checker.calls == 0
    assert tokens["generate_prompt"] == 0 and tokens["ground_prompt"] == 0
    assert final_of(second.events).usage.cache_hits["split"] == 1


def test_an_uncached_retrieval_only_item_makes_one_split_call_and_stores_one_split_row() -> None:
    from rag.contracts import StopAfter

    chunk = make_chunk()
    store = InMemoryStageStore()
    case = run(chunk, store, stop_after=StopAfter.retrieve)
    assert case.scenario.generator.calls == 1
    assert store.stages().count("split") == 1
    assert sorted(store.stages()) == sorted(
        ["split", "embed", "retrieve", "retrieve_dense", "retrieve_sparse"]
    )


# -------------------------------------------------------------------- who may use the cache


@pytest.mark.parametrize("stage_cache", [False, True])
def test_a_prod_request_never_touches_the_store_and_queries_the_index_once_per_part(stage_cache) -> None:
    chunk = make_chunk()
    store = InMemoryStageStore()
    case = run(
        chunk, store, eval_privileged=False, stage_cache=stage_cache, question_id=None,
        corpus_version="live", corpus_fingerprint=None, debug=False,
    )
    assert store.reads == [] and store.writes == []
    assert final_of(case.events).usage.cache_hits == {}
    assert len(case.scenario.index.queries) == 1  # one fused query for the single Part
    assert case.scenario.index.leg_queries == []


def test_an_admin_debug_request_is_not_eval_privileged_and_runs_no_legs() -> None:
    chunk = make_chunk()
    case = run(
        chunk, InMemoryStageStore(), eval_privileged=False, stage_cache=False, debug=True,
    )
    assert case.scenario.index.leg_queries == []
    debug = next(event for event in case.events if event.type == "debug")
    assert {chunk.stage for chunk in debug.chunks} == {"retrieve", "rerank", "context"}


@pytest.mark.parametrize(
    "overrides",
    [
        {"corpus_version": "live"},
        {"corpus_fingerprint": None},
        {"question_id": None},
        {"stage_store": None},
    ],
)
def test_the_cache_stays_off_without_a_named_frozen_corpus_an_id_or_a_store(overrides) -> None:
    store = InMemoryStageStore()
    case = run(make_chunk(), store, **({"stage_store": store} | overrides))
    assert final_of(case.events).usage.cache_hits == {}
    assert store.reads == [] and store.writes == []


# -------------------------------------------------------------------- observation legs


def test_legs_run_for_an_eval_request_with_debug_and_never_feed_rerank() -> None:
    chunk, other = make_chunk(), make_chunk(text="Điều 2. Khác.")
    plain = _scenario(chunk)
    plain.index = RecordingIndex([[make_hit(chunk)]])
    off = run(
        chunk, InMemoryStageStore(), scenario=plain, stage_cache=False, debug=False,
        chunks=[chunk, other],
    )
    leg_scenario = _scenario(chunk)
    leg_scenario.index = RecordingIndex(
        [[make_hit(chunk)]], leg_responses=[[make_hit(other)], [make_hit(other)]]
    )
    on = run(
        chunk, InMemoryStageStore(), scenario=leg_scenario, stage_cache=False, debug=True,
        chunks=[chunk, other],
    )

    assert off.scenario.index.leg_queries == []
    assert len(on.scenario.index.leg_queries) == 2
    assert {q.limit for q in on.scenario.index.leg_queries} == {100}
    assert [bool(q.dense_vec) for q in on.scenario.index.leg_queries] == [True, False]
    # The rerank input is the fused list, whatever the legs returned.
    assert off.scenario.reranker.requests[0].documents == on.scenario.reranker.requests[0].documents
    debug = next(event for event in on.events if event.type == "debug")
    by_stage = {}
    for row in debug.chunks:
        by_stage.setdefault(row.stage, []).append(row.chunk_id)
    assert by_stage["dense"] == [other.chunk_id] and by_stage["sparse"] == [other.chunk_id]
    assert by_stage["retrieve"] == [chunk.chunk_id]


def test_a_failing_leg_never_changes_the_response() -> None:
    chunk = make_chunk()
    broken = _scenario(chunk)
    broken.index = RecordingIndex([[make_hit(chunk)]], leg_responses=[RuntimeError("leg down")] * 2)
    plain = _scenario(chunk)
    plain.index = RecordingIndex([[make_hit(chunk)]])
    a = run(chunk, InMemoryStageStore(), scenario=broken, stage_cache=False, debug=True)
    b = run(chunk, InMemoryStageStore(), scenario=plain, stage_cache=False, debug=False)

    def without_debug(case):
        # The debug event shifts every later ``seq`` by one.
        return [
            {key: value for key, value in row.items() if key != "seq"}
            for row in _normalized(case) if row["type"] != "debug"
        ]

    assert without_debug(a) == without_debug(b)


# -------------------------------------------------------------------- only successful results


def test_a_split_parse_failure_stores_no_row_for_it_or_anything_computed_from_it() -> None:
    chunk = make_chunk()
    scenario = _scenario(chunk)
    scenario.generator = ScriptedGenerator([
        "not json", "still not json",
        claims_json(("p1", "answer", "Câu trả lời.", [chunk.chunk_id])), EMPTY_CLAIMS,
    ])
    store = InMemoryStageStore()
    case = run(chunk, store, scenario=scenario)
    assert case.result.split_fallback is True
    assert store.rows == {}


def test_a_degraded_rerank_stores_no_rerank_row_and_poisons_nothing_downstream() -> None:
    chunk = make_chunk()
    scenario = _scenario(chunk)
    scenario.reranker = FakeReranker(fail=True)
    store = InMemoryStageStore()
    case = run(chunk, store, scenario=scenario)
    assert case.result.degraded is True
    assert "rerank" not in store.stages()
    assert "generate" not in store.stages() and "ground" not in store.stages()
    # Rows computed before the fallback are still valid and stored.
    assert {"split", "embed", "retrieve"} <= set(store.stages())


def test_a_failed_generation_is_never_stored() -> None:
    chunk = make_chunk()
    scenario = _scenario(chunk)
    scenario.generator = ScriptedGenerator([SPLIT_ONE, "bad", "bad"])
    store = InMemoryStageStore()
    case = run(chunk, store, scenario=scenario)
    assert case.result.error_code is not None
    assert "generate" not in store.stages() and "ground" not in store.stages()


def test_a_checker_parse_failure_is_never_stored() -> None:
    chunk = make_chunk()
    scenario = _scenario(chunk)
    scenario.checker = FakeChecker(["bad", "bad"])
    store = InMemoryStageStore()
    case = run(chunk, store, scenario=scenario)
    assert case.result.failed_stage == "ground"
    assert "ground" not in store.stages() and "generate" in store.stages()


# -------------------------------------------------------------------- id collisions and store faults


def test_the_same_id_with_a_different_question_misses_and_never_overwrites(caplog) -> None:
    chunk = make_chunk()
    store = InMemoryStageStore()
    run(chunk, store)
    snapshot = {key: (stage, payload) for key, (stage, payload) in store.rows.items()}
    with caplog.at_level(logging.WARNING, logger="rag.stage_cache"):
        second = run(chunk, store, question="Một câu hỏi hoàn toàn khác về lao động?")
    assert all(value == 0 for value in final_of(second.events).usage.cache_hits.values())
    assert any("stage_cache_input_mismatch" in record.message for record in caplog.records)
    assert store.rows == snapshot


def test_a_store_that_fails_on_read_and_write_is_a_miss_with_a_log_and_the_same_response(caplog) -> None:
    chunk = make_chunk()
    good = run(chunk, InMemoryStageStore())
    broken = InMemoryStageStore(fail_reads=True, fail_writes=True)
    with caplog.at_level(logging.WARNING, logger="rag.stage_cache"):
        degraded = run(chunk, broken)
    assert _normalized(degraded) == _normalized(good)
    assert all(value == 0 for value in final_of(degraded.events).usage.cache_hits.values())
    messages = [record.message for record in caplog.records]
    assert any("stage_cache_read_failed" in message for message in messages)
    assert broken.rows == {}


def test_a_write_failure_alone_is_logged_and_skipped(caplog) -> None:
    chunk = make_chunk()
    store = InMemoryStageStore(fail_writes=True)
    with caplog.at_level(logging.WARNING, logger="rag.stage_cache"):
        run(chunk, store)
    assert any("stage_cache_write_failed" in record.message for record in caplog.records)


# -------------------------------------------------------------------- StageCache unit behaviour


def _keyer() -> StageKeyer:
    config = make_config("V5b")
    from rag.stage_keys import prefix_hashes

    return StageKeyer(prefix_hashes(config), "q", "fp", date(2025, 6, 1))


class _Json:
    def encode(self, value):
        return value

    def decode(self, data):
        return data


def test_an_inactive_cache_calls_through_and_never_touches_the_store() -> None:
    store = InMemoryStageStore()
    cache = StageCache(False, store=store, keyer=_keyer())
    assert cache.run("split", lambda: 5, payload_codec=_Json()) == 5
    assert cache.hits == {} and store.reads == [] and store.writes == []


def test_a_stage_that_raises_is_recorded_as_a_miss_and_the_error_propagates() -> None:
    cache = StageCache(True, store=InMemoryStageStore(), keyer=_keyer(), input_sha256="x")

    def explode():
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        cache.run("ground", explode, payload_codec=_Json(), content={})
    assert cache.hits == {"ground": 0}


def test_a_non_cacheable_stage_is_a_pass_through_with_no_hit_entry() -> None:
    store = InMemoryStageStore()
    cache = StageCache(True, store=store, keyer=_keyer(), input_sha256="x")
    assert cache.run("hydrate", lambda: 1) == 1
    assert cache.run("gate", lambda: 2) == 2
    assert cache.hits == {} and store.reads == []


def test_a_cacheable_stage_without_a_codec_is_a_programming_error() -> None:
    cache = StageCache(True, store=InMemoryStageStore(), keyer=_keyer(), input_sha256="x")
    with pytest.raises(ValueError, match="codec"):
        cache.run("split", lambda: 1)


def test_a_none_encoding_is_not_stored_and_a_bad_payload_is_a_miss() -> None:
    store = InMemoryStageStore()
    cache = StageCache(True, store=store, keyer=_keyer(), input_sha256="x")

    class Skip(_Json):
        def encode(self, value):
            return None

    cache.run("split", lambda: 1, payload_codec=Skip())
    assert store.rows == {}

    class Boom(_Json):
        def decode(self, data):
            raise ValueError("stale")

    cache2 = StageCache(True, store=store, keyer=_keyer(), input_sha256="x")
    cache2.run("split", lambda: 1, payload_codec=_Json())
    cache3 = StageCache(True, store=store, keyer=_keyer(), input_sha256="x")
    assert cache3.run("split", lambda: 2, payload_codec=Boom()) == 2
    assert cache3.hits == {"split": 0}


def test_bypass_downstream_stops_reads_and_writes() -> None:
    store = InMemoryStageStore()
    cache = StageCache(True, store=store, keyer=_keyer(), input_sha256="x")
    cache.bypass_downstream()
    assert cache.run("split", lambda: 1, payload_codec=_Json()) == 1
    assert store.reads == [] and store.writes == [] and cache.hits == {"split": 0}


def test_codecs_treat_a_stale_payload_as_a_miss() -> None:
    chunk = make_chunk()
    codec = RerankCodec({})
    assert codec.decode({"ranked": [[str(chunk.chunk_id), 0.5]], "top_score": 0.5}) is None
    assert RerankCodec({}).encode(RerankOutcome([], degraded=True)) is None
    assert PartHitsCodec(["p1"]).decode({"p2": []}) is None
    assert list(PartHitsCodec(["p1", "p2"]).decode({"p2": [], "p1": []})) == ["p1", "p2"]


# -------------------------------------------------------------------- Postgres store


class _Cursor:
    def __init__(self, row):
        self._row = row

    def fetchone(self):
        return self._row


class _Conn:
    def __init__(self, row=None):
        self.row = row
        self.calls = []

    def execute(self, sql, params=()):
        self.calls.append((" ".join(sql.split()), params))
        return _Cursor(self.row)


def test_the_postgres_store_reads_by_key_and_inserts_once() -> None:
    conn = _Conn(row=({"v": 1},))
    store = PostgresStageStore(conn)
    assert store.get("k") == {"v": 1}
    assert conn.calls[0] == ("SELECT payload FROM public.stage_cache WHERE key = %s", ("k",))
    assert PostgresStageStore(_Conn(row=None)).get("k") is None

    store.put("k", "split", {"data": 1})
    sql, params = conn.calls[1]
    assert sql.startswith("INSERT INTO public.stage_cache (key, stage, payload)")
    assert sql.endswith("ON CONFLICT (key) DO NOTHING")
    assert params[:2] == ("k", "split")
    assert json.loads(params[2].obj if hasattr(params[2], "obj") else params[2]) == {"data": 1} if isinstance(
        getattr(params[2], "obj", None), str
    ) else params[2].obj == {"data": 1}


def test_the_migration_is_rls_deny_by_default_with_the_pk_as_the_only_index() -> None:
    from pathlib import Path

    sql = (Path(__file__).resolve().parents[1] / "db" / "migrations" / "0013_stage_cache.sql").read_text(
        encoding="utf-8"
    )
    assert "key text PRIMARY KEY CHECK (key ~ '^[0-9a-f]{64}$')" in sql
    assert "ALTER TABLE public.stage_cache ENABLE ROW LEVEL SECURITY" in sql
    assert "REVOKE ALL ON public.stage_cache FROM anon, authenticated" in sql
    assert "CREATE INDEX" not in sql.upper() and "CREATE POLICY" not in sql.upper()
