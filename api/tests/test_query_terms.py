"""Query terms reuse ingest tokenization/ids without vocabulary writes."""
import math
from unittest.mock import Mock

import pytest

from rag.ingest.vocab import _SELECT
from rag.ports import SparseVector
from rag.query_terms import InMemoryTermLookup, PostgresTermLookup, TermStats, sparse_query

COLL = "live__article_bc__syllable"


def idf(n, df):
    return math.log(1 + (n - df + 0.5) / (df + 0.5))


def test_unique_sorted_weighted_ids_partial_and_all_oov_use_one_lookup_and_one_stats_call():
    lookup = Mock(wraps=InMemoryTermLookup({"syllable": {"a": 7, "b": 3}}, {COLL: TermStats(20, {7: 4, 3: 1})}))
    a, b = idf(20, 4), idf(20, 1)
    assert sparse_query(["a b a unknown", "unknown", "b"], "syllable", lookup, COLL) == [
        SparseVector((3, 7), (pytest.approx(b), pytest.approx(a))), None, SparseVector((3,), (pytest.approx(b),))]
    lookup.lookup.assert_called_once_with("syllable", {"a", "b", "unknown"})
    assert lookup.stats.call_count == 1 and lookup.stats.call_args.args[0] == COLL


def test_term_in_every_chunk_still_has_a_positive_weight():
    lookup = InMemoryTermLookup({"syllable": {"a": 7}}, {COLL: TermStats(5, {7: 5})})
    (vector,) = sparse_query(["a"], "syllable", lookup, COLL)
    assert vector.values == (pytest.approx(math.log(1 + 0.5 / 5.5)),) and vector.values[0] > 0


def test_all_oov_makes_no_statistics_call():
    lookup = Mock(wraps=InMemoryTermLookup())
    assert sparse_query(["x y"], "syllable", lookup, COLL) == [None]
    lookup.stats.assert_not_called()


def test_statistics_exception_is_not_swallowed():
    lookup = Mock(wraps=InMemoryTermLookup({"syllable": {"a": 7}}))
    lookup.stats.side_effect = RuntimeError("offline")
    with pytest.raises(RuntimeError, match="offline"):
        sparse_query(["a"], "syllable", lookup, COLL)


def test_postgres_stats_is_one_select_over_ready_undeleted_chunks_of_the_collection():
    conn = Mock()
    conn.execute.return_value.fetchall.return_value = [(None, 20), ("7", 4), ("3", 1)]
    stats = PostgresTermLookup(conn).stats(COLL, [7, 3, 7])
    assert stats == TermStats(20, {7: 4, 3: 1})
    (sql, params), = [call.args for call in conn.execute.call_args_list]
    assert sql.startswith("WITH pop AS (SELECT t.counts FROM public.chunks c")
    assert "d.status = 'ready' AND d.deleted_at IS NULL" in sql
    assert "corpus_version_docs" not in sql  # live: no membership restriction
    assert params == ("syllable", "article_bc", ["3", "7"])


def test_postgres_stats_of_a_frozen_version_counts_all_its_members_without_status_filter():
    conn = Mock()
    conn.execute.return_value.fetchall.return_value = []
    assert PostgresTermLookup(conn).stats("v1.0__fixed__word", [1]) == TermStats(0, {})
    sql, params = conn.execute.call_args.args
    assert "m.name = %s AND m.doc_id = c.doc_id" in sql
    assert "status" not in sql and "deleted_at" not in sql
    assert params == ("word", "fixed", "v1.0", ["1"])


def test_postgres_uses_only_shared_select_with_unique_terms():
    conn = Mock()
    conn.execute.return_value.fetchall.return_value = [("a", 7)]
    lookup = PostgresTermLookup(conn)
    assert lookup.lookup("word", ["a", "a", "absent"]) == {"a": 7}
    conn.execute.assert_called_once_with(_SELECT, ("word", ["a", "absent"]))
    assert lookup.lookup("word", []) == {}
    assert conn.execute.call_count == 1


def test_canonical_nfc_tokenizer_is_used():
    lookup = InMemoryTermLookup({"syllable": {"điều": 12}})
    (vector,) = sparse_query(["Điều ĐIỀU"], "syllable", lookup, COLL)
    assert vector.indices == (12,)


def test_lookup_exception_is_not_swallowed():
    lookup = Mock()
    lookup.lookup.side_effect = RuntimeError("offline")
    with pytest.raises(RuntimeError, match="offline"):
        sparse_query(["a"], "syllable", lookup, COLL)
