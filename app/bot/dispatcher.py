"""Dispatcher yiğiş: feature router'lari va ularga kerakli boğliqliklar."""

from dataclasses import dataclass

from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from app.quizzes import QuizDeps
from app.quizzes import create_bot_router as create_quizzes_router
from app.students import create_bot_router as create_students_router


@dataclass(frozen=True, slots=True)
class BotContext:
    """Handler'larga workflow_data orqali beriladigan qiymatlar."""

    quiz_deps: QuizDeps
    teacher_ids: frozenset[int]
    dashboard_url: str


def build_dispatcher(context: BotContext) -> Dispatcher:
    """Dispatcher yaratadi.

    Args:
        context: Sessiya resurslari, ustoz ID'lari va dashboard manzili.

    Returns:
        Router'lari ulangan dispatcher (röyxatdan ötiş birinçi).
    """
    dispatcher = Dispatcher(
        storage=MemoryStorage(),
        db=context.quiz_deps.db,
        quiz_deps=context.quiz_deps,
        teacher_ids=context.teacher_ids,
        dashboard_url=context.dashboard_url,
    )
    dispatcher.include_router(create_students_router())
    dispatcher.include_router(create_quizzes_router())
    return dispatcher
