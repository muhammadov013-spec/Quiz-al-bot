"""
database/models.py

Ilova bo'ylab ishlatiladigan domain modellari (ma'lumot tuzilmalari).
Bu klasslar hech qanday tashqi kutubxonaga bog'liq emas - ular sof Python
dataclasslari bo'lib, biznes-logikani ma'lumotlar bazasi sxemasidan ajratib turadi.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class SourceType(str, Enum):
    """Foydalanuvchi yuborgan manba turi."""

    DOCX = "docx"
    PDF = "pdf"
    IMAGE = "image"
    TEXT = "text"


@dataclass(slots=True)
class QuizQuestion:
    """Bitta test savolini ifodalovchi model.

    Attributes:
        question: Savol matni.
        options: Variantlar ro'yxati (2 dan 10 tagacha, Telegram Poll cheklovi).
        correct_option_index: To'g'ri javob variantining indeksi (0-based).
            Agar AI to'g'ri javobni aniqlay olmasa, None bo'lishi mumkin -
            bunday holda savol quiz yaratishda o'tkazib yuboriladi yoki
            foydalanuvchidan so'raladi.
        explanation: Ixtiyoriy tushuntirish matni (Telegram Poll'da ko'rsatiladi).
    """

    question: str
    options: list[str]
    correct_option_index: int | None
    explanation: str | None = None

    def is_valid(self) -> bool:
        """Savol Telegram Quiz Poll yaratish uchun yaroqli ekanligini tekshiradi.

        Telegram cheklovlari: savol matni <= 300 belgi, variantlar soni 2-10 ta,
        har bir variant <= 100 belgi, to'g'ri javob indeksi belgilangan bo'lishi kerak.

        Returns:
            Savol barcha shartlarga javob bersa True, aks holda False.
        """
        if not self.question or len(self.question) > 300:
            return False
        if not (2 <= len(self.options) <= 10):
            return False
        if any(not opt or len(opt) > 100 for opt in self.options):
            return False
        if self.correct_option_index is None:
            return False
        if not (0 <= self.correct_option_index < len(self.options)):
            return False
        return True


@dataclass(slots=True)
class QuizBatch:
    """Bir marta yuklangan fayl/matndan aniqlangan savollar to'plami.

    Attributes:
        user_id: Telegram foydalanuvchi ID'si.
        source_type: Manba turi (docx, pdf, image, text).
        questions: Aniqlangan savollar ro'yxati.
        created_at: Yaratilgan vaqt.
    """

    user_id: int
    source_type: SourceType
    questions: list[QuizQuestion] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)

    @property
    def valid_questions(self) -> list[QuizQuestion]:
        """Faqat Telegram Poll uchun yaroqli savollarni qaytaradi."""
        return [q for q in self.questions if q.is_valid()]


@dataclass(slots=True)
class UserRecord:
    """Foydalanuvchi haqidagi statistik yozuv.

    Attributes:
        user_id: Telegram foydalanuvchi ID'si.
        username: Telegram username (bo'lmasligi mumkin).
        full_name: To'liq ism.
        total_quizzes_created: Jami yaratilgan quizlar soni.
        total_questions_generated: Jami generatsiya qilingan savollar soni.
        first_seen: Botdan birinchi foydalangan vaqt.
    """

    user_id: int
    username: str | None
    full_name: str
    total_quizzes_created: int = 0
    total_questions_generated: int = 0
    first_seen: datetime = field(default_factory=datetime.utcnow)
