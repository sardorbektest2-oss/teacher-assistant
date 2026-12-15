"""Dashboard sozlamalari API: guruhlar va öquvçini guruhga ötkaziş."""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.core.db import DbSession
from app.students.service import (
    DefaultGroupError,
    GroupNameTakenError,
    InvalidNameError,
    NotFoundError,
    StudentsError,
    create_group,
    delete_group,
    list_groups,
    move_student,
    rename_group,
)

router = APIRouter(prefix="/api", tags=["settings"])


class GroupOut(BaseModel):
    """Guruh va öquvçilar soni."""

    id: int
    name: str
    is_default: bool
    students: int


class GroupIn(BaseModel):
    """Guruh yaratiş yoki nomini özgartiriş."""

    name: str = Field(min_length=1, max_length=200)


class StudentGroupIn(BaseModel):
    """Öquvçini guruhga ötkaziş."""

    group_id: int


class StudentGroupOut(BaseModel):
    """Ötkazilgan öquvçi."""

    id: int
    group_id: int


def _to_http(error: StudentsError) -> HTTPException:
    codes: dict[type[StudentsError], int] = {
        NotFoundError: status.HTTP_404_NOT_FOUND,
        GroupNameTakenError: status.HTTP_409_CONFLICT,
        DefaultGroupError: status.HTTP_409_CONFLICT,
        InvalidNameError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    }
    return HTTPException(codes.get(type(error), status.HTTP_400_BAD_REQUEST), detail=str(error))


async def _summary(session: DbSession, group_id: int) -> GroupOut:
    for group in await list_groups(session):
        if group.id == group_id:
            return _out(group)
    raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Guruh topilmadi.")


def _out(group: object) -> GroupOut:
    return GroupOut.model_validate(group, from_attributes=True)


@router.get("/groups")
async def get_groups(session: DbSession) -> list[GroupOut]:
    """Barça guruhlar."""
    return [_out(group) for group in await list_groups(session)]


@router.post("/groups", status_code=status.HTTP_201_CREATED)
async def post_group(body: GroupIn, session: DbSession) -> GroupOut:
    """Yangi guruh."""
    try:
        group = await create_group(session, body.name)
    except StudentsError as error:
        raise _to_http(error) from error
    return await _summary(session, group.id)


@router.patch("/groups/{group_id}")
async def patch_group(group_id: int, body: GroupIn, session: DbSession) -> GroupOut:
    """Guruh nomini özgartiriş."""
    try:
        group = await rename_group(session, group_id, body.name)
    except StudentsError as error:
        raise _to_http(error) from error
    return await _summary(session, group.id)


@router.delete("/groups/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_group(group_id: int, session: DbSession) -> None:
    """Guruhni öçiriş (öquvçilar "Umumiy"ga qaytadi)."""
    try:
        await delete_group(session, group_id)
    except StudentsError as error:
        raise _to_http(error) from error


@router.patch("/students/{student_id}")
async def patch_student(
    student_id: int, body: StudentGroupIn, session: DbSession
) -> StudentGroupOut:
    """Öquvçini boşqa guruhga ötkaziş."""
    try:
        student = await move_student(session, student_id, body.group_id)
    except StudentsError as error:
        raise _to_http(error) from error
    return StudentGroupOut(id=student.id, group_id=student.group_id)
