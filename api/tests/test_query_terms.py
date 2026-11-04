"""Query terms reuse ingest tokenization/ids without vocabulary writes."""
from unittest.mock import Mock

import pytest

from rag.ingest.vocab import _SELECT
from rag.ports import SparseVector
from rag.query_terms import InMemoryTermLookup, PostgresTermLookup, sparse_query


def test_unique_sorted_ids_partial_and_all_oov_use_one_lookup():
    lookup = Mock(wraps=InMemoryTermLookup({"syllable": {"a": 7, "b": 3}}))
    assert sparse_query(["a b a unknown", "unknown", "b"], "syllable", lookup) == [
        SparseVector((3, 7), (1.0, 1.0)), None, SparseVector((3,), (1.0,))]
    lookup.lookup.assert_called_once_with("syllable", {"a", "b", "unknown"})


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
    assert sparse_query(["Điều ĐIỀU"], "syllable", lookup) == [SparseVector((12,), (1.0,))]


def test_lookup_exception_is_not_swallowed():
    lookup = Mock()
    lookup.lookup.side_effect = RuntimeError("offline")
    with pytest.raises(RuntimeError, match="offline"):
        sparse_query(["a"], "syllable", lookup)
