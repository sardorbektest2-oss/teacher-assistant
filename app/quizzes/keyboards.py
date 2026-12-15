"""Ustoz uçun inline tugmalar."""

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

ALL_GROUPS = 0


class QuizAction(CallbackData, prefix="quiz"):
    """Tugma ma'lumoti: `action` — group/send/regen/cancel/close."""

    action: str
    quiz_id: int
    group_id: int = ALL_GROUPS


def choose_group(quiz_id: int, groups: list[tuple[int, str]]) -> InlineKeyboardMarkup:
    """Guruh tanlaş: "Hammaga" va har guruh (`(id, nom)`)."""
    builder = InlineKeyboardBuilder()
    builder.button(text="Hammaga", callback_data=QuizAction(action="group", quiz_id=quiz_id))
    for group_id, name in groups:
        builder.button(
            text=name,
            callback_data=QuizAction(action="group", quiz_id=quiz_id, group_id=group_id),
        )
    builder.adjust(2)
    return builder.as_markup()


def preview(quiz_id: int) -> InlineKeyboardMarkup:
    """Preview tugmalari."""
    builder = InlineKeyboardBuilder()
    builder.button(text="Yuboriş", callback_data=QuizAction(action="send", quiz_id=quiz_id))
    builder.button(text="Qayta yaratiş", callback_data=QuizAction(action="regen", quiz_id=quiz_id))
    builder.button(text="Bekor qiliş", callback_data=QuizAction(action="cancel", quiz_id=quiz_id))
    builder.adjust(1, 2)
    return builder.as_markup()


def retry(quiz_id: int) -> InlineKeyboardMarkup:
    """Generatsiya xatosidan keyin."""
    builder = InlineKeyboardBuilder()
    builder.button(text="Qayta uriniş", callback_data=QuizAction(action="regen", quiz_id=quiz_id))
    builder.button(text="Bekor qiliş", callback_data=QuizAction(action="cancel", quiz_id=quiz_id))
    return builder.as_markup()


def close(quiz_id: int) -> InlineKeyboardMarkup:
    """Faol sessiyani yakunlaş."""
    builder = InlineKeyboardBuilder()
    builder.button(text="Yakunlaş", callback_data=QuizAction(action="close", quiz_id=quiz_id))
    return builder.as_markup()
