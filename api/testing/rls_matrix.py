"""RLS matrix predicates: each returns the offending object names (empty means compliant).

Used by the dev integration suite (``schema="public"``) and by local tests that plant violations.
"""

from __future__ import annotations

import psycopg

CLIENT_ROLES = frozenset({"anon", "authenticated", "public"})


def tables_without_rls(conn: psycopg.Connection, schema: str = "public") -> list[str]:
    rows = conn.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname = %s AND NOT rowsecurity ORDER BY 1",
        (schema,),
    ).fetchall()
    return [r[0] for r in rows]


def client_policies_outside(
    conn: psycopg.Connection, schema: str = "public", allowed: frozenset[str] = frozenset()
) -> list[str]:
    rows = conn.execute(
        "SELECT tablename, policyname, roles FROM pg_policies WHERE schemaname = %s ORDER BY 1, 2",
        (schema,),
    ).fetchall()
    return [
        f"{table}.{policy}"
        for table, policy, roles in rows
        if CLIENT_ROLES & set(roles) and table not in allowed
    ]


def views(conn: psycopg.Connection, schema: str = "public") -> list[str]:
    """Views and materialized views: both bypass the base tables' RLS."""
    rows = conn.execute(
        "SELECT name FROM ("
        "SELECT viewname AS name FROM pg_views WHERE schemaname = %s "
        "UNION ALL SELECT matviewname FROM pg_matviews WHERE schemaname = %s) v ORDER BY 1",
        (schema, schema),
    ).fetchall()
    return [r[0] for r in rows]


def client_executable_definer_functions(conn: psycopg.Connection, schema: str = "public") -> list[str]:
    rows = conn.execute(
        "SELECT p.oid::regprocedure::text || ' -> ' || r.rolname FROM pg_proc p "
        "JOIN pg_namespace n ON n.oid = p.pronamespace "
        "CROSS JOIN (VALUES ('anon'), ('authenticated')) AS r(rolname) "
        "WHERE n.nspname = %s AND p.prosecdef "
        "AND has_function_privilege(r.rolname, p.oid, 'EXECUTE') ORDER BY 1",
        (schema,),
    ).fetchall()
    return [r[0] for r in rows]
