"""AD-8 BM25 weights: golden values, edge cases and rejected input."""

from __future__ import annotations

import math

import pytest

from rag.ingest.sparse import Bm25Params, bm25_weight, document_vector, query_vector

PARAMS = Bm25Params(k1=1.2, b=0.75, avgdl=8)
# dl/avgdl = 10/8 -> length norm 1 - 0.75 + 0.75 * 1.25 = 1.1875
W_T1 = 2 * 2.2 / (2 + 1.2 * 1.1875)   # tf = 2
W_T2 = 1 * 2.2 / (1 + 1.2 * 1.1875)   # tf = 1


def test_golden_document_vector() -> None:
    vector = document_vector({1: 2, 2: 1}, 10, PARAMS)
    assert vector == pytest.approx({1: W_T1, 2: W_T2})
    assert W_T1 == pytest.approx(1.2846715, rel=1e-6)
    assert W_T2 == pytest.approx(0.9072165, rel=1e-6)


def test_average_length_document_reduces_to_the_textbook_form() -> None:
    assert bm25_weight(3, 8, PARAMS) == pytest.approx(3 * 2.2 / (3 + 1.2))


def test_query_vector_is_unique_term_ids_weighted_by_lucene_idf() -> None:
    df = {3: 4, 7: 1}
    assert query_vector([7, 3, 7], 20, df) == {
        3: pytest.approx(math.log(1 + 16.5 / 4.5)), 7: pytest.approx(math.log(1 + 19.5 / 1.5))}
    assert list(query_vector([7, 3, 7], 20, df)) == [3, 7]
    assert query_vector([], 20, df) == {}


def test_idf_edges() -> None:
    assert query_vector([1], 10, {1: 10})[1] == pytest.approx(math.log(1 + 0.5 / 10.5))
    assert query_vector([1], 10, {1: 10})[1] > 0
    assert query_vector([1], 10, {})[1] == pytest.approx(math.log(1 + 10.5 / 0.5))  # df 0
    with pytest.raises(ValueError, match="df"):
        query_vector([1], 3, {1: 4})


def test_avgdl_zero_gives_zero_weights_and_empty_document_vector() -> None:
    empty = Bm25Params(k1=1.2, b=0.75, avgdl=0)
    assert bm25_weight(2, 10, empty) == 0.0
    assert document_vector({1: 2}, 10, empty) == {}


def test_zero_tf_is_zero_and_omitted() -> None:
    assert bm25_weight(0, 10, PARAMS) == 0.0
    assert document_vector({1: 0, 2: 1}, 10, PARAMS) == pytest.approx({2: W_T2})


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf, -1.0])
def test_bad_params_are_rejected(bad: float) -> None:
    for field in ("k1", "b", "avgdl"):
        kwargs = {"k1": 1.2, "b": 0.75, "avgdl": 8, field: bad}
        with pytest.raises(ValueError, match=field):
            Bm25Params(**kwargs)


@pytest.mark.parametrize("bad", [math.nan, math.inf, -1])
def test_bad_tf_or_dl_is_rejected_before_any_result(bad: float) -> None:
    with pytest.raises(ValueError, match="tf"):
        bm25_weight(bad, 10, PARAMS)
    with pytest.raises(ValueError, match="dl"):
        bm25_weight(1, bad, PARAMS)
    # One bad entry rejects the whole vector (nothing partial to write).
    with pytest.raises(ValueError, match="tf"):
        document_vector({1: 1, 2: bad}, 10, PARAMS)
    with pytest.raises(ValueError, match="dl"):
        document_vector({1: 1}, bad, PARAMS)


def test_non_numbers_are_rejected() -> None:
    with pytest.raises(ValueError):
        bm25_weight(True, 10, PARAMS)
    with pytest.raises(ValueError):
        bm25_weight("2", 10, PARAMS)  # type: ignore[arg-type]


def test_b_above_one_is_rejected() -> None:
    with pytest.raises(ValueError, match="b"):
        Bm25Params(k1=1.2, b=1.5, avgdl=8)
    Bm25Params(k1=1.2, b=1.0, avgdl=8)


@pytest.mark.parametrize("bad", ["1", -1, True, 2**32, 1.0])
def test_bad_term_ids_are_rejected(bad: object) -> None:
    with pytest.raises(ValueError, match="term id"):
        document_vector({bad: 1}, 10, PARAMS)  # type: ignore[dict-item]
    with pytest.raises(ValueError, match="term id"):
        query_vector([1, bad], 5, {})  # type: ignore[list-item]


def test_term_id_bounds_are_accepted() -> None:
    assert set(query_vector([0, 2**32 - 1], 5, {})) == {0, 2**32 - 1}
