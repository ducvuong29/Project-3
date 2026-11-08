"""Offline checker payload, batch validation and selection tests."""
import json
from html import unescape
from dataclasses import replace
from uuid import uuid4

import pytest

from adapters.llm.fake import FakeChecker
from rag.contracts import Verdict
from rag.model_ports import CheckerUnavailable, TokenUsage
from rag.pipeline_schemas import ClaimDraft
from rag.stages.ground import ResolvedClaim, ground
from test_pipeline import make_chunk


def draft(claim_id="c1", part_id="p1"):
    return ResolvedClaim(claim_id, ClaimDraft(part_id=part_id, kind="answer", text="claim", cited_chunk_ids=[]))


def batch(*rows):
    return json.dumps({"verdicts": [dict(claim_id=cid, verdict=verdict,
        support_chunk_ids=[str(key) for key in ids], clause="khoản 2")
        for cid, verdict, ids in rows]})


@pytest.mark.parametrize("mode", ["observe", "enforce"])
def test_single_batch_full_payload_real_verdicts_and_original_order(mode):
    a, b = make_chunk(text="First evidence <quoted> & complete."), make_chunk(text="Second distinct evidence.")
    checker = FakeChecker([batch(("c3", "grounded", [b.chunk_id]),
        ("c2", "contradicted", []), ("c1", "grounded", [a.chunk_id]))],
        usage=[TokenUsage(prompt_tokens=3, completion_tokens=4, total_tokens=7)])
    claims = [ResolvedClaim(f"c{index}", ClaimDraft(part_id=part_id, kind=kind,
        text=text, cited_chunk_ids=[])) for index, (part_id, kind, text) in enumerate([
            ("p1", "answer", "First claim <data> & text."),
            ("p2", "answer", "Second claim."), ("p1", "exception", "Third exception.")], start=1)]
    outcome = ground(claims,
                     {a.chunk_id: a, b.chunk_id: b}, checker, mode=mode)
    assert checker.calls == 1
    prompt = checker.requests[0].prompt
    assert all(value in prompt for value in ("c1", "c2", "c3", str(a.chunk_id), str(b.chunk_id)))
    question = prompt.split("<question>\n", 1)[1].split("\n</question>", 1)[0]
    assert json.loads(unescape(question)) == {"claims": [
        {"claim_id": "c1", "part_id": "p1", "kind": "answer", "text": "First claim <data> & text."},
        {"claim_id": "c2", "part_id": "p2", "kind": "answer", "text": "Second claim."},
        {"claim_id": "c3", "part_id": "p1", "kind": "exception", "text": "Third exception."}]}
    assert f'<document id="{a.chunk_id}">\nFirst evidence &lt;quoted&gt; &amp; complete.\n</document>' in prompt
    assert f'<document id="{b.chunk_id}">\nSecond distinct evidence.\n</document>' in prompt
    assert [row.claim.claim_id for row in outcome.results] == ["c1", "c2", "c3"]
    assert outcome.results[1].claim.draft.part_id == "p2"
    assert outcome.results[1].verdict == Verdict.contradicted
    assert [row.claim.claim_id for row in outcome.grounded] == ["c1", "c3"]
    assert outcome.results[0].clause == "khoản 2"
    assert outcome.usage.prompt_tokens == 3
    assert [(row.claim_id, row.reason) for row in outcome.dropped] == ([('c2', 'contradicted')] if mode == 'enforce' else [])


@pytest.mark.parametrize("ids", [[], ["foreign"], [str(uuid4())]])
def test_enforce_grounded_without_support_drops_as_no_support(ids):
    checker = FakeChecker([batch(("c1", "grounded", ids))])
    outcome = ground([draft()], {}, checker, mode="enforce")
    assert not outcome.grounded
    assert outcome.dropped[0].reason == "no_support"
    assert outcome.support_out_of_context == len(ids)


def test_support_filter_dedup_and_articleless_support():
    a = make_chunk()
    b = replace(make_chunk(), article_ids=[])
    checker = FakeChecker([batch(("c1", "grounded", [a.chunk_id, a.chunk_id, uuid4(), "bad"]),
                                ("c2", "grounded", [b.chunk_id]))])
    outcome = ground([draft(), draft("c2")], {a.chunk_id: a, b.chunk_id: b}, checker, mode="enforce")
    assert outcome.results[0].support_chunk_ids == [a.chunk_id]
    assert outcome.support_out_of_context == 2
    assert outcome.dropped[0].claim_id == "c2" and outcome.dropped[0].reason == "no_support"


@pytest.mark.parametrize("bad", [[], [("c9", "grounded", [])],
    [("c1", "grounded", []), ("c1", "unsupported", [])]])
def test_exact_batch_ids_retry_then_fail_with_summed_usage(bad):
    checker = FakeChecker([batch(*bad), batch(*bad)], usage=[
        TokenUsage(prompt_tokens=2), TokenUsage(prompt_tokens=3)])
    outcome = ground([draft()], {}, checker, mode="observe")
    assert outcome.parse_failure and not outcome.results
    assert checker.calls == 2 and outcome.usage.prompt_tokens == 5


def test_bad_then_valid_and_empty_batch():
    checker = FakeChecker(["bad", batch(("c1", "unsupported", []))])
    outcome = ground([draft()], {}, checker, mode="observe")
    assert not outcome.parse_failure and checker.calls == 2
    empty = FakeChecker(fail=True)
    assert ground([], {}, empty, mode="observe").usage == TokenUsage()
    assert empty.calls == 0


def test_provider_failure_propagates():
    with pytest.raises(CheckerUnavailable):
        ground([draft()], {}, FakeChecker(fail=True), mode="observe")
