"""Dashboard API javob schema'lari."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

SortField = Literal["name", "avg_score", "answers", "last_activity"]
SortOrder = Literal["asc", "desc"]


class Kpis(BaseModel):
    """Asosiy körsatkiçlar."""

    students: int
    sessions: int
    avg_score: float | None
    answer_rate: float | None


class TrendPoint(BaseModel):
    """Bitta sessiyaning örtaça bali."""

    session_id: int
    date: datetime
    topic: str
    avg_score: float | None


class TopicStat(BaseModel):
    """Mavzu böyiça örtaça ball."""

    topic: str
    avg_score: float | None
    answers: int


class DifficultyStat(BaseModel):
    """Daraja böyiça sessiyalar soni."""

    difficulty: str
    label: str
    sessions: int


class TopStudent(BaseModel):
    """Eng yaxşi öquvçi."""

    id: int
    name: str
    avg_score: float
    answers: int


class Overview(BaseModel):
    """Umumiy bölim."""

    kpis: Kpis
    trend: list[TrendPoint]
    by_topic: list[TopicStat]
    by_difficulty: list[DifficultyStat]
    top_students: list[TopStudent]


class StudentRow(BaseModel):
    """Öquvçilar jadvali qatori."""

    id: int
    full_name: str
    group_id: int
    group_name: str
    answers: int
    avg_score: float | None
    last_activity: datetime | None
    joined_at: datetime


class StudentPage(BaseModel):
    """Öquvçilar sahifasi."""

    items: list[StudentRow]
    total: int
    page: int
    size: int


class StudentAnswer(BaseModel):
    """Öquvçining bitta javobi."""

    session_id: int
    topic: str
    difficulty: str
    question: str
    answer: str
    score: int | None
    feedback: str | None
    grading_status: str
    answered_at: datetime


class StudentDetail(BaseModel):
    """Öquvçi va uning javoblari."""

    student: StudentRow
    answers: list[StudentAnswer]


class SessionRow(BaseModel):
    """Sessiyalar jadvali qatori."""

    id: int
    topic: str
    difficulty: str
    audience: str
    status: str
    started_at: datetime | None
    participants: int
    finished: int
    answers: int
    avg_score: float | None


class SessionPage(BaseModel):
    """Sessiyalar sahifasi."""

    items: list[SessionRow]
    total: int
    page: int
    size: int


class QuestionResult(BaseModel):
    """Savol va unga javob."""

    position: int
    subtopic: str
    text: str
    answer: str | None
    score: int | None
    feedback: str | None
    grading_status: str | None


class ParticipantResult(BaseModel):
    """Sessiyadagi öquvçi natijasi."""

    student_id: int
    name: str
    status: str
    score: int
    max_score: int
    questions: list[QuestionResult]


class SessionDetail(BaseModel):
    """Sessiya tafsiloti."""

    session: SessionRow
    command: str
    participants: list[ParticipantResult]
