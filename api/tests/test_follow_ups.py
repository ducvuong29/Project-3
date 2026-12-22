"""Next-question suggestions (abstain prompt v2): lenient parse, cache round trip, contract default."""
import pytest

from rag.contracts import AnswerPayload
from rag.pipeline_schemas import FOLLOW_UP_MAX, ClaimsOutput
from rag.stage_codecs import GeneratedDrafts, GenerateCodec


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, []),
        ("not a list", []),
        ([], []),
        (["  Một?  ", "Hai?", "Hai?", "", 3, "Ba?", "Bốn?"], ["Một?", "Hai?", "Ba?"]),
        (["x" * 201, "Ổn?"], ["Ổn?"]),
    ],
)
def test_follow_ups_are_trimmed_never_a_parse_failure(raw, expected):
    data = {"claims": []} if raw is None else {"claims": [], "follow_ups": raw}
    output = ClaimsOutput.model_validate(data)
    assert output.follow_ups == expected
    assert len(output.follow_ups) <= FOLLOW_UP_MAX


def test_follow_ups_default_to_empty_when_the_model_omits_them():
    assert ClaimsOutput.model_validate({"claims": []}).follow_ups == []


def test_generate_codec_round_trips_follow_ups_and_reads_old_cache_rows():
    codec = GenerateCodec()
    encoded = codec.encode(GeneratedDrafts([], frozenset(), None, ("Câu một?",)))
    assert codec.decode(encoded).follow_ups == ("Câu một?",)
    del encoded["follow_ups"]  # a row cached before this field existed
    assert codec.decode(encoded).follow_ups == ()


def test_stored_answer_payload_without_follow_ups_still_validates():
    payload = AnswerPayload.model_validate(
        {
            "claims": [],
            "gaps": [],
            "trust_summary": {"emoji": "✅", "label": "x", "text": "y"},
            "suggestions": [],
            "reminders": [],
        }
    )
    assert payload.follow_ups == []
