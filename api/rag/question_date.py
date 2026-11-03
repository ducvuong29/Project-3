"""Shared, pure resolution of the privileged question-date override."""
from dataclasses import dataclass
from datetime import date, datetime

from rag.contracts import QuestionDateSource
from rag.effective import today_ict


@dataclass(frozen=True)
class ResolvedQuestionDate:
    date: date
    source: QuestionDateSource


def resolve_question_date(
    requested: date | None, *, privileged: bool, now: datetime | None = None
) -> ResolvedQuestionDate:
    if privileged and requested is not None:
        return ResolvedQuestionDate(requested, QuestionDateSource.request)
    return ResolvedQuestionDate(today_ict(now), QuestionDateSource.today)
