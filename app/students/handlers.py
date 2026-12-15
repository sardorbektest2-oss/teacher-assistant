"""Bot handler'lari: /start, ism kiritiş, /ism, /id."""

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from app.core.db import SessionFactory
from app.students import texts
from app.students.filters import is_not_teacher, is_teacher
from app.students.service import InvalidNameError, get_student_by_telegram_id, register_student


class Registration(StatesGroup):
    """Ism kutilayotgan holat."""

    waiting_name = State()


async def teacher_start(message: Message, state: FSMContext) -> None:
    """Ustozga qisqa yöriqnoma."""
    await state.clear()
    await message.answer(texts.TEACHER_WELCOME)


async def student_start(
    message: Message, state: FSMContext, db: SessionFactory, teacher_ids: frozenset[int]
) -> None:
    """Öquvçi: röyxatdan ötgan bölsa salom, aks holda ismini söraydi."""
    if message.from_user is None:
        return
    if not teacher_ids:
        await message.answer(texts.teacher_not_configured(message.from_user.id))
    async with db() as session:
        student = await get_student_by_telegram_id(session, message.from_user.id)
    if student is not None:
        await state.clear()
        await message.answer(texts.already_registered(student.full_name))
        return
    await state.set_state(Registration.waiting_name)
    await message.answer(texts.ASK_NAME)


async def show_id(message: Message) -> None:
    """Foydalanuvçining Telegram ID'sini körsatadi."""
    if message.from_user is not None:
        await message.answer(texts.your_id(message.from_user.id))


async def ask_new_name(message: Message, state: FSMContext) -> None:
    """Ismni özgartirişni boşlaydi."""
    await state.set_state(Registration.waiting_name)
    await message.answer(texts.ASK_NEW_NAME)


async def save_name(message: Message, state: FSMContext, db: SessionFactory) -> None:
    """Ismni saqlaydi (yangi öquvçi "Umumiy" guruhga tuşadi)."""
    if message.from_user is None or message.text is None:
        return
    try:
        async with db() as session:
            student = await register_student(session, message.from_user.id, message.text)
    except InvalidNameError as error:
        await message.answer(f"{error} Qayta yozing:")
        return
    await state.clear()
    await message.answer(texts.registered(student.full_name))


async def name_not_text(message: Message) -> None:
    """Rasm, stiker va hokazo yuborilsa."""
    await message.answer(texts.NAME_NOT_TEXT)


def create_bot_router() -> Router:
    """Röyxatdan ötiş router'i (har dispatcher uçun yangi nusxa)."""
    router = Router(name="students")
    router.message.register(teacher_start, CommandStart(), is_teacher)
    router.message.register(student_start, CommandStart())
    router.message.register(show_id, Command("id"))
    router.message.register(ask_new_name, Command("ism"), is_not_teacher)
    router.message.register(save_name, Registration.waiting_name, F.text)
    router.message.register(name_not_text, Registration.waiting_name)
    return router
