"""`python -m app`: sozlamalarni tekşiradi, migratsiya qiladi va serverni işga tuşiradi."""

import argparse
import logging

import uvicorn

from app.core.config import ConfigError, load_settings
from app.core.db import run_migrations
from app.core.logging import setup_logging

logger = logging.getLogger("app")


def main() -> None:
    """Bitta buyruq bilan bot va dashboard'ni işga tuşiradi."""
    parser = argparse.ArgumentParser(description="Teacher Assistant: Telegram bot + dashboard")
    parser.add_argument("--reload", action="store_true", help="auto-reload on code changes")
    args = parser.parse_args()
    try:
        settings = load_settings()
    except ConfigError as error:
        raise SystemExit(str(error)) from error
    setup_logging(settings.log_level)
    run_migrations(settings.database_url)
    logger.info("Dashboard: %s", settings.dashboard_url)
    uvicorn.run(
        "app.main:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
        reload=args.reload,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
