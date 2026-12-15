"""Composition root: FastAPI ilovasi, lifespan'da bot polling va fon vazifalari."""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from pathlib import Path

import httpx
from aiogram import Bot
from aiogram.utils.token import TokenValidationError
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.ext.asyncio import AsyncEngine

from app.bot import BotContext, StatusSetter, build_dispatcher, run_polling
from app.core.config import Settings, load_settings
from app.core.db import create_engine, create_session_factory
from app.core.health import router as health_router
from app.core.security import install_local_guards
from app.llm import DbUsageRecorder, LLMConfig, OpenRouterClient
from app.quizzes import QuizDeps, auto_close_loop
from app.stats import api_router as stats_api
from app.students import api_router as students_api
from app.students import ensure_default_group

logger = logging.getLogger(__name__)

WEB_DIR = Path(__file__).resolve().parent / "web"


@dataclass
class Runtime:
    """Lifespan davomida yaşaydigan resurslar."""

    engine: AsyncEngine
    http: httpx.AsyncClient
    llm: OpenRouterClient
    bot: Bot | None = None
    tasks: list[asyncio.Task[None]] = field(default_factory=list)


def _set_bot_status(app: FastAPI) -> StatusSetter:
    def setter(status: str, error: str | None) -> None:
        app.state.bot_status = status
        app.state.bot_error = error

    return setter


async def _startup(app: FastAPI, settings: Settings, run_bot: bool) -> Runtime:
    engine = create_engine(settings.database_url)
    factory = create_session_factory(engine)
    app.state.session_factory = factory
    async with factory() as session:
        await ensure_default_group(session)
    http = httpx.AsyncClient()
    llm = OpenRouterClient(
        LLMConfig(
            api_key=settings.openrouter_api_key,
            model=settings.openrouter_model,
            base_url=settings.openrouter_base_url,
        ),
        http,
        DbUsageRecorder(factory),
    )
    runtime = Runtime(engine=engine, http=http, llm=llm)
    app.state.bot_status, app.state.bot_error = "disabled", None
    if run_bot:
        _start_bot(app, settings, runtime)
    return runtime


def _start_bot(app: FastAPI, settings: Settings, runtime: Runtime) -> None:
    set_status = _set_bot_status(app)
    try:
        bot = Bot(token=settings.telegram_bot_token.get_secret_value())
    except TokenValidationError:
        logger.error("TELEGRAM_BOT_TOKEN has an invalid format: copy it again from @BotFather")
        set_status("error", "TELEGRAM_BOT_TOKEN formati notöğri — @BotFather'dan qayta nusxalang.")
        return
    quiz_deps = QuizDeps(
        db=app.state.session_factory,
        llm=runtime.llm,
        auto_close_minutes=settings.quiz_auto_close_minutes,
    )
    dispatcher = build_dispatcher(
        BotContext(
            quiz_deps=quiz_deps,
            teacher_ids=settings.teacher_telegram_ids,
            dashboard_url=settings.dashboard_url,
        )
    )
    runtime.bot = bot
    runtime.tasks.append(asyncio.create_task(run_polling(dispatcher, bot, set_status)))
    runtime.tasks.append(asyncio.create_task(auto_close_loop(bot, quiz_deps)))


async def _shutdown(runtime: Runtime) -> None:
    for task in runtime.tasks:
        task.cancel()
    for task in runtime.tasks:
        with contextlib.suppress(asyncio.CancelledError):
            await task
    if runtime.bot is not None:
        await runtime.bot.session.close()
    await runtime.http.aclose()
    await runtime.engine.dispose()


def create_app(settings: Settings | None = None, *, run_bot: bool = True) -> FastAPI:
    """FastAPI ilovasini yiğadi.

    Args:
        settings: Sozlamalar; berilmasa environment'dan yuklanadi.
        run_bot: Telegram polling'ni yoqiş (testlarda öçiq).

    Returns:
        Tayyor ilova.
    """
    config = settings or load_settings()

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        runtime = await _startup(app, config, run_bot)
        try:
            yield
        finally:
            await _shutdown(runtime)

    app = FastAPI(title="Teacher Assistant", lifespan=lifespan, docs_url="/api/docs")
    install_local_guards(app)
    app.include_router(health_router)
    app.include_router(students_api)
    app.include_router(stats_api)
    app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(WEB_DIR / "index.html")

    return app
