"""Story 2.9b: ``restore_corpus``'s SQL helpers against the real Postgres schema.

The stub-based tests in ``test_restore_corpus.py`` match query substrings, so a renamed
column would pass them and surface as a runtime exit 4; this module runs ``_read_rows``,
``_members`` and ``_expected_counts`` on migrated tables.
"""

from __future__ import annotations

from rag.ingest.stages import SEED_LAYOUTS

# Reused fixtures: DATABASE_URL guard, Supabase stub roles, throwaway schema, migrated DB.
from test_corpus_schema import _chunk, _doc, conn, dimension, migrated  # noqa: F401
from test_migrations import _require_database, _supabase_stub, schema  # noqa: F401
from test_restore_corpus import cli  # noqa: F401

NAME = "v10restore"


def test_sql_helpers_read_the_real_schema(conn, dimension, cli):  # noqa: F811
    doc_id = _doc(conn)
    _chunk(conn, doc_id, dimension, layout="article_bc")
    _chunk(conn, doc_id, dimension, layout="article_bc", ordinal=1)
    _chunk(conn, doc_id, dimension, layout="fixed")
    conn.execute(
        "INSERT INTO public.corpus_version_docs (name, doc_id) VALUES (%s, %s)", (NAME, doc_id)
    )
    for layout, tokenizer in SEED_LAYOUTS:
        conn.execute(
            "INSERT INTO public.corpus_versions (name, layout, tokenizer, fingerprint, avgdl, "
            "frozen_at, snapshot_names, snapshot_paths, snapshot_sha256, snapshot_status) "
            "VALUES (%s, %s, %s, 'fingerprint', 3.0, now(), %s, %s, %s, 'stored')",
            (
                NAME,
                layout,
                tokenizer,
                ["snap"],
                [f"corpus_versions/{NAME}/{layout}__{tokenizer}.snapshot"],
                ["0" * 64],
            ),
        )
    collections = [f"{NAME}__{layout}__{tokenizer}" for layout, tokenizer in SEED_LAYOUTS]

    pairs = cli._read_rows(conn, NAME, collections)

    assert [(pair.layout, pair.tokenizer, pair.collection) for pair in pairs] == [
        (layout, tokenizer, f"{NAME}__{layout}__{tokenizer}") for layout, tokenizer in SEED_LAYOUTS
    ]
    assert pairs[0].paths == (f"corpus_versions/{NAME}/fixed__word.snapshot",)
    assert pairs[0].sha256 == ("0" * 64,)
    assert cli._members(conn, NAME) == {doc_id}
    assert cli._expected_counts(conn, {doc_id}) == {"article_bc": 2, "fixed": 1}
