"""Vaqt yordamçisi: hamma joyda timezone'li UTC."""

from datetime import UTC, datetime


def utcnow() -> datetime:
    """Hozirgi vaqt, UTC (timezone bilan)."""
    return datetime.now(UTC)
