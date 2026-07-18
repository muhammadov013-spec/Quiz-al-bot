"""
services/ocr_service.py

Rasm fayllardan (JPG, PNG) Tesseract OCR yordamida matnni ajratib oluvchi servis.
Bu servis blokловchi (sinxron) `pytesseract` chaqiruvini `asyncio.to_thread` orqali
alohida threadda bajaradi, shunda bot event loop bloklanmaydi.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytesseract
from PIL import Image

from utils.logger import get_logger

logger = get_logger(__name__)


class OCRError(Exception):
    """OCR jarayonida xatolik yuz berganda ko'tariladigan istisno."""


class OCRService:
    """Tesseract OCR yordamida rasmdan matn ajratib oluvchi servis klassi."""

    def __init__(self, tesseract_cmd: str | None = None, languages: str = "uzb+rus+eng") -> None:
        """
        Args:
            tesseract_cmd: Tesseract binary faylining to'liq manzili
                (Windows'da odatda kerak bo'ladi, Linux'da bo'sh qoldirilsa ham bo'ladi).
            languages: OCR uchun tillar (Tesseract til kodlari, "+"bilan birlashtirilgan).
        """
        if tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
        self._languages = languages

    async def extract_text(self, image_path: Path) -> str:
        """Rasmdan matnni asinxron tarzda ajratib oladi.

        Args:
            image_path: Rasm fayl manzili (JPG yoki PNG).

        Returns:
            Rasmdan aniqlangan matn.

        Raises:
            OCRError: Rasm ochilmasa yoki matn aniqlanmasa.
        """
        try:
            extracted_text = await asyncio.to_thread(self._run_ocr_sync, image_path)
        except Exception as exc:  # noqa: BLE001
            raise OCRError(f"OCR jarayonida xatolik: {exc}") from exc

        if not extracted_text.strip():
            raise OCRError(
                "Rasmdan matn aniqlanmadi. Iltimos, sifatliroq va aniq rasm yuboring."
            )

        logger.info("OCR orqali %d belgi matn ajratildi.", len(extracted_text))
        return extracted_text

    def _run_ocr_sync(self, image_path: Path) -> str:
        """Tesseract OCR'ni sinxron tarzda ishga tushiradi (alohida threadda chaqiriladi).

        Args:
            image_path: Rasm fayl manzili.

        Returns:
            Aniqlangan xom matn.
        """
        with Image.open(image_path) as image:
            # Rasm sifatini OCR uchun optimallashtirish - kulrang rejimga o'tkazish
            grayscale_image = image.convert("L")
            text = pytesseract.image_to_string(grayscale_image, lang=self._languages)
        return text
