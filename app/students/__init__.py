"""Öquvçilar va guruhlar: röyxatdan ötiş, ustozni taniş, sozlamalar API."""

from app.students.filters import is_not_teacher, is_teacher
from app.students.handlers import create_bot_router
from app.students.models import DEFAULT_GROUP_NAME, Group, Student
from app.students.router import router as api_router
from app.students.service import (
    ensure_default_group,
    find_group_by_name,
    get_student_by_telegram_id,
    list_groups,
    students_for_quiz,
)

__all__ = [
    "DEFAULT_GROUP_NAME",
    "Group",
    "Student",
    "api_router",
    "create_bot_router",
    "ensure_default_group",
    "find_group_by_name",
    "get_student_by_telegram_id",
    "is_not_teacher",
    "is_teacher",
    "list_groups",
    "students_for_quiz",
]
