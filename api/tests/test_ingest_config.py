"""Strict ``ingest.yaml`` loader: heartbeat 30 s / lease 300 s and every rejection case."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from config.ingest import DEFAULT_INGEST_PATH, IngestConfig, load_ingest_config


def write(path: Path, data: object) -> Path:
    text = data if isinstance(data, str) else yaml.safe_dump(data)
    path.write_text(text, encoding="utf-8")
    return path


def worker_file(tmp_path: Path, **overrides: object) -> Path:
    section = {"heartbeat_seconds": 30, "lease_seconds": 300, **overrides}
    return write(tmp_path / "ingest.yaml", {"worker": section})


def test_shipped_config_pins_30_and_300() -> None:
    config = load_ingest_config()
    assert (config.heartbeat_seconds, config.lease_seconds) == (30, 300)
    assert DEFAULT_INGEST_PATH.name == "ingest.yaml"
    assert DEFAULT_INGEST_PATH.is_file()


def test_a_valid_file_loads(tmp_path: Path) -> None:
    path = worker_file(tmp_path, heartbeat_seconds=5, lease_seconds=60)
    assert load_ingest_config(path) == IngestConfig(5, 60)


@pytest.mark.parametrize(
    "data",
    [{}, {"worker": None}, {"worker": []}, {"worker": "30/300"}, "- just\n- a list\n"],
    ids=["empty", "null", "list", "string", "not-a-mapping"],
)
def test_a_missing_worker_mapping_is_rejected(tmp_path: Path, data: object) -> None:
    path = write(tmp_path / "ingest.yaml", data)
    with pytest.raises(ValueError, match="needs a 'worker:' mapping") as info:
        load_ingest_config(path)
    assert repr(str(path)) in str(info.value)


@pytest.mark.parametrize("key", ["heartbeat_seconds", "lease_seconds"])
def test_a_missing_key_is_named(tmp_path: Path, key: str) -> None:
    section = {name: value for name, value in (("heartbeat_seconds", 30), ("lease_seconds", 300)) if name != key}
    path = write(tmp_path / "ingest.yaml", {"worker": section})
    with pytest.raises(ValueError, match=f"missing key\\(s\\): {key}") as info:
        load_ingest_config(path)
    assert repr(str(path)) in str(info.value)


def test_an_unknown_top_level_key_is_named(tmp_path: Path) -> None:
    path = write(
        tmp_path / "ingest.yaml",
        {"worker": {"heartbeat_seconds": 30, "lease_seconds": 300}, "retry": 3},
    )
    with pytest.raises(ValueError, match="unknown top-level key\\(s\\): retry") as info:
        load_ingest_config(path)
    assert repr(str(path)) in str(info.value)


def test_an_unknown_key_is_named(tmp_path: Path) -> None:
    path = worker_file(tmp_path, retry_seconds=5)
    with pytest.raises(ValueError, match="unknown key\\(s\\): retry_seconds") as info:
        load_ingest_config(path)
    assert repr(str(path)) in str(info.value)


@pytest.mark.parametrize("key", ["heartbeat_seconds", "lease_seconds"])
@pytest.mark.parametrize(
    "value", [True, False, 0, -1, 1.5, "30", None], ids=["true", "false", "zero", "negative", "float", "string", "null"]
)
def test_values_must_be_positive_integers(tmp_path: Path, key: str, value: object) -> None:
    path = worker_file(tmp_path, **{key: value})
    with pytest.raises(ValueError, match=f"{key!r} must be a positive integer"):
        load_ingest_config(path)


@pytest.mark.parametrize(("heartbeat", "lease"), [(30, 30), (60, 30)])
def test_the_heartbeat_must_be_shorter_than_the_lease(tmp_path: Path, heartbeat: int, lease: int) -> None:
    path = worker_file(tmp_path, heartbeat_seconds=heartbeat, lease_seconds=lease)
    with pytest.raises(ValueError, match="'heartbeat_seconds' must be < 'lease_seconds'"):
        load_ingest_config(path)


def test_non_utf8_input_is_a_value_error_naming_the_path(tmp_path: Path) -> None:
    path = tmp_path / "ingest.yaml"
    path.write_bytes(b"worker:\n  heartbeat_seconds: 30\n  lease_seconds: \xff\n")
    with pytest.raises(ValueError, match="cannot read ingest config") as info:
        load_ingest_config(path)
    assert repr(str(path)) in str(info.value)


def test_an_unreadable_path_is_a_value_error(tmp_path: Path) -> None:
    path = tmp_path / "missing.yaml"
    with pytest.raises(ValueError, match="cannot read ingest config") as info:
        load_ingest_config(path)
    assert repr(str(path)) in str(info.value)


def test_malformed_yaml_is_a_value_error(tmp_path: Path) -> None:
    path = write(tmp_path / "ingest.yaml", "worker: [unclosed\n")
    with pytest.raises(ValueError, match="cannot read ingest config"):
        load_ingest_config(path)


def test_the_dataclass_validates_direct_construction() -> None:
    assert IngestConfig(30, 300) == IngestConfig(heartbeat_seconds=30, lease_seconds=300)
    with pytest.raises(ValueError, match="must be a positive integer"):
        IngestConfig(0, 300)
    with pytest.raises(ValueError, match="must be a positive integer"):
        IngestConfig(30, True)
    with pytest.raises(ValueError, match="must be <"):
        IngestConfig(300, 300)
