"""The migrations guard: missing DATABASE_URL fails in CI, skips otherwise.

Loads ``api/tests/test_migrations.py`` by path and calls its autouse guard
directly, so no database is needed.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent / "test_migrations.py"

_spec = importlib.util.spec_from_file_location("_migrations_guard_target", SCRIPT)
assert _spec is not None and _spec.loader is not None
migrations = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = migrations
_spec.loader.exec_module(migrations)

_require_database = migrations._require_database.__wrapped__


@pytest.mark.parametrize("value", ["1", "true", "TRUE", "yes"])
def test_missing_database_url_fails_when_ci_is_true(monkeypatch, value):
    monkeypatch.setenv("CI", value)
    monkeypatch.setattr(migrations, "DATABASE_URL", None)
    with pytest.raises(pytest.fail.Exception, match="must not skip"):
        _require_database()


@pytest.mark.parametrize("value", ["", "0", "false", "FALSE"])
def test_missing_database_url_skips_when_ci_is_false(monkeypatch, value):
    monkeypatch.setenv("CI", value)
    monkeypatch.setattr(migrations, "DATABASE_URL", None)
    with pytest.raises(pytest.skip.Exception):
        _require_database()


def test_missing_ci_variable_skips(monkeypatch):
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr(migrations, "DATABASE_URL", None)
    with pytest.raises(pytest.skip.Exception):
        _require_database()
