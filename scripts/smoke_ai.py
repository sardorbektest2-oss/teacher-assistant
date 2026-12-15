"""Haqiqiy OpenRouter bilan qisqa sinov (~$0.001): buyruq tahlili, 1 öquvçiga 2 savol, bitta baho.

Darsdan oldin model özbekça yaxşi yozayotganini tekşiriş uçun: `uv run poe smoke-ai`.
"""

import asyncio
import logging
import sys

import httpx

from app.core.config import ConfigError, load_settings
from app.llm import LLMConfig, LLMError, OpenRouterClient
from app.quizzes.generation import GenerationError, generate_questions, parse_command
from app.quizzes.grading import grade_answer
from app.quizzes.schemas import GradingInput, QuizSpec

COMMAND = "Öquvçilarga Prompt Engineeringdan 2 tadan oson savol bering"
SAMPLE_ANSWER = (
    "Prompt — bu AI modelga beriladigan körsatma. Yaxşi prompt aniq vazifa, kontekst "
    "va kutilgan format körinişini öz içiga oladi."
)

logger = logging.getLogger("smoke_ai")


async def run() -> None:
    """Uç bosqiçli sinovni bajaradi va natijani log'ga yozadi."""
    settings = load_settings()
    config = LLMConfig(
        api_key=settings.openrouter_api_key,
        model=settings.openrouter_model,
        base_url=settings.openrouter_base_url,
    )
    async with httpx.AsyncClient() as http:
        llm = OpenRouterClient(config, http)
        parsed = await parse_command(llm, COMMAND, ["Umumiy"])
        logger.info("Model: %s", settings.openrouter_model)
        logger.info("Parsed command: %s", parsed.model_dump())
        spec = QuizSpec(parsed.topic or "Prompt Engineering", parsed.difficulty, 2)
        questions = (await generate_questions(llm, spec, [1]))[1]
        for item in questions:
            logger.info("Question [%s]: %s", item.subtopic, item.text)
        grade = await grade_answer(
            llm, GradingInput(spec.topic, spec.difficulty, questions[0].text, SAMPLE_ANSWER)
        )
        logger.info("Grade: %s/10 — %s", grade.score, grade.feedback)


def main() -> None:
    """Sinovni işga tuşiradi; xato bölsa sababini aytib, 1 kod bilan çiqadi."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        asyncio.run(run())
    except ConfigError as error:
        sys.exit(str(error))
    except (LLMError, GenerationError) as error:
        sys.exit(
            f"AI smoke test failed: {error}\nCheck OPENROUTER_API_KEY and your OpenRouter balance."
        )


if __name__ == "__main__":
    main()
