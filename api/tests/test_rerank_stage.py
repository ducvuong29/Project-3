"""Per-Part pools, union and failure semantics."""
import pytest

from adapters.rerank.fake import FakeReranker
from rag.contracts import Part
from rag.model_ports import RerankHit, RerankResult
from rag.stages.rerank import rerank_parts
from test_pipeline import make_chunk, make_config, make_hit

def fixture():
    chunks = [make_chunk(text=str(i)) for i in range(5)]
    hits = [make_hit(chunk, 1 - i / 10) for i, chunk in enumerate(chunks)]
    parts = [Part(part_id="p1", text="question one"), Part(part_id="p2", text="question two")]
    return chunks, hits, parts, {chunk.chunk_id: chunk for chunk in chunks}

def test_per_part_pool_hydration_drops_and_best_score_union():
    chunks, hits, parts, fetched = fixture()
    del fetched[chunks[1].chunk_id]
    class Reranker(FakeReranker):
        def rerank(self, request):
            super().rerank(request)
            scores = [.4, .3] if len(self.requests) == 1 else [.9, .2]
            return RerankResult(results=[RerankHit(index=i, relevance_score=s) for i, s in enumerate(scores)])
    reranker = Reranker()
    outcome = rerank_parts(parts, {"p1": hits, "p2": [hits[0], hits[3]]}, fetched,
                           make_config("V3", rerank_pool_size=2, top_k=2), reranker)
    assert [r.query for r in reranker.requests] == [p.text for p in parts]
    assert reranker.requests[0].documents == ["0", "2"]
    assert all(r.top_n == len(r.documents) == 2 for r in reranker.requests)
    assert outcome.ranked[0][0].chunk_id == chunks[0].chunk_id
    assert outcome.ranked[0][0].score == .9
    assert len(outcome.ranked) == 2 and not outcome.degraded

def test_partial_tiers_ranked_ahead_of_fused_scores():
    from dataclasses import replace
    chunks, hits, parts, fetched = fixture()
    hits = [replace(hit, score=1) for hit in hits]
    outcome = rerank_parts(parts[:1], {"p1": hits}, fetched, make_config("V3"),
                           FakeReranker([.01, .02, .03, .04, .05], partial=1))
    assert outcome.degraded
    assert [hit.chunk_id for hit, _ in outcome.ranked] == [chunks[4].chunk_id] + [c.chunk_id for c in chunks[:4]]

def test_any_part_failure_discards_all_reranked_scores(caplog):
    chunks, hits, parts, fetched = fixture()
    class LateFailure(FakeReranker):
        def rerank(self, request):
            if self.calls:
                raise TimeoutError("down")
            return super().rerank(request)
    for reranker, nonfinite in [(LateFailure(), False), (FakeReranker(nan_at=0), True),
                               (FakeReranker(fail=True), False)]:
        outcome = rerank_parts(parts, {"p1": hits[:3], "p2": hits[2:]}, fetched,
                               make_config("V3", top_k=2), reranker)
        assert outcome.degraded and outcome.nonfinite == nonfinite
        assert [hit for hit, _ in outcome.ranked] == hits[:2]
        assert outcome.top_score is None
    assert "rerank failed; using whole-request fused fallback" in caplog.text
    assert "TimeoutError: down" in caplog.text
    assert any(record.exc_info for record in caplog.records)


def test_nonfinite_adapter_error_keeps_cause_for_gate():
    from rag.model_ports import RerankUnavailable
    chunks, hits, parts, fetched = fixture()
    class Reranker:
        def rerank(self, request):
            raise RerankUnavailable("non-finite provider score", nonfinite=True)
    outcome = rerank_parts(parts, {"p1": hits}, fetched, make_config("V3"), Reranker())
    assert outcome.degraded and outcome.nonfinite


def test_partial_thirty_of_fifty_keeps_ranked_scores_then_fused_remainder():
    chunks = [make_chunk(text=f"chunk {i}") for i in range(50)]
    hits = [make_hit(chunk, 1 - i / 100) for i, chunk in enumerate(chunks)]
    fetched = {chunk.chunk_id: chunk for chunk in chunks}
    scores = [(i + 1) / 100 for i in range(50)]
    reranker = FakeReranker(scores, partial=30)
    outcome = rerank_parts([Part(part_id="p1", text="question")], {"p1": hits}, fetched,
                           make_config("V3", top_k=50), reranker)
    ranked_ids = [chunk.chunk_id for chunk in reversed(chunks[20:])]
    missing_ids = [chunk.chunk_id for chunk in chunks[:20]]
    assert reranker.requests[0].top_n == 50
    assert len(outcome.ranked) == 50 and outcome.degraded
    assert [hit.chunk_id for hit, _ in outcome.ranked] == ranked_ids + missing_ids
    assert [hit.score for hit, _ in outcome.ranked[:30]] == list(reversed(scores[20:]))
    assert [hit.score for hit, _ in outcome.ranked[30:]] == [hit.score for hit in hits[:20]]


@pytest.mark.parametrize("invalid_indexes", [[0, 0], [3]])
def test_invalid_second_part_indexes_discard_first_part_scores(invalid_indexes):
    chunks, hits, parts, fetched = fixture()
    class InvalidSecondPart(FakeReranker):
        def rerank(self, request):
            first = super().rerank(request)
            if self.calls == 1:
                return first
            return RerankResult(results=[RerankHit(index=index, relevance_score=.8)
                                         for index in invalid_indexes])
    reranker = InvalidSecondPart([.01, .99])
    outcome = rerank_parts(parts, {"p1": hits[:2], "p2": hits[2:]}, fetched,
                           make_config("V3", top_k=3), reranker)
    assert reranker.calls == 2
    assert outcome.degraded and not outcome.nonfinite
    assert outcome.top_score is None
    assert [hit for hit, _ in outcome.ranked] == hits[:3]


def test_multipart_partial_union_promotes_shared_scored_hit_over_fallback():
    chunks, hits, parts, fetched = fixture()
    shared, ranked_a, missing_a, ranked_b, missing_b = hits
    class PartialPerPart(FakeReranker):
        def rerank(self, request):
            super().rerank(request)
            results = [(1, .3)] if self.calls == 1 else [(0, .1), (1, .2)]
            return RerankResult(results=[RerankHit(index=index, relevance_score=score)
                                         for index, score in results])
    outcome = rerank_parts(parts, {"p1": [shared, ranked_a, missing_a],
                                  "p2": [shared, ranked_b, missing_b]}, fetched,
                           make_config("V3", top_k=5), PartialPerPart())
    assert outcome.degraded
    assert [hit.chunk_id for hit, _ in outcome.ranked] == [
        ranked_a.chunk_id, ranked_b.chunk_id, shared.chunk_id, missing_a.chunk_id, missing_b.chunk_id]
    assert [hit.score for hit, _ in outcome.ranked] == [.3, .2, .1, missing_a.score, missing_b.score]
