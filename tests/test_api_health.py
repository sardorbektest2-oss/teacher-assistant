"""Health, bosh sahifa va lokal himoya çoralari."""

import httpx
import pytest

from app import __build_id__

pytestmark = pytest.mark.anyio


async def test_health_reports_database_and_build(api: httpx.AsyncClient) -> None:
    response = await api.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["database"] == "ok"
    assert body["bot"] == "disabled"
    assert body["status"] == "ok"
    assert body["build"] == __build_id__


async def test_index_page_is_served(api: httpx.AsyncClient) -> None:
    response = await api.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert 'name="build-id"' in response.text


async def test_foreign_host_header_is_rejected(api: httpx.AsyncClient) -> None:
    # DNS rebinding: boşqa domen orqali kelgan sörov
    response = await api.get("/api/health", headers={"Host": "evil.example.com"})

    assert response.status_code == 400


async def test_form_post_is_rejected(api: httpx.AsyncClient) -> None:
    # Boşqa sayt yuboradigan oddiy form (CSRF) — JSON emas
    response = await api.post("/api/groups", data={"name": "PE-1"})

    assert response.status_code == 415
