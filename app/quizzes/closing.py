"""Sessiyani yakunlaş: holat, baholanmaganlar, natijalar xulosasi."""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import utcnow
from app.quizzes.models import (
    Answer,
    Difficulty,
    GradingStatus,
    ParticipantStatus,
    Question,
    QuizSession,
    QuizStatus,
    SessionParticipant,
)
from app.quizzes.schemas import GradingInput
from app.students import Student


@dataclass(frozen=True, slots=True)
class StudentResult:
    """Bitta öquvçining sessiyadagi natijasi."""

    telegram_id: int
    name: str
    status: ParticipantStatus
    answered: int
    graded: int
    score: int
    max_score: int


@dataclass(frozen=True, slots=True)
class QuizSummary:
    """Ustozga yuboriladigan xulosa."""

    topic: str
    difficulty: Difficulty
    audience: str
    results: list[StudentResult]
    ungraded: int

    @property
    def average(self) -> float | None:
        """Baholangan javoblarning örtaça bali (0–10)."""
        graded = sum(r.graded for r in self.results)
        return sum(r.score for r in self.results) / graded if graded else None


async def mark_closed(session: AsyncSession, quiz_id: int) -> bool:
    """Faol sessiyani yopadi. Allaqaçon yopilgan bölsa `False` (ikki marta yopilmaydi)."""
    result = await session.execute(
        update(QuizSession)
        .where(QuizSession.id == quiz_id, QuizSession.status == QuizStatus.ACTIVE)
        .values(status=QuizStatus.CLOSED, closed_at=utcnow())
    )
    await session.commit()
    return bool(getattr(result, "rowcount", 0))


async def failed_answers(session: AsyncSession, quiz_id: int) -> list[tuple[int, GradingInput]]:
    """Baholanmay qolgan (`failed`) javoblar — qayta uriniş uçun."""
    rows = await session.execute(
        select(Answer.id, Answer.text, Question.text, QuizSession.topic, QuizSession.difficulty)
        .join(Question, Question.id == Answer.question_id)
        .join(QuizSession, QuizSession.id == Question.session_id)
        .where(Question.session_id == quiz_id, Answer.grading_status == GradingStatus.FAILED)
    )
    return [
        (row[0], GradingInput(topic=row[3], difficulty=row[4], question=row[2], answer=row[1]))
        for row in rows
    ]


async def build_summary(session: AsyncSession, quiz_id: int) -> QuizSummary:
    """Sessiya natijalari (eng yaxşisi birinçi)."""
    quiz = await session.get(QuizSession, quiz_id)
    if quiz is None:
        raise LookupError(f"quiz {quiz_id} not found")
    stats = (
        select(
            Question.student_id.label("student_id"),
            func.count(Answer.id).label("answered"),
            func.count(Answer.score).label("graded"),
            func.coalesce(func.sum(Answer.score), 0).label("score"),
        )
        .outerjoin(Answer, Answer.question_id == Question.id)
        .where(Question.session_id == quiz_id)
        .group_by(Question.student_id)
        .subquery()
    )
    rows = await session.execute(
        select(Student.telegram_id, Student.full_name, SessionParticipant.status, stats)
        .join(Student, Student.id == SessionParticipant.student_id)
        .join(stats, stats.c.student_id == SessionParticipant.student_id)
        .where(SessionParticipant.session_id == quiz_id)
    )
    max_score = quiz.questions_per_student * 10
    results = [
        StudentResult(
            telegram_id=row.telegram_id,
            name=row.full_name,
            status=row.status,
            answered=row.answered,
            graded=row.graded,
            score=row.score,
            max_score=max_score,
        )
        for row in rows
    ]
    results.sort(key=lambda r: (-r.score, r.name))
    ungraded = sum(r.answered - r.graded for r in results)
    return QuizSummary(quiz.topic, quiz.difficulty, quiz.audience, results, ungraded)


async def expired_quizzes(session: AsyncSession, started_before: datetime) -> list[int]:
    """Vaqti tugagan faol sessiyalar."""
    ids = await session.scalars(
        select(QuizSession.id).where(
            QuizSession.status == QuizStatus.ACTIVE, QuizSession.started_at < started_before
        )
    )
    return list(ids)
