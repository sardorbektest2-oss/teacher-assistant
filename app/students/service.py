"""Öquvçi va guruh biznes qoidalari (DB orqali)."""

from dataclasses import dataclass

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.uzbek import normalize_uz
from app.students.models import (
    DEFAULT_GROUP_NAME,
    GROUP_NAME_MAX_LENGTH,
    NAME_MAX_LENGTH,
    Group,
    Student,
)

MIN_NAME_LENGTH = 2


class StudentsError(Exception):
    """Foydalanuvçiga körsatiladigan xato (xabar özbekça)."""


class InvalidNameError(StudentsError):
    """Ism yoki guruh nomi qoidaga mos emas."""


class GroupNameTakenError(StudentsError):
    """Bu nomli guruh bor."""


class NotFoundError(StudentsError):
    """Guruh yoki öquvçi topilmadi."""


class DefaultGroupError(StudentsError):
    """Asosiy guruhni öçirib bölmaydi."""


@dataclass(frozen=True, slots=True)
class GroupSummary:
    """Guruh va undagi öquvçilar soni."""

    id: int
    name: str
    is_default: bool
    students: int


def _clean(text: str, max_length: int, what: str) -> str:
    value = " ".join(text.split())
    if value.startswith("/"):
        raise InvalidNameError(f'{what} "/" bilan boşlanmasin.')
    if not MIN_NAME_LENGTH <= len(value) <= max_length:
        raise InvalidNameError(f"{what} {MIN_NAME_LENGTH}–{max_length} belgi bölsin.")
    if not any(char.isalpha() for char in value):
        raise InvalidNameError(f"{what} kamida bitta harfdan iborat bölsin.")
    return value


def clean_full_name(text: str) -> str:
    """Öquvçi ismini tozalaydi va tekşiradi.

    Raises:
        InvalidNameError: Ism qisqa, uzun yoki harfsiz bölsa.
    """
    return _clean(text, NAME_MAX_LENGTH, "Ism")


def clean_group_name(text: str) -> str:
    """Guruh nomini tozalaydi va tekşiradi.

    Raises:
        InvalidNameError: Nom qoidaga mos bölmasa.
    """
    return _clean(text, GROUP_NAME_MAX_LENGTH, "Guruh nomi")


async def ensure_default_group(session: AsyncSession) -> Group:
    """ "Umumiy" guruhni qaytaradi, yöq bölsa yaratadi."""
    group = await session.scalar(select(Group).where(Group.is_default.is_(True)))
    if group is None:
        group = Group(name=DEFAULT_GROUP_NAME, is_default=True)
        session.add(group)
        await session.commit()
    return group


async def get_student_by_telegram_id(session: AsyncSession, telegram_id: int) -> Student | None:
    """Telegram ID böyiça öquvçini topadi."""
    return await session.scalar(select(Student).where(Student.telegram_id == telegram_id))


async def register_student(session: AsyncSession, telegram_id: int, full_name: str) -> Student:
    """Yangi öquvçini "Umumiy" guruhga qöşadi yoki mavjudining ismini yangilaydi.

    Raises:
        InvalidNameError: Ism notöğri bölsa.
    """
    name = clean_full_name(full_name)
    student = await get_student_by_telegram_id(session, telegram_id)
    if student is None:
        group = await ensure_default_group(session)
        student = Student(
            telegram_id=telegram_id, group_id=group.id, full_name=name, name_search=""
        )
        session.add(student)
    student.full_name = name
    student.name_search = normalize_uz(name)
    await session.commit()
    return student


async def list_groups(session: AsyncSession) -> list[GroupSummary]:
    """Barça guruhlar, öquvçilar soni bilan ("Umumiy" birinçi)."""
    rows = await session.execute(
        select(Group.id, Group.name, Group.is_default, func.count(Student.id))
        .outerjoin(Student, Student.group_id == Group.id)
        .group_by(Group.id)
        .order_by(Group.is_default.desc(), Group.name)
    )
    return [GroupSummary(id=r[0], name=r[1], is_default=r[2], students=r[3]) for r in rows]


async def _get_group(session: AsyncSession, group_id: int) -> Group:
    group = await session.get(Group, group_id)
    if group is None:
        raise NotFoundError("Guruh topilmadi.")
    return group


async def _ensure_name_free(session: AsyncSession, name: str, except_id: int | None) -> None:
    wanted = normalize_uz(name)
    for group in await session.scalars(select(Group)):
        if group.id != except_id and normalize_uz(group.name) == wanted:
            raise GroupNameTakenError(f'"{group.name}" nomli guruh allaqaçon bor.')


async def create_group(session: AsyncSession, name: str) -> Group:
    """Yangi guruh yaratadi.

    Raises:
        InvalidNameError: Nom notöğri bölsa.
        GroupNameTakenError: Bu nom band bölsa.
    """
    clean = clean_group_name(name)
    await _ensure_name_free(session, clean, except_id=None)
    group = Group(name=clean)
    session.add(group)
    await session.commit()
    return group


async def rename_group(session: AsyncSession, group_id: int, name: str) -> Group:
    """Guruh nomini özgartiradi.

    Raises:
        NotFoundError, InvalidNameError, GroupNameTakenError.
    """
    group = await _get_group(session, group_id)
    clean = clean_group_name(name)
    await _ensure_name_free(session, clean, except_id=group.id)
    group.name = clean
    await session.commit()
    return group


async def delete_group(session: AsyncSession, group_id: int) -> None:
    """Guruhni öçiradi; öquvçilari "Umumiy"ga qaytadi.

    Raises:
        NotFoundError: Guruh yöq bölsa.
        DefaultGroupError: "Umumiy" guruhni öçirib bölmaydi.
    """
    group = await _get_group(session, group_id)
    if group.is_default:
        raise DefaultGroupError("Asosiy guruhni öçirib bölmaydi.")
    default = await ensure_default_group(session)
    await session.execute(
        update(Student).where(Student.group_id == group.id).values(group_id=default.id)
    )
    await session.delete(group)
    await session.commit()


async def move_student(session: AsyncSession, student_id: int, group_id: int) -> Student:
    """Öquvçini boşqa guruhga ötkazadi.

    Raises:
        NotFoundError: Öquvçi yoki guruh yöq bölsa.
    """
    student = await session.get(Student, student_id)
    if student is None:
        raise NotFoundError("Öquvçi topilmadi.")
    await _get_group(session, group_id)
    student.group_id = group_id
    await session.commit()
    return student


async def find_group_by_name(session: AsyncSession, name: str) -> Group | None:
    """Guruhni nomi böyiça topadi (yozuv farqlari hisobga olinmaydi)."""
    wanted = normalize_uz(name)
    for group in await session.scalars(select(Group)):
        if normalize_uz(group.name) == wanted:
            return group
    return None


async def students_for_quiz(session: AsyncSession, group_id: int | None) -> list[Student]:
    """Savol yuboriladigan öquvçilar: guruh böyiça yoki hammasi (`None`)."""
    query = select(Student).order_by(Student.id)
    if group_id is not None:
        query = query.where(Student.group_id == group_id)
    return list(await session.scalars(query))
