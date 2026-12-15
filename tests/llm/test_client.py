"""OpenRouter klienti: sörov formati, retry, xatolar va usage log."""

import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from pydantic import BaseModel, ConfigDict, SecretStr
from sqlalchemy import select

from app.core.db import SessionFactory
from app.llm import DbUsageRecorder, JsonRequest, LLMCall, LLMConfig, LLMError, OpenRouterClient

pytestmark = pytest.mark.anyio

REQUEST = JsonRequest(purpose="grade", system="sys", user="user")


class Echo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: str


def _ok(content: str) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 3, "cost": 0.002},
        },
    )


async def _no_sleep(_seconds: float) -> None:
    return None


def _client(
    responses: Iterator[httpx.Response], db: SessionFactory, seen: list[Any]
) -> OpenRouterClient:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return next(responses)

    client = OpenRouterClient(
        LLMConfig(api_key=SecretStr("sk-test"), model="qwen/qwen3.8-27b"),
        httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        DbUsageRecorder(db),
    )
    client.sleep = _no_sleep
    return client


async def _calls(db: SessionFactory) -> list[LLMCall]:
    async with db() as session:
        return list(await session.scalars(select(LLMCall).order_by(LLMCall.id)))


async def test_request_uses_strict_schema_and_disables_reasoning(db: SessionFactory) -> None:
    seen: list[httpx.Request] = []
    client = _client(iter([_ok('{"value": "a"}')]), db, seen)

    result = await client.complete_json(REQUEST, Echo)

    assert result.value == "a"
    payload = json.loads(seen[0].content)
    assert payload["model"] == "qwen/qwen3.8-27b"
    assert payload["reasoning"] == {"effort": "none"}
    assert payload["provider"] == {"require_parameters": True}
    schema = payload["response_format"]["json_schema"]
    assert schema["strict"] is True
    assert schema["schema"]["additionalProperties"] is False
    assert seen[0].headers["Authorization"] == "Bearer sk-test"


async def test_retries_rate_limit_then_records_usage(db: SessionFactory) -> None:
    seen: list[httpx.Request] = []
    responses = iter([httpx.Response(429, text="slow down"), _ok('{"value": "b"}')])
    client = _client(responses, db, seen)

    result = await client.complete_json(REQUEST, Echo)

    assert result.value == "b"
    assert len(seen) == 2
    calls = await _calls(db)
    assert [c.ok for c in calls] == [False, True]
    assert calls[1].prompt_tokens == 12
    assert calls[1].cost_usd == pytest.approx(0.002)


async def test_unauthorized_is_not_retried(db: SessionFactory) -> None:
    seen: list[httpx.Request] = []
    client = _client(iter([httpx.Response(401, text="bad key")]), db, seen)

    with pytest.raises(LLMError, match="401"):
        await client.complete_json(REQUEST, Echo)

    assert len(seen) == 1


async def test_invalid_output_fails_after_all_attempts(db: SessionFactory) -> None:
    seen: list[httpx.Request] = []
    client = _client(iter([_ok("not json")] * 3), db, seen)

    with pytest.raises(LLMError, match="invalid model output"):
        await client.complete_json(REQUEST, Echo)

    assert len(seen) == 3


async def test_code_fence_is_stripped(db: SessionFactory) -> None:
    client = _client(iter([_ok('```json\n{"value": "c"}\n```')]), db, [])

    result = await client.complete_json(REQUEST, Echo)

    assert result.value == "c"


async def test_network_error_is_retried(db: SessionFactory) -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise httpx.ConnectError("offline", request=request)
        return _ok('{"value": "d"}')

    client = OpenRouterClient(
        LLMConfig(api_key=SecretStr("k"), model="m"),
        httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    client.sleep = _no_sleep

    assert (await client.complete_json(REQUEST, Echo)).value == "d"
    assert attempts == 2
