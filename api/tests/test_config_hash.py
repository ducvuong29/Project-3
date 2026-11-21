"""Story 3.2b config identity: RFC 8785 canonical bytes and the SHA-256 config hash."""

from __future__ import annotations

import json
import re
import shutil
import unicodedata
from pathlib import Path

import pytest
import yaml

from config.models import ConfigError
from rag.config import RungConfig, canonical_config, config_hash, load_rungs

TESTS_DIR = Path(__file__).resolve().parent
API_DIR = TESTS_DIR.parent
RUNGS_PATH = API_DIR / "config" / "rungs.yaml"
MODELS_PATH = API_DIR / "config" / "models.yaml"
PROMPTS_DIR = API_DIR / "prompts"
GOLDEN_PATH = TESTS_DIR / "fixtures" / "config-hash.golden.json"
B_THR_GOLDEN_PATH = TESTS_DIR / "fixtures" / "config-hash-b-thr.golden.json"


def _copy_prompts(tmp_path: Path) -> Path:
    target = tmp_path / "prompts"
    shutil.copytree(PROMPTS_DIR, target)
    return target


def _write_models(tmp_path: Path, mutate) -> Path:
    data = yaml.safe_load(MODELS_PATH.read_text(encoding="utf-8"))
    mutate(data)
    path = tmp_path / "models.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def _write_rungs(tmp_path: Path, mutate) -> Path:
    data = yaml.safe_load(RUNGS_PATH.read_text(encoding="utf-8"))
    mutate(data)
    path = tmp_path / "rungs.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def registry():
    return load_rungs()


def test_two_loads_produce_identical_bytes_and_hash(registry):
    again = load_rungs()
    for name in registry:
        assert canonical_config(registry[name]) == canonical_config(again[name])
        assert config_hash(registry[name]) == config_hash(again[name])


def test_every_hash_is_lowercase_sha256(registry):
    for name in registry:
        digest = config_hash(registry[name])
        assert len(digest) == 64
        assert digest == digest.lower()
        int(digest, 16)


def test_prod_hash_equals_v6(registry):
    assert registry["prod"] == registry["V6"]
    assert config_hash(registry["prod"]) == config_hash(registry["V6"])


def test_v6_equals_b_prompt_by_construction_and_shadow_differs(registry):
    assert config_hash(registry["V6"]) == config_hash(registry["B_prompt"])
    assert config_hash(registry["V6_shadow"]) != config_hash(registry["V6"])


def test_canonical_bytes_are_jcs_not_python_json(registry):
    canonical = canonical_config(registry["V3"])
    text = canonical.decode("utf-8")
    # compact: no whitespace between tokens (the query prefix legitimately contains ": ")
    compact = json.dumps(json.loads(text), separators=(",", ":"), sort_keys=True, ensure_ascii=False)
    assert canonical == compact.encode("utf-8")
    assert b'"temperature":0' in canonical
    assert b'"temperature":0.0' not in canonical
    keys = list(json.loads(text))
    assert keys == sorted(keys)


def test_canonical_bytes_use_jcs_float_serialization():
    assert canonical_config({"x": 0.0}) == b'{"x":0}'
    assert canonical_config({"x": -0.0}) == b'{"x":0}'
    assert canonical_config({"x": 1.5}) == b'{"x":1.5}'
    python_json = json.dumps({"x": 0.0}, separators=(",", ":")).encode()
    assert python_json == b'{"x":0.0}'
    assert canonical_config({"x": 0.0}) != python_json


def test_b_thr_threshold_is_jcs_encoded(registry):
    canonical = canonical_config(registry["B_thr"])
    assert b'"refusal_threshold":0.8900991678237915,' in canonical  # shortest round-trip form


def test_canonical_bytes_nfc_normalize_keys_and_values():
    composed = "Pháp luật"
    decomposed = unicodedata.normalize("NFD", composed)
    assert canonical_config({decomposed: decomposed}) == canonical_config(
        {composed: composed}
    )


def test_golden_fixture_pins_canonical_bytes_and_sha256():
    fixture = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    config = RungConfig(**fixture["config"])
    assert config.model_dump(mode="json") == fixture["config"]
    assert canonical_config(config).decode("utf-8") == fixture["canonical"]
    assert config_hash(config) == fixture["sha256"]


def test_b_thr_preset_matches_its_golden_hash_and_threshold(registry):
    """Edit rungs.yaml's B_thr threshold and this golden together (Story 4.4b)."""
    fixture = json.loads(B_THR_GOLDEN_PATH.read_text(encoding="utf-8"))
    config = registry["B_thr"]
    assert config.refusal_threshold == fixture["refusal_threshold"]
    assert canonical_config(config).decode("utf-8") == fixture["canonical"]
    assert config_hash(config) == fixture["sha256"]


def test_hash_changes_when_rrf_k_changes(tmp_path, registry):
    path = _write_rungs(tmp_path, lambda data: data["V3"].update(rrf_k=61))
    changed = load_rungs(path)
    assert config_hash(changed["V3"]) != config_hash(registry["V3"])
    assert changed["V3"].rrf_k == 61


def test_hash_changes_when_a_model_id_changes(tmp_path, registry):
    path = _write_models(
        tmp_path, lambda data: data["generator"].update(model="deepseek-other")
    )
    changed = load_rungs(models_path=path)
    assert config_hash(changed["V3"]) != config_hash(registry["V3"])
    assert changed["V3"].models.generator == "deepseek-other"


@pytest.mark.parametrize(
    "filename, changed_rung, unchanged_rung",
    [
        ("claims.md", "V3", None),
        ("split.md", "V3", None),
        ("exceptions.md", "V3", None),
        ("ground.md", "V5b", "V3"),
    ],
)
def test_hash_changes_when_a_consumed_prompt_body_changes(
    tmp_path, registry, filename, changed_rung, unchanged_rung
):
    prompts = _copy_prompts(tmp_path)
    edited = prompts / filename
    edited.write_text(
        edited.read_text(encoding="utf-8") + "\nExtra rule.\n", encoding="utf-8"
    )
    changed = load_rungs(prompts_dir=prompts)
    assert config_hash(changed[changed_rung]) != config_hash(registry[changed_rung])
    if unchanged_rung is not None:
        assert config_hash(changed[unchanged_rung]) == config_hash(registry[unchanged_rung])


def test_hash_changes_when_a_prompt_version_changes(tmp_path, registry):
    prompts = _copy_prompts(tmp_path)
    claims = prompts / "claims.md"
    text = claims.read_text(encoding="utf-8")
    bumped, count = re.subn(
        r"^version: (\d+)$",
        lambda match: f"version: {int(match.group(1)) + 1}",
        text,
        count=1,
        flags=re.MULTILINE,
    )
    assert count == 1
    claims.write_text(bumped, encoding="utf-8")
    changed = load_rungs(prompts_dir=prompts)
    assert config_hash(changed["V3"]) != config_hash(registry["V3"])


def test_abstain_prompt_only_affects_b_prompt(tmp_path, registry):
    prompts = _copy_prompts(tmp_path)
    abstain = prompts / "abstain.md"
    abstain.write_text(abstain.read_text(encoding="utf-8") + "\nExtra rule.\n", encoding="utf-8")
    changed = load_rungs(prompts_dir=prompts)
    assert config_hash(changed["B_prompt"]) != config_hash(registry["B_prompt"])
    assert config_hash(changed["V3"]) == config_hash(registry["V3"])


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_config_values_are_rejected(registry, value):
    config = registry["V3"].model_copy(update={"refusal_threshold": value})
    with pytest.raises(ConfigError, match="non-finite"):
        canonical_config(config)
    with pytest.raises(ConfigError, match="non-finite"):
        config_hash(config)


@pytest.mark.parametrize("payload", [{"x": float("nan")}, {"x": [float("inf")]}])
def test_non_finite_mapping_values_are_rejected(payload):
    with pytest.raises(ConfigError, match="non-finite"):
        canonical_config(payload)


def test_non_config_input_is_a_type_error():
    with pytest.raises(TypeError, match="RungConfig"):
        canonical_config(42)  # type: ignore[arg-type]
