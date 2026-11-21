"""Grounding stream matrix and the offline V3/V5a draft-identity proof."""
from dataclasses import replace
from uuid import uuid4

import pytest

from adapters.llm.fake import FakeChecker
from rag.contracts import CitationSource, ErrorCode, Step, Verdict
from rag.model_ports import TokenUsage
from test_ground_stage import batch
from test_pipeline import (EMPTY_CLAIMS, SPLIT_TWO, ScriptedGenerator, claims_json,
                           claims_of, final_of, gaps_of, make_chunk, make_config, make_hit, RecordingIndex, run_case)


def run_ground(mode="observe", checker=None, *, chunk=None, empty=False, preset=None):
    chunk = chunk or make_chunk()
    drafts = EMPTY_CLAIMS if empty else claims_json(
        ("p1", "answer", "first", [chunk.chunk_id]), ("p2", "answer", "second", [chunk.chunk_id]),
        ("p1", "exception", "third", [chunk.chunk_id]), ("p9", "answer", "unknown", []),
        ("p1", "answer", "first", [chunk.chunk_id]))
    checker = checker or FakeChecker([batch(("c1", "grounded", [chunk.chunk_id]),
        ("c2", "unsupported", [chunk.chunk_id]), ("c3", "grounded", [chunk.chunk_id]))])
    config = make_config(preset) if preset is not None else make_config("V3", grounding=mode)
    case = run_case(config=config, chunks=[chunk], checker=checker,
                    index=RecordingIndex([[make_hit(chunk)], [make_hit(chunk)]]),
                    generator=ScriptedGenerator([SPLIT_TWO, drafts, EMPTY_CLAIMS]))
    return case, checker


@pytest.mark.parametrize("preset,observe,ids", [("V5a", True, ["c1", "c2", "c3"]),
    ("V5b", False, ["c1", "c3"])])
def test_actual_presets_apply_observe_or_enforce(preset, observe, ids):
    case, checker = run_ground(preset=preset)
    claims = claims_of(case.events)
    assert checker.calls == 1 and case.events[0].observe_only is observe
    assert [claim.claim_id for claim in claims] == ids
    assert all(c.source == CitationSource.checker for claim in claims for c in claim.citations)
    assert [claim.verdict for claim in claims] == ([Verdict.grounded, Verdict.unsupported, Verdict.grounded]
                                                  if observe else [Verdict.grounded, Verdict.grounded])


@pytest.mark.parametrize("mode,ids", [("observe", ["c1", "c2", "c3"]), ("enforce", ["c1", "c3"])])
def test_mode_controls_grounding_and_stable_ids(mode, ids):
    case, checker = run_ground(mode)
    claims = claims_of(case.events)
    assert [row.claim_id for row in claims] == ids
    assert case.events[0].observe_only is (mode == "observe")
    assert checker.calls == 1
    assert case.result.dropped_claims == 1
    assert case.result.verdicts == {"c1": "grounded", "c2": "unsupported", "c3": "grounded"}
    assert all(c.source == CitationSource.checker and c.clause == "khoản 2" for row in claims for c in row.citations)
    assert claims[0].citations
    if mode == "observe":
        assert claims[1].verdict == Verdict.unsupported and claims[1].citations
    else:
        assert all(row.verdict == Verdict.grounded for row in claims)
        assert [(row.claim_id, row.reason) for row in case.result.dropped_by_ground] == [("c2", "unsupported")]
    assert [gap.part_id for gap in gaps_of(case.events)] == ([] if mode == "observe" else ["p2"])
    assert final_of(case.events).answer_status.value == ("fully" if mode == "observe" else "partial")
    assert case.result.timings.ground > 0
    assert case.result.stages.index("generate") < case.result.stages.index("ground") < case.result.stages.index("compose")
    assert next(e for e in case.events if e.type == "status" and e.step == Step.check).seq < claims[0].seq


def test_v3_and_v5a_same_drafts_have_identical_text_order_part_kind():
    a, checker = run_ground("off")
    b, _ = run_ground()
    identity = lambda case: [(c.text, c.part_id, c.kind) for c in claims_of(case.events)]
    assert identity(a) == identity(b)
    assert checker.calls == 0 and a.result.verdicts == {}
    assert a.result.tokens["ground_prompt"] == a.result.tokens["ground_completion"] == 0


@pytest.mark.parametrize("kind", ["partial", "exception", "unavailable"])
def test_checker_failure_is_terminal_without_claims_or_verdicts(kind):
    if kind == "partial":
        checker = FakeChecker([batch(("c1", "grounded", []))] * 2,
            usage=[TokenUsage(prompt_tokens=2, completion_tokens=3)] * 2)
    elif kind == "unavailable":
        checker = FakeChecker(fail=True)
    else:
        class BrokenChecker:
            def check_batch(self, request):
                raise RuntimeError("failed")
        checker = BrokenChecker()
    case, _ = run_ground(checker=checker)
    assert not claims_of(case.events) and case.result.verdicts == {}
    assert case.events[-1].code == ErrorCode.grounding_unavailable and case.events[-1].retryable
    assert case.result.failed_stage == "ground"
    assert case.result.parse_failures == ({"ground": 1} if kind == "partial" else {})
    if kind == "partial":
        assert case.result.tokens["ground_prompt"] == 4
        assert case.result.tokens["ground_completion"] == 6


def test_bad_schema_then_good_records_retry_usage_without_parse_failure():
    chunk = make_chunk()
    raw = batch(("c1", "grounded", [chunk.chunk_id]), ("c2", "contradicted", [chunk.chunk_id]), ("c3", "grounded", [chunk.chunk_id]))
    checker = FakeChecker(["bad", raw], usage=[TokenUsage(prompt_tokens=2)] * 2)
    case, _ = run_ground(checker=checker, chunk=chunk)
    assert checker.calls == 2 and case.result.parse_failures == {}
    assert case.result.tokens["ground_prompt"] == 4
    assert claims_of(case.events)[1].verdict == Verdict.contradicted


def test_empty_drafts_skip_checker_timing_and_tokens():
    case, checker = run_ground(empty=True)
    assert checker.calls == 0 and case.result.timings.ground == 0
    assert case.result.tokens["ground_prompt"] == case.result.tokens["ground_completion"] == 0


def test_enforce_articleless_chunk_is_no_support_and_preserves_gap():
    chunk = replace(make_chunk(), article_ids=[])
    case, _ = run_ground("enforce", chunk=chunk)
    assert not claims_of(case.events)
    assert [row.reason for row in case.result.dropped_by_ground] == ["no_support", "unsupported", "no_support"]
    assert [(gap.part_id, gap.kind.value) for gap in gaps_of(case.events)] == [("p1", "claim_dropped"), ("p2", "claim_dropped")]
    assert case.result.dropped_exceptions == 1


def test_foreign_support_is_counted_and_only_context_citation_is_emitted():
    chunk = make_chunk()
    checker = FakeChecker([batch(
        ("c1", "grounded", [chunk.chunk_id, uuid4()]),
        ("c2", "unsupported", [chunk.chunk_id]), ("c3", "grounded", [chunk.chunk_id]))])
    case, _ = run_ground(checker=checker, chunk=chunk)
    assert checker.calls == 1
    assert case.result.support_out_of_context == 1
    assert [citation.chunk_id for citation in claims_of(case.events)[0].citations] == [chunk.chunk_id]


def test_enforce_all_foreign_grounded_support_drops_claim_as_no_support():
    checker = FakeChecker([batch(
        ("c1", "grounded", [uuid4()]),
        ("c2", "unsupported", []), ("c3", "contradicted", []))])
    case, _ = run_ground("enforce", checker=checker)
    assert checker.calls == 1 and not claims_of(case.events)
    assert case.result.support_out_of_context == 1
    assert [(row.claim_id, row.reason) for row in case.result.dropped_by_ground] == [
        ("c1", "no_support"), ("c2", "unsupported"), ("c3", "contradicted")]
    assert final_of(case.events).answer_status.value == "refused"


@pytest.mark.parametrize("rung", ["V0", "V3", "B_thr", "B_prompt", "V6", "prod"])
def test_off_presets_never_call_checker(rung):
    chunk = make_chunk()
    checker = FakeChecker(fail=True)
    case = run_case(config=make_config(rung), chunks=[chunk], checker=checker,
        generator=ScriptedGenerator([SPLIT_TWO,
            claims_json(("p1", "answer", "answer", [chunk.chunk_id])), EMPTY_CLAIMS]))
    assert checker.calls == 0
    assert claims_of(case.events) and all(claim.verdict == Verdict.unchecked for claim in claims_of(case.events))
    assert case.result.verdicts == {} and case.result.timings.ground == 0
    assert case.result.tokens["ground_prompt"] == case.result.tokens["ground_completion"] == 0


# ------------------------------------------------------------ story 4.4d: V6 / V6_shadow


_V6_CHUNK = make_chunk()


def _v6_case(preset, checker, *, empty_p2=False):
    chunk = _V6_CHUNK
    drafts = claims_json(("p1", "answer", "first", [chunk.chunk_id]),
                         ("p2", "answer", "second", [chunk.chunk_id]),
                         ("p1", "exception", "third", [chunk.chunk_id]))
    hits = [[make_hit(chunk)], [] if empty_p2 else [make_hit(chunk)]]
    return run_case(config=make_config(preset), chunks=[chunk], checker=checker,
                    index=RecordingIndex(hits),
                    generator=ScriptedGenerator([SPLIT_TWO, drafts, EMPTY_CLAIMS])), chunk


def _stream_core(events):
    """Every claim/gap event in full plus the full final payload minus only ``usage`` (owner 2026-11-22)."""
    core = [event.model_dump(mode="json") for event in events if event.type in ("claim", "gap")]
    final = final_of(events).model_dump(mode="json")
    final.pop("usage", None)
    return core, final


def _meta_core(events):
    meta = events[0].model_dump(mode="json")
    meta.pop("rung"), meta.pop("config_hash")
    meta.pop("conversation_id")  # minted per run by the harness, not by the pipeline
    return meta


def test_shadow_stream_equals_v6_and_logs_verdicts_only():
    chunk = _V6_CHUNK
    checker = FakeChecker([batch(("c1", "grounded", [chunk.chunk_id]),
        ("c2", "unsupported", []), ("c3", "contradicted", []))])
    v6, _ = _v6_case("V6", FakeChecker(fail=True))
    shadow, _ = _v6_case("V6_shadow", checker)
    assert checker.calls == 1
    assert _stream_core(shadow.events) == _stream_core(v6.events)
    steps = [e.step for e in shadow.events if e.type == "status"]
    assert steps == [e.step for e in v6.events if e.type == "status"]
    assert Step.check not in steps
    assert shadow.events[0].observe_only is False
    assert _meta_core(shadow.events) == _meta_core(v6.events)
    claims = claims_of(shadow.events)
    assert all(c.verdict == Verdict.unchecked and all(x.source == CitationSource.generator for x in c.citations)
               for c in claims)
    assert final_of(shadow.events).status_counts.claims_checked == 0
    assert [row["verdict"] for row in shadow.result.shadow_verdicts] == ["grounded", "unsupported", "contradicted"]
    assert shadow.result.shadow_verdicts[0]["support_ids"] == [str(chunk.chunk_id)]
    assert v6.result.shadow_verdicts is None
    assert shadow.result.verdicts == {} and v6.result.verdicts == {}


def test_shadow_checker_failure_leaves_the_answer_unchanged():
    v6, _ = _v6_case("V6", FakeChecker(fail=True))
    shadow, _ = _v6_case("V6_shadow", FakeChecker(fail=True))
    assert _stream_core(shadow.events) == _stream_core(v6.events)
    assert shadow.result.shadow_verdicts is None and shadow.result.error_code is None
    assert all(event.type != "error" for event in shadow.events)


def test_shadow_checker_sees_only_claims_of_parts_that_kept_retrieval():
    checker = FakeChecker([batch(("c1", "grounded", []), ("c3", "grounded", []))])
    case, _ = _v6_case("V6_shadow", checker, empty_p2=True)
    assert checker.calls == 1
    assert [row["claim_id"] for row in case.result.shadow_verdicts] == ["c1", "c3"]
    assert [(g.part_id, g.kind.value) for g in gaps_of(case.events)] == [("p2", "part_not_found")]


def test_shadow_makes_no_checker_call_when_retrieval_is_empty_or_every_claim_is_removed():
    chunk = _V6_CHUNK
    empty = FakeChecker(fail=True)
    case = run_case(config=make_config("V6_shadow"), chunks=[], checker=empty,
                    index=RecordingIndex([[], []]), generator=ScriptedGenerator([SPLIT_TWO]))
    assert empty.calls == 0 and case.result.shadow_verdicts is None
    nothing = FakeChecker(fail=True)
    case = run_case(config=make_config("V6_shadow"), chunks=[chunk], checker=nothing,
                    index=RecordingIndex([[make_hit(chunk)], [make_hit(chunk)]]),
                    generator=ScriptedGenerator([SPLIT_TWO, EMPTY_CLAIMS, EMPTY_CLAIMS]))
    assert nothing.calls == 0 and case.result.shadow_verdicts is None
    assert final_of(case.events).answer_status.value == "refused"


def test_v6_unresolvable_citation_drops_claim_and_part_gets_gap():
    chunk = make_chunk()
    checker = FakeChecker(fail=True)
    case = run_case(config=make_config("V6"), chunks=[chunk], checker=checker,
        index=RecordingIndex([[make_hit(chunk)], [make_hit(chunk)]]),
        generator=ScriptedGenerator([SPLIT_TWO, claims_json(
            ("p1", "answer", "first", [chunk.chunk_id]), ("p2", "answer", "second", [uuid4()])), EMPTY_CLAIMS]))
    assert checker.calls == 0
    assert [c.part_id for c in claims_of(case.events)] == ["p1"]
    assert [(g.part_id, g.kind.value) for g in gaps_of(case.events)] == [("p2", "part_not_found")]
    assert final_of(case.events).answer_status.value == "partial"


def test_prod_checker_outage_is_invisible():
    case, _ = _v6_case("prod", FakeChecker(fail=True))
    assert case.result.error_code is None
    assert not [e for e in case.events if e.type == "error"]
    assert final_of(case.events).answer_status.value == "fully"


@pytest.mark.parametrize("preset", ["V6", "V6_shadow", "prod"])
def test_citation_to_a_document_not_in_force_is_dropped_under_off(preset):
    from datetime import date
    chunk = replace(make_chunk(), effective_date=date(2020, 1, 1), expiry_date=date(2025, 5, 31))
    checker = FakeChecker(fail=True)
    case = run_case(config=make_config(preset), chunks=[chunk], checker=checker,
        index=RecordingIndex([[make_hit(chunk)], [make_hit(chunk)]]), question_date=date(2025, 6, 1),
        generator=ScriptedGenerator([SPLIT_TWO, claims_json(
            ("p1", "answer", "first", [chunk.chunk_id]), ("p2", "answer", "second", [chunk.chunk_id])),
            EMPTY_CLAIMS]))
    assert claims_of(case.events) == []
    assert [(g.part_id, g.kind.value) for g in gaps_of(case.events)] == [
        ("p1", "part_not_found"), ("p2", "part_not_found")]
    assert final_of(case.events).answer_status.value == "refused"


@pytest.mark.parametrize("preset", ["V6", "prod"])
def test_v6_status_refused_when_the_model_refuses_every_part(preset):
    import json
    chunk = make_chunk()
    raw = json.loads(claims_json(("p1", "answer", "first", [chunk.chunk_id]),
                                 ("p2", "answer", "second", [chunk.chunk_id])))
    raw["parts"] = [{"part_id": "p1", "insufficient": True}, {"part_id": "p2", "insufficient": True}]
    case = run_case(config=make_config(preset), chunks=[chunk], checker=FakeChecker(fail=True),
        index=RecordingIndex([[make_hit(chunk)], [make_hit(chunk)]]),
        generator=ScriptedGenerator([SPLIT_TWO, json.dumps(raw), EMPTY_CLAIMS]))
    assert claims_of(case.events) == []
    assert final_of(case.events).answer_status.value == "refused"


@pytest.mark.parametrize("preset", ["V6", "prod"])
def test_v6_empty_retrieval_is_refused_without_a_generator_call(preset):
    generator = ScriptedGenerator([SPLIT_TWO])
    case = run_case(config=make_config(preset), chunks=[], checker=FakeChecker(fail=True),
                    index=RecordingIndex([[], []]), generator=generator)
    assert final_of(case.events).answer_status.value == "refused"
    assert "generate" not in case.result.stages
    assert len(generator.requests) == 1  # the split call only


def test_v6_one_part_question_is_only_fully_or_refused():
    import json
    from test_pipeline import SPLIT_ONE
    chunk = make_chunk()
    statuses = set()
    for insufficient in (False, True):
        raw = json.loads(claims_json(("p1", "answer", "first", [chunk.chunk_id])))
        raw["parts"] = [{"part_id": "p1", "insufficient": insufficient}]
        case = run_case(config=make_config("V6"), chunks=[chunk], checker=FakeChecker(fail=True),
            generator=ScriptedGenerator([SPLIT_ONE, json.dumps(raw), EMPTY_CLAIMS]))
        statuses.add(final_of(case.events).answer_status.value)
    assert statuses == {"fully", "refused"}


def test_shadow_checker_parse_failure_changes_only_final_usage():
    v6, _ = _v6_case("V6", FakeChecker(fail=True))
    shadow, _ = _v6_case("V6_shadow", FakeChecker())  # "{}" is not a valid verdict batch
    assert shadow.result.shadow_verdicts is None
    assert shadow.result.parse_failures == {"ground": 1}
    assert _stream_core(shadow.events) == _stream_core(v6.events)
    assert _meta_core(shadow.events) == _meta_core(v6.events)
    assert final_of(shadow.events).usage.parse_failures == {"ground": 1}
