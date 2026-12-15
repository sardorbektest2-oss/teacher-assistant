"""Buyruq tahlili va har öquvçiga alohida savollar generatsiyasi."""

import asyncio
import logging
from collections import Counter

from app.core.uzbek import normalize_uz, to_new_alphabet
from app.llm import OpenRouterClient
from app.quizzes.prompts import parse_request, questions_request, subtopics_request
from app.quizzes.schemas import (
    GeneratedQuestion,
    ParsedCommand,
    QuestionBatch,
    QuizSpec,
    SubtopicPlan,
)

logger = logging.getLogger(__name__)

MAX_PER_STUDENT = 10
MAX_SUBTOPICS = 100
BATCH_SIZE = 5
BATCH_ATTEMPTS = 2


class GenerationError(Exception):
    """AI kerakli miqdorda savol qaytarmadi."""


async def parse_command(
    llm: OpenRouterClient, command: str, group_names: list[str]
) -> ParsedCommand:
    """Ustoz buyruğini tahlil qiladi.

    Args:
        llm: AI klient.
        command: Ustozning xom matni.
        group_names: Mavjud guruh nomlari (moslaştiriş uçun).

    Returns:
        Tahlil; son 1..10 oraliğiga keltiriladi, matnlar yangi alifboda.

    Raises:
        LLMError: AI javob bermasa.
    """
    parsed = await llm.complete_json(parse_request(command, group_names), ParsedCommand)
    return parsed.model_copy(
        update={
            "topic": to_new_alphabet(parsed.topic.strip()),
            "questions_per_student": max(1, min(MAX_PER_STUDENT, parsed.questions_per_student)),
        }
    )


def _assign(subtopics: list[str], students: int, per_student: int) -> list[list[str]]:
    # Öquvçi i: subtopics[i*N .. i*N+N-1] (aylanma) — mavzular yetsa hammaga har xil
    total = len(subtopics)
    return [
        [subtopics[(index * per_student + offset) % total] for offset in range(per_student)]
        for index in range(students)
    ]


def _unique(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        key = normalize_uz(item)
        if item and key not in seen:
            seen.add(key)
            result.append(item)
    return result


async def _plan_subtopics(llm: OpenRouterClient, spec: QuizSpec, count: int) -> list[str]:
    plan = await llm.complete_json(subtopics_request(spec, count), SubtopicPlan)
    subtopics = _unique([to_new_alphabet(s.strip()) for s in plan.subtopics])
    if not subtopics:
        raise GenerationError("model returned no subtopics")
    return subtopics


async def _generate_batch(
    llm: OpenRouterClient, spec: QuizSpec, assignments: list[list[str]], avoid: list[str]
) -> list[list[str]]:
    for attempt in range(1, BATCH_ATTEMPTS + 1):
        batch = await llm.complete_json(questions_request(spec, assignments, avoid), QuestionBatch)
        by_student = {
            item.student: [q.strip() for q in item.questions if q.strip()] for item in batch.items
        }
        result = [by_student.get(index, []) for index in range(1, len(assignments) + 1)]
        if all(len(questions) >= spec.per_student for questions in result):
            return [[to_new_alphabet(q) for q in qs[: spec.per_student]] for qs in result]
        logger.warning("Question batch is incomplete (attempt %d/%d)", attempt, BATCH_ATTEMPTS)
    raise GenerationError("model did not return enough questions")


def _duplicated_students(questions: list[list[str]]) -> list[int]:
    counts = Counter(normalize_uz(q) for qs in questions for q in qs)
    return [i for i, qs in enumerate(questions) if any(counts[normalize_uz(q)] > 1 for q in qs)]


async def generate_questions(
    llm: OpenRouterClient, spec: QuizSpec, student_ids: list[int]
) -> dict[int, list[GeneratedQuestion]]:
    """Har öquvçiga `spec.per_student` ta alohida savol tuzadi.

    Args:
        llm: AI klient.
        spec: Mavzu, daraja va son.
        student_ids: Öquvçilar (DB id).

    Returns:
        `student_id → savollar` (tartib böyiça).

    Raises:
        GenerationError: AI yetarli savol bermasa.
        LLMError: AI javob bermasa.
    """
    count = min(len(student_ids) * spec.per_student, MAX_SUBTOPICS)
    subtopics = await _plan_subtopics(llm, spec, max(count, spec.per_student))
    assignments = _assign(subtopics, len(student_ids), spec.per_student)
    chunks = [
        range(i, min(i + BATCH_SIZE, len(student_ids)))
        for i in range(0, len(student_ids), BATCH_SIZE)
    ]
    results = await asyncio.gather(
        *(_generate_batch(llm, spec, [assignments[i] for i in chunk], []) for chunk in chunks)
    )
    questions = [qs for batch in results for qs in batch]
    duplicated = _duplicated_students(questions)
    if duplicated:
        # Takrorlangan savolli öquvçilarga bir marta qayta tuzamiz, boşqa savollarni körsatib
        logger.info("Regenerating questions for %d students with duplicates", len(duplicated))
        others = [q for i, qs in enumerate(questions) if i not in duplicated for q in qs]
        fixed = await _generate_batch(llm, spec, [assignments[i] for i in duplicated], others[:60])
        for index, new in zip(duplicated, fixed, strict=True):
            questions[index] = new
    return {
        student_id: [
            GeneratedQuestion(subtopic=assignments[i][j], text=text)
            for j, text in enumerate(questions[i])
        ]
        for i, student_id in enumerate(student_ids)
    }
