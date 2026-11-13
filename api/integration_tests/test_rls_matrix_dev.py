"""Story 1.7b against dev: RLS matrix over ``public``, A/B isolation and the signup trigger.

``CLIENT_POLICY_TABLES`` is the executable template for Epic 3: a table that legitimately
carries client (anon/authenticated/public) policies is listed here, nothing else may.
"""

from __future__ import annotations

import httpx
import psycopg
import pytest

from conftest import DevEnv, FixtureUser
from testing import rls_matrix

CLIENT_POLICY_TABLES: frozenset[str] = frozenset({"conversations", "messages"})


@pytest.fixture(scope="module")
def conn(dev_env: DevEnv):
    with psycopg.connect(dev_env.database_url, autocommit=True) as c:
        yield c


def test_every_public_table_has_row_level_security(conn: psycopg.Connection) -> None:
    assert rls_matrix.tables_without_rls(conn) == [], "public tables without RLS"


def test_no_client_policy_outside_the_allowlist(conn: psycopg.Connection) -> None:
    offenders = rls_matrix.client_policies_outside(conn, allowed=CLIENT_POLICY_TABLES)
    assert offenders == [], f"client policies on non-allowlisted tables: {offenders}"


def test_profiles_has_exactly_the_auth_admin_select_policy(conn: psycopg.Connection) -> None:
    rows = conn.execute(
        "SELECT policyname, cmd, roles FROM pg_policies WHERE schemaname = 'public' AND tablename = 'profiles'"
    ).fetchall()
    assert [(n, c, set(r)) for n, c, r in rows] == [
        ("profiles_auth_admin_select", "SELECT", {"supabase_auth_admin"})
    ]


@pytest.mark.parametrize("table", ["conversations", "messages"])
def test_history_tables_have_one_authenticated_only_owner_policy(
    conn: psycopg.Connection, table: str
) -> None:
    rows = conn.execute(
        "SELECT cmd, roles, qual, with_check FROM pg_policies "
        "WHERE schemaname = 'public' AND tablename = %s",
        (table,),
    ).fetchall()
    assert len(rows) == 1
    cmd, roles, qual, with_check = rows[0]
    assert cmd == "ALL" and set(roles) == {"authenticated"}
    assert "auth.uid()" in qual and "user_id" in qual
    assert "auth.uid()" in with_check and "user_id" in with_check
    assert conn.execute(
        "SELECT has_table_privilege('anon', %s, 'SELECT')", (f"public.{table}",)
    ).fetchone() == (False,)
    # Deletes go through the API so pipeline_log is anonymized; clients may only read.
    assert conn.execute(
        "SELECT has_table_privilege('authenticated', %s, 'DELETE'), "
        "has_table_privilege('authenticated', %s, 'INSERT')",
        (f"public.{table}", f"public.{table}"),
    ).fetchone() == (False, False)


def test_public_schema_has_no_views(conn: psycopg.Connection) -> None:
    assert rls_matrix.views(conn) == []


def test_no_client_can_execute_a_security_definer_function_in_public(conn: psycopg.Connection) -> None:
    rows = rls_matrix.client_executable_definer_functions(conn)
    assert rows == [], f"client-executable SECURITY DEFINER functions: {rows}"


def test_migration_ledger_is_locked_to_clients(conn: psycopg.Connection) -> None:
    row = conn.execute(
        "SELECT relrowsecurity FROM pg_class WHERE oid = 'public.schema_migrations'::regclass"
    ).fetchone()
    assert row == (True,)
    for role in ("anon", "authenticated"):
        assert conn.execute(
            "SELECT has_table_privilege(%s, 'public.schema_migrations', 'SELECT')", (role,)
        ).fetchone() == (False,)


def _rest(dev_env: DevEnv, token: str) -> dict[str, str]:
    return {"apikey": dev_env.anon_key, "Authorization": f"Bearer {token}"}


@pytest.mark.parametrize("actor,target", [("a", "b"), ("b", "a")])
def test_user_cannot_read_or_patch_another_users_profile(
    dev_env: DevEnv,
    conn: psycopg.Connection,
    fixture_users: dict[str, FixtureUser],
    actor: str,
    target: str,
) -> None:
    headers = _rest(dev_env, fixture_users[actor].token)
    url = f"{dev_env.url}/rest/v1/profiles"
    query = {"id": f"eq.{fixture_users[target].id}"}
    assert httpx.get(url, headers=headers, params=query, timeout=30).status_code == 403
    patch = httpx.patch(url, headers=headers, params=query, json={"role": "admin"}, timeout=30)
    assert patch.status_code == 403
    row = conn.execute("SELECT role FROM public.profiles WHERE id = %s", (fixture_users[target].id,)).fetchone()
    assert row == ("user",)


def test_signup_trigger_is_hardened_and_enabled(conn: psycopg.Connection) -> None:
    fn = conn.execute(
        "SELECT prosecdef, proconfig FROM pg_proc WHERE oid = 'public.handle_new_user()'::regprocedure"
    ).fetchone()
    assert fn is not None and fn[0] is True
    assert 'search_path=""' in (fn[1] or [])
    trigger = conn.execute(
        "SELECT tgenabled FROM pg_trigger WHERE tgname = 'on_auth_user_created' "
        "AND tgrelid = 'auth.users'::regclass AND NOT tgisinternal"
    ).fetchone()
    assert trigger == ("O",)
