"""Umumiy bölim statistikasi."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.quizzes import DIFFICULTY_LABELS, Answer, Difficulty, Question, QuizSession
from app.stats.schemas import DifficultyStat, Kpis, Overview, TopicStat, TopStudent, TrendPoint
from app.stats.scope import StatsFilter, rounded, scoped
from app.students import Student

TREND_LIMIT = 30
TOPIC_LIMIT = 8
TOP_STUDENTS = 5


async def _kpis(session: AsyncSession, stats_filter: StatsFilter) -> Kpis:
    students_query = select(func.count(Student.id))
    if stats_filter.group_id is not None:
        students_query = students_query.where(Student.group_id == stats_filter.group_id)
    row = (
        await session.execute(
            scoped(
                select(
                    func.count(func.distinct(Question.session_id)),
                    func.count(Question.id),
                    func.count(Answer.id),
                    func.avg(Answer.score),
                )
                .select_from(Question)
                .outerjoin(Answer, Answer.question_id == Question.id),
                stats_filter,
            )
        )
    ).one()
    sessions, questions, answers, average = row
    return Kpis(
        students=int(await session.scalar(students_query) or 0),
        sessions=sessions,
        avg_score=rounded(average),
        answer_rate=rounded(answers / questions) if questions else None,
    )


async def _trend(session: AsyncSession, stats_filter: StatsFilter) -> list[TrendPoint]:
    rows = await session.execute(
        scoped(
            select(
                QuizSession.id, QuizSession.started_at, QuizSession.topic, func.avg(Answer.score)
            )
            .select_from(Question)
            .outerjoin(Answer, Answer.question_id == Question.id),
            stats_filter,
        )
        .group_by(QuizSession.id)
        .order_by(QuizSession.started_at.desc())
        .limit(TREND_LIMIT)
    )
    points = [
        TrendPoint(session_id=r[0], date=r[1], topic=r[2], avg_score=rounded(r[3])) for r in rows
    ]
    return list(reversed(points))


async def _by_topic(session: AsyncSession, stats_filter: StatsFilter) -> list[TopicStat]:
    rows = await session.execute(
        scoped(
            select(QuizSession.topic, func.avg(Answer.score), func.count(Answer.id))
            .select_from(Question)
            .join(Answer, Answer.question_id == Question.id),
            stats_filter,
        )
        .group_by(QuizSession.topic)
        .order_by(func.count(Answer.id).desc())
        .limit(TOPIC_LIMIT)
    )
    return [TopicStat(topic=r[0], avg_score=rounded(r[1]), answers=r[2]) for r in rows]


async def _by_difficulty(session: AsyncSession, stats_filter: StatsFilter) -> list[DifficultyStat]:
    rows = await session.execute(
        scoped(
            select(QuizSession.difficulty, func.count(func.distinct(QuizSession.id))).select_from(
                Question
            ),
            stats_filter,
        ).group_by(QuizSession.difficulty)
    )
    counts = {Difficulty(r[0]): r[1] for r in rows}
    return [
        DifficultyStat(
            difficulty=level.value, label=DIFFICULTY_LABELS[level], sessions=counts[level]
        )
        for level in Difficulty
        if counts.get(level)
    ]


async def _top_students(session: AsyncSession, stats_filter: StatsFilter) -> list[TopStudent]:
    average = func.avg(Answer.score)
    rows = await session.execute(
        scoped(
            select(Student.id, Student.full_name, average, func.count(Answer.score))
            .select_from(Question)
            .join(Answer, Answer.question_id == Question.id),
            stats_filter,
        )
        .where(Answer.score.is_not(None))
        .group_by(Student.id)
        .order_by(average.desc(), Student.full_name)
        .limit(TOP_STUDENTS)
    )
    return [
        TopStudent(id=r[0], name=r[1], avg_score=rounded(r[2]) or 0.0, answers=r[3]) for r in rows
    ]


async def build_overview(session: AsyncSession, stats_filter: StatsFilter) -> Overview:
    """Umumiy bölim uçun barça ma'lumot.

    Args:
        session: DB session.
        stats_filter: Guruh va vaqt oraliği.

    Returns:
        KPI, trend, mavzular, darajalar va eng yaxşi öquvçilar.
    """
    return Overview(
        kpis=await _kpis(session, stats_filter),
        trend=await _trend(session, stats_filter),
        by_topic=await _by_topic(session, stats_filter),
        by_difficulty=await _by_difficulty(session, stats_filter),
        top_students=await _top_students(session, stats_filter),
    )
