"""Guruh va öquvçi modellari."""

from datetime import datetime

from sqlalchemy import BigInteger, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.clock import utcnow
from app.core.db import Base, UtcDateTime

DEFAULT_GROUP_NAME = "Umumiy"
NAME_MAX_LENGTH = 100
GROUP_NAME_MAX_LENGTH = 64


class Group(Base):
    """Öquvçilar guruhi; bitta `is_default` guruh ("Umumiy") doim bor."""

    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(GROUP_NAME_MAX_LENGTH), unique=True)
    is_default: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)


class Student(Base):
    """Botda röyxatdan ötgan öquvçi."""

    __tablename__ = "students"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    full_name: Mapped[str] = mapped_column(String(NAME_MAX_LENGTH))
    # Qidiruv uçun normallaştirilgan ism (normalize_uz)
    name_search: Mapped[str] = mapped_column(String(NAME_MAX_LENGTH), index=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id", ondelete="RESTRICT"), index=True)
    joined_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)

    group: Mapped[Group] = relationship(lazy="raise")
