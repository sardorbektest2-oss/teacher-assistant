"""Sessiya oqimi: preview, yuboriş, javob → baho → keyingi savol, yakunlaş.

DB tranzaksiyasi heç qaçon AI yoki Telegram çaqiruvi davomida oçiq turmaydi
(SQLite — bitta yozuvçi).
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import timedelta

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.types import InlineKeyboardMarkup, Message
from sqlalchemy.exc import SQLAlchemyError

from app.core.clock import utcnow
from app.core.db import SessionFactory
from app.llm import LLMError, OpenRouterClient
from app.quizzes import keyboards, texts
from app.quizzes.answers import Progress, Rejection, accept_answer, advance, progress, save_grade
from app.quizzes.closing import build_summary, expired_quizzes, failed_answers, mark_closed
from app.quizzes.generation import GenerationError, generate_questions
from app.quizzes.grading import grade_answer
from app.quizzes.models import ParticipantStatus, QuizStatus
from app.quizzes.schemas import Grade, GradingInput, QuizSpec
from app.quizzes.service import (
    AnotherQuizActiveError,
    QuizStateError,
    activate,
    get_quiz,
    mark_unreachable,
    preview_info,
    replace_questions,
    set_progress_message,
)
from app.students import students_for_quiz

logger = logging.getLogger(__name__)

SEND_PAUSE_SECONDS = 0.05
AUTO_CLOSE_CHECK_SECONDS = 30.0


@dataclass(frozen=True, slots=True)
class QuizDeps:
    """Oqim uçun kerakli resurslar."""

    db: SessionFactory
    llm: OpenRouterClient
    auto_close_minutes: int


async def safe_send(
    bot: Bot, chat_id: int, text: str, markup: InlineKeyboardMarkup | None = None
) -> Message | None:
    """Xabar yuboradi; öquvçi botni bloklagan bölsa `None` (xato log'ga yoziladi)."""
    for _ in range(2):
        try:
            return await bot.send_message(chat_id, text, reply_markup=markup)
        except TelegramRetryAfter as error:
            await asyncio.sleep(error.retry_after)
        except (TelegramForbiddenError, TelegramBadRequest) as error:
            logger.warning("Cannot send a message to chat %s: %s", chat_id, error.message)
            return None
    return None


async def prepare_preview(bot: Bot, deps: QuizDeps, quiz_id: int) -> None:
    """Savollarni yaratadi va ustozga preview yuboradi."""
    async with deps.db() as session:
        quiz = await get_quiz(session, quiz_id)
        if quiz is None or quiz.status != QuizStatus.DRAFT:
            return
        students = await students_for_quiz(session, quiz.group_id)
    chat_id = quiz.teacher_chat_id
    if not students:
        await safe_send(bot, chat_id, texts.NO_STUDENTS)
        return
    await safe_send(bot, chat_id, texts.GENERATING)
    spec = QuizSpec(quiz.topic, quiz.difficulty, quiz.questions_per_student)
    try:
        questions = await generate_questions(deps.llm, spec, [s.id for s in students])
    except (LLMError, GenerationError):
        logger.exception("Question generation failed for quiz %s", quiz_id)
        await safe_send(bot, chat_id, texts.AI_UNAVAILABLE, keyboards.retry(quiz_id))
        return
    async with deps.db() as session:
        await replace_questions(session, quiz_id, questions)
        info = await preview_info(session, quiz_id)
    text = texts.preview(quiz.topic, quiz.difficulty, quiz.audience, info)
    await safe_send(bot, chat_id, text, keyboards.preview(quiz_id))


async def start_quiz(bot: Bot, deps: QuizDeps, quiz_id: int, chat_id: int) -> None:
    """Sessiyani boşlaydi va har öquvçiga 1-savolini yuboradi."""
    async with deps.db() as session:
        try:
            items = await activate(session, quiz_id)
        except AnotherQuizActiveError as error:
            markup = keyboards.close(error.active_id)
            await safe_send(bot, chat_id, texts.another_active(error.active_id), markup)
            return
        except QuizStateError as error:
            await safe_send(bot, chat_id, str(error))
            return
        quiz = await get_quiz(session, quiz_id)
    if quiz is None:
        return
    for item in items:
        if await safe_send(
            bot, item.telegram_id, texts.question(item, quiz.topic, quiz.difficulty)
        ):
            await asyncio.sleep(SEND_PAUSE_SECONDS)
            continue
        async with deps.db() as session:
            await mark_unreachable(session, quiz_id, item.student_id)
    async with deps.db() as session:
        state = await progress(session, quiz_id)
    message = await safe_send(
        bot, chat_id, texts.started(quiz_id, quiz.topic, state), keyboards.close(quiz_id)
    )
    if message is not None:
        async with deps.db() as session:
            await set_progress_message(session, quiz_id, message.message_id)
    if state.everyone_done:
        await close_quiz(bot, deps, quiz_id)


async def _grade(deps: QuizDeps, answer_id: int, item: GradingInput) -> Grade | None:
    try:
        grade = await grade_answer(deps.llm, item)
    except LLMError:
        logger.exception("Grading failed for answer %s", answer_id)
        grade = None
    async with deps.db() as session:
        await save_grade(session, answer_id, grade)
    return grade


async def handle_answer(bot: Bot, deps: QuizDeps, telegram_id: int, text: str) -> None:
    """Öquvçi javobi: saqlaş → baholaş → baho va keyingi savol."""
    async with deps.db() as session:
        accepted = await accept_answer(session, telegram_id, text)
    if isinstance(accepted, Rejection):
        await safe_send(bot, telegram_id, texts.REJECTIONS[accepted])
        return
    grade = await _grade(deps, accepted.answer_id, accepted.grading)
    async with deps.db() as session:
        step = await advance(session, accepted)
        quiz = await get_quiz(session, accepted.quiz_id)
    reply = texts.feedback(grade.score, grade.feedback) if grade else texts.GRADE_FAILED
    await safe_send(bot, telegram_id, reply)
    if step.next_question is not None and quiz is not None:
        await safe_send(
            bot, telegram_id, texts.question(step.next_question, quiz.topic, quiz.difficulty)
        )
    elif step.finished:
        await safe_send(bot, telegram_id, texts.student_finished(step.score, step.max_score))
        state = await refresh_progress(bot, deps, accepted.quiz_id)
        if state.everyone_done:
            await close_quiz(bot, deps, accepted.quiz_id)


async def refresh_progress(bot: Bot, deps: QuizDeps, quiz_id: int) -> Progress:
    """Ustozdagi jonli holat xabarini yangilaydi."""
    async with deps.db() as session:
        quiz = await get_quiz(session, quiz_id)
        state = await progress(session, quiz_id)
    if quiz is not None and quiz.progress_message_id and quiz.status == QuizStatus.ACTIVE:
        try:
            await bot.edit_message_text(
                text=texts.started(quiz_id, quiz.topic, state),
                chat_id=quiz.teacher_chat_id,
                message_id=quiz.progress_message_id,
                reply_markup=keyboards.close(quiz_id),
            )
        except TelegramBadRequest as error:
            logger.debug("Progress message was not updated: %s", error.message)
    return state


async def close_quiz(bot: Bot, deps: QuizDeps, quiz_id: int) -> bool:
    """Sessiyani yopadi, baholanmaganlarni qayta baholaydi va xulosa yuboradi.

    Returns:
        `False` — sessiya allaqaçon yopilgan edi.
    """
    async with deps.db() as session:
        if not await mark_closed(session, quiz_id):
            return False
        pending = await failed_answers(session, quiz_id)
    for answer_id, item in pending:
        await _grade(deps, answer_id, item)
    async with deps.db() as session:
        summary = await build_summary(session, quiz_id)
        quiz = await get_quiz(session, quiz_id)
    if quiz is None:
        return True
    for result in summary.results:
        if result.status == ParticipantStatus.IN_PROGRESS:
            text = texts.student_closed(result.score, result.max_score)
            await safe_send(bot, result.telegram_id, text)
    if quiz.progress_message_id:
        try:
            await bot.edit_message_reply_markup(
                chat_id=quiz.teacher_chat_id, message_id=quiz.progress_message_id, reply_markup=None
            )
        except TelegramBadRequest as error:
            logger.debug("Progress keyboard was not removed: %s", error.message)
    await safe_send(bot, quiz.teacher_chat_id, texts.summary(quiz_id, summary))
    return True


async def auto_close_loop(bot: Bot, deps: QuizDeps) -> None:
    """Vaqti tugagan sessiyalarni yopib turadi (bot qayta yoqilsa ham işlaydi)."""
    while True:
        await asyncio.sleep(AUTO_CLOSE_CHECK_SECONDS)
        try:
            cutoff = utcnow() - timedelta(minutes=deps.auto_close_minutes)
            async with deps.db() as session:
                quiz_ids = await expired_quizzes(session, cutoff)
            for quiz_id in quiz_ids:
                logger.info("Auto-closing quiz %s", quiz_id)
                await close_quiz(bot, deps, quiz_id)
        except (SQLAlchemyError, TelegramAPIError):
            logger.exception("Auto-close check failed; will retry")
