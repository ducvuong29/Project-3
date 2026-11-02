"""Story 2.2a against dev: corpus column sets, halfvec dimension and the closed PostgREST door."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import psycopg
import pytest

from conftest import DevEnv, FixtureUser
from config.models import load_models_config

TABLES = ("documents", "chunks", "vocab", "chunk_terms", "corpus_versions", "corpus_version_docs", "upload_urls")
FIXTURE = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "corpus_schema_columns.json"


@pytest.fixture(scope="module")
def conn(dev_env: DevEnv):
    with psycopg.connect(dev_env.database_url, autocommit=True) as c:
        yield c


def test_column_sets_equal_the_fixture(conn: psycopg.Connection) -> None:
    rows = conn.execute(
        "SELECT table_name, column_name FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = ANY(%s)",
        (list(TABLES),),
    ).fetchall()
    actual: dict[str, list[str]] = {}
    for table, column in rows:
        actual.setdefault(table, []).append(column)
    assert {t: sorted(c) for t, c in actual.items()} == json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_dense_column_dimension_matches_models_yaml(conn: psycopg.Connection) -> None:
    (rendered,) = conn.execute(
        "SELECT format_type(atttypid, atttypmod) FROM pg_attribute "
        "WHERE attrelid = 'public.chunks'::regclass AND attname = 'dense'"
    ).fetchone()
    assert rendered.removeprefix("extensions.") == f"halfvec({load_models_config().dimension})"


@pytest.mark.parametrize("table", TABLES)
def test_anon_key_and_user_jwts_cannot_read_corpus_tables(
    dev_env: DevEnv, fixture_users: dict[str, FixtureUser], table: str
) -> None:
    url = f"{dev_env.url}/rest/v1/{table}"
    tokens = {"anon": dev_env.anon_key, "a": fixture_users["a"].token, "b": fixture_users["b"].token}
    for who, token in tokens.items():
        headers = {"apikey": dev_env.anon_key, "Authorization": f"Bearer {token}"}
        response = httpx.get(url, headers=headers, params={"limit": "1"}, timeout=30)
        assert response.status_code in (401, 403), f"{who} read {table}: {response.status_code}"
