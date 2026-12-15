"""Öquvçilar jadvali va öquvçi tafsiloti."""

from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.uzbek import normalize_uz
from app.quizzes import Answer, Question, QuizSession
from app.stats.schemas import SortField, SortOrder, StudentAnswer, StudentPage, StudentRow
from app.stats.scope import LISTED_STATUSES, rounded
from app.students import Group, Student

ANSWER_LIMIT = 200


def _rows_query() -> Select[Any]:
    agg = (
        select(
            Question.student_id.label("student_id"),
            func.count(Answer.id).label("answers"),
            func.avg(Answer.score).label("avg_score"),
            func.max(Answer.answered_at).label("last_activity"),
        )
        .join(Answer, Answer.question_id == Question.id)
        .join(QuizSession, QuizSession.id == Question.session_id)
        .where(QuizSession.status.in_(LISTED_STATUSES))
        .group_by(Question.student_id)
        .subquery()
    )
    return (
        select(
            Student,
            Group.name,
            func.coalesce(agg.c.answers, 0).label("answers"),
            agg.c.avg_score,
            agg.c.last_activity,
        )
        .join(Group, Group.id == Student.group_id)
        .outerjoin(agg, agg.c.student_id == Student.id)
    )


def _to_row(row: Any) -> StudentRow:
    student: Student = row[0]
    return StudentRow(
        id=student.id,
        full_name=student.full_name,
        group_id=student.group_id,
        group_name=row[1],
        answers=row[2],
        avg_score=rounded(row[3]),
        last_activity=row[4],
        joined_at=student.joined_at,
    )


def _order(query: Select[Any], sort: SortField, order: SortOrder) -> Select[Any]:
    columns = {
        "name": Student.name_search,
        "avg_score": query.selected_columns.avg_score,
        "answers": query.selected_columns.answers,
        "last_activity": query.selected_columns.last_activity,
    }
    column = columns[sort]
    ordered = column.desc().nulls_last() if order == "desc" else column.asc().nulls_last()
    return query.order_by(ordered, Student.id)


async def student_page(
    session: AsyncSession,
    filters: tuple[int | None, str | None],
    sorting: tuple[SortField, SortOrder],
    page: tuple[int, int],
) -> StudentPage:
    """Öquvçilar jadvali sahifasi.

    Args:
        session: DB session.
        filters: `(group_id, qidiruv)`.
        sorting: `(maydon, tartib)`.
        page: `(sahifa, hajm)`, sahifa 1 dan.
    """
    group_id, search = filters
    query = _rows_query()
    if group_id is not None:
        query = query.where(Student.group_id == group_id)
    if search and search.strip():
        query = query.where(Student.name_search.contains(normalize_uz(search), autoescape=True))
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    number, size = page
    rows = await session.execute(_order(query, *sorting).offset((number - 1) * size).limit(size))
    return StudentPage(
        items=[_to_row(r) for r in rows], total=int(total or 0), page=number, size=size
    )


async def student_detail(
    session: AsyncSession, student_id: int
) -> tuple[StudentRow, list[StudentAnswer]] | None:
    """Öquvçi va uning oxirgi javoblari (`None` — topilmadi)."""
    row = (await session.execute(_rows_query().where(Student.id == student_id))).first()
    if row is None:
        return None
    answers = await session.execute(
        select(QuizSession, Question.text, Answer)
        .join(Question, Question.session_id == QuizSession.id)
        .join(Answer, Answer.question_id == Question.id)
        .where(Question.student_id == student_id, QuizSession.status.in_(LISTED_STATUSES))
        .order_by(Answer.answered_at.desc())
        .limit(ANSWER_LIMIT)
    )
    return _to_row(row), [
        StudentAnswer(
            session_id=quiz.id,
            topic=quiz.topic,
            difficulty=quiz.difficulty.value,
            question=question,
            answer=answer.text,
            score=answer.score,
            feedback=answer.feedback,
            grading_status=answer.grading_status.value,
            answered_at=answer.answered_at,
        )
        for quiz, question, answer in answers
    ]
