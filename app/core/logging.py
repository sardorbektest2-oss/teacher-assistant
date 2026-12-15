"""Log sozlamasi: bitta format, şovqinli kutubxonalar jim."""

import logging


def setup_logging(level: str) -> None:
    """Root logger'ni sozlaydi.

    Args:
        level: `INFO`, `DEBUG` va hokazo.
    """
    logging.basicConfig(
        level=level.upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    # httpx har sörovni INFO'da yozadi; aiogram.event — har update'ni
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("aiogram.event").setLevel(logging.WARNING)
