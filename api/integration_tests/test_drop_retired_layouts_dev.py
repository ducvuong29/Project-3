"""Story 3.2a: one dry run of ``scripts/drop_retired_layouts.py`` against dev (never ``--apply``).

After the owner's cleanup the plan is legitimately empty, so this pins the contract (exit 0,
one JSON object, the plan shape, no stderr) rather than non-empty content. The planner's full
matrix and the SQL are covered by ``api/tests/test_drop_retired_layouts.py`` and
``api/tests/test_drop_retired_layouts_sql.py``.

Needs DEV_QDRANT_URL / DEV_QDRANT_API_KEY (repo secrets). A missing value fails when CI is set
and skips only on a developer machine.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

from conftest import DevEnv

ROOT = Path(__file__).resolve().parents[2]


def _cli():
    name = "drop_retired_layouts_dev"
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "drop_retired_layouts.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def drop_env(dev_env: DevEnv) -> dict[str, str]:
    url, key = os.environ.get("DEV_QDRANT_URL"), os.environ.get("DEV_QDRANT_API_KEY")
    if not url or not key:
        if os.environ.get("CI", "").strip().lower() not in ("", "0", "false"):
            pytest.fail("DEV_QDRANT_URL / DEV_QDRANT_API_KEY are not set in CI; this test must not skip", pytrace=False)
        pytest.skip("DEV_QDRANT_URL / DEV_QDRANT_API_KEY are not set")
    return {
        "DATABASE_URL": dev_env.database_url,
        "QDRANT_URL": url,
        "QDRANT_API_KEY": key,
        "SUPABASE_URL": dev_env.url,
        "SUPABASE_SERVICE_ROLE_KEY": dev_env.service_key,
    }


def test_a_dry_run_against_dev_prints_the_plan_and_writes_nothing(drop_env: dict[str, str], capsys) -> None:
    assert _cli().main([], drop_env) == 0

    captured = capsys.readouterr()
    assert captured.err == ""
    result = json.loads(captured.out)
    assert result["apply"] is False
    assert set(result["plan"]) == {"collections", "snapshot_objects", "rows"}
    assert set(result["plan"]["rows"]) == {"chunk_terms", "vocab", "chunks", "corpus_versions"}
    assert all(isinstance(value, int) and value >= 0 for value in result["plan"]["rows"].values())
    assert all(isinstance(name, str) for name in result["plan"]["collections"])
    assert all(isinstance(path, str) for path in result["plan"]["snapshot_objects"])
    assert isinstance(result["warnings"], list)
    assert result["remaining_collections"] == sorted(result["remaining_collections"])
    assert set(result["remaining_collections"]).isdisjoint(result["plan"]["collections"])
