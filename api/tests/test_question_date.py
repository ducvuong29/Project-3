"""Shared question-date resolution and the ICT calendar boundary."""
from datetime import date, datetime, timezone

import pytest

from rag.contracts import QuestionDateSource
from rag.question_date import resolve_question_date


@pytest.mark.parametrize('privileged,requested,expected,source', [
    (True, date(2024, 3, 15), date(2024, 3, 15), QuestionDateSource.request),
    (False, date(2024, 3, 15), date(2025, 6, 1), QuestionDateSource.today),
    (True, None, date(2025, 6, 1), QuestionDateSource.today),
    (False, None, date(2025, 6, 1), QuestionDateSource.today),
])
def test_resolver_privilege_matrix(privileged, requested, expected, source):
    result = resolve_question_date(requested, privileged=privileged,
                                   now=datetime(2025, 6, 1, tzinfo=timezone.utc))
    assert result.date == expected
    assert result.date.isoformat() == expected.isoformat()
    assert result.source is source


@pytest.mark.parametrize('now,expected', [
    (datetime(2025, 6, 1, 16, 59, 59, tzinfo=timezone.utc), date(2025, 6, 1)),
    (datetime(2025, 6, 1, 17, 0, 0, tzinfo=timezone.utc), date(2025, 6, 2)),
])
def test_resolver_uses_ict_date(now, expected):
    assert resolve_question_date(None, privileged=True, now=now).date == expected


def test_resolver_rejects_naive_clock():
    with pytest.raises(ValueError, match='timezone-aware'):
        resolve_question_date(None, privileged=False, now=datetime(2025, 6, 1))
