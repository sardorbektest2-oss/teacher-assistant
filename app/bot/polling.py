"""Bot polling: dashboard bilan bitta jarayonda fon vazifasi sifatida."""

import logging
from collections.abc import Callable

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramNetworkError, TelegramUnauthorizedError
from aiogram.types import BotCommand

logger = logging.getLogger(__name__)

StatusSetter = Callable[[str, str | None], None]

COMMANDS = [
    BotCommand(command="start", description="Boşlaş"),
    BotCommand(command="ism", description="Ismni özgartiriş"),
    BotCommand(command="dashboard", description="Natijalar (ustoz uçun)"),
    BotCommand(command="id", description="Telegram ID'ni köriş"),
]


async def run_polling(dispatcher: Dispatcher, bot: Bot, set_status: StatusSetter) -> None:
    """Polling'ni boşlaydi; token notöğri bölsa holatni `error` qiladi, dashboard işlayveradi.

    Args:
        dispatcher: Router'lari ulangan dispatcher.
        bot: Bot obyekti.
        set_status: `(status, error)` ni health'ga yozadigan funksiya.
    """
    try:
        await bot.set_my_commands(COMMANDS)
    except TelegramUnauthorizedError:
        logger.error(
            "Telegram rejected TELEGRAM_BOT_TOKEN: "
            "create a token with @BotFather and put it in .env"
        )
        set_status(
            "error", "TELEGRAM_BOT_TOKEN notöğri — @BotFather bergan tokenni .env'ga yozing."
        )
        return
    except TelegramNetworkError:
        logger.warning("Telegram is not reachable yet; polling will keep retrying")
    set_status("ok", None)
    await dispatcher.start_polling(bot, handle_signals=False, close_bot_session=False)
