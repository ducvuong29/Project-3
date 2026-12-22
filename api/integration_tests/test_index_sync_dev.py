"""Story 2.2b against dev: rebuild the `test` collection on the dev Qdrant cluster from the dev
database, then require the sync check to be clean.

Needs DEV_QDRANT_URL / DEV_QDRANT_API_KEY (repo secrets). A missing value fails when CI is set
and skips only on a developer machine.
"""

from __future__ import annotations

import importlib.util
import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest

from conftest import DevEnv
from testing import index_fixture

ROOT = Path(__file__).resolve().parents[2]
INDEX_LOCK_KEY = 7_017_002  # one run at a time owns the dev `test__*` collections and fixture rows


def _cli(name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_dev", ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def qdrant_env(dev_env: DevEnv) -> dict[str, str]:
    url, key = os.environ.get("DEV_QDRANT_URL"), os.environ.get("DEV_QDRANT_API_KEY")
    if not url or not key:
        if os.environ.get("CI", "").strip().lower() not in ("", "0", "false"):
            pytest.fail("DEV_QDRANT_URL / DEV_QDRANT_API_KEY are not set in CI; this test must not skip", pytrace=False)
        pytest.skip("DEV_QDRANT_URL / DEV_QDRANT_API_KEY are not set")
    return {"DATABASE_URL": dev_env.database_url, "QDRANT_URL": url, "QDRANT_API_KEY": key, "APP_ENV": "test"}


@pytest.fixture()
def fixture_prefix(dev_env: DevEnv) -> Iterator[str]:
    prefix = f"it{uuid.uuid4().hex[:8]}"
    with psycopg.connect(dev_env.database_url, autocommit=True) as lock:
        lock.execute("SET lock_timeout = '120s'")  # fail with a clear error instead of waiting forever
        lock.execute("SELECT pg_advisory_lock(%s)", (INDEX_LOCK_KEY,))
        try:
            with psycopg.connect(dev_env.database_url) as conn:
                index_fixture.seed(conn, version="test", law_id_prefix=prefix)
            yield prefix
        finally:
            with psycopg.connect(dev_env.database_url) as conn:
                index_fixture.purge(conn, prefix)  # stale points go with the next rebuild
            lock.execute("SELECT pg_advisory_unlock(%s)", (INDEX_LOCK_KEY,))


def test_rebuild_then_sync_check_is_clean_on_dev(qdrant_env: dict[str, str], fixture_prefix: str, capsys) -> None:
    assert _cli("rebuild_index").main(["--version", "test"], qdrant_env) == 0
    assert _cli("sync_check").main(["--version", "test"], qdrant_env) == 0
    assert _cli("rebuild_index").main(["--version", "test"], qdrant_env) == 0  # idempotent
    capsys.readouterr()
