"""
services/file_parser.py

Turli fayl formatlaridan (DOCX, PDF, oddiy matn) matnni ajratib oluvchi servis.
Rasm fayllar uchun OCR alohida `services/ocr_service.py` modulida amalga oshirilgan,
chunki OCR mantig'i boshqacha kutubxona va sozlamalarni talab qiladi.

Clean Architecture tamoyiliga ko'ra, bu servis faqat "matn ajratish" vazifasini
bajaradi va AI yoki Telegram bilan bog'liq hech narsani bilmaydi.
"""

from __future__ import annotations

from pathlib import Path

import docx
import pdfplumber

from utils.logger import get_logger

logger = get_logger(__name__)


class FileParsingError(Exception):
    """Fayldan matn ajratishda xatolik yuz berganda ko'tariladigan istisno."""


class FileParserService:
    """DOCX va PDF fayllardan matnni ajratib oluvchi servis klassi."""

    @staticmethod
    def parse_docx(file_path: Path) -> str:
        """Word (.docx) fayldan barcha matnni ajratib oladi.

        Paragraflar, shuningdek jadval ichidagi matnlar ham o'qiladi,
        chunki testlar ko'pincha jadval ko'rinishida ham berilishi mumkin.

        Args:
            file_path: .docx fayl manzili.

        Returns:
            Fayldagi barcha matn (qatorlar bo'yicha birlashtirilgan).

        Raises:
            FileParsingError: Fayl o'qilmasa yoki noto'g'ri formatda bo'lsa.
        """
        try:
            document = docx.Document(str(file_path))
        except Exception as exc:  # noqa: BLE001 - kutubxona turli xil xatolik chiqarishi mumkin
            raise FileParsingError(f"DOCX faylni o'qib bo'lmadi: {exc}") from exc

        lines: list[str] = []

        for paragraph in document.paragraphs:
            text = paragraph.text.strip()
            if text:
                lines.append(text)

        for table in document.tables:
            for row in table.rows:
                cells_text = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells_text:
                    lines.append(" | ".join(cells_text))

        result = "\n".join(lines)
        if not result.strip():
            raise FileParsingError("DOCX fayl ichida matn topilmadi.")

        logger.info("DOCX fayldan %d qator matn ajratildi.", len(lines))
        return result

    @staticmethod
    def parse_pdf(file_path: Path) -> str:
        """PDF fayldan barcha sahifalar matnini ajratib oladi.

        Args:
            file_path: .pdf fayl manzili.

        Returns:
            Fayldagi barcha matn (sahifalar bo'yicha birlashtirilgan).

        Raises:
            FileParsingError: Fayl o'qilmasa yoki matn topilmasa
                (masalan, skanerlangan PDF bo'lsa - bunday holda OCR kerak bo'ladi).
        """
        lines: list[str] = []
        try:
            with pdfplumber.open(str(file_path)) as pdf:
                for page_number, page in enumerate(pdf.pages, start=1):
                    page_text = page.extract_text() or ""
                    if page_text.strip():
                        lines.append(page_text.strip())
                    else:
                        logger.warning(
                            "PDF'ning %d-sahifasida matn topilmadi (ehtimol skanerlangan rasm).",
                            page_number,
                        )
        except Exception as exc:  # noqa: BLE001
            raise FileParsingError(f"PDF faylni o'qib bo'lmadi: {exc}") from exc

        result = "\n".join(lines)
        if not result.strip():
            raise FileParsingError(
                "PDF fayl ichida matn topilmadi. Agar bu skanerlangan hujjat bo'lsa, "
                "uni rasm (JPG/PNG) sifatida yuboring - OCR orqali o'qib beramiz."
            )

        logger.info("PDF fayldan %d sahifa matni ajratildi.", len(lines))
        return result

    @staticmethod
    def parse_plain_text(raw_text: str) -> str:
        """Foydalanuvchi to'g'ridan-to'g'ri yuborgan matnni tozalab qaytaradi.

        Args:
            raw_text: Telegram xabaridan olingan xom matn.

        Returns:
            Ortiqcha bo'shliqlardan tozalangan matn.

        Raises:
            FileParsingError: Matn bo'sh bo'lsa.
        """
        cleaned = raw_text.strip()
        if not cleaned:
            raise FileParsingError("Yuborilgan matn bo'sh.")
        return cleaned
