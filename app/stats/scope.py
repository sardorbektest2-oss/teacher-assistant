"""Umumiy filtr: guruh va vaqt oraliği; faqat yuborilgan (active/closed) sessiyalar."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import Select

from app.core.clock import utcnow
from app.quizzes import Question, QuizSession, QuizStatus
from app.students import Student

LISTED_STATUSES = (QuizStatus.ACTIVE, QuizStatus.CLOSED)


@dataclass(frozen=True, slots=True)
class StatsFilter:
    """Dashboard filtri."""

    group_id: int | None = None
    days: int | None = None

    def since(self) -> datetime | None:
        """Oraliq boşi (`None` — hammasi)."""
        return utcnow() - timedelta(days=self.days) if self.days else None


def scoped[*Ts](query: Select[*Ts], stats_filter: StatsFilter) -> Select[*Ts]:
    """`Question` dan boşlangan sörovga sessiya, öquvçi va filtrlarni qöşadi."""
    query = (
        query.join(QuizSession, QuizSession.id == Question.session_id)
        .join(Student, Student.id == Question.student_id)
        .where(QuizSession.status.in_(LISTED_STATUSES))
    )
    if stats_filter.group_id is not None:
        query = query.where(Student.group_id == stats_filter.group_id)
    since = stats_filter.since()
    if since is not None:
        query = query.where(QuizSession.started_at >= since)
    return query


def rounded(value: float | None) -> float | None:
    """Örtaça qiymatni 2 xonagaça yaxlitlaydi."""
    return None if value is None else round(float(value), 2)
