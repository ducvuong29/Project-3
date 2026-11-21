"""Story 3.2b: frozen rung presets, the YAML loader and its load-time checks.

The conformance fixture is the spine's preset table as data; it is compared field by
field so a typo in ``rungs.yaml`` (or a mistaken "cleanup" of a preset) fails here.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from config.models import ConfigError, load_model_roles
from rag.config import RungConfig, config_hash, load_rungs
from rag.contracts import Rung
from rag.prompts import prompt_set_hash

TESTS_DIR = Path(__file__).resolve().parent
API_DIR = TESTS_DIR.parent
RUNGS_PATH = API_DIR / "config" / "rungs.yaml"
MODELS_PATH = API_DIR / "config" / "models.yaml"
PROMPTS_DIR = API_DIR / "prompts"
CONFORMANCE_PATH = TESTS_DIR / "fixtures" / "rungs-conformance.json"

EXPECTED_FIELDS = (
    "layout",
    "dense",
    "sparse",
    "tokenizer",
    "fusion",
    "rerank",
    "rewrite",
    "grounding",
    "refusal_gate",
    "refusal_threshold",
    "abstain_prompt",
    "features",
    "xref_cap",
    "retrieve_top_k",
    "rerank_pool_size",
    "top_k",
    "context_token_budget",
    "rrf_k",
    "models",
    "temperature",
    "prompt_set_hash",
)
V3_DESCRIPTION = (
    "article_bc chunks + one BM25 sparse leg + RRF fusion + rerank; bundles chunking, "
    "breadcrumb, sparse leg, fusion, word segmentation and rerank "
    "(V1a/V1b/V2 removed 2026-10-30)"
)


def _rungs_data() -> dict:
    return yaml.safe_load(RUNGS_PATH.read_text(encoding="utf-8"))


def _models_data() -> dict:
    return yaml.safe_load(MODELS_PATH.read_text(encoding="utf-8"))


def _write_rungs(tmp_path: Path, data: dict) -> Path:
    path = tmp_path / "rungs.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def registry():
    return load_rungs()


def test_rung_config_field_set_is_exactly_pinned():
    assert tuple(RungConfig.model_fields) == EXPECTED_FIELDS
    assert "thesis_phase" not in RungConfig.model_fields
    assert "tuned" not in RungConfig.model_fields
    assert "description" not in RungConfig.model_fields


def test_exactly_the_rung_presets_load(registry):
    assert len(Rung) == 14
    assert len(registry) == 14
    assert set(registry) == {member.value for member in Rung}
    for name in registry:
        assert registry.meta(name).description.strip()


def test_v3_description_matches_the_spine_verbatim(registry):
    assert registry.meta("V3").description == V3_DESCRIPTION


def test_conformance_table_matches_every_preset(registry):
    fixture = json.loads(CONFORMANCE_PATH.read_text(encoding="utf-8"))
    assert set(fixture["presets"]) == set(registry) - {"prod"}
    for name, expected in fixture["presets"].items():
        config = registry[name]
        for field in fixture["fields"]:
            assert getattr(config, field) == expected[field], f"{name}.{field}"
        assert config.features.model_dump() == expected["features"], name


def test_baseline_presets_have_the_spine_features(registry):
    for name in ("B0", "V0"):
        features = registry[name].features
        assert features.split_parts and features.exceptions_prompt
        assert not features.xref and not features.version_select
    v3_features = registry["V3"].features
    assert v3_features.split_parts and v3_features.exceptions_prompt
    assert v3_features.xref and v3_features.version_select


def test_special_presets_carry_their_spine_values(registry):
    b_thr = registry["B_thr"]
    assert b_thr.refusal_gate == "score_threshold"
    assert b_thr.refusal_threshold == 0.8900991678237915  # eval/runs/threshold-tune-2026-11-19.json
    assert registry.meta("B_thr").tuned is True
    assert registry["B_prompt"].abstain_prompt is True
    assert registry.meta("B_prompt").tuned is False
    for name in ("V4", "V5a_v4", "V5b_v4", "V6_v4"):
        assert registry[name].rewrite is True
        assert registry.meta(name).thesis_phase is True
    assert registry.meta("V3").thesis_phase is False


def test_provisional_numbers_are_pinned(registry):
    config = registry["V3"]
    assert config.xref_cap == 3
    assert config.retrieve_top_k == 100
    assert config.rerank_pool_size == 50
    assert config.top_k == 5
    assert config.context_token_budget == 6000
    assert config.rrf_k == 60
    assert config.temperature == 0
    assert config.tokenizer == "word"


def test_model_ids_come_from_every_role(registry):
    roles = load_model_roles()
    models = registry["V3"].models
    assert models.embedding == roles.embedding.model
    assert models.generator == roles.generator.model
    assert models.checker == roles.checker.model
    assert models.reranker == roles.reranker.model
    assert models.generator_thinking == roles.generator.thinking == "disabled"


def test_generator_thinking_is_part_of_config_hash(registry):
    config = registry["V3"]
    enabled = config.model_copy(
        update={"models": config.models.model_copy(update={"generator_thinking": "enabled"})}
    )
    absent = config.model_copy(
        update={"models": config.models.model_copy(update={"generator_thinking": None})}
    )
    hashes = {config_hash(config), config_hash(enabled), config_hash(absent)}
    assert len(hashes) == 3


def test_prod_is_an_alias_of_v6(registry):
    assert registry["prod"] == registry["V6"]
    assert registry.meta("prod").name == "prod"
    assert registry.meta("V6").name == "V6"


def test_ad2_prod_has_grounding_off_and_abstain_prompt(registry):
    assert registry["prod"].grounding == "off"
    assert registry["prod"].abstain_prompt is True


def test_v6_presets_carry_their_decided_flags(registry):
    assert registry["V6"] == registry["B_prompt"]
    assert registry["V6_shadow"].grounding == "shadow"
    assert registry["V6_shadow"].abstain_prompt is True
    assert registry["V6_v4"].rewrite is True and registry["V6_v4"].grounding == "off"
    assert registry.meta("V6_v4").thesis_phase is True
    assert registry.meta("V6_shadow").thesis_phase is False


@pytest.mark.parametrize(
    "target", ["B0", "V0", "V3", "B_thr", "B_prompt", "V5a", "V5b", "V6_shadow"]
)
def test_other_presets_cannot_be_prods_target(tmp_path, target):
    data = _rungs_data()
    data["prod"]["alias_of"] = target
    with pytest.raises(ConfigError, match="prod"):
        load_rungs(_write_rungs(tmp_path, data))


def test_rung_config_is_frozen(registry):
    config = registry["V3"]
    with pytest.raises(ValidationError):
        config.rrf_k = 10
    with pytest.raises(ValidationError):
        config.features.xref = False


@pytest.mark.parametrize(
    "mutate, match",
    [
        (
            lambda data: data["B0"].update(dense=True),
            "layout=none requires",
        ),
        (
            lambda data: data["V3"].update(rrf_k=0),
            "is invalid",
        ),
        (
            lambda data: data["V3"].update(sparse="off"),
            "fusion=rrf requires",
        ),
        (
            lambda data: data["B_thr"].update(refusal_threshold=None),
            "refusal_threshold is required",
        ),
        (
            lambda data: data["V3"].update(refusal_threshold=0.5),
            "refusal_threshold must be null",
        ),
        (
            lambda data: data["V3"].update(refusal_gate="score_threshold", refusal_threshold=float("nan")),
            "is invalid",
        ),
        (
            lambda data: data["V3"].update(refusal_gate="score_threshold", refusal_threshold=float("inf")),
            "is invalid",
        ),
        (
            lambda data: data["V3"].update(bogus=1),
            "unknown key",
        ),
        (
            lambda data: data["V3"].pop("description"),
            "missing key",
        ),
    ],
)
def test_load_rejects_an_inconsistent_preset(tmp_path, mutate, match):
    data = _rungs_data()
    mutate(data)
    path = _write_rungs(tmp_path, data)
    with pytest.raises(ConfigError, match=match):
        load_rungs(path)


@pytest.mark.parametrize(
    "mutate, match",
    [
        (
            lambda data: data["prod"].update(alias_of="V3"),
            "must target 'V6'",
        ),
        (
            lambda data: data["prod"].pop("alias_of"),
            "must be an alias",
        ),
        (
            lambda data: data["prod"].update(alias_of="V5b_v4"),
            "must target 'V6'",
        ),
        (
            lambda data: data["prod"].update(alias_of="V9"),
            "must target 'V6'",
        ),
        (
            lambda data: data["prod"].update(layout="none"),
            "not allowed on an alias",
        ),
    ],
)
def test_load_rejects_an_unsafe_prod_alias(tmp_path, mutate, match):
    data = _rungs_data()
    mutate(data)
    if "alias_of" not in data["prod"]:
        data["prod"].update(
            {
                "layout": "none",
                "dense": False,
                "sparse": "off",
                "fusion": "none",
                "rerank": False,
            }
        )
    path = _write_rungs(tmp_path, data)
    with pytest.raises(ConfigError, match=match):
        load_rungs(path)


def test_only_prod_may_be_an_alias(tmp_path):
    data = _rungs_data()
    data["V3"] = {
        "description": "Not allowed.",
        "thesis_phase": False,
        "tuned": False,
        "alias_of": "V6",
    }
    with pytest.raises(ConfigError, match="only 'prod' is an alias"):
        load_rungs(_write_rungs(tmp_path, data))


def test_prod_alias_requires_a_grounding_off_abstain_target(tmp_path):
    data = _rungs_data()
    data["V6"]["grounding"] = "observe"
    with pytest.raises(ConfigError, match="grounding='off' and abstain_prompt=true"):
        load_rungs(_write_rungs(tmp_path, data))


def test_duplicate_yaml_keys_are_rejected(tmp_path):
    path = tmp_path / "rungs.yaml"
    path.write_text(
        "defaults:\n  layout: article_bc\n  layout: fixed\n", encoding="utf-8"
    )
    with pytest.raises(ConfigError, match="duplicate key"):
        load_rungs(path)


def test_non_utf8_rungs_file_is_a_config_error(tmp_path):
    path = tmp_path / "rungs.yaml"
    path.write_bytes(b"defaults:\n  layout: \xff\n")
    with pytest.raises(ConfigError, match="cannot read rungs config"):
        load_rungs(path)


def test_defaults_features_must_be_a_mapping(tmp_path):
    data = _rungs_data()
    data["defaults"]["features"] = ["split_parts"]
    with pytest.raises(ConfigError, match="defaults.features"):
        load_rungs(_write_rungs(tmp_path, data))


def test_quoted_feature_flag_uses_the_validated_value_for_the_hash(tmp_path):
    data = _rungs_data()
    data["B0"]["features"]["split_parts"] = "false"
    data["B0"]["features"]["exceptions_prompt"] = "false"
    changed = load_rungs(_write_rungs(tmp_path, data))
    assert changed["B0"].features.split_parts is False
    assert changed["B0"].features.exceptions_prompt is False
    assert changed["B0"].prompt_set_hash == prompt_set_hash(
        ["claims_closed_book"], directory=PROMPTS_DIR
    )


def test_load_rejects_a_same_family_checker(tmp_path):
    models = _models_data()
    models["checker"]["family"] = models["generator"]["family"]
    models_path = tmp_path / "models.yaml"
    models_path.write_text(yaml.safe_dump(models, sort_keys=False), encoding="utf-8")
    with pytest.raises(ConfigError, match="checker.family == generator.family"):
        load_rungs(models_path=models_path)


def test_load_rejects_a_missing_or_unknown_preset(tmp_path):
    missing = _rungs_data()
    missing.pop("B_prompt")
    with pytest.raises(ConfigError, match="missing preset"):
        load_rungs(_write_rungs(tmp_path, missing))
    extra = _rungs_data()
    extra["V2"] = dict(extra["V3"])
    with pytest.raises(ConfigError, match="unknown preset"):
        load_rungs(_write_rungs(tmp_path, extra))


@pytest.mark.parametrize("change,match", [
    (lambda data: data["B_thr"].update(rerank=False), "rerank=true"),
    (lambda data: data["prod"].update(alias_of="B_thr"), "must target"),
])
def test_score_gate_load_contracts(tmp_path, change, match):
    data = _rungs_data()
    change(data)
    with pytest.raises(ConfigError, match=match):
        load_rungs(_write_rungs(tmp_path, data))
