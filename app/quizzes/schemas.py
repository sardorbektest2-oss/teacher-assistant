"""AI javob schema'lari (structured output) va içki domen tiplari."""

from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field

from app.quizzes.models import Difficulty


class _Strict(BaseModel):
    # Strict JSON schema: ortiqça maydon taqiqlangan
    model_config = ConfigDict(extra="forbid")


class ParsedCommand(_Strict):
    """Ustoz buyruğining tahlili."""

    is_quiz_request: bool
    topic: str
    difficulty: Difficulty
    questions_per_student: int
    group_name: str | None


class SubtopicPlan(_Strict):
    """Takrorlanmaydigan kiçik mavzular."""

    subtopics: list[str]


class StudentQuestionSet(_Strict):
    """Paketdagi bitta öquvçining savollari (`student` — 1 dan boşlanadigan tartib raqami)."""

    student: int
    questions: list[str]


class QuestionBatch(_Strict):
    """Bir neçta öquvçi uçun savollar paketi."""

    items: list[StudentQuestionSet]


class Grade(_Strict):
    """Javob bahosi."""

    score: int = Field(ge=0, le=10)
    feedback: str


@dataclass(frozen=True, slots=True)
class QuizSpec:
    """Savol tuziş parametrlari."""

    topic: str
    difficulty: Difficulty
    per_student: int


@dataclass(frozen=True, slots=True)
class GeneratedQuestion:
    """Tayyor savol."""

    subtopic: str
    text: str


@dataclass(frozen=True, slots=True)
class GradingInput:
    """Baholaş uçun kerakli ma'lumot."""

    topic: str
    difficulty: Difficulty
    question: str
    answer: str
