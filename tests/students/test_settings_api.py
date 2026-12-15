"""Sozlamalar API: guruhlar va öquvçini ötkaziş."""

import httpx
import pytest

from app.core.db import SessionFactory
from app.students import Student, get_student_by_telegram_id
from app.students.service import register_student

pytestmark = pytest.mark.anyio


async def _student(db: SessionFactory, telegram_id: int, name: str) -> Student:
    async with db() as session:
        return await register_student(session, telegram_id, name)


async def test_default_group_exists(api: httpx.AsyncClient) -> None:
    response = await api.get("/api/groups")

    assert response.status_code == 200
    assert response.json() == [{"id": 1, "name": "Umumiy", "is_default": True, "students": 0}]


async def test_create_group_and_reject_duplicate_spelling(api: httpx.AsyncClient) -> None:
    created = await api.post("/api/groups", json={"name": "  Shahzoda-1 "})
    assert created.status_code == 201
    assert created.json()["name"] == "Shahzoda-1"

    # Eski va yangi alifbo, katta-kiçik harf — bitta nom
    duplicate = await api.post("/api/groups", json={"name": "şahzoda-1"})
    assert duplicate.status_code == 409


async def test_invalid_group_name(api: httpx.AsyncClient) -> None:
    response = await api.post("/api/groups", json={"name": "1"})

    assert response.status_code == 422
    assert "Guruh nomi" in response.json()["detail"]


async def test_rename_group(api: httpx.AsyncClient) -> None:
    group = (await api.post("/api/groups", json={"name": "PE-1"})).json()

    response = await api.patch(f"/api/groups/{group['id']}", json={"name": "PE-2"})

    assert response.status_code == 200
    assert response.json()["name"] == "PE-2"


async def test_move_student_and_delete_group_returns_students(
    api: httpx.AsyncClient, db: SessionFactory
) -> None:
    student = await _student(db, 42, "Ali")
    group = (await api.post("/api/groups", json={"name": "PE-1"})).json()

    moved = await api.patch(f"/api/students/{student.id}", json={"group_id": group["id"]})
    assert moved.status_code == 200
    groups = {g["name"]: g["students"] for g in (await api.get("/api/groups")).json()}
    assert groups == {"Umumiy": 0, "PE-1": 1}

    deleted = await api.delete(f"/api/groups/{group['id']}")
    assert deleted.status_code == 204
    async with db() as session:
        refreshed = await get_student_by_telegram_id(session, 42)
    assert refreshed is not None
    assert refreshed.group_id == 1


async def test_default_group_cannot_be_deleted(api: httpx.AsyncClient) -> None:
    response = await api.delete("/api/groups/1")

    assert response.status_code == 409


async def test_move_to_missing_group(api: httpx.AsyncClient, db: SessionFactory) -> None:
    student = await _student(db, 43, "Vali")

    response = await api.patch(f"/api/students/{student.id}", json={"group_id": 999})

    assert response.status_code == 404
    assert response.json()["detail"] == "Guruh topilmadi."
