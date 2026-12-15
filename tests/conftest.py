"""Umumiy fixture'lar: vaqtinçalik SQLite, sozlamalar, API klient va soxta bot."""

from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from aiogram import Bot, Dispatcher

from app.bot import BotContext, build_dispatcher
from app.core.config import Settings
from app.core.db import Base, SessionFactory, create_engine, create_session_factory
from app.llm import DbUsageRecorder, LLMConfig, OpenRouterClient
from app.main import create_app
from app.quizzes import QuizDeps
from app.students import ensure_default_group
from tests.fakes import FakeOpenRouter, FakeTelegram, ScriptedAI

TEACHER_ID = 1000


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    # Haqiqiy .env heç qaçon öqilmaydi
    return Settings(
        _env_file=None,
        telegram_bot_token="123456:TEST-token",
        openrouter_api_key="test-key",
        teacher_telegram_ids=frozenset({TEACHER_ID}),
        database_url=f"sqlite+aiosqlite:///{tmp_path.as_posix()}/test.db",
    )


@pytest.fixture
async def db(settings: Settings) -> AsyncIterator[SessionFactory]:
    engine = create_engine(settings.database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)
    async with factory() as session:
        await ensure_default_group(session)
    yield factory
    await engine.dispose()


@pytest.fixture
async def api(settings: Settings, db: SessionFactory) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(settings, run_bot=False)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
            yield client


@pytest.fixture
def telegram() -> FakeTelegram:
    return FakeTelegram()


@pytest.fixture
async def bot(telegram: FakeTelegram) -> AsyncIterator[Bot]:
    bot = Bot(token="123456:TEST-token", session=telegram)
    yield bot
    await bot.session.close()


@pytest.fixture
def ai() -> ScriptedAI:
    return ScriptedAI()


@pytest.fixture
def openrouter(ai: ScriptedAI) -> FakeOpenRouter:
    return FakeOpenRouter(ai.respond)


async def _no_sleep(_seconds: float) -> None:
    return None


@pytest.fixture
async def llm(
    openrouter: FakeOpenRouter, settings: Settings, db: SessionFactory
) -> AsyncIterator[OpenRouterClient]:
    async with openrouter.client() as http:
        client = OpenRouterClient(
            LLMConfig(api_key=settings.openrouter_api_key, model="test/model"),
            http,
            DbUsageRecorder(db),
        )
        client.sleep = _no_sleep
        yield client


@pytest.fixture
def quiz_deps(db: SessionFactory, llm: OpenRouterClient) -> QuizDeps:
    return QuizDeps(db=db, llm=llm, auto_close_minutes=30)


@pytest.fixture
def dispatcher(quiz_deps: QuizDeps, settings: Settings) -> Dispatcher:
    return build_dispatcher(
        BotContext(
            quiz_deps=quiz_deps,
            teacher_ids=settings.teacher_telegram_ids,
            dashboard_url=settings.dashboard_url,
        )
    )
