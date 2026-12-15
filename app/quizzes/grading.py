"""Öquvçi javobini AI bilan baholaş."""

from app.core.uzbek import to_new_alphabet
from app.llm import OpenRouterClient
from app.quizzes.prompts import grade_request
from app.quizzes.schemas import Grade, GradingInput


async def grade_answer(llm: OpenRouterClient, item: GradingInput) -> Grade:
    """Javobga 0–10 ball va qisqa izoh qöyadi.

    Args:
        llm: AI klient.
        item: Mavzu, daraja, savol va javob.

    Returns:
        Baho; izoh yangi alifboda.

    Raises:
        LLMError: AI javob bermasa yoki notöğri format qaytarsa.
    """
    grade = await llm.complete_json(grade_request(item), Grade)
    return Grade(score=grade.score, feedback=to_new_alphabet(grade.feedback.strip()))
