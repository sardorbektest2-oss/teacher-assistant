"""Savol sessiyasi modellari: sessiya, savol, qatnaşçi, javob."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import BigInteger, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import utcnow
from app.core.db import Base, UtcDateTime, enum_column


class Difficulty(StrEnum):
    """Savol darajasi."""

    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


DIFFICULTY_LABELS = {Difficulty.EASY: "oson", Difficulty.MEDIUM: "örta", Difficulty.HARD: "qiyin"}


class QuizStatus(StrEnum):
    """Sessiya holati: draft → active → closed (yoki cancelled)."""

    DRAFT = "draft"
    ACTIVE = "active"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class ParticipantStatus(StrEnum):
    """Öquvçining sessiyadagi holati."""

    IN_PROGRESS = "in_progress"
    DONE = "done"
    UNREACHABLE = "unreachable"


class GradingStatus(StrEnum):
    """Javobni baholaş holati."""

    PENDING = "pending"
    GRADED = "graded"
    FAILED = "failed"


class QuizSession(Base):
    """Ustozning bitta buyruği böyiça savol sessiyasi."""

    __tablename__ = "quiz_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int | None] = mapped_column(ForeignKey("groups.id", ondelete="SET NULL"))
    # Körsatiş uçun nom nusxasi: guruh keyin öçirilsa ham saqlanadi
    audience: Mapped[str] = mapped_column(String(64), default="")
    teacher_chat_id: Mapped[int] = mapped_column(BigInteger)
    teacher_command: Mapped[str] = mapped_column(Text)
    topic: Mapped[str] = mapped_column(String(200))
    difficulty: Mapped[Difficulty] = mapped_column(enum_column(Difficulty))
    questions_per_student: Mapped[int]
    status: Mapped[QuizStatus] = mapped_column(
        enum_column(QuizStatus), default=QuizStatus.DRAFT, index=True
    )
    model: Mapped[str] = mapped_column(String(100))
    progress_message_id: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow, index=True)
    started_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    closed_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class Question(Base):
    """Bitta öquvçiga tuzilgan savol."""

    __tablename__ = "questions"
    __table_args__ = (UniqueConstraint("session_id", "student_id", "position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("quiz_sessions.id", ondelete="CASCADE"), index=True
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int]
    subtopic: Mapped[str] = mapped_column(String(200))
    text: Mapped[str] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class SessionParticipant(Base):
    """Sessiyadagi öquvçi va u qaysi savolda turgani."""

    __tablename__ = "session_participants"
    __table_args__ = (UniqueConstraint("session_id", "student_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("quiz_sessions.id", ondelete="CASCADE"), index=True
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    current_position: Mapped[int] = mapped_column(default=1)
    status: Mapped[ParticipantStatus] = mapped_column(
        enum_column(ParticipantStatus), default=ParticipantStatus.IN_PROGRESS
    )
    started_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class Answer(Base):
    """Öquvçining javobi va AI bahosi (bitta savolga bitta javob)."""

    __tablename__ = "answers"

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), unique=True
    )
    text: Mapped[str] = mapped_column(Text)
    score: Mapped[int | None]
    feedback: Mapped[str | None] = mapped_column(Text)
    grading_status: Mapped[GradingStatus] = mapped_column(
        enum_column(GradingStatus), default=GradingStatus.PENDING
    )
    answered_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow, index=True)
    graded_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
