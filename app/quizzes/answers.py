"""Öquvçi javobini qabul qiliş, bahoni saqlaş va keyingi savolga ötiş."""

from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import utcnow
from app.quizzes.models import (
    Answer,
    GradingStatus,
    ParticipantStatus,
    Question,
    QuizSession,
    QuizStatus,
    SessionParticipant,
)
from app.quizzes.schemas import Grade, GradingInput
from app.quizzes.service import QuestionToSend, get_active_quiz
from app.students import get_student_by_telegram_id

MAX_ANSWER_LENGTH = 4000


class Rejection(StrEnum):
    """Javob nega qabul qilinmadi."""

    NOT_REGISTERED = "not_registered"
    NO_ACTIVE_QUIZ = "no_active_quiz"
    NOT_PARTICIPANT = "not_participant"
    FINISHED = "finished"
    WAIT = "wait"


@dataclass(frozen=True, slots=True)
class AcceptedAnswer:
    """Saqlangan javob — baholaşga tayyor."""

    answer_id: int
    quiz_id: int
    participant_id: int
    question: QuestionToSend
    grading: GradingInput


@dataclass(frozen=True, slots=True)
class NextStep:
    """Bahodan keyin nima qilinadi."""

    next_question: QuestionToSend | None
    finished: bool
    score: int
    max_score: int


@dataclass(frozen=True, slots=True)
class Progress:
    """Sessiyaning jonli holati."""

    participants: int
    finished: int
    unreachable: int
    answered: int
    total_questions: int

    @property
    def everyone_done(self) -> bool:
        """Hamma tugatdi yoki yetib bölmadi."""
        return self.participants > 0 and self.finished + self.unreachable >= self.participants


async def _current(
    session: AsyncSession, telegram_id: int
) -> tuple[QuizSession, SessionParticipant, Question] | Rejection:
    student = await get_student_by_telegram_id(session, telegram_id)
    if student is None:
        return Rejection.NOT_REGISTERED
    quiz = await get_active_quiz(session)
    if quiz is None:
        return Rejection.NO_ACTIVE_QUIZ
    participant = await session.scalar(
        select(SessionParticipant).where(
            SessionParticipant.session_id == quiz.id, SessionParticipant.student_id == student.id
        )
    )
    if participant is None:
        return Rejection.NOT_PARTICIPANT
    if participant.status != ParticipantStatus.IN_PROGRESS:
        return Rejection.FINISHED
    question = await session.scalar(
        select(Question).where(
            Question.session_id == quiz.id,
            Question.student_id == student.id,
            Question.position == participant.current_position,
        )
    )
    # Savol hali yuborilmagan yoki oldingi javob baholanmoqda
    if question is None or question.sent_at is None:
        return Rejection.WAIT
    return quiz, participant, question


async def accept_answer(
    session: AsyncSession, telegram_id: int, text: str
) -> AcceptedAnswer | Rejection:
    """Öquvçining joriy savoliga javobni saqlaydi.

    Args:
        session: DB session.
        telegram_id: Öquvçining Telegram ID'si.
        text: Javob matni.

    Returns:
        Saqlangan javob yoki rad etiliş sababi.
    """
    current = await _current(session, telegram_id)
    if isinstance(current, Rejection):
        return current
    quiz, participant, question = current
    if await session.scalar(select(Answer.id).where(Answer.question_id == question.id)):
        return Rejection.WAIT
    answer = Answer(question_id=question.id, text=text.strip()[:MAX_ANSWER_LENGTH])
    session.add(answer)
    try:
        await session.commit()
    except IntegrityError:
        # Ikki xabar bir vaqtda kelsa, ikkinçisi şu yerda tuşadi
        await session.rollback()
        return Rejection.WAIT
    return AcceptedAnswer(
        answer_id=answer.id,
        quiz_id=quiz.id,
        participant_id=participant.id,
        question=QuestionToSend(
            telegram_id=telegram_id,
            student_id=question.student_id,
            position=question.position,
            total=quiz.questions_per_student,
            text=question.text,
        ),
        grading=GradingInput(
            topic=quiz.topic, difficulty=quiz.difficulty, question=question.text, answer=answer.text
        ),
    )


async def save_grade(session: AsyncSession, answer_id: int, grade: Grade | None) -> None:
    """Bahoni yozadi; `None` — AI baholay olmadi (`failed`)."""
    answer = await session.get(Answer, answer_id)
    if answer is None:
        return
    if grade is None:
        answer.grading_status = GradingStatus.FAILED
    else:
        answer.score, answer.feedback = grade.score, grade.feedback
        answer.grading_status, answer.graded_at = GradingStatus.GRADED, utcnow()
    await session.commit()


async def student_score(session: AsyncSession, quiz_id: int, student_id: int) -> int:
    """Öquvçining sessiyadagi jami bali."""
    total = await session.scalar(
        select(func.coalesce(func.sum(Answer.score), 0))
        .join(Question, Question.id == Answer.question_id)
        .where(Question.session_id == quiz_id, Question.student_id == student_id)
    )
    return int(total or 0)


async def advance(session: AsyncSession, accepted: AcceptedAnswer) -> NextStep:
    """Keyingi savolni oçadi yoki öquvçini `done` qiladi."""
    current = accepted.question
    participant = await session.get(SessionParticipant, accepted.participant_id)
    quiz = await session.get(QuizSession, accepted.quiz_id)
    if participant is None or quiz is None:
        raise LookupError(f"quiz {accepted.quiz_id} or its participant no longer exists")
    next_question: QuestionToSend | None = None
    finished = current.position >= current.total
    if finished:
        participant.status, participant.finished_at = ParticipantStatus.DONE, utcnow()
    elif quiz.status == QuizStatus.ACTIVE and participant.status == ParticipantStatus.IN_PROGRESS:
        question = await session.scalar(
            select(Question).where(
                Question.session_id == quiz.id,
                Question.student_id == current.student_id,
                Question.position == current.position + 1,
            )
        )
        if question is not None:
            participant.current_position = question.position
            question.sent_at = utcnow()
            next_question = QuestionToSend(
                telegram_id=current.telegram_id,
                student_id=current.student_id,
                position=question.position,
                total=current.total,
                text=question.text,
            )
    await session.commit()
    score = await student_score(session, quiz.id, current.student_id)
    return NextStep(next_question, finished, score, current.total * 10)


async def progress(session: AsyncSession, quiz_id: int) -> Progress:
    """Qatnaşçilar va javoblar soni."""
    statuses = dict(
        (
            await session.execute(
                select(SessionParticipant.status, func.count())
                .where(SessionParticipant.session_id == quiz_id)
                .group_by(SessionParticipant.status)
            )
        ).all()
    )
    answered = await session.scalar(
        select(func.count(Answer.id))
        .join(Question, Question.id == Answer.question_id)
        .where(Question.session_id == quiz_id)
    )
    total = await session.scalar(
        select(func.count(Question.id)).where(Question.session_id == quiz_id)
    )
    return Progress(
        participants=sum(statuses.values()),
        finished=statuses.get(ParticipantStatus.DONE, 0),
        unreachable=statuses.get(ParticipantStatus.UNREACHABLE, 0),
        answered=int(answered or 0),
        total_questions=int(total or 0),
    )
