"""OpenRouter adapter: structured output (JSON schema), retry, parallel çeklov, usage log."""

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from typing import Any

import httpx
from pydantic import BaseModel, SecretStr, ValidationError

logger = logging.getLogger(__name__)

RETRYABLE_STATUS = frozenset({408, 409, 425, 429, 500, 502, 503, 504})


class LLMError(Exception):
    """AI xizmati javob bermadi yoki notöğri javob qaytardi (retry'lardan keyin)."""


@dataclass(frozen=True, slots=True)
class LLMConfig:
    """OpenRouter sozlamalari."""

    api_key: SecretStr
    model: str
    base_url: str = "https://openrouter.ai/api/v1"
    timeout_seconds: float = 60.0
    max_attempts: int = 3
    max_concurrency: int = 8


@dataclass(frozen=True, slots=True)
class JsonRequest:
    """Bitta structured-output sörovi."""

    purpose: str
    system: str
    user: str
    temperature: float = 0.7
    max_tokens: int = 2000


@dataclass(frozen=True, slots=True)
class CallRecord:
    """`llm_calls` jadvaliga yoziladigan bitta çaqiruv natijasi."""

    purpose: str
    model: str
    ok: bool
    latency_ms: int
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0


UsageRecorder = Callable[[CallRecord], Awaitable[None]]
Sleeper = Callable[[float], Awaitable[None]]


class _RetryableError(Exception):
    pass


def _strip_code_fence(content: str) -> str:
    # Ba'zi provayderlar JSON'ni ```json ... ``` içiga oladi
    stripped = content.strip()
    if stripped.startswith("```"):
        stripped = stripped.split("\n", 1)[1] if "\n" in stripped else ""
        stripped = stripped.rsplit("```", 1)[0]
    return stripped.strip()


class OpenRouterClient:
    """OpenRouter chat completions klienti."""

    def __init__(
        self,
        config: LLMConfig,
        http: httpx.AsyncClient,
        recorder: UsageRecorder | None = None,
    ) -> None:
        self._config = config
        self._http = http
        self._recorder = recorder
        self._semaphore = asyncio.Semaphore(config.max_concurrency)
        self.sleep: Sleeper = asyncio.sleep

    @property
    def model(self) -> str:
        """Işlatilayotgan model ID."""
        return self._config.model

    async def complete_json[T: BaseModel](self, request: JsonRequest, output: type[T]) -> T:
        """Modelga sörov yuboradi va javobni `output` schema'si böyiça tekşiradi.

        Args:
            request: Prompt va parametrlar.
            output: Kutilgan javob modeli (JSON schema undan olinadi).

        Returns:
            Tekşirilgan javob.

        Raises:
            LLMError: Barça urinişlar muvaffaqiyatsiz bölsa.
        """
        body = self._build_body(request, output)
        last_error = "no attempts made"
        for attempt in range(1, self._config.max_attempts + 1):
            try:
                async with self._semaphore:
                    return await self._attempt(request.purpose, body, output)
            except _RetryableError as error:
                last_error = str(error)
                logger.warning(
                    "LLM %s attempt %d/%d failed: %s",
                    request.purpose,
                    attempt,
                    self._config.max_attempts,
                    last_error,
                )
                if attempt < self._config.max_attempts:
                    await self.sleep(2 ** (attempt - 1))
        raise LLMError(f"LLM {request.purpose} failed: {last_error}")

    def _build_body(self, request: JsonRequest, output: type[BaseModel]) -> dict[str, Any]:
        return {
            "model": self._config.model,
            "messages": [
                {"role": "system", "content": request.system},
                {"role": "user", "content": request.user},
            ],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "reasoning": {"effort": "none"},
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": output.__name__,
                    "strict": True,
                    "schema": output.model_json_schema(),
                },
            },
            # Faqat structured output'ni qöllaydigan provayderlarga yuboriladi
            "provider": {"require_parameters": True},
        }

    async def _attempt[T: BaseModel](
        self, purpose: str, body: dict[str, Any], output: type[T]
    ) -> T:
        started = time.monotonic()
        record = CallRecord(purpose=purpose, model=self._config.model, ok=False, latency_ms=0)
        try:
            data = await self._post(body)
            record = _record_from_usage(record, data.get("usage"))
            result = output.model_validate_json(_extract_content(data))
            record = replace(record, ok=True)
            return result
        except (ValidationError, ValueError) as error:
            raise _RetryableError(f"invalid model output: {error}") from error
        finally:
            elapsed = int((time.monotonic() - started) * 1000)
            await self._record(replace(record, latency_ms=elapsed))

    async def _post(self, body: dict[str, Any]) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self._config.api_key.get_secret_value()}"}
        try:
            response = await self._http.post(
                f"{self._config.base_url}/chat/completions",
                json=body,
                headers=headers,
                timeout=self._config.timeout_seconds,
            )
        except httpx.TransportError as error:
            raise _RetryableError(f"network error: {type(error).__name__}") from error
        if response.status_code in RETRYABLE_STATUS:
            raise _RetryableError(f"HTTP {response.status_code}: {response.text[:200]}")
        if response.status_code >= httpx.codes.BAD_REQUEST:
            # 401/402/403 — kalit yoki balans muammosi, qayta urinişdan foyda yöq
            raise LLMError(f"OpenRouter HTTP {response.status_code}: {response.text[:300]}")
        data: dict[str, Any] = response.json()
        return data

    async def _record(self, record: CallRecord) -> None:
        if self._recorder is not None:
            await self._recorder(record)


def _extract_content(data: dict[str, Any]) -> str:
    if "error" in data:
        raise ValueError(f"provider error: {json.dumps(data['error'])[:300]}")
    choices = data.get("choices") or []
    if not choices:
        raise ValueError("response has no choices")
    content = choices[0].get("message", {}).get("content")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("response content is empty")
    return _strip_code_fence(content)


def _record_from_usage(record: CallRecord, usage: object) -> CallRecord:
    if not isinstance(usage, dict):
        return record
    return replace(
        record,
        prompt_tokens=int(usage.get("prompt_tokens") or 0),
        completion_tokens=int(usage.get("completion_tokens") or 0),
        cost_usd=float(usage.get("cost") or 0.0),
    )
