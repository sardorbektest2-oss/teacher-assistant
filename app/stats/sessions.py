"""Sessiyalar jadvali va sessiya tafsiloti."""

from typing import Any

from sqlalchemy import Select, case, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.quizzes import Answer, ParticipantStatus, Question, QuizSession, SessionParticipant
from app.stats.schemas import (
    ParticipantResult,
    QuestionResult,
    SessionDetail,
    SessionPage,
    SessionRow,
)
from app.stats.scope import LISTED_STATUSES, rounded
from app.students import Student


def _rows_query() -> Select[Any]:
    answers = (
        select(
            Question.session_id.label("session_id"),
            func.count(Answer.id).label("answers"),
            func.avg(Answer.score).label("avg_score"),
        )
        .outerjoin(Answer, Answer.question_id == Question.id)
        .group_by(Question.session_id)
        .subquery()
    )
    done = case((SessionParticipant.status == ParticipantStatus.DONE, 1), else_=0)
    people = (
        select(
            SessionParticipant.session_id.label("session_id"),
            func.count(SessionParticipant.id).label("participants"),
            func.sum(done).label("finished"),
        )
        .group_by(SessionParticipant.session_id)
        .subquery()
    )
    return (
        select(
            QuizSession,
            people.c.participants,
            people.c.finished,
            answers.c.answers,
            answers.c.avg_score,
        )
        .outerjoin(people, people.c.session_id == QuizSession.id)
        .outerjoin(answers, answers.c.session_id == QuizSession.id)
        .where(QuizSession.status.in_(LISTED_STATUSES))
    )


def _to_row(row: Any) -> SessionRow:
    quiz: QuizSession = row[0]
    return SessionRow(
        id=quiz.id,
        topic=quiz.topic,
        difficulty=quiz.difficulty.value,
        audience=quiz.audience,
        status=quiz.status.value,
        started_at=quiz.started_at,
        participants=int(row[1] or 0),
        finished=int(row[2] or 0),
        answers=int(row[3] or 0),
        avg_score=rounded(row[4]),
    )


async def session_page(
    session: AsyncSession, group_id: int | None, page: tuple[int, int]
) -> SessionPage:
    """Yuborilgan sessiyalar, yangisi birinçi.

    Args:
        session: DB session.
        group_id: Şu guruh öquvçilari qatnaşgan sessiyalar.
        page: `(sahifa, hajm)`, sahifa 1 dan.
    """
    query = _rows_query()
    if group_id is not None:
        query = query.where(
            exists(
                select(SessionParticipant.id)
                .join(Student, Student.id == SessionParticipant.student_id)
                .where(
                    SessionParticipant.session_id == QuizSession.id,
                    Student.group_id == group_id,
                )
            )
        )
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    number, size = page
    rows = await session.execute(
        query.order_by(QuizSession.started_at.desc(), QuizSession.id.desc())
        .offset((number - 1) * size)
        .limit(size)
    )
    return SessionPage(
        items=[_to_row(r) for r in rows], total=int(total or 0), page=number, size=size
    )


async def session_detail(session: AsyncSession, quiz_id: int) -> SessionDetail | None:
    """Sessiya, har öquvçining savollari va javoblari (`None` — topilmadi)."""
    row = (await session.execute(_rows_query().where(QuizSession.id == quiz_id))).first()
    if row is None:
        return None
    quiz: QuizSession = row[0]
    people = await session.execute(
        select(SessionParticipant.student_id, Student.full_name, SessionParticipant.status)
        .join(Student, Student.id == SessionParticipant.student_id)
        .where(SessionParticipant.session_id == quiz_id)
        .order_by(Student.full_name)
    )
    items = await session.execute(
        select(Question, Answer)
        .outerjoin(Answer, Answer.question_id == Question.id)
        .where(Question.session_id == quiz_id)
        .order_by(Question.student_id, Question.position)
    )
    by_student: dict[int, list[QuestionResult]] = {}
    for question, answer in items:
        by_student.setdefault(question.student_id, []).append(
            QuestionResult(
                position=question.position,
                subtopic=question.subtopic,
                text=question.text,
                answer=answer.text if answer else None,
                score=answer.score if answer else None,
                feedback=answer.feedback if answer else None,
                grading_status=answer.grading_status.value if answer else None,
            )
        )
    participants = [
        ParticipantResult(
            student_id=student_id,
            name=name,
            status=status.value,
            score=sum(q.score or 0 for q in by_student.get(student_id, [])),
            max_score=quiz.questions_per_student * 10,
            questions=by_student.get(student_id, []),
        )
        for student_id, name, status in people
    ]
    participants.sort(key=lambda p: (-p.score, p.name))
    return SessionDetail(
        session=_to_row(row), command=quiz.teacher_command, participants=participants
    )
