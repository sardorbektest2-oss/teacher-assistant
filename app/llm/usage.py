"""`llm_calls` jadvali: har AI çaqiruvining token, narx va vaqti."""

import logging
from datetime import datetime

from sqlalchemy import Float, String
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import utcnow
from app.core.db import Base, SessionFactory, UtcDateTime
from app.llm.client import CallRecord

logger = logging.getLogger(__name__)


class LLMCall(Base):
    """Bitta AI çaqiruvi."""

    __tablename__ = "llm_calls"

    id: Mapped[int] = mapped_column(primary_key=True)
    purpose: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(100))
    ok: Mapped[bool]
    latency_ms: Mapped[int]
    prompt_tokens: Mapped[int]
    completion_tokens: Mapped[int]
    cost_usd: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)


class DbUsageRecorder:
    """Çaqiruvlarni DB'ga yozadi; yozib bölmasa asosiy işni töxtatmaydi (faqat log)."""

    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    async def __call__(self, record: CallRecord) -> None:
        """Bitta yozuvni saqlaydi."""
        try:
            async with self._session_factory() as session:
                session.add(
                    LLMCall(
                        purpose=record.purpose,
                        model=record.model,
                        ok=record.ok,
                        latency_ms=record.latency_ms,
                        prompt_tokens=record.prompt_tokens,
                        completion_tokens=record.completion_tokens,
                        cost_usd=record.cost_usd,
                    )
                )
                await session.commit()
        except SQLAlchemyError:
            logger.exception("Could not store LLM usage record (purpose=%s)", record.purpose)
