"""Test soxtalari: Telegram session va OpenRouter transport (haqiqiy tarmoqsiz)."""

import itertools
import json
import re
from collections.abc import AsyncGenerator, Callable
from datetime import UTC, datetime
from typing import Any, cast

import httpx
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.methods import EditMessageText, SendMessage, TelegramMethod
from aiogram.methods.base import TelegramType
from aiogram.types import CallbackQuery, Chat, Message, Update, User

_ids = itertools.count(1)


class FakeTelegram(BaseSession):
    """Bot API çaqiruvlarini yozib boradi va oddiy javob qaytaradi."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[TelegramMethod[Any]] = []

    async def close(self) -> None:
        """Yopiladigan resurs yöq."""

    async def make_request(
        self, bot: Bot, method: TelegramMethod[TelegramType], timeout: int | None = None
    ) -> TelegramType:
        """Çaqiruvni saqlaydi; SendMessage uçun Message qaytaradi."""
        self.calls.append(method)
        if isinstance(method, SendMessage):
            message = Message(
                message_id=next(_ids),
                date=datetime.now(UTC),
                chat=Chat(id=int(str(method.chat_id)), type="private"),
                text=method.text,
            )
            return cast(TelegramType, message)
        return cast(TelegramType, True)

    async def stream_content(
        self,
        url: str,
        headers: dict[str, Any] | None = None,
        timeout: int = 30,
        chunk_size: int = 65536,
        raise_for_status: bool = True,
    ) -> AsyncGenerator[bytes, None]:
        """Fayl yuklaş testlarda kerak emas."""
        yield b""

    def texts_to(self, chat_id: int) -> list[str]:
        """Şu çat'ga yuborilgan va tahrirlangan matnlar."""
        result: list[str] = []
        for call in self.calls:
            if isinstance(call, SendMessage | EditMessageText) and call.chat_id == chat_id:
                result.append(call.text or "")
        return result

    def last_text_to(self, chat_id: int) -> str:
        """Şu çat'ga oxirgi matn."""
        texts = self.texts_to(chat_id)
        assert texts, f"no messages were sent to {chat_id}"
        return texts[-1]

    def last_message_to(self, chat_id: int) -> SendMessage:
        """Şu çat'ga oxirgi SendMessage (tugmalarni tekşiriş uçun)."""
        sent = [c for c in self.calls if isinstance(c, SendMessage) and c.chat_id == chat_id]
        assert sent, f"no messages were sent to {chat_id}"
        return sent[-1]


def _user(user_id: int) -> User:
    return User(id=user_id, is_bot=False, first_name=f"User{user_id}")


def text_update(user_id: int, text: str) -> Update:
    """Şaxsiy çatdan matnli xabar."""
    return Update(
        update_id=next(_ids),
        message=Message(
            message_id=next(_ids),
            date=datetime.now(UTC),
            chat=Chat(id=user_id, type="private"),
            from_user=_user(user_id),
            text=text,
        ),
    )


def callback_update(user_id: int, data: str) -> Update:
    """Inline tugma bosilişi."""
    return Update(
        update_id=next(_ids),
        callback_query=CallbackQuery(
            id=str(next(_ids)),
            from_user=_user(user_id),
            chat_instance="test",
            data=data,
            message=Message(
                message_id=next(_ids),
                date=datetime.now(UTC),
                chat=Chat(id=user_id, type="private"),
                text="preview",
            ),
        ),
    )


Responder = Callable[[str, dict[str, Any]], dict[str, Any] | httpx.Response]


class FakeOpenRouter:
    """OpenRouter'ni almaştiradi: schema nomi böyiça javob tayyorlaydi.

    `responder(schema_name, request_body)` dict qaytarsa — u model javobi (JSON) böladi,
    `httpx.Response` qaytarsa — aynan şu javob yuboriladi.
    """

    def __init__(self, responder: Responder) -> None:
        self.responder = responder
        self.requests: list[dict[str, Any]] = []

    def schema_names(self) -> list[str]:
        """Yuborilgan sörovlarning schema nomlari, tartib bilan."""
        return [r["response_format"]["json_schema"]["name"] for r in self.requests]

    def handler(self, request: httpx.Request) -> httpx.Response:
        """httpx.MockTransport uçun handler."""
        body: dict[str, Any] = json.loads(request.content)
        self.requests.append(body)
        result = self.responder(body["response_format"]["json_schema"]["name"], body)
        if isinstance(result, httpx.Response):
            return result
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"role": "assistant", "content": json.dumps(result)}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 50, "cost": 0.0001},
            },
        )

    def client(self) -> httpx.AsyncClient:
        """Şu soxta bilan işlaydigan httpx klient."""
        return httpx.AsyncClient(transport=httpx.MockTransport(self.handler))


class ScriptedAI:
    """Soxta model: har schema uçun oddiy, deterministik javob.

    Testlar `parsed`, `grade`, `failing`, `batch_override` ni özgartirib boşqaradi.
    """

    def __init__(self) -> None:
        self.parsed: dict[str, Any] = {
            "is_quiz_request": True,
            "topic": "Prompt Engineering",
            "difficulty": "easy",
            "questions_per_student": 2,
            "group_name": None,
        }
        self.grade: dict[str, Any] = {"score": 8, "feedback": "Yaxşi javob."}
        # Şu schema nomlari uçun 500 qaytariladi
        self.failing: set[str] = set()
        self.batch_override: Callable[[list[list[str]]], dict[str, Any]] | None = None

    @staticmethod
    def _user_text(body: dict[str, Any]) -> str:
        return str(body["messages"][1]["content"])

    def _subtopics(self, body: dict[str, Any]) -> dict[str, Any]:
        match = re.search(r"exactly (\d+)", self._user_text(body))
        count = int(match.group(1)) if match else 3
        return {"subtopics": [f"Kiçik mavzu {i}" for i in range(1, count + 1)]}

    def _batch(self, body: dict[str, Any]) -> dict[str, Any]:
        lines = re.findall(r"^Student (\d+): (.+)$", self._user_text(body), flags=re.MULTILINE)
        assignments = [subtopics.split("; ") for _, subtopics in lines]
        if self.batch_override is not None:
            return self.batch_override(assignments)
        return {
            "items": [
                {"student": index, "questions": [f"{s} nima?" for s in subtopics]}
                for index, subtopics in enumerate(assignments, start=1)
            ]
        }

    def respond(self, schema: str, body: dict[str, Any]) -> dict[str, Any] | httpx.Response:
        """FakeOpenRouter uçun responder."""
        if schema in self.failing:
            return httpx.Response(500, text="upstream error")
        if schema == "ParsedCommand":
            return self.parsed
        if schema == "SubtopicPlan":
            return self._subtopics(body)
        if schema == "QuestionBatch":
            return self._batch(body)
        if schema == "Grade":
            return self.grade
        raise AssertionError(f"unexpected schema {schema}")
