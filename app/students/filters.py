"""Bot filterlari: ustozni Telegram ID böyiça taniş."""

from aiogram.types import CallbackQuery, Message


def _user_id(event: Message | CallbackQuery) -> int | None:
    return event.from_user.id if event.from_user is not None else None


async def is_teacher(event: Message | CallbackQuery, teacher_ids: frozenset[int]) -> bool:
    """Xabar ustozdan kelganmi (`teacher_ids` dispatcher workflow_data'dan)."""
    return _user_id(event) in teacher_ids


async def is_not_teacher(event: Message | CallbackQuery, teacher_ids: frozenset[int]) -> bool:
    """Xabar ustozdan emasmi."""
    return not await is_teacher(event, teacher_ids)
