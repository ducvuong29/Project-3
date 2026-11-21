"""Pure 3.8 composition matrix, independent of providers and SSE emission."""
from dataclasses import replace
from datetime import date

import pytest

from rag.contracts import AnswerStatus, ClaimKind, GapKind, Part, Verdict
from rag.messages_vi import COMPOSE_VI, PIPELINE_VI
from rag.pipeline import _citation
from rag.pipeline_schemas import ClaimDraft
from rag.stages.compose import ComposedClaim, compose
from test_pipeline import make_chunk

PARTS = [Part(part_id="p1", text="Án phí?"), Part(part_id="p2", text="Quyền nuôi con?")]
D = date(2025, 6, 1)


def row(chunk, number=1, part_id="p1", verdict=Verdict.grounded, kind=ClaimKind.answer):
    return ComposedClaim(f"c{number}", ClaimDraft(part_id=part_id, kind=kind,
        text=f"Ý {number}", cited_chunk_ids=[]), [_citation(chunk)], verdict)


def outcome(rows=(), *, chunk=None, parts=PARTS, **kwargs):
    return compose(parts, list(rows), {chunk.chunk_id: chunk} if chunk else {},
                   question_date=D, mode="enforce", **kwargs)


def test_v5b_mixed_drops_once_per_answer_and_preserves_ids():
    chunk = make_chunk()
    result = outcome([row(chunk), row(chunk, 2, verdict=Verdict.unsupported),
                      row(chunk, 3, "p2", Verdict.contradicted)], chunk=chunk)
    assert [claim.claim_id for claim in result.claims] == ["c1"]
    assert [(gap.part_id, gap.kind) for gap in result.gaps] == [
        ("p1", GapKind.claim_dropped), ("p2", GapKind.claim_dropped)]
    assert result.answer_status == AnswerStatus.partial
    assert result.trust_summary.text == "Có căn cứ về án phí. Chưa tìm thấy quy định về án phí, quyền nuôi con."


def test_no_support_is_one_claim_dropped_without_extra_part_gap():
    chunk = make_chunk()
    result = outcome([replace(row(chunk), citations=[])], chunk=chunk, parts=PARTS[:1])
    assert [gap.kind for gap in result.gaps] == [GapKind.claim_dropped]
    assert result.answer_status == AnswerStatus.refused


@pytest.mark.parametrize("effective,expiry,emitted", [
    (date(2020, 1, 1), date(2025, 6, 1), True),
    (date(2025, 6, 1), None, True),
    (date(2020, 1, 1), date(2025, 5, 31), False),
    (date(2025, 6, 2), None, False),
])
def test_out_of_window_drops_but_boundary_dates_are_inclusive(effective, expiry, emitted):
    chunk = replace(make_chunk(), effective_date=effective, expiry_date=expiry)
    result = outcome([row(chunk)], chunk=chunk, parts=PARTS[:1])
    assert bool(result.claims) is emitted
    assert [gap.kind for gap in result.gaps] == ([] if emitted else [GapKind.claim_dropped])


def test_exception_dropped_counts_without_claim_dropped_gap():
    chunk = make_chunk()
    result = outcome([row(chunk), row(chunk, 2, verdict=Verdict.unsupported, kind=ClaimKind.exception)],
                     chunk=chunk, parts=PARTS[:1])
    assert result.dropped_exceptions == 1
    assert result.gaps == [] and result.answer_status == AnswerStatus.fully


def test_grounded_exception_does_not_cover_part_or_change_refused_status():
    chunk = make_chunk()
    result = outcome([row(chunk, kind=ClaimKind.exception)], chunk=chunk, parts=PARTS[:1])
    assert len(result.claims) == 1 and result.answer_status == AnswerStatus.refused
    assert [gap.kind for gap in result.gaps] == [GapKind.part_not_found]


def test_empty_part_gets_exactly_one_part_not_found():
    chunk = make_chunk()
    result = outcome([row(chunk), row(chunk, 2, "p2")], chunk=chunk, empty_parts={"p2"})
    assert [claim.part_id for claim in result.claims] == ["p1"]
    assert [(gap.part_id, gap.kind) for gap in result.gaps] == [("p2", GapKind.part_not_found)]


def test_all_empty_refuses_with_standard_suggestion():
    result = outcome(empty_parts={"p1", "p2"})
    assert result.answer_status == AnswerStatus.refused and result.claims == []
    assert result.trust_summary.text == PIPELINE_VI["refusal"]
    assert result.suggestions == [COMPOSE_VI["suggestion"]]


def test_domain_gap_last_and_does_not_change_status():
    chunk = make_chunk()
    result = outcome([row(chunk)], chunk=chunk, domain="dan_su")
    assert result.gaps[-1].kind == GapKind.domain_limited and result.gaps[-1].part_id is None
    assert result.answer_status == AnswerStatus.partial
    assert outcome([row(chunk)], chunk=chunk, parts=PARTS[:1], domain="dan_su").gaps == []


def test_unindexed_note_once_per_document_in_part_order_does_not_lower_status():
    chunk = replace(make_chunk(), pages_unindexed=3)
    result = outcome([row(chunk, 2, "p2"), row(chunk)], chunk=chunk)
    assert [(gap.part_id, gap.kind, gap.text) for gap in result.gaps] == [
        ("p1", GapKind.pages_unindexed, "3 trang của tài liệu này chưa được lập chỉ mục")]
    assert result.answer_status == AnswerStatus.fully and result.suggestions == []


def test_empty_parts_refuses_even_with_claims():
    chunk = make_chunk()
    result = outcome([row(chunk)], chunk=chunk, parts=[])
    assert result.answer_status == AnswerStatus.refused and result.claims == []
    assert result.trust_summary.text == PIPELINE_VI["refusal"]


@pytest.mark.parametrize("topics,missing", [({}, "quyền nuôi con"),
    ({"p2": "  "}, "quyền nuôi con"), ({"p2": "nuôi con"}, "nuôi con")])
def test_topic_missing_uses_part_text_fallback(topics, missing):
    chunk = make_chunk()
    result = outcome([row(chunk)], chunk=chunk, topics=topics)
    assert result.gaps[0].text == COMPOSE_VI["gap_about_topic"].format(topic=missing)
    assert result.trust_summary.text == f"Có căn cứ về án phí. Chưa tìm thấy quy định về {missing}."


def test_insufficient_has_one_gap_and_other_claims_stay_unchecked():
    chunk = make_chunk()
    result = compose(PARTS, [row(chunk, verdict=Verdict.unchecked), row(chunk, 2, "p2", Verdict.unchecked)],
                     {chunk.chunk_id: chunk}, question_date=D, mode="off", insufficient={"p2"})
    assert [claim.verdict for claim in result.claims] == [Verdict.unchecked]
    assert [(gap.part_id, gap.kind) for gap in result.gaps] == [("p2", GapKind.part_not_found)]


@pytest.mark.parametrize("mode", ["off"])
@pytest.mark.parametrize("effective,expiry", [
    (date(2020, 1, 1), date(2025, 5, 31)),
    (date(2025, 6, 2), None),
])
def test_off_mode_drops_a_citation_to_a_document_not_in_force_and_the_uncited_claim(mode, effective, expiry):
    chunk = replace(make_chunk(), effective_date=effective, expiry_date=expiry)
    result = compose(PARTS[:1], [row(chunk, verdict=Verdict.unchecked)], {chunk.chunk_id: chunk},
                     question_date=D, mode=mode)
    assert result.claims == []
    assert [gap.kind for gap in result.gaps] == [GapKind.part_not_found]
    assert result.answer_status == AnswerStatus.refused
