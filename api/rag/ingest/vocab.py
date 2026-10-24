"""Term-id assignment for the BM25 sparse vectors.

Ids come from a database identity, so they are append-only (never change; gaps allowed after
rolled-back inserts). ``INSERT ... ON CONFLICT DO NOTHING`` followed by a re-read makes two
concurrent callers with overlapping new terms agree on one id per term.

The re-read must see rows another caller committed in between, so this needs READ COMMITTED
(the default); it refuses to run in a REPEATABLE READ / SERIALIZABLE transaction.
"""
from __future__ import annotations

from collections.abc import Iterable

import psycopg

_INSERT = (
    "INSERT INTO public.vocab (tokenizer, term) "
    "SELECT %s, t FROM unnest(%s::text[]) AS t ON CONFLICT DO NOTHING"
)
_SELECT = "SELECT term, term_id FROM public.vocab WHERE tokenizer = %s AND term = ANY(%s)"


def term_ids(conn: psycopg.Connection, tokenizer: str, terms: Iterable[str]) -> dict[str, int]:
    # Sorted so concurrent callers take row locks in the same order (no deadlock).
    unique = sorted(set(terms))
    if not unique:
        return {}
    isolation = conn.execute("SHOW transaction_isolation").fetchone()
    if isolation is None or isolation[0] not in ("read committed", "read uncommitted"):
        raise RuntimeError(f"term_ids needs READ COMMITTED, transaction is {isolation[0] if isolation else '?'}")
    # Look up first: ON CONFLICT DO NOTHING still burns an identity value per conflicting row.
    ids = dict(conn.execute(_SELECT, (tokenizer, unique)).fetchall())
    new = [t for t in unique if t not in ids]
    if new:
        conn.execute(_INSERT, (tokenizer, new))  # DO NOTHING covers a concurrent insert of the same term
        ids.update(conn.execute(_SELECT, (tokenizer, new)).fetchall())
    missing = [t for t in unique if t not in ids]
    if missing:
        raise RuntimeError(f"vocab re-read lost {len(missing)} term(s); first: {missing[0]!r}")
    return ids
