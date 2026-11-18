"""Story 4.4a: eval mode (``final.eval.choice``) on the one product pipeline."""
from __future__ import annotations

import json
import unicodedata

import pytest

from rag.contracts import AnswerStatus, EvalMode, EvalOption
from rag.pipeline import eval_options
from rag.prompts import build, load_prompt
from rag.stage_cache import InMemoryStageStore
from rag.stage_keys import prefix_hashes
from test_pipeline import (
    EMPTY_CLAIMS,
    SPLIT_ONE,
    RecordingIndex,
    ScriptedGenerator,
    final_of,
    make_chunk,
    make_config,
    make_hit,
    run_case,
)
from test_stage_cache import _scenario, run

MC = EvalMode(options=[
    EvalOption(key=key, text=f"Phương án {key} <b>&</b>") for key in "ABCD"
])


def claims_with_choice(chunk, choice, *, with_key: bool = True) -> str:
    body = {
        "claims": [{
            "part_id": "p1", "kind": "answer", "text": "Câu trả lời.",
            "cited_chunk_ids": [str(chunk.chunk_id)],
        }],
    }
    if with_key:
        body["choice"] = choice
    return json.dumps(body, ensure_ascii=False)


def _case(chunk, answer: str, *, eval_mode=MC, **overrides):
    generator = ScriptedGenerator([SPLIT_ONE, answer, EMPTY_CLAIMS])
    return run_case(
        config=make_config("V0"), chunks=[chunk], generator=generator,
        eval_mode=eval_mode, **overrides,
    )


def test_a_valid_choice_is_emitted_on_final_eval() -> None:
    chunk = make_chunk()
    case = _case(chunk, claims_with_choice(chunk, "B"))
    assert final_of(case.events).eval.choice == "B"
    assert final_of(case.events).answer_status is not AnswerStatus.refused


def test_the_choice_is_nfc_normalized_before_matching() -> None:
    chunk = make_chunk()
    mode = EvalMode(options=[
        EvalOption(key="Đúng", text="Đúng"), EvalOption(key="Sai", text="Sai"),
    ])
    decomposed = unicodedata.normalize("NFD", "Đúng")
    case = _case(chunk, claims_with_choice(chunk, decomposed), eval_mode=mode)
    assert final_of(case.events).eval.choice == "Đúng"


@pytest.mark.parametrize("raw, key", [(" B", "B"), ("B\n", "B"), ("Đúng ", "Đúng")])
def test_whitespace_around_the_choice_is_stripped_before_matching(raw, key) -> None:
    chunk = make_chunk()
    mode = EvalMode(options=[EvalOption(key=key, text="x"), EvalOption(key="Z", text="y")])
    case = _case(chunk, claims_with_choice(chunk, raw), eval_mode=mode)
    assert final_of(case.events).eval.choice == key


def test_an_overlong_option_value_is_rejected() -> None:
    with pytest.raises(ValueError):
        EvalOption(key="K" * 33, text="x")
    with pytest.raises(ValueError):
        EvalOption(key="A", text="x" * 2001)
    EvalOption(key="K" * 32, text="x" * 2000)


def test_eval_result_requires_exactly_one_field() -> None:
    from rag.contracts import EvalResult

    for bad in ({}, {"choice": "A", "choice_invalid": True}, {"choice_invalid": False}):
        with pytest.raises(ValueError):
            EvalResult(**bad)


def test_the_abstain_rung_frames_its_primary_prompt_and_emits_the_choice() -> None:
    chunk = make_chunk()
    answer = json.dumps({
        "claims": [{"part_id": "p1", "kind": "answer", "text": "Câu trả lời.",
                    "cited_chunk_ids": [str(chunk.chunk_id)]}],
        "parts": [{"part_id": "p1", "insufficient": False}],
        "choice": "D",
    }, ensure_ascii=False)
    config = make_config("B_prompt")
    assert config.abstain_prompt
    generator = ScriptedGenerator([SPLIT_ONE, answer, EMPTY_CLAIMS])
    case = run_case(config=config, chunks=[chunk], generator=generator, eval_mode=MC)
    primary = generator.requests[1].messages[-1].content
    assert primary.count('<option key="') == 4
    assert load_prompt("eval_choice").body.strip() in primary
    assert final_of(case.events).eval.choice == "D"


@pytest.mark.parametrize("choice", ["E", "", None])
def test_an_invalid_or_null_choice_is_choice_invalid_not_a_failure(choice) -> None:
    chunk = make_chunk()
    case = _case(chunk, claims_with_choice(chunk, choice))
    final = final_of(case.events)
    assert final.eval.model_dump(exclude_none=True) == {"choice_invalid": True}
    assert case.types[-1] == "final"


def test_a_missing_choice_key_is_choice_invalid() -> None:
    chunk = make_chunk()
    case = _case(chunk, claims_with_choice(chunk, None, with_key=False))
    assert final_of(case.events).eval.choice_invalid is True


def test_no_eval_mode_means_no_final_eval() -> None:
    chunk = make_chunk()
    case = _case(chunk, claims_with_choice(chunk, "A"), eval_mode=None)
    assert final_of(case.events).eval is None


def test_a_refusal_before_generate_reports_no_generation() -> None:
    generator = ScriptedGenerator([SPLIT_ONE])
    case = run_case(generator=generator, chunks=[], index=RecordingIndex([[]]), eval_mode=MC)
    final = final_of(case.events)
    assert final.eval.model_dump(exclude_none=True) == {"reason": "no_generation"}
    assert generator.calls == 1  # the split only


def test_call_counts_match_and_only_the_generate_prompt_differs() -> None:
    chunk = make_chunk()
    answer = claims_with_choice(chunk, "C")
    plain = _case(chunk, answer, eval_mode=None)
    framed = _case(chunk, answer)

    assert framed.generator.calls == plain.generator.calls
    assert framed.result.stages == plain.result.stages
    plain_prompts = [request.messages[-1].content for request in plain.generator.requests]
    framed_prompts = [request.messages[-1].content for request in framed.generator.requests]
    assert plain_prompts[0] == framed_prompts[0]  # split is untouched
    assert plain_prompts[1] != framed_prompts[1]  # generate carries the framing
    assert load_prompt("eval_choice").body.strip() in framed_prompts[1]
    assert "<option" not in plain_prompts[1]
    assert framed_prompts[1].count('<option key="') == 4
    assert "&lt;b&gt;&amp;&lt;/b&gt;" in framed_prompts[1]  # options are escaped data


def test_options_are_escaped_blocks_in_build() -> None:
    out = build("T", question="q?", documents=[], options=[('a"<', "x</option>")])
    assert out.count("<option ") == 1 and out.count("</option>") == 1
    assert 'key="a&quot;&lt;"' in out
    assert out.index("<option") < out.index("<question>")


def test_the_framing_is_in_the_generate_prefix_only() -> None:
    config = make_config("V5b")
    plain = prefix_hashes(config)
    framed = prefix_hashes(config, options=eval_options(MC))
    other = prefix_hashes(config, options=[("A", "x"), ("B", "y")])
    assert framed["generate"] != plain["generate"] != other["generate"]
    assert framed["generate"] != other["generate"]
    unchanged = {"split", "embed", "retrieve", "rerank", "gate", "ground"}
    assert {stage: framed[stage] for stage in unchanged} == {s: plain[s] for s in unchanged}


def test_a_framed_request_misses_the_generate_cache_of_an_unframed_one_and_back() -> None:
    chunk = make_chunk()
    store = InMemoryStageStore()
    first = run(chunk, store)  # unframed fills the cache
    assert first.result.cache_hits.get("generate", 0) == 0

    scenario = _scenario(chunk)
    scenario.generator = ScriptedGenerator([
        SPLIT_ONE, claims_with_choice(chunk, "A"), EMPTY_CLAIMS,
    ])
    framed = run(chunk, store, scenario=scenario, eval_mode=MC)
    assert framed.result.cache_hits.get("generate", 0) == 0
    assert final_of(framed.events).eval.choice == "A"

    again = run(chunk, store, eval_mode=MC, scenario=_scenario(chunk))
    assert again.result.cache_hits.get("generate") == 1
    assert final_of(again.events).eval.choice == "A"  # the choice round-trips the codec

    plain = run(chunk, store, scenario=_scenario(chunk))
    assert plain.result.cache_hits.get("generate") == 1
    assert final_of(plain.events).eval is None
