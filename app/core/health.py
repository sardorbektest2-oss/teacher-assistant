"""Health endpoint: DB va bot holati, build id."""

import logging
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import __build_id__
from app.core.db import DbSession

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])

ComponentStatus = Literal["ok", "error", "disabled"]


class HealthOut(BaseModel):
    """Health javobi."""

    status: Literal["ok", "degraded"]
    database: ComponentStatus
    bot: ComponentStatus
    bot_error: str | None
    build: str


@router.get("/api/health")
async def health(request: Request, session: DbSession) -> HealthOut:
    """Ilova holatini qaytaradi."""
    database: ComponentStatus = "ok"
    try:
        await session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("Health check: database is not reachable")
        database = "error"
    bot: ComponentStatus = request.app.state.bot_status
    bot_error: str | None = request.app.state.bot_error
    ok = database == "ok" and bot != "error"
    return HealthOut(
        status="ok" if ok else "degraded",
        database=database,
        bot=bot,
        bot_error=bot_error,
        build=__build_id__,
    )
