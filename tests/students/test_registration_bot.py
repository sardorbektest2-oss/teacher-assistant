"""Bot orqali röyxatdan ötiş: /start → ism → "Umumiy" guruh."""

import pytest
from aiogram import Bot, Dispatcher
from sqlalchemy import select

from app.bot import BotContext, build_dispatcher
from app.core.db import SessionFactory
from app.quizzes import QuizDeps
from app.students import DEFAULT_GROUP_NAME, Group, Student, get_student_by_telegram_id
from app.students.texts import ASK_NAME, TEACHER_WELCOME
from tests.conftest import TEACHER_ID
from tests.fakes import FakeTelegram, text_update

pytestmark = pytest.mark.anyio

STUDENT_ID = 501


async def test_new_student_registers_with_name(
    dispatcher: Dispatcher, bot: Bot, telegram: FakeTelegram, db: SessionFactory
) -> None:
    await dispatcher.feed_update(bot, text_update(STUDENT_ID, "/start"))
    assert telegram.last_text_to(STUDENT_ID) == ASK_NAME

    await dispatcher.feed_update(bot, text_update(STUDENT_ID, "  Ali   Valiyev "))

    async with db() as session:
        student = await get_student_by_telegram_id(session, STUDENT_ID)
        assert student is not None
        group = await session.get(Group, student.group_id)
    assert student.full_name == "Ali Valiyev"
    assert group is not None
    assert group.name == DEFAULT_GROUP_NAME
    assert "Ali Valiyev" in telegram.last_text_to(STUDENT_ID)


async def test_invalid_name_asks_again(
    dispatcher: Dispatcher, bot: Bot, telegram: FakeTelegram, db: SessionFactory
) -> None:
    await dispatcher.feed_update(bot, text_update(STUDENT_ID, "/start"))
    await dispatcher.feed_update(bot, text_update(STUDENT_ID, "1"))

    assert "Qayta yozing" in telegram.last_text_to(STUDENT_ID)
    await dispatcher.feed_update(bot, text_update(STUDENT_ID, "Vali"))
    async with db() as session:
        student = await get_student_by_telegram_id(session, STUDENT_ID)
    assert student is not None
    assert student.full_name == "Vali"


async def test_registered_student_is_greeted(
    dispatcher: Dispatcher, bot: Bot, telegram: FakeTelegram
) -> None:
    await dispatcher.feed_update(bot, text_update(STUDENT_ID, "/start"))
    await dispatcher.feed_update(bot, text_update(STUDENT_ID, "Ali"))

    await dispatcher.feed_update(bot, text_update(STUDENT_ID, "/start"))

    assert "röyxatdan ötgansiz: Ali" in telegram.last_text_to(STUDENT_ID)


async def test_rename_with_ism_command(
    dispatcher: Dispatcher, bot: Bot, db: SessionFactory
) -> None:
    await dispatcher.feed_update(bot, text_update(STUDENT_ID, "/start"))
    await dispatcher.feed_update(bot, text_update(STUDENT_ID, "Ali"))

    await dispatcher.feed_update(bot, text_update(STUDENT_ID, "/ism"))
    await dispatcher.feed_update(bot, text_update(STUDENT_ID, "Ali Karimov"))

    async with db() as session:
        students = list(await session.scalars(select(Student)))
    assert [s.full_name for s in students] == ["Ali Karimov"]


async def test_teacher_gets_instructions_and_is_not_registered(
    dispatcher: Dispatcher, bot: Bot, telegram: FakeTelegram, db: SessionFactory
) -> None:
    await dispatcher.feed_update(bot, text_update(TEACHER_ID, "/start"))

    assert telegram.last_text_to(TEACHER_ID) == TEACHER_WELCOME
    async with db() as session:
        assert await get_student_by_telegram_id(session, TEACHER_ID) is None


async def test_unconfigured_teacher_sees_own_id(
    quiz_deps: QuizDeps, bot: Bot, telegram: FakeTelegram
) -> None:
    dispatcher = build_dispatcher(
        BotContext(quiz_deps=quiz_deps, teacher_ids=frozenset(), dashboard_url="http://x")
    )

    await dispatcher.feed_update(bot, text_update(777, "/start"))

    assert any("777" in text and "TEACHER_TELEGRAM_IDS" in text for text in telegram.texts_to(777))
