"""Sessiya yaratiş va yuboriş: draft → active (DB orqali)."""

from dataclasses import dataclass

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import utcnow
from app.quizzes.models import (
    Difficulty,
    ParticipantStatus,
    Question,
    QuizSession,
    QuizStatus,
    SessionParticipant,
)
from app.quizzes.schemas import GeneratedQuestion
from app.students import Student

SAMPLE_COUNT = 3


class QuizStateError(Exception):
    """Sessiya kutilgan holatda emas (xabar özbekça)."""


class AnotherQuizActiveError(QuizStateError):
    """Boşqa sessiya hali oçiq."""

    def __init__(self, active_id: int) -> None:
        super().__init__("Avval joriy sessiyani yakunlang.")
        self.active_id = active_id


@dataclass(frozen=True, slots=True)
class DraftInput:
    """Yangi draft uçun ma'lumot."""

    teacher_chat_id: int
    command: str
    topic: str
    difficulty: Difficulty
    per_student: int
    model: str


@dataclass(frozen=True, slots=True)
class PreviewInfo:
    """Preview xabari uçun."""

    students: int
    questions: int
    samples: list[str]


@dataclass(frozen=True, slots=True)
class QuestionToSend:
    """Öquvçiga yuboriladigan savol."""

    telegram_id: int
    student_id: int
    position: int
    total: int
    text: str


async def create_draft(session: AsyncSession, data: DraftInput) -> QuizSession:
    """Draft sessiya yaratadi."""
    quiz = QuizSession(
        teacher_chat_id=data.teacher_chat_id,
        teacher_command=data.command,
        topic=data.topic,
        difficulty=data.difficulty,
        questions_per_student=data.per_student,
        model=data.model,
    )
    session.add(quiz)
    await session.commit()
    return quiz


async def get_quiz(session: AsyncSession, quiz_id: int) -> QuizSession | None:
    """Sessiyani id böyiça qaytaradi."""
    return await session.get(QuizSession, quiz_id)


async def set_audience(
    session: AsyncSession, quiz_id: int, group_id: int | None, audience: str
) -> None:
    """Kimga yuborilişini belgilaydi (`group_id=None` — hammaga)."""
    await session.execute(
        update(QuizSession)
        .where(QuizSession.id == quiz_id)
        .values(group_id=group_id, audience=audience)
    )
    await session.commit()


async def replace_questions(
    session: AsyncSession, quiz_id: int, questions: dict[int, list[GeneratedQuestion]]
) -> None:
    """Draft savollarini yangilaydi (qayta yaratişda eski savollar öçadi)."""
    await session.execute(delete(Question).where(Question.session_id == quiz_id))
    session.add_all(
        Question(
            session_id=quiz_id,
            student_id=student_id,
            position=position,
            subtopic=item.subtopic,
            text=item.text,
        )
        for student_id, items in questions.items()
        for position, item in enumerate(items, start=1)
    )
    await session.commit()


async def preview_info(session: AsyncSession, quiz_id: int) -> PreviewInfo:
    """Neçta öquvçi, neçta savol va bir neçta namuna."""
    row = (
        await session.execute(
            select(func.count(func.distinct(Question.student_id)), func.count(Question.id)).where(
                Question.session_id == quiz_id
            )
        )
    ).one()
    samples = await session.scalars(
        select(Question.text)
        .where(Question.session_id == quiz_id, Question.position == 1)
        .order_by(Question.id)
        .limit(SAMPLE_COUNT)
    )
    return PreviewInfo(students=row[0], questions=row[1], samples=list(samples))


async def cancel_draft(session: AsyncSession, quiz_id: int) -> bool:
    """Draft'ni bekor qiladi. Draft bölmasa `False`."""
    result = await session.execute(
        update(QuizSession)
        .where(QuizSession.id == quiz_id, QuizSession.status == QuizStatus.DRAFT)
        .values(status=QuizStatus.CANCELLED, closed_at=utcnow())
    )
    await session.commit()
    return bool(getattr(result, "rowcount", 0))


async def get_active_quiz(session: AsyncSession) -> QuizSession | None:
    """Hozir oçiq sessiya (bir vaqtda bittadan oşmaydi)."""
    return await session.scalar(
        select(QuizSession).where(QuizSession.status == QuizStatus.ACTIVE).limit(1)
    )


async def activate(session: AsyncSession, quiz_id: int) -> list[QuestionToSend]:
    """Sessiyani boşlaydi va har öquvçining 1-savolini qaytaradi.

    Raises:
        AnotherQuizActiveError: Boşqa sessiya oçiq bölsa.
        QuizStateError: Sessiya draft bölmasa yoki savolsiz bölsa.
    """
    quiz = await session.get(QuizSession, quiz_id)
    if quiz is None or quiz.status != QuizStatus.DRAFT:
        raise QuizStateError("Bu sessiya allaqaçon yuborilgan yoki bekor qilingan.")
    active = await get_active_quiz(session)
    if active is not None:
        raise AnotherQuizActiveError(active.id)
    rows = (
        await session.execute(
            select(Question, Student.telegram_id)
            .join(Student, Student.id == Question.student_id)
            .where(Question.session_id == quiz_id, Question.position == 1)
        )
    ).all()
    if not rows:
        raise QuizStateError("Savollar hali tayyor emas.")
    now = utcnow()
    quiz.status, quiz.started_at = QuizStatus.ACTIVE, now
    result: list[QuestionToSend] = []
    for question, telegram_id in rows:
        question.sent_at = now
        session.add(SessionParticipant(session_id=quiz_id, student_id=question.student_id))
        result.append(
            QuestionToSend(
                telegram_id=telegram_id,
                student_id=question.student_id,
                position=1,
                total=quiz.questions_per_student,
                text=question.text,
            )
        )
    await session.commit()
    return result


async def mark_unreachable(session: AsyncSession, quiz_id: int, student_id: int) -> None:
    """Xabar yetkazib bölmagan öquvçini belgilaydi (botni bloklagan va h.k.)."""
    await session.execute(
        update(SessionParticipant)
        .where(
            SessionParticipant.session_id == quiz_id, SessionParticipant.student_id == student_id
        )
        .values(status=ParticipantStatus.UNREACHABLE, finished_at=utcnow())
    )
    await session.commit()


async def set_progress_message(session: AsyncSession, quiz_id: int, message_id: int) -> None:
    """Ustozdagi jonli holat xabarining id'si."""
    await session.execute(
        update(QuizSession).where(QuizSession.id == quiz_id).values(progress_message_id=message_id)
    )
    await session.commit()
