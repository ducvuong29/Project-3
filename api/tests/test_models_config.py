"""models.yaml loader (the embedder pin) and its agreement with the migration's halfvec literal."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from config.models import DEFAULT_MODELS_PATH, load_models_config

MIGRATION = Path(__file__).resolve().parents[1] / "db" / "migrations" / "0005_corpus_schema.sql"
VALID = """embedding:
  provider: openai
  model: text-embedding-3-large
  dimension: 1024
  normalize: true
  batch_size: 64
"""


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "models.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_shipped_config_loads_the_placeholders() -> None:
    cfg = load_models_config()
    assert (cfg.provider, cfg.model, cfg.dimension, cfg.normalize, cfg.batch_size) == (
        "openai", "text-embedding-3-large", 1024, True, 64)


def test_every_shipped_value_is_marked_as_an_oq2_placeholder() -> None:
    lines = DEFAULT_MODELS_PATH.read_text(encoding="utf-8").splitlines()
    value_lines = [ln for ln in lines if re.match(r"\s+\w+:\s", ln)]
    assert len(value_lines) == 5
    assert all("# OQ-2 placeholder (bake-off week 2)" in ln for ln in value_lines)


def test_sql_halfvec_literal_equals_the_configured_dimension() -> None:
    literals = re.findall(r"halfvec\((\d+)\)", MIGRATION.read_text(encoding="utf-8"))
    assert literals == [str(load_models_config().dimension)]


@pytest.mark.parametrize("key", ["provider", "model", "dimension", "normalize", "batch_size"])
def test_missing_key_is_rejected_naming_the_key(tmp_path: Path, key: str) -> None:
    text = "\n".join(ln for ln in VALID.splitlines() if not ln.strip().startswith(f"{key}:"))
    with pytest.raises(ValueError, match=key):
        load_models_config(_write(tmp_path, text))


def test_unknown_key_is_rejected(tmp_path: Path) -> None:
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
