"""Story 3.2a: ``drop_retired_layouts``'s SQL helpers against the real Postgres schema.

The stub-based matrix in ``test_drop_retired_layouts.py`` matches query substrings, so a
renamed column or a wrong cascade would pass it. This module runs ``_db_plan`` and
``_delete_rows`` on migrated tables, inside the per-test rollback (``conn``), and checks the
kept ``fixed/word`` + ``article_bc/word`` rows survive.
"""

from __future__ import annotations

import uuid

# Reused fixtures: DATABASE_URL guard, Supabase stub roles, throwaway schema, migrated DB.
from test_corpus_schema import _chunk, _doc, conn, dimension, migrated  # noqa: F401
from test_migrations import _require_database, _supabase_stub, schema  # noqa: F401
from test_drop_retired_layouts import cli  # noqa: F401


def test_the_plan_matches_the_cascade_and_only_retired_rows_are_deleted(conn, dimension, cli):  # noqa: F811
    prefix = f"drop{uuid.uuid4().hex[:10]}"
    names = (prefix, f"old{prefix[4:]}")
    # The baseline uses the plan's own predicates, so rows other tests left behind do
    # not skew the delta; only this test's inserts (and the kept rows) matter.
    baseline = {
        "chunk_terms": conn.execute(
            "SELECT count(*) FROM public.chunk_terms t WHERE t.tokenizer = 'syllable' OR t.chunk_id IN "
            "(SELECT c.chunk_id FROM public.chunks c WHERE c.layout = 'article')"
        ).fetchone()[0],
        "vocab": conn.execute(
            "SELECT count(*) FROM public.vocab WHERE tokenizer = 'syllable'"
        ).fetchone()[0],
        "chunks": conn.execute(
            "SELECT count(*) FROM public.chunks WHERE layout = 'article'"
        ).fetchone()[0],
        "corpus_versions": conn.execute(
            "SELECT count(*) FROM public.corpus_versions WHERE "
            "(layout = 'article' AND tokenizer = 'word') OR "
            "(layout = 'article_bc' AND tokenizer = 'syllable')"
        ).fetchone()[0],
    }

    doc = _doc(conn)
    chunks = {
        "fixed": _chunk(conn, doc, dimension, layout="fixed"),
        "article_bc": _chunk(conn, doc, dimension, layout="article_bc"),
        "article": _chunk(conn, doc, dimension, layout="article"),
    }
    terms = (
        ("fixed", "word"),
        ("article_bc", "word"),
        ("article_bc", "syllable"),
        ("article", "word"),
        ("article", "syllable"),
    )
    for layout, tokenizer in terms:
        conn.execute(
            "INSERT INTO public.chunk_terms (chunk_id, tokenizer, dl, counts) VALUES (%s, %s, 3, '{\"1\": 1}')",
            (chunks[layout], tokenizer),
        )
    conn.execute(
        "INSERT INTO public.vocab (tokenizer, term) VALUES ('word', %s), ('syllable', %s)",
        (f"{prefix}w", f"{prefix}s"),
    )
    for name in names:
        for layout, tokenizer in cli.SEED_LAYOUTS:
            conn.execute(
                "INSERT INTO public.corpus_versions (name, layout, tokenizer) VALUES (%s, %s, %s)",
                (name, layout, tokenizer),
            )
        for layout, tokenizer in cli.RETIRED_LAYOUTS:
            conn.execute(
                "INSERT INTO public.corpus_versions (name, layout, tokenizer, snapshot_paths) "
                "VALUES (%s, %s, %s, %s)",
                (name, layout, tokenizer, [f"corpus_versions/{name}/{layout}__{tokenizer}.snapshot"]),
            )

    plan = cli._db_plan(conn)

    # The chunk_terms delta is 3, not 2: the chunks DELETE cascades the article/word term row.
    assert plan.counts == {
        "chunk_terms": baseline["chunk_terms"] + 3,
        "vocab": baseline["vocab"] + 1,
        "chunks": baseline["chunks"] + 1,
        "corpus_versions": baseline["corpus_versions"] + 4,
    }
    assert set(names) <= set(plan.names)
    expected_paths = {
        f"corpus_versions/{name}/{layout}__{tokenizer}.snapshot"
        for name in names
        for layout, tokenizer in cli.RETIRED_LAYOUTS
    }
    assert expected_paths <= set(plan.snapshot_paths)

    assert cli._delete_rows(conn, plan.counts) == plan.counts

    # Retired rows are gone; the kept pairs and the document itself survive.
    assert conn.execute(
        "SELECT count(*) FROM public.chunks WHERE chunk_id = %s", (chunks["article"],)
    ).fetchone() == (0,)
    assert conn.execute(
        "SELECT count(*) FROM public.chunks WHERE chunk_id = ANY(%s)", (list(chunks.values()),)
    ).fetchone() == (2,)
    assert set(
        conn.execute(
            "SELECT chunk_id, tokenizer FROM public.chunk_terms WHERE chunk_id = ANY(%s)",
            (list(chunks.values()),),
        ).fetchall()
    ) == {(chunks["fixed"], "word"), (chunks["article_bc"], "word")}
    assert conn.execute(
        "SELECT tokenizer FROM public.vocab WHERE term = ANY(%s) ORDER BY tokenizer",
        (list((f"{prefix}w", f"{prefix}s")),),
    ).fetchall() == [("word",)]
    assert conn.execute(
        "SELECT name, layout, tokenizer FROM public.corpus_versions WHERE name = ANY(%s) "
        "ORDER BY name, layout, tokenizer",
        (list(names),),
    ).fetchall() == sorted(
        (name, layout, tokenizer)
        for name in names
        for layout, tokenizer in cli.SEED_LAYOUTS
    )
    assert conn.execute(
        "SELECT count(*) FROM public.documents WHERE doc_id = %s", (doc,)
    ).fetchone() == (1,)
