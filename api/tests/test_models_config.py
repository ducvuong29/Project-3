"""models.yaml loader (four role pins) and its agreement with the migration's halfvec literal."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from config.models import (
    DEFAULT_MODELS_PATH,
    ROLE_NAMES,
    ConfigError,
    load_model_roles,
    load_models_config,
)

MIGRATION = Path(__file__).resolve().parents[1] / "db" / "migrations" / "0005_corpus_schema.sql"
VALID = """embedding:
  provider: openai
  model: text-embedding-3-large
  dimension: 1024
  normalize: true
  batch_size: 64
"""
VALID_ROLES = """embedding:
  provider: openai
  model: text-embedding-3-large
  family: openai
  price_ref: "https://example.test/embedding"
  selection_id: model-selection-2026-11-07
  dimension: 1024
  normalize: true
  batch_size: 64

generator:
  provider: deepseek
  model: deepseek-flash
  family: deepseek
  price_ref: "https://example.test/generator"
  selection_id: model-selection-2026-11-07

checker:
  provider: openai
  model: gpt-5.4-nano
  family: openai
  price_ref: "https://example.test/checker"
  selection_id: model-selection-2026-11-07

reranker:
  provider: deepinfra
  model: Qwen/Qwen3-Reranker-4B
  family: qwen
  price_ref: "https://example.test/reranker"
  selection_id: model-selection-2026-11-07
"""


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "models.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def _drop_role(text: str, role: str) -> str:
    blocks = text.split("\n\n")
    kept = [block for block in blocks if not block.startswith(f"{role}:")]
    return "\n\n".join(kept)


def test_shipped_config_loads_the_embedding_pin() -> None:
    cfg = load_models_config()
    assert (cfg.provider, cfg.model, cfg.dimension, cfg.normalize, cfg.batch_size) == (
        "deepinfra", "Qwen/Qwen3-Embedding-8B", 1024, True, 64)
    assert cfg.query_prefix == (
        "Instruct: Given a Vietnamese legal question, retrieve the law articles that "
        "answer it\nQuery:"
    )


def test_shipped_config_loads_all_four_roles_with_one_selection_id() -> None:
    roles = load_model_roles()
    assert tuple(name for name in ROLE_NAMES if getattr(roles, name)) == ROLE_NAMES
    assert roles.embedding.provider == "deepinfra"
    assert roles.embedding.model == "Qwen/Qwen3-Embedding-8B"
    assert roles.generator.provider == "deepseek"
    assert roles.checker.provider == "openai"
    assert roles.reranker.provider == "deepinfra"
    assert {getattr(roles, name).selection_id for name in ROLE_NAMES} == {
        "model-selection-2026-11-07",
        "model-selection-2026-11-08",
    }
    assert roles.embedding.selection_id == "model-selection-2026-11-08"
    assert roles.generator.thinking == "disabled"
    assert roles.embedding.thinking is None
    assert roles.checker.thinking is None
    assert roles.reranker.thinking is None


def test_shipped_checker_family_differs_from_the_generator_family() -> None:
    roles = load_model_roles()
    assert roles.checker.family.strip().casefold() != roles.generator.family.strip().casefold()


def test_sql_halfvec_literal_equals_the_configured_dimension() -> None:
    literals = re.findall(r"halfvec\((\d+)\)", MIGRATION.read_text(encoding="utf-8"))
    assert literals == [str(load_models_config().dimension)]


def test_role_configs_from_a_valid_file_are_parsed(tmp_path: Path) -> None:
    roles = load_model_roles(_write(tmp_path, VALID_ROLES))
    assert roles.generator.model == "deepseek-flash"
    assert roles.checker.family == "openai"
    assert roles.reranker.price_ref == "https://example.test/reranker"


@pytest.mark.parametrize("role", ROLE_NAMES)
def test_missing_role_section_is_rejected_naming_the_role(tmp_path: Path, role: str) -> None:
    with pytest.raises(ConfigError, match=role):
        load_model_roles(_write(tmp_path, _drop_role(VALID_ROLES, role)))


@pytest.mark.parametrize("role", ROLE_NAMES)
def test_missing_role_key_is_rejected_naming_the_role_and_key(
    tmp_path: Path, role: str
) -> None:
    block = next(b for b in VALID_ROLES.split("\n\n") if b.startswith(f"{role}:"))
    broken = block.replace("  family: ", "  not_family: ", 1)
    text = VALID_ROLES.replace(block, broken)
    with pytest.raises(ConfigError, match="family") as caught:
        load_model_roles(_write(tmp_path, text))
    assert role in str(caught.value)


def test_unknown_role_key_is_rejected(tmp_path: Path) -> None:
    text = VALID_ROLES.replace(
        "  price_ref: \"https://example.test/reranker\"",
        "  price_ref: \"https://example.test/reranker\"\n  extra: 1",
    )
    with pytest.raises(ConfigError, match="extra") as caught:
        load_model_roles(_write(tmp_path, text))
    assert "reranker" in str(caught.value)


def test_same_family_is_rejected_case_insensitively(tmp_path: Path) -> None:
    text = VALID_ROLES.replace("  family: deepseek", "  family: ' OpenAI '")
    with pytest.raises(ConfigError, match="different model family"):
        load_model_roles(_write(tmp_path, text))


def test_missing_selection_id_is_rejected(tmp_path: Path) -> None:
    text = VALID_ROLES.replace("  selection_id: model-selection-2026-11-07\n", "", 1)
    with pytest.raises(ConfigError, match="selection_id") as caught:
        load_model_roles(_write(tmp_path, text))
    assert "embedding" in str(caught.value)


def test_batch_size_on_a_non_embedding_role_is_rejected(tmp_path: Path) -> None:
    text = VALID_ROLES.replace(
        "  family: qwen\n", "  family: qwen\n  batch_size: 8\n", 1
    )
    with pytest.raises(ConfigError, match="batch_size") as caught:
        load_model_roles(_write(tmp_path, text))
    assert "reranker" in str(caught.value)


def test_embedding_still_needs_its_vector_keys(tmp_path: Path) -> None:
    text = VALID_ROLES.replace("  batch_size: 64\n", "", 1)
    with pytest.raises(ConfigError, match="batch_size") as caught:
        load_models_config(_write(tmp_path, text))
    assert "embedding" in str(caught.value)


def test_config_error_is_a_value_error() -> None:
    assert issubclass(ConfigError, ValueError)


@pytest.mark.parametrize("key", ["provider", "model", "dimension", "normalize", "batch_size"])
def test_missing_embedding_key_is_rejected_naming_the_key(tmp_path: Path, key: str) -> None:
    text = "\n".join(ln for ln in VALID.splitlines() if not ln.strip().startswith(f"{key}:"))
    with pytest.raises(ValueError, match=key):
        load_models_config(_write(tmp_path, text))


def test_unknown_embedding_key_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="extra"):
        load_models_config(_write(tmp_path, VALID + "  extra: 1\n"))


@pytest.mark.parametrize(
    "old, new, key",
    [
        ("dimension: 1024", "dimension: 0", "dimension"),
        ("dimension: 1024", "dimension: -3", "dimension"),
        ("dimension: 1024", "dimension: true", "dimension"),  # bool is not an int
        ("dimension: 1024", "dimension: '1024'", "dimension"),
        ("batch_size: 64", "batch_size: 1.5", "batch_size"),
        ("normalize: true", "normalize: 1", "normalize"),
        ("model: text-embedding-3-large", "model: ''", "model"),
        ("provider: openai", "provider: 7", "provider"),
    ],
)
def test_invalid_value_is_rejected_naming_the_key(tmp_path: Path, old: str, new: str, key: str) -> None:
    with pytest.raises(ValueError, match=key):
        load_models_config(_write(tmp_path, VALID.replace(old, new)))


@pytest.mark.parametrize("text", ["", "- a\n- b\n", "embedding: 3\n", "embedding: [\n"])
def test_bad_structure_or_yaml_is_rejected(tmp_path: Path, text: str) -> None:
    with pytest.raises(ValueError):
        load_models_config(_write(tmp_path, text))


def test_unreadable_file_is_a_value_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="cannot read"):
        load_models_config(tmp_path / "missing.yaml")


def test_default_path_points_at_the_shipped_file() -> None:
    assert DEFAULT_MODELS_PATH.is_file()
    assert DEFAULT_MODELS_PATH.name == "models.yaml"


def _with_line(text: str, after: str, line: str) -> str:
    assert after in text
    return text.replace(after, after + line, 1)


def test_generator_thinking_is_parsed_and_defaults_to_none(tmp_path: Path) -> None:
    assert load_model_roles(_write(tmp_path, VALID_ROLES)).generator.thinking is None
    for value in ("enabled", "disabled"):
        text = _with_line(VALID_ROLES, "  family: deepseek\n", f"  thinking: {value}\n")
        assert load_model_roles(_write(tmp_path, text)).generator.thinking == value


@pytest.mark.parametrize("value", ["off", "'Enabled'", "true", "1", "null", "[]"])
def test_generator_thinking_bad_value_is_rejected_naming_role_and_key(
    tmp_path: Path, value: str
) -> None:
    text = _with_line(VALID_ROLES, "  family: deepseek\n", f"  thinking: {value}\n")
    with pytest.raises(ConfigError, match="thinking") as caught:
        load_model_roles(_write(tmp_path, text))
    assert "generator" in str(caught.value)


@pytest.mark.parametrize(
    "role, after",
    [
        ("embedding", "  dimension: 1024\n"),
        ("checker", "  family: openai\n  price_ref: \"https://example.test/checker\"\n"),
        ("reranker", "  family: qwen\n"),
    ],
)
def test_thinking_on_a_non_generator_role_is_rejected(
    tmp_path: Path, role: str, after: str
) -> None:
    text = _with_line(VALID_ROLES, after, "  thinking: disabled\n")
    with pytest.raises(ConfigError, match="thinking") as caught:
        load_model_roles(_write(tmp_path, text))
    assert role in str(caught.value)


def test_query_prefix_is_optional_and_defaults_to_raw_queries(tmp_path: Path) -> None:
    assert load_models_config(_write(tmp_path, VALID)).query_prefix == ""
    with_prefix = VALID_ROLES.replace(
        "  batch_size: 64\n", '  batch_size: 64\n  query_prefix: "Q:"\n', 1
    )
    path = _write(tmp_path, with_prefix)
    assert load_models_config(path).query_prefix == "Q:"
    assert load_model_roles(path).embedding.model == "text-embedding-3-large"


def test_non_string_query_prefix_names_role_and_key(tmp_path: Path) -> None:
    bad = VALID_ROLES.replace("  batch_size: 64\n", "  batch_size: 64\n  query_prefix: 7\n", 1)
    with pytest.raises(ConfigError, match="'embedding'.*'query_prefix'"):
        load_model_roles(_write(tmp_path, bad))
    with pytest.raises(ConfigError, match="'embedding'.*'query_prefix'"):
        load_models_config(_write(tmp_path, bad))


def test_query_texts_prepends_the_prefix_and_is_identity_when_empty() -> None:
    from config.models import query_texts

    assert query_texts("P:", ["a", "b"]) == ["P:a", "P:b"]
    assert query_texts("", ["a"]) == ["a"]
