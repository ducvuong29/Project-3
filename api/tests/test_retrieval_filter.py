"""Date windows are applied by real Qdrant local filtering, before top-k."""
import json
from datetime import date
from pathlib import Path
from uuid import uuid4

import pytest

from adapters.search_index.fake import FakeSearchIndex
from adapters.search_index.qdrant import build_filter as adapter_filter
from rag.config import load_rungs
from rag.effective import EffectiveStatus, effective_status_at
from rag.ports import CollectionSpec, IndexPoint, PointPayload, SearchQuery
from rag.retrieval_filter import build_filter

FIXTURES = Path(__file__).parent / 'fixtures'
REGISTRY = load_rungs()
ROWS = json.loads((FIXTURES / 'date-window-boundary.json').read_text(encoding='utf-8'))


@pytest.mark.parametrize('row', ROWS, ids=lambda row: row['document'] + '-' + row['question_date'])
def test_date_window_agrees_with_effective_status_at(row):
    effective = date.fromisoformat(row['effective_date'])
    expiry = date.fromisoformat(row['expiry_date']) if row['expiry_date'] else None
    day = date.fromisoformat(row['question_date'])
    index = FakeSearchIndex()
    try:
        index.ensure_collection(CollectionSpec('live__article_bc__word', 2))
        point = IndexPoint(uuid4(), (1.0, 0.0), None, PointPayload(
            uuid4(), row['document'], ('1',), 'dan_su', 'ready', effective, expiry))
        index.upsert('live__article_bc__word', [point])
        hits = index.search(SearchQuery('live__article_bc__word', dense_vec=[1.0, 0.0],
            filter=build_filter(REGISTRY['V3'], day, None)))
        assert bool(hits) == row['in_force']
        assert (effective_status_at(effective, expiry, day) is EffectiveStatus.in_force) == row['in_force']
    finally:
        index._client.close()


def test_serialized_window_filter_matches_fixture():
    actual = adapter_filter(build_filter(REGISTRY['V3'], date(2025, 6, 1), None))
    assert actual.model_dump(mode='json') == json.loads(
        (FIXTURES / 'date-window-filter.json').read_text(encoding='utf-8'))


def test_v0_has_no_window_and_domain_is_optional():
    for domain in (None, 'dan_su'):
        flt = build_filter(REGISTRY['V0'], date(2025, 6, 1), domain)
        serialized = adapter_filter(flt).model_dump_json()
        assert 'effective_date' not in serialized and 'expiry_date' not in serialized
        assert flt.domain == domain
        assert 'ready' in serialized
