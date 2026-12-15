"""Dashboard öqiş API: umumiy statistika, öquvçilar, sessiyalar."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.core.db import DbSession
from app.stats.overview import build_overview
from app.stats.schemas import (
    Overview,
    SessionDetail,
    SessionPage,
    SortField,
    SortOrder,
    StudentDetail,
    StudentPage,
)
from app.stats.scope import StatsFilter
from app.stats.sessions import session_detail, session_page
from app.stats.students import student_detail, student_page

router = APIRouter(prefix="/api", tags=["stats"])

GroupFilter = Annotated[int | None, Query(ge=1)]
PageNumber = Annotated[int, Query(ge=1)]
PageSize = Annotated[int, Query(ge=1, le=100)]


@router.get("/stats/overview")
async def get_overview(
    session: DbSession,
    group_id: GroupFilter = None,
    days: Annotated[int | None, Query(ge=1, le=366)] = None,
) -> Overview:
    """Umumiy bölim: KPI, trend, mavzular, darajalar, eng yaxşi öquvçilar."""
    return await build_overview(session, StatsFilter(group_id=group_id, days=days))


@router.get("/students")
async def get_students(  # noqa: PLR0913 — FastAPI query parametrlari
    session: DbSession,
    group_id: GroupFilter = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    sort: SortField = "name",
    order: SortOrder = "asc",
    page: PageNumber = 1,
    size: PageSize = 20,
) -> StudentPage:
    """Öquvçilar jadvali (qidiruv, saralaş, sahifalaş)."""
    return await student_page(session, (group_id, search), (sort, order), (page, size))


@router.get("/students/{student_id}")
async def get_student(student_id: int, session: DbSession) -> StudentDetail:
    """Öquvçi va uning javoblari."""
    found = await student_detail(session, student_id)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Öquvçi topilmadi.")
    row, answers = found
    return StudentDetail(student=row, answers=answers)


@router.get("/sessions")
async def get_sessions(
    session: DbSession,
    group_id: GroupFilter = None,
    page: PageNumber = 1,
    size: PageSize = 20,
) -> SessionPage:
    """Yuborilgan sessiyalar."""
    return await session_page(session, group_id, (page, size))


@router.get("/sessions/{session_id}")
async def get_session(session_id: int, session: DbSession) -> SessionDetail:
    """Sessiya tafsiloti."""
    detail = await session_detail(session, session_id)
    if detail is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Sessiya topilmadi.")
    return detail
