"""Dashboard öqiş API: hisoblar, filtrlar, qidiruv, sahifalaş."""

import httpx
import pytest

from app.core.db import SessionFactory
from app.quizzes import Difficulty
from app.quizzes.answers import Rejection, accept_answer, advance, save_grade
from app.quizzes.schemas import GeneratedQuestion, Grade
from app.quizzes.service import DraftInput, activate, create_draft, replace_questions, set_audience
from app.students.service import create_group, move_student, register_student

pytestmark = pytest.mark.anyio


def _draft(topic: str) -> DraftInput:
    return DraftInput(
        teacher_chat_id=1000,
        command=f"{topic} haqida savol bering",
        topic=topic,
        difficulty=Difficulty.EASY,
        per_student=2,
        model="test/model",
    )


@pytest.fixture
async def seeded(db: SessionFactory) -> dict[str, int]:
    """Ali: 8 va 6 ball (tugatdi), Shavkat (PE-1): 4 ball (bitta javob)."""
    async with db() as session:
        ali = await register_student(session, 1, "Ali Valiyev")
        shavkat = await register_student(session, 2, "Shavkat Ergashev")
        group = await create_group(session, "PE-1")
        await move_student(session, shavkat.id, group.id)
        quiz = await create_draft(session, _draft("Few-shot"))
        await set_audience(session, quiz.id, None, "Hammaga")
        await replace_questions(
            session,
            quiz.id,
            {
                ali.id: [GeneratedQuestion("a", "Q1?"), GeneratedQuestion("b", "Q2?")],
                shavkat.id: [GeneratedQuestion("c", "Q3?"), GeneratedQuestion("d", "Q4?")],
            },
        )
        await activate(session, quiz.id)
        # Röyxatda körinmasligi kerak bölgan draft
        await create_draft(session, _draft("Draft"))
    for telegram_id, score in [(1, 8), (1, 6), (2, 4)]:
        async with db() as session:
            accepted = await accept_answer(session, telegram_id, f"javob {score}")
            assert not isinstance(accepted, Rejection)
            await save_grade(session, accepted.answer_id, Grade(score=score, feedback="Yaxşi"))
            await advance(session, accepted)
    return {"ali": ali.id, "shavkat": shavkat.id, "group": group.id, "quiz": quiz.id}


async def test_overview_numbers(api: httpx.AsyncClient, seeded: dict[str, int]) -> None:
    body = (await api.get("/api/stats/overview")).json()

    assert body["kpis"] == {"students": 2, "sessions": 1, "avg_score": 6.0, "answer_rate": 0.75}
    assert [p["avg_score"] for p in body["trend"]] == [6.0]
    assert body["by_topic"] == [{"topic": "Few-shot", "avg_score": 6.0, "answers": 3}]
    assert body["by_difficulty"] == [{"difficulty": "easy", "label": "oson", "sessions": 1}]
    assert [(s["name"], s["avg_score"]) for s in body["top_students"]] == [
        ("Ali Valiyev", 7.0),
        ("Shavkat Ergashev", 4.0),
    ]


async def test_overview_group_and_range_filters(
    api: httpx.AsyncClient, seeded: dict[str, int]
) -> None:
    group = (await api.get(f"/api/stats/overview?group_id={seeded['group']}&days=7")).json()

    assert group["kpis"] == {"students": 1, "sessions": 1, "avg_score": 4.0, "answer_rate": 0.5}
    assert (await api.get("/api/stats/overview?days=0")).status_code == 422


async def test_empty_overview(api: httpx.AsyncClient) -> None:
    body = (await api.get("/api/stats/overview")).json()

    assert body["kpis"] == {"students": 0, "sessions": 0, "avg_score": None, "answer_rate": None}
    assert body["trend"] == body["by_topic"] == body["top_students"] == []


async def test_students_sorted_and_searched(api: httpx.AsyncClient, seeded: dict[str, int]) -> None:
    by_score = (await api.get("/api/students?sort=avg_score&order=desc")).json()
    assert [s["full_name"] for s in by_score["items"]] == ["Ali Valiyev", "Shavkat Ergashev"]
    assert by_score["items"][0]["answers"] == 2
    assert by_score["total"] == 2

    # Eski va yangi alifbo bilan qidiruv bir xil natija beradi
    for query in ("şavkat", "SHAVKAT", "ergaş"):
        found = (await api.get("/api/students", params={"search": query})).json()
        assert [s["full_name"] for s in found["items"]] == ["Shavkat Ergashev"], query

    page = (await api.get("/api/students?size=1&page=2")).json()
    assert page["total"] == 2
    assert [s["full_name"] for s in page["items"]] == ["Shavkat Ergashev"]


async def test_student_detail(api: httpx.AsyncClient, seeded: dict[str, int]) -> None:
    body = (await api.get(f"/api/students/{seeded['ali']}")).json()

    assert body["student"]["group_name"] == "Umumiy"
    assert [a["score"] for a in body["answers"]] == [6, 8]
    assert body["answers"][0]["topic"] == "Few-shot"
    assert (await api.get("/api/students/999")).status_code == 404


async def test_sessions_list_hides_drafts(api: httpx.AsyncClient, seeded: dict[str, int]) -> None:
    body = (await api.get("/api/sessions")).json()

    assert body["total"] == 1
    row = body["items"][0]
    assert row | {"started_at": None} == {
        "id": seeded["quiz"],
        "topic": "Few-shot",
        "difficulty": "easy",
        "audience": "Hammaga",
        "status": "active",
        "started_at": None,
        "participants": 2,
        "finished": 1,
        "answers": 3,
        "avg_score": 6.0,
    }
    in_group = (await api.get(f"/api/sessions?group_id={seeded['group']}")).json()
    assert in_group["total"] == 1


async def test_session_detail(api: httpx.AsyncClient, seeded: dict[str, int]) -> None:
    body = (await api.get(f"/api/sessions/{seeded['quiz']}")).json()

    assert body["command"] == "Few-shot haqida savol bering"
    people = [(p["name"], p["score"], p["max_score"]) for p in body["participants"]]
    assert people == [("Ali Valiyev", 14, 20), ("Shavkat Ergashev", 4, 20)]
    unanswered = body["participants"][1]["questions"][1]
    assert unanswered["answer"] is None
    assert unanswered["text"] == "Q4?"
    assert (await api.get("/api/sessions/999")).status_code == 404


async def test_page_size_is_limited(api: httpx.AsyncClient) -> None:
    assert (await api.get("/api/students?size=500")).status_code == 422
    assert (await api.get("/api/sessions?page=0")).status_code == 422
