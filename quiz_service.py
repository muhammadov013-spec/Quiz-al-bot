"""
services/quiz_service.py

Turli manba (DOCX, PDF, rasm, matn) dan Telegram Quiz Poll yaratishgacha bo'lgan
butun jarayonni boshqaruvchi yuqori darajali (orchestrator) servis.

Bu servis boshqa servislarni (FileParserService, OCRService, QuizExtractionService)
birlashtirib, handlerlar uchun yagona, sodda interfeys taqdim etadi
(Facade dizayn patterni).
"""

from __future__ import annotations

from pathlib import Path

from database.models import QuizBatch, QuizQuestion, SourceType
from services.ai_service import AIServiceError, QuizExtractionService
from services.file_parser import FileParserService, FileParsingError
from services.ocr_service import OCRError, OCRService
from utils.logger import get_logger

logger = get_logger(__name__)


class QuizGenerationError(Exception):
    """Quiz yaratish jarayonining istalgan bosqichida yuz beradigan umumiy istisno."""


class QuizService:
    """Fayl/matn manbasidan tayyor `QuizBatch` yaratuvchi orkestrator servis."""

    def __init__(
        self,
        file_parser: FileParserService,
        ocr_service: OCRService,
        extraction_service: QuizExtractionService,
    ) -> None:
        """
        Args:
            file_parser: DOCX/PDF fayllardan matn ajratuvchi servis.
            ocr_service: Rasmlardan matn ajratuvchi OCR servis.
            extraction_service: Xom matndan savollarni AI yordamida aniqlovchi servis.
        """
        self._file_parser = file_parser
        self._ocr_service = ocr_service
        self._extraction_service = extraction_service

    async def build_batch_from_docx(self, user_id: int, file_path: Path) -> QuizBatch:
        """DOCX fayldan to'liq QuizBatch yaratadi.

        Args:
            user_id: So'rov yuborgan foydalanuvchi ID'si.
            file_path: Diskdagi vaqtinchalik DOCX fayl manzili.

        Returns:
            Aniqlangan savollar bilan to'ldirilgan QuizBatch.

        Raises:
            QuizGenerationError: Matn ajratish yoki AI tahlili muvaffaqiyatsiz bo'lsa.
        """
        try:
            raw_text = self._file_parser.parse_docx(file_path)
        except FileParsingError as exc:
            raise QuizGenerationError(str(exc)) from exc
        return await self._build_batch_from_text(user_id, raw_text, SourceType.DOCX)

    async def build_batch_from_pdf(self, user_id: int, file_path: Path) -> QuizBatch:
        """PDF fayldan to'liq QuizBatch yaratadi.

        Args:
            user_id: So'rov yuborgan foydalanuvchi ID'si.
            file_path: Diskdagi vaqtinchalik PDF fayl manzili.

        Returns:
            Aniqlangan savollar bilan to'ldirilgan QuizBatch.

        Raises:
            QuizGenerationError: Matn ajratish yoki AI tahlili muvaffaqiyatsiz bo'lsa.
        """
        try:
            raw_text = self._file_parser.parse_pdf(file_path)
        except FileParsingError as exc:
            raise QuizGenerationError(str(exc)) from exc
        return await self._build_batch_from_text(user_id, raw_text, SourceType.PDF)

    async def build_batch_from_image(self, user_id: int, file_path: Path) -> QuizBatch:
        """Rasm fayldan (OCR orqali) to'liq QuizBatch yaratadi.

        Args:
            user_id: So'rov yuborgan foydalanuvchi ID'si.
            file_path: Diskdagi vaqtinchalik rasm fayl manzili.

        Returns:
            Aniqlangan savollar bilan to'ldirilgan QuizBatch.

        Raises:
            QuizGenerationError: OCR yoki AI tahlili muvaffaqiyatsiz bo'lsa.
        """
        try:
            raw_text = await self._ocr_service.extract_text(file_path)
        except OCRError as exc:
            raise QuizGenerationError(str(exc)) from exc
        return await self._build_batch_from_text(user_id, raw_text, SourceType.IMAGE)

    async def build_batch_from_plain_text(self, user_id: int, text: str) -> QuizBatch:
        """Foydalanuvchi to'g'ridan-to'g'ri yuborgan matndan QuizBatch yaratadi.

        Args:
            user_id: So'rov yuborgan foydalanuvchi ID'si.
            text: Telegram xabaridagi xom matn.

        Returns:
            Aniqlangan savollar bilan to'ldirilgan QuizBatch.

        Raises:
            QuizGenerationError: Matn bo'sh bo'lsa yoki AI tahlili muvaffaqiyatsiz bo'lsa.
        """
        try:
            cleaned_text = self._file_parser.parse_plain_text(text)
        except FileParsingError as exc:
            raise QuizGenerationError(str(exc)) from exc
        return await self._build_batch_from_text(user_id, cleaned_text, SourceType.TEXT)

    async def _build_batch_from_text(
        self, user_id: int, raw_text: str, source_type: SourceType
    ) -> QuizBatch:
        """Xom matndan AI yordamida savollarni aniqlab, QuizBatch yaratadi.

        Args:
            user_id: Foydalanuvchi ID'si.
            raw_text: Tahlil qilinadigan xom matn.
            source_type: Manba turi (statistika va log uchun).

        Returns:
            To'ldirilgan QuizBatch obyekti.

        Raises:
            QuizGenerationError: AI tahlili muvaffaqiyatsiz bo'lsa.
        """
        try:
            questions: list[QuizQuestion] = await self._extraction_service.extract_questions(raw_text)
        except AIServiceError as exc:
            raise QuizGenerationError(f"AI orqali savollarni aniqlashda xatolik: {exc}") from exc

        batch = QuizBatch(user_id=user_id, source_type=source_type, questions=questions)
        logger.info(
            "Foydalanuvchi %d uchun %s manbasidan %d ta savol (shundan %d ta yaroqli) aniqlandi.",
            user_id,
            source_type.value,
            len(batch.questions),
            len(batch.valid_questions),
        )
        return batch
