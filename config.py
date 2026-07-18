"""
config/config.py

Loyihaning barcha konfiguratsiya sozlamalari shu yerda saqlanadi.
.env faylidan muhit o'zgaruvchilarini o'qib, dataclass ko'rinishida taqdim etadi.
Bu yondashuv sozlamalarni bir joyda markazlashtiradi va boshqa modullarga
osongina inject qilish imkonini beradi (Dependency Injection tamoyili).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# .env faylini loyiha ildizidan yuklaymiz
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True, slots=True)
class BotConfig:
    """Telegram bot bilan bog'liq sozlamalar."""

    token: str
    admin_ids: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class AIConfig:
    """AI provayder (OpenAI yoki Claude) bilan bog'liq sozlamalar."""

    provider: str  # "openai" yoki "claude"
    api_key: str
    model: str
    request_timeout: int


@dataclass(frozen=True, slots=True)
class OCRConfig:
    """OCR (rasmdan matn ajratish) bilan bog'liq sozlamalar."""

    tesseract_cmd: str | None
    languages: str  # masalan: "uzb+rus+eng"


@dataclass(frozen=True, slots=True)
class DatabaseConfig:
    """Ma'lumotlar bazasi bilan bog'liq sozlamalar."""

    path: Path


@dataclass(frozen=True, slots=True)
class AppConfig:
    """Butun ilova uchun yagona konfiguratsiya konteyneri."""

    bot: BotConfig
    ai: AIConfig
    ocr: OCRConfig
    db: DatabaseConfig
    max_questions_per_batch: int
    log_level: str


def _get_env(name: str, default: str | None = None, required: bool = False) -> str:
    """Muhit o'zgaruvchisini xavfsiz tarzda o'qish uchun yordamchi funksiya.

    Args:
        name: Muhit o'zgaruvchisi nomi.
        default: Agar topilmasa, qaytariladigan standart qiymat.
        required: True bo'lsa va qiymat topilmasa, xatolik chiqaradi.

    Returns:
        Muhit o'zgaruvchisi qiymati (str).

    Raises:
        RuntimeError: required=True bo'lib, qiymat topilmasa.
    """
    value = os.getenv(name, default)
    if required and not value:
        raise RuntimeError(
            f"Majburiy muhit o'zgaruvchisi topilmadi: '{name}'. "
            f".env faylini tekshiring."
        )
    return value or ""


def load_config() -> AppConfig:
    """.env faylidan barcha sozlamalarni o'qib, AppConfig obyektini quradi.

    Returns:
        To'liq to'ldirilgan AppConfig obyekti.
    """
    admin_ids_raw = _get_env("ADMIN_IDS", default="")
    admin_ids = tuple(
        int(item.strip()) for item in admin_ids_raw.split(",") if item.strip().isdigit()
    )

    bot_cfg = BotConfig(
        token=_get_env("BOT_TOKEN", required=True),
        admin_ids=admin_ids,
    )

    ai_cfg = AIConfig(
        provider=_get_env("AI_PROVIDER", default="openai"),
        api_key=_get_env("AI_API_KEY", required=True),
        model=_get_env("AI_MODEL", default="gpt-4o-mini"),
        request_timeout=int(_get_env("AI_REQUEST_TIMEOUT", default="60")),
    )

    ocr_cfg = OCRConfig(
        tesseract_cmd=_get_env("TESSERACT_CMD", default="") or None,
        languages=_get_env("OCR_LANGUAGES", default="uzb+rus+eng"),
    )

    db_cfg = DatabaseConfig(
        path=BASE_DIR / _get_env("DATABASE_PATH", default="database/quizbot.sqlite3"),
    )

    return AppConfig(
        bot=bot_cfg,
        ai=ai_cfg,
        ocr=ocr_cfg,
        db=db_cfg,
        max_questions_per_batch=int(_get_env("MAX_QUESTIONS_PER_BATCH", default="30")),
        log_level=_get_env("LOG_LEVEL", default="INFO"),
    )


# Butun ilova bo'ylab foydalanish uchun yagona (singleton) konfiguratsiya obyekti
config: AppConfig = load_config()
