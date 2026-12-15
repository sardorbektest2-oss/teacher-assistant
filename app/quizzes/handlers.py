"""Bot handler'lari: ustoz buyruği, tugmalar, öquvçi javoblari."""

import logging

from aiogram import Bot, F, Router
from aiogram.filters import Command, StateFilter
from aiogram.types import CallbackQuery, Message

from app.llm import LLMError
from app.quizzes import keyboards, texts
from app.quizzes.flow import (
    QuizDeps,
    close_quiz,
    handle_answer,
    prepare_preview,
    safe_send,
    start_quiz,
)
from app.quizzes.generation import parse_command
from app.quizzes.keyboards import ALL_GROUPS, QuizAction
from app.quizzes.service import DraftInput, cancel_draft, create_draft, get_quiz, set_audience
from app.students import find_group_by_name, is_not_teacher, is_teacher, list_groups

logger = logging.getLogger(__name__)


async def show_dashboard(message: Message, dashboard_url: str) -> None:
    """Dashboard havolasi."""
    await message.answer(texts.dashboard(dashboard_url))


async def _choose_audience(bot: Bot, quiz_deps: QuizDeps, quiz_id: int, named: str | None) -> None:
    # Guruh aniq bölsa — darhol generatsiya; aks holda ustozdan söraymiz
    async with quiz_deps.db() as session:
        groups = await list_groups(session)
        group = await find_group_by_name(session, named) if named else None
        resolved = group is not None or (named is None and len(groups) <= 1)
        if group is not None:
            await set_audience(session, quiz_id, group.id, group.name)
        elif resolved:
            await set_audience(session, quiz_id, None, texts.EVERYONE)
        quiz = await get_quiz(session, quiz_id)
    if quiz is None:
        return
    if resolved:
        await prepare_preview(bot, quiz_deps, quiz_id)
        return
    prompt = texts.group_not_found(named) if named else texts.CHOOSE_GROUP
    markup = keyboards.choose_group(quiz_id, [(g.id, g.name) for g in groups])
    await safe_send(bot, quiz.teacher_chat_id, prompt, markup)


async def teacher_command(message: Message, bot: Bot, quiz_deps: QuizDeps) -> None:
    """Ustozning oddiy matnli buyruği → draft sessiya."""
    if message.text is None:
        return
    await message.answer(texts.PARSING)
    async with quiz_deps.db() as session:
        group_names = [g.name for g in await list_groups(session)]
    try:
        parsed = await parse_command(quiz_deps.llm, message.text, group_names)
    except LLMError:
        logger.exception("Command parsing failed")
        await message.answer(texts.AI_UNAVAILABLE)
        return
    if not parsed.is_quiz_request or not parsed.topic:
        await message.answer(texts.NOT_UNDERSTOOD)
        return
    async with quiz_deps.db() as session:
        quiz = await create_draft(
            session,
            DraftInput(
                teacher_chat_id=message.chat.id,
                command=message.text,
                topic=parsed.topic,
                difficulty=parsed.difficulty,
                per_student=parsed.questions_per_student,
                model=quiz_deps.llm.model,
            ),
        )
    await _choose_audience(bot, quiz_deps, quiz.id, parsed.group_name)


async def _pick_group(bot: Bot, quiz_deps: QuizDeps, data: QuizAction) -> None:
    async with quiz_deps.db() as session:
        if data.group_id == ALL_GROUPS:
            await set_audience(session, data.quiz_id, None, texts.EVERYONE)
        else:
            groups = {g.id: g.name for g in await list_groups(session)}
            if data.group_id not in groups:
                return
            await set_audience(session, data.quiz_id, data.group_id, groups[data.group_id])
    await prepare_preview(bot, quiz_deps, data.quiz_id)


async def on_quiz_action(
    callback: CallbackQuery, callback_data: QuizAction, bot: Bot, quiz_deps: QuizDeps
) -> None:
    """Ustoz tugmalari: guruh, yuboriş, qayta yaratiş, bekor qiliş, yakunlaş."""
    await callback.answer()
    if not isinstance(callback.message, Message):
        return
    chat_id = callback.message.chat.id
    if callback_data.action != "close":
        # Ikki marta bosilmasligi uçun tugmalarni olib taşlaymiz
        await callback.message.edit_reply_markup(reply_markup=None)
    match callback_data.action:
        case "group":
            await _pick_group(bot, quiz_deps, callback_data)
        case "send":
            await start_quiz(bot, quiz_deps, callback_data.quiz_id, chat_id)
        case "regen":
            await prepare_preview(bot, quiz_deps, callback_data.quiz_id)
        case "cancel":
            async with quiz_deps.db() as session:
                await cancel_draft(session, callback_data.quiz_id)
            await safe_send(bot, chat_id, texts.CANCELLED)
        case "close":
            if not await close_quiz(bot, quiz_deps, callback_data.quiz_id):
                await safe_send(bot, chat_id, texts.ALREADY_CLOSED)


async def student_answer(message: Message, bot: Bot, quiz_deps: QuizDeps) -> None:
    """Öquvçining matnli javobi."""
    if message.from_user is not None and message.text:
        await handle_answer(bot, quiz_deps, message.from_user.id, message.text)


def create_bot_router() -> Router:
    """Savol sessiyasi router'i (har dispatcher uçun yangi nusxa)."""
    router = Router(name="quizzes")
    plain_text = F.text & ~F.text.startswith("/")
    router.message.register(show_dashboard, Command("dashboard"), is_teacher)
    router.message.register(teacher_command, is_teacher, StateFilter(None), plain_text)
    router.callback_query.register(on_quiz_action, QuizAction.filter(), is_teacher)
    router.message.register(student_answer, is_not_teacher, StateFilter(None), plain_text)
    return router
