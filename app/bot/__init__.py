"""Bot wiring: dispatcher, router'lar va polling. Biznes logikasi feature'larda."""

from app.bot.dispatcher import BotContext, build_dispatcher
from app.bot.polling import StatusSetter, run_polling

__all__ = ["BotContext", "StatusSetter", "build_dispatcher", "run_polling"]
