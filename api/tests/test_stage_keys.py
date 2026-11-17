"""Story 4.3: stage-cache key chain, golden keys and the RungConfig field classification."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from rag.config import RungConfig, load_rungs
from rag.stage_keys import (
    CACHED_STAGES,
    DATE_STAGES,
    EXCLUDED,
    FIELD_USE,
    KEY_STAGES,
    StageKeyer,
    ground_prefix,
    input_sha256,
    prefix_hashes,
    prefix_hashes_from,
    stage_key,
)

GOLDEN = Path(__file__).resolve().parents[2] / "eval" / "fixtures" / "cache" / "key.golden.json"
REGISTRY = load_rungs()


def _golden() -> dict:
    return json.loads(GOLDEN.read_text(encoding="utf-8"))


def _keys(inputs: dict) -> dict[str, str]:
    config = RungConfig.model_validate(inputs["config"])
    keyer = StageKeyer(
        prefix_hashes_from(config, inputs["prompt_hashes"]),
        inputs["question_id"],
        inputs["corpus_fingerprint"],
        date.fromisoformat(inputs["question_date"]),
    )
    return {stage: keyer.key(stage, inputs["ground_content"]) for stage in KEY_STAGES}


def _patched(base: dict, patch: dict) -> dict:
    out = json.loads(json.dumps(base))
    for key, value in patch.items():
        if isinstance(value, dict):
            out[key].update(value)
        else:
            out[key] = value
    return out


def test_golden_keys_equal_the_pinned_hex() -> None:
    golden = _golden()
    assert _keys(golden["inputs"]) == golden["keys"]
    assert set(golden["keys"]) == set(KEY_STAGES)
    assert all(len(key) == 64 and key == key.lower() for key in golden["keys"].values())


@pytest.mark.parametrize("variant", _golden()["variants"], ids=lambda v: v["name"])
def test_golden_variants_match_and_change_exactly_the_listed_stages(variant: dict) -> None:
    golden = _golden()
    keys = _keys(_patched(golden["inputs"], variant["patch"]))
    assert keys == variant["keys"]
    changed = sorted(stage for stage in keys if keys[stage] != golden["keys"][stage])
    assert changed == sorted(variant["changed"])


def test_a_generation_prompt_change_leaves_every_retrieval_key_alone() -> None:
    golden = _golden()
    variant = next(v for v in golden["variants"] if v["name"] == "generation_prompt_changed")
    for stage in ("split", "embed", "retrieve_dense", "retrieve_sparse", "retrieve", "rerank", "gate"):
        assert variant["keys"][stage] == golden["keys"][stage]
    assert variant["keys"]["generate"] != golden["keys"]["generate"]


def test_a_refusal_threshold_change_moves_only_the_gate_key() -> None:
    golden = _golden()
    variant = next(v for v in golden["variants"] if v["name"] == "refusal_threshold_changed")
    assert [s for s in KEY_STAGES if variant["keys"][s] != golden["keys"][s]] == ["gate"]


def test_the_question_date_moves_the_retrieval_keys_and_not_split_or_embed() -> None:
    golden = _golden()
    variant = next(v for v in golden["variants"] if v["name"] == "question_date_changed")
    for stage in ("split", "embed"):
        assert variant["keys"][stage] == golden["keys"][stage]
    for stage in ("retrieve_dense", "retrieve_sparse", "retrieve", "rerank"):
        assert variant["keys"][stage] != golden["keys"][stage]


def test_the_fusion_parameter_moves_retrieve_but_not_split_embed_or_the_legs() -> None:
    golden = _golden()
    variant = next(v for v in golden["variants"] if v["name"] == "rrf_k_changed")
    for stage in ("split", "embed", "retrieve_dense", "retrieve_sparse"):
        assert variant["keys"][stage] == golden["keys"][stage]
    assert variant["keys"]["retrieve"] != golden["keys"]["retrieve"]


def test_the_date_stages_match_the_design_notes() -> None:
    assert DATE_STAGES == set(KEY_STAGES) - {"split", "embed"}
    assert set(CACHED_STAGES) == {
        "split", "embed", "retrieve", "retrieve_dense", "retrieve_sparse", "rerank", "generate", "ground"
    }
    assert "gate" in KEY_STAGES and "gate" not in CACHED_STAGES


def test_stage_key_ignores_the_date_for_split_and_embed_and_requires_it_elsewhere() -> None:
    a = stage_key("split", "p", "q", "f", date(2025, 6, 1))
    assert a == stage_key("split", "p", "q", "f", None)
    with pytest.raises(ValueError, match="question date"):
        stage_key("retrieve", "p", "q", "f", None)
    with pytest.raises(ValueError, match="unknown stage"):
        stage_key("hydrate", "p", "q", "f", None)
    with pytest.raises(ValueError, match="question id"):
        stage_key("split", "p", "", "f", None)
    with pytest.raises(ValueError, match="fingerprint"):
        stage_key("split", "p", "q", "", None)


def test_the_key_depends_on_question_id_and_fingerprint() -> None:
    base = stage_key("split", "p", "q1", "f1", None)
    assert stage_key("split", "p", "q2", "f1", None) != base
    assert stage_key("split", "p", "q1", "f2", None) != base


def test_ground_content_is_part_of_the_ground_key_only() -> None:
    golden = _golden()
    config = RungConfig.model_validate(golden["inputs"]["config"])
    prefixes = prefix_hashes_from(config, golden["inputs"]["prompt_hashes"])
    keyer = StageKeyer(prefixes, "q", "f", date(2025, 6, 1))
    assert keyer.key("ground", {"a": 1}) != keyer.key("ground", {"a": 2})
    assert keyer.key("generate", {"a": 1}) == keyer.key("generate", {"a": 2})
    assert ground_prefix("p", {"a": 1}) != ground_prefix("p", {"a": 2})


def test_grounding_mode_is_not_in_any_key_so_v5b_replays_v5a() -> None:
    golden = _golden()
    observe = _patched(golden["inputs"], {"config": {"grounding": "observe"}})
    assert _keys(observe) == golden["keys"]


def test_input_hash_covers_question_history_and_domain() -> None:
    base = input_sha256("q", [("user", "a")], None)
    assert input_sha256("q2", [("user", "a")], None) != base
    assert input_sha256("q", [("user", "b")], None) != base
    assert input_sha256("q", [("user", "a")], "dan_su") != base


def _flat_fields() -> set[str]:
    names: set[str] = set()
    for name, field in RungConfig.model_fields.items():
        if name in {"features", "models"}:
            names.update(f"{name}.{sub}" for sub in field.annotation.model_fields)
        else:
            names.add(name)
    return names


def test_every_rung_config_field_is_classified() -> None:
    """A new RungConfig field fails here until it is assigned to a stage or excluded."""
    assert set(FIELD_USE) == _flat_fields()
    for name, stages in FIELD_USE.items():
        assert stages, name
        assert stages == (EXCLUDED,) or set(stages) <= set(KEY_STAGES), name


def test_every_consumed_field_moves_its_stages_and_every_excluded_field_moves_none() -> None:
    golden = _golden()
    base_inputs = golden["inputs"]
    base = golden["keys"]
    variations = {
        "layout": "fixed", "dense": False, "sparse": "off", "tokenizer": "syllable", "fusion": "none",
        "rerank": False, "rewrite": True, "grounding": "observe", "refusal_gate": "off",
        "refusal_threshold": 0.9, "abstain_prompt": True, "xref_cap": 7, "retrieve_top_k": 11,
        "rerank_pool_size": 12, "top_k": 13, "context_token_budget": 14, "rrf_k": 15,
        "temperature": 0, "prompt_set_hash": "9" * 64,
        "features.split_parts": False, "features.exceptions_prompt": False, "features.xref": False,
        "features.version_select": False,
        "models.embedding": "x", "models.embedding_provider": "x", "models.embedding_query_prefix": "x",
        "models.generator": "x", "models.generator_thinking": "enabled", "models.checker": "x",
        "models.reranker": "x",
    }
    assert set(variations) == set(FIELD_USE)
    downstream = {
        "split": {"split", "embed", "retrieve_dense", "retrieve_sparse", "retrieve", "rerank", "gate", "generate", "ground"},
        "embed": {"embed", "retrieve_dense", "retrieve", "rerank", "gate", "generate", "ground"},
        "retrieve_dense": {"retrieve_dense"},
        "retrieve_sparse": {"retrieve_sparse"},
        "retrieve": {"retrieve", "rerank", "gate", "generate", "ground"},
        "rerank": {"rerank", "gate", "generate", "ground"},
        "gate": {"gate"},
        "generate": {"generate", "ground"},
        "ground": {"ground"},
    }
    # Companion edits that keep the varied config valid (RungConfig cross-field rules).
    companions = {
        "sparse": {"fusion": "none"},
        "dense": {"fusion": "none"},
        "rerank": {"refusal_gate": "off", "refusal_threshold": None},
        "refusal_gate": {"refusal_threshold": None},
    }
    for name, value in variations.items():
        inputs = json.loads(json.dumps(base_inputs))
        target = inputs["config"]
        parts = name.split(".")
        for part in parts[:-1]:
            target = target[part]
        target[parts[-1]] = value
        inputs["config"].update(companions.get(name, {}))
        keys = _keys(inputs)
        changed = {stage for stage in keys if keys[stage] != base[stage]}
        expected: set[str] = set()
        for stage in FIELD_USE[name]:
            if stage != EXCLUDED:
                expected |= downstream[stage]
        for companion in companions.get(name, {}):
            for stage in FIELD_USE[companion]:
                expected |= downstream[stage]
        assert changed >= expected, (name, sorted(expected - changed))
        if FIELD_USE[name] == (EXCLUDED,):
            assert changed == set(), name


def test_real_presets_have_distinct_chains_where_they_should() -> None:
    v5a, v5b = prefix_hashes(REGISTRY["V5a"]), prefix_hashes(REGISTRY["V5b"])
    assert v5a == v5b  # grounding mode is not part of any prefix
    v3, b_thr, b_prompt = (prefix_hashes(REGISTRY[name]) for name in ("V3", "B_thr", "B_prompt"))
    # B_thr reuses V3's cache for everything up to and including generate.
    for stage in ("split", "embed", "retrieve", "retrieve_dense", "retrieve_sparse", "rerank", "generate"):
        assert b_thr[stage] == v3[stage], stage
    assert b_thr["gate"] != v3["gate"]
    # B_prompt has a new generation prompt, so only generate (and ground) are repaid.
    for stage in ("split", "embed", "retrieve", "rerank"):
        assert b_prompt[stage] == v3[stage], stage
    assert b_prompt["generate"] != v3["generate"]


def test_the_golden_file_equals_a_fresh_render_of_the_generator_script() -> None:
    """The file is written by eval/scripts/make_stage_key_golden.py and never hand-edited."""
    import importlib.util

    script = GOLDEN.parents[2] / "scripts" / "make_stage_key_golden.py"
    spec = importlib.util.spec_from_file_location("make_stage_key_golden", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert GOLDEN.read_text(encoding="utf-8") == module.render()
