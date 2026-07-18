"""
main.py

Botning asosiy kirish nuqtasi (entry point).
Bu fayl barcha qatlamlarni (config, database, services, handlers) bir-biriga
bog'laydi (Dependency Injection) va aiogram Dispatcher orqali botni ishga tushiradi.
"""

from __future__ import annotations

import asyncio

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config.config import config
from database.db import Database
from handlers import quiz, start
from services.ai_service import OpenAIProvider, QuizExtractionService
from services.file_parser import FileParserService
from services.ocr_service import OCRService
from services.quiz_service import QuizService
from utils.logger import get_logger, setup_logging

logger = get_logger(__name__)


async def main() -> None:
    """Botning barcha komponentlarini yaratib, polling rejimida ishga tushiradi."""
    setup_logging(config.log_level)
    logger.info("Bot ishga tushirilmoqda...")

    # --- Ma'lumotlar bazasi ---
    database = Database(config.db.path)
    await database.connect()

    # --- Servislar (Dependency Injection) ---
    file_parser = FileParserService()
    ocr_service = OCRService(
        tesseract_cmd=config.ocr.tesseract_cmd,
        languages=config.ocr.languages,
    )

    if config.ai.provider == "openai":
        ai_provider = OpenAIProvider(
            api_key=config.ai.api_key,
            model=config.ai.model,
            timeout=config.ai.request_timeout,
        )
    else:
        # Kelajakda Claude yoki boshqa provayder shu yerga qo'shiladi.
        raise RuntimeError(
            f"Qo'llab-quvvatlanmaydigan AI_PROVIDER: '{config.ai.provider}'. "
            f"Hozircha faqat 'openai' qo'llab-quvvatlanadi."
        )

    extraction_service = QuizExtractionService(provider=ai_provider)
    quiz_service = QuizService(
        file_parser=file_parser,
        ocr_service=ocr_service,
        extraction_service=extraction_service,
    )

    # --- Bot va Dispatcher ---
    bot = Bot(
        token=config.bot.token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    # Dispatcher'ga uzatilgan kwarg'lar barcha handlerlarga avtomatik "inject" qilinadi
    dp = Dispatcher(
        database=database,
        quiz_service=quiz_service,
        config=config,
    )

    dp.include_router(start.router)
    dp.include_router(quiz.router)

    try:
        await bot.delete_webhook(drop_pending_updates=True)
        logger.info("Bot polling rejimida ishga tushdi.")
        await dp.start_polling(bot)
    finally:
        await database.close()
        await bot.session.close()
        logger.info("Bot to'xtatildi.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot foydalanuvchi tomonidan to'xtatildi.")
