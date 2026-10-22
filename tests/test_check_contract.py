"""Contract placeholder behavior (matrix: missing files, files present).

Stdlib-only; loads ``scripts/check_contract.py`` by path so the check does not
depend on the working directory or on package installation.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_contract.py"

_spec = importlib.util.spec_from_file_location("check_contract", SCRIPT)
assert _spec is not None and _spec.loader is not None
check_contract = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = check_contract
_spec.loader.exec_module(check_contract)


def test_missing_artifacts_exit_zero_with_placeholder_reason(tmp_path, capsys):
    assert check_contract.main(tmp_path) == 0
    out = capsys.readouterr().out
    assert "CONTRACT PLACEHOLDER" in out
    assert "Story 1.3" in out


def test_contracts_py_fails_and_names_the_file(tmp_path, capsys):
    artifact = tmp_path / "api" / "rag" / "contracts.py"
    artifact.parent.mkdir(parents=True)
    artifact.write_text("", encoding="utf-8")

    assert check_contract.main(tmp_path) == 1
    assert "api/rag/contracts.py" in capsys.readouterr().err


def test_default_root_is_the_repository():
    assert check_contract.ROOT == ROOT
    assert check_contract.unexpected_artifacts() == check_contract.unexpected_artifacts(ROOT)


@pytest.mark.parametrize(
    "relative",
    ["api/openapi.json", "openapi.json", "web/lib/api-types.ts"],
)
def test_either_openapi_location_fails_and_names_the_file(tmp_path, capsys, relative):
    artifact = tmp_path / relative
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_text("{}", encoding="utf-8")

    assert check_contract.main(tmp_path) == 1
    assert relative in capsys.readouterr().err
