"""
utils/logger.py

Butun loyiha uchun yagona logging konfiguratsiyasi.
Har bir modul shu yerdagi `get_logger` funksiyasi orqali logger oladi,
shunda barcha loglar bir xil formatda va bir joyda (konsol + fayl) chiqadi.
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_FILE = LOG_DIR / "bot.log"

_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

_is_configured = False


def setup_logging(level: str = "INFO") -> None:
    """Root loggerni bir marta sozlaydi (konsol va aylanuvchi fayl handlerlari bilan).

    Args:
        level: Log darajasi ("DEBUG", "INFO", "WARNING", "ERROR").
    """
    global _is_configured
    if _is_configured:
        return

    LOG_DIR.mkdir(parents=True, exist_ok=True)

    root_logger = logging.getLogger()
    root_logger.setLevel(level.upper())

    formatter = logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)

    file_handler = RotatingFileHandler(
        LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)

    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    # Kutubxonalarning ortiqcha "shov-shuvli" loglarini kamaytiramiz
    logging.getLogger("aiogram").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

    _is_configured = True


def get_logger(name: str) -> logging.Logger:
    """Berilgan nom uchun logger obyektini qaytaradi.

    Args:
        name: Odatda `__name__` (modul nomi) beriladi.

    Returns:
        Sozlangan logging.Logger obyekti.
    """
    return logging.getLogger(name)
