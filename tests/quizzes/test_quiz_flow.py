"""Sessiya oqimi bot orqali: buyruq → preview → yuboriş → javob → baho → yakunlaş."""

from datetime import timedelta

import pytest
from aiogram import Bot, Dispatcher
from sqlalchemy import select

from app.core.clock import utcnow
from app.core.db import SessionFactory
from app.quizzes import Answer, GradingStatus, QuizDeps, QuizSession, QuizStatus
from app.quizzes import texts as quiz_texts
from app.quizzes.answers import Rejection, accept_answer
from app.quizzes.closing import expired_quizzes
from app.quizzes.flow import close_quiz
from app.quizzes.keyboards import QuizAction
from app.students.service import create_group, move_student
from tests.conftest import TEACHER_ID
from tests.fakes import FakeTelegram, ScriptedAI, callback_update, text_update

pytestmark = pytest.mark.anyio

ALI, VALI = 601, 602
COMMAND = "Öquvçilarga Prompt Engineeringdan 2 tadan oson savol bering"


async def _register(dispatcher: Dispatcher, bot: Bot, user_id: int, name: str) -> None:
    await dispatcher.feed_update(bot, text_update(user_id, "/start"))
    await dispatcher.feed_update(bot, text_update(user_id, name))


async def _say(dispatcher: Dispatcher, bot: Bot, user_id: int, text: str) -> None:
    await dispatcher.feed_update(bot, text_update(user_id, text))


async def _press(
    dispatcher: Dispatcher, bot: Bot, action: str, quiz_id: int, group_id: int = 0
) -> None:
    data = QuizAction(action=action, quiz_id=quiz_id, group_id=group_id).pack()
    await dispatcher.feed_update(bot, callback_update(TEACHER_ID, data))


async def _last_quiz(db: SessionFactory) -> QuizSession:
    async with db() as session:
        quiz = await session.scalar(select(QuizSession).order_by(QuizSession.id.desc()))
    assert quiz is not None
    return quiz


@pytest.fixture
async def two_students(dispatcher: Dispatcher, bot: Bot) -> None:
    await _register(dispatcher, bot, ALI, "Ali Valiyev")
    await _register(dispatcher, bot, VALI, "Vali Karimov")


@pytest.mark.usefixtures("two_students")
async def test_full_session(
    dispatcher: Dispatcher, bot: Bot, telegram: FakeTelegram, db: SessionFactory
) -> None:
    await _say(dispatcher, bot, TEACHER_ID, COMMAND)
    preview = telegram.last_message_to(TEACHER_ID)
    assert "4 ta savol tayyor" in preview.text
    assert "Kimga: Hammaga (2 öquvçi)" in preview.text
    assert preview.reply_markup is not None
    quiz = await _last_quiz(db)
    assert quiz.status == QuizStatus.DRAFT

    await _press(dispatcher, bot, "send", quiz.id)
    assert "Savol 1/2" in telegram.last_text_to(ALI)
    assert telegram.last_text_to(ALI).startswith("Yangi savollar!")
    assert "Tugatdi: 0/2" in telegram.last_text_to(TEACHER_ID)

    await _say(dispatcher, bot, ALI, "Prompt — bu modelga beriladigan körsatma.")
    assert "Baho: 8/10" in telegram.texts_to(ALI)[-2]
    assert telegram.last_text_to(ALI).startswith("Savol 2/2")
    await _say(dispatcher, bot, ALI, "Ikkinçi javob")
    assert "Natijangiz: 16/20" in telegram.last_text_to(ALI)
    assert "Tugatdi: 1/2" in telegram.last_text_to(TEACHER_ID)

    await _say(dispatcher, bot, VALI, "Javob 1")
    await _say(dispatcher, bot, VALI, "Javob 2")

    summary = telegram.last_text_to(TEACHER_ID)
    assert "yakunlandi" in summary
    assert "Örtaça ball: 8.0 / 10" in summary
    assert "1. Ali Valiyev — 16/20" in summary
    assert (await _last_quiz(db)).status == QuizStatus.CLOSED

    await _say(dispatcher, bot, ALI, "Yana javob")
    assert telegram.last_text_to(ALI) == quiz_texts.NO_ACTIVE_QUIZ


@pytest.mark.usefixtures("two_students")
async def test_failed_grade_is_retried_on_close(
    dispatcher: Dispatcher, bot: Bot, telegram: FakeTelegram, db: SessionFactory, ai: ScriptedAI
) -> None:
    await _say(dispatcher, bot, TEACHER_ID, COMMAND)
    quiz = await _last_quiz(db)
    await _press(dispatcher, bot, "send", quiz.id)
    ai.failing = {"Grade"}

    await _say(dispatcher, bot, ALI, "Javob")

    assert quiz_texts.GRADE_FAILED in telegram.texts_to(ALI)
    assert telegram.last_text_to(ALI).startswith("Savol 2/2")

    ai.failing = set()
    await _press(dispatcher, bot, "close", quiz.id)

    async with db() as session:
        answer = await session.scalar(select(Answer))
    assert answer is not None
    assert answer.grading_status == GradingStatus.GRADED
    assert "Natijangiz: 8/20" in telegram.last_text_to(ALI)
    assert "Javob bermaganlar: Vali Karimov" in telegram.last_text_to(TEACHER_ID)


async def test_not_understood(
    dispatcher: Dispatcher, bot: Bot, telegram: FakeTelegram, ai: ScriptedAI
) -> None:
    ai.parsed.update(is_quiz_request=False, topic="")

    await _say(dispatcher, bot, TEACHER_ID, "Salom, qalaysan?")

    assert telegram.last_text_to(TEACHER_ID) == quiz_texts.NOT_UNDERSTOOD


async def test_ai_down_on_parse(
    dispatcher: Dispatcher, bot: Bot, telegram: FakeTelegram, ai: ScriptedAI
) -> None:
    ai.failing = {"ParsedCommand"}

    await _say(dispatcher, bot, TEACHER_ID, COMMAND)

    assert telegram.last_text_to(TEACHER_ID) == quiz_texts.AI_UNAVAILABLE


async def test_no_students_yet(dispatcher: Dispatcher, bot: Bot, telegram: FakeTelegram) -> None:
    await _say(dispatcher, bot, TEACHER_ID, COMMAND)

    assert telegram.last_text_to(TEACHER_ID) == quiz_texts.NO_STUDENTS


async def test_unregistered_student_is_told_to_start(
    dispatcher: Dispatcher, bot: Bot, telegram: FakeTelegram
) -> None:
    await _say(dispatcher, bot, 999, "Salom")

    assert telegram.last_text_to(999) == quiz_texts.NOT_REGISTERED


@pytest.mark.usefixtures("two_students")
async def test_teacher_chooses_group(
    dispatcher: Dispatcher, bot: Bot, telegram: FakeTelegram, db: SessionFactory
) -> None:
    async with db() as session:
        group = await create_group(session, "PE-1")
        await move_student(session, 2, group.id)

    await _say(dispatcher, bot, TEACHER_ID, COMMAND)
    assert telegram.last_text_to(TEACHER_ID) == quiz_texts.CHOOSE_GROUP

    await _press(dispatcher, bot, "group", (await _last_quiz(db)).id, group.id)

    assert "Kimga: PE-1 (1 öquvçi)" in telegram.last_text_to(TEACHER_ID)


@pytest.mark.usefixtures("two_students")
async def test_named_group_is_used_or_reported(
    dispatcher: Dispatcher, bot: Bot, telegram: FakeTelegram, ai: ScriptedAI
) -> None:
    ai.parsed["group_name"] = "umumiy"
    await _say(dispatcher, bot, TEACHER_ID, COMMAND)
    assert "Kimga: Umumiy (2 öquvçi)" in telegram.last_text_to(TEACHER_ID)

    ai.parsed["group_name"] = "PE-9"
    await _say(dispatcher, bot, TEACHER_ID, COMMAND)
    assert telegram.last_text_to(TEACHER_ID).startswith('"PE-9" guruhi topilmadi')


@pytest.mark.usefixtures("two_students")
async def test_only_one_active_session(
    dispatcher: Dispatcher, bot: Bot, telegram: FakeTelegram, db: SessionFactory
) -> None:
    await _say(dispatcher, bot, TEACHER_ID, COMMAND)
    first = await _last_quiz(db)
    await _press(dispatcher, bot, "send", first.id)
    await _say(dispatcher, bot, TEACHER_ID, COMMAND)
    second = await _last_quiz(db)

    await _press(dispatcher, bot, "send", second.id)

    assert telegram.last_text_to(TEACHER_ID) == quiz_texts.another_active(first.id)
    await _press(dispatcher, bot, "send", first.id)
    assert "allaqaçon yuborilgan" in telegram.last_text_to(TEACHER_ID)


@pytest.mark.usefixtures("two_students")
async def test_cancel_draft(
    dispatcher: Dispatcher, bot: Bot, telegram: FakeTelegram, db: SessionFactory
) -> None:
    await _say(dispatcher, bot, TEACHER_ID, COMMAND)

    await _press(dispatcher, bot, "cancel", (await _last_quiz(db)).id)

    assert telegram.last_text_to(TEACHER_ID) == quiz_texts.CANCELLED
    assert (await _last_quiz(db)).status == QuizStatus.CANCELLED


@pytest.mark.usefixtures("two_students")
async def test_second_message_while_waiting_is_rejected(
    dispatcher: Dispatcher, bot: Bot, db: SessionFactory
) -> None:
    await _say(dispatcher, bot, TEACHER_ID, COMMAND)
    await _press(dispatcher, bot, "send", (await _last_quiz(db)).id)

    async with db() as session:
        first = await accept_answer(session, ALI, "Birinçi")
        second = await accept_answer(session, ALI, "Ikkinçi")

    assert not isinstance(first, Rejection)
    assert second == Rejection.WAIT


@pytest.mark.usefixtures("two_students")
async def test_expired_session_is_closed(
    dispatcher: Dispatcher,
    bot: Bot,
    telegram: FakeTelegram,
    db: SessionFactory,
    quiz_deps: QuizDeps,
) -> None:
    await _say(dispatcher, bot, TEACHER_ID, COMMAND)
    quiz = await _last_quiz(db)
    await _press(dispatcher, bot, "send", quiz.id)

    async with db() as session:
        assert await expired_quizzes(session, utcnow() - timedelta(minutes=30)) == []
        expired = await expired_quizzes(session, utcnow() + timedelta(seconds=1))
    assert expired == [quiz.id]

    assert await close_quiz(bot, quiz_deps, quiz.id) is True
    assert await close_quiz(bot, quiz_deps, quiz.id) is False
    assert telegram.last_text_to(VALI).startswith("Sessiya yakunlandi")


async def test_dashboard_link(dispatcher: Dispatcher, bot: Bot, telegram: FakeTelegram) -> None:
    await _say(dispatcher, bot, TEACHER_ID, "/dashboard")

    assert "http://127.0.0.1:8000" in telegram.last_text_to(TEACHER_ID)
