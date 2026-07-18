"""
services/ai_service.py

AI (Katta til modeli) orqali xom matndan test savollarini aniqlab, tuzilgan
(structured) JSON ko'rinishiga o'tkazuvchi servis.

Kengaytirish oson bo'lishi uchun `AIProvider` abstrakt bazaviy klassi orqali
turli provayderlar (OpenAI, Claude, ...) bir xil interfeys ostida ulanadi.
Yangi provayder qo'shish uchun shunchaki `AIProvider`ni meros olib,
`generate_json` metodini amalga oshirish kifoya.
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod

from openai import AsyncOpenAI

from database.models import QuizQuestion
from utils.logger import get_logger

logger = get_logger(__name__)


class AIServiceError(Exception):
    """AI bilan ishlashda xatolik yuz berganda ko'tariladigan istisno."""


_SYSTEM_PROMPT = """\
Sen test (quiz) savollarini matndan ajratib oluvchi yordamchisan.
Senga foydalanuvchi hujjatidan olingan xom matn beriladi. Bu matnda bir yoki
bir nechta test savollari bo'lishi mumkin (savol + bir nechta javob varianti,
ba'zan to'g'ri javob belgilangan, ba'zan belgilanmagan).

Vazifang:
1. Matndagi barcha test savollarini top.
2. Har bir savol uchun: savol matni, javob variantlari (kamida 2 ta,
   ko'pi bilan 6 ta) va agar aniqlansa to'g'ri javobning indeksini (0 dan boshlab) top.
3. Turli formatlardagi testlarni tanish: "A) ...", "1. ...", "a. ...",
   yulduzcha (*) yoki qalin harf bilan belgilangan to'g'ri javoblarni ham aniqla.
4. Agar to'g'ri javob hech qanday tarzda ko'rsatilmagan bo'lsa,
   "correct_option_index" maydonini `null` qilib qo'y.
5. Test bo'lmagan matnlarni (sarlavha, izoh, sahifa raqami) e'tiborsiz qoldir.

Javobni FAQAT quyidagi JSON formatida qaytar, boshqa hech qanday matn,
izoh yoki markdown belgilarisiz:

{
  "questions": [
    {
      "question": "Savol matni",
      "options": ["Variant A", "Variant B", "Variant C", "Variant D"],
      "correct_option_index": 0,
      "explanation": null
    }
  ]
}

Agar matnda umuman test topilmasa, {"questions": []} qaytar.
"""


class AIProvider(ABC):
    """Turli AI provayderlar uchun umumiy abstrakt interfeys."""

    @abstractmethod
    async def generate_json(self, user_text: str) -> str:
        """Berilgan matn asosida AI'dan JSON ko'rinishidagi javob oladi.

        Args:
            user_text: Foydalanuvchi hujjatidan ajratilgan xom matn.

        Returns:
            AI qaytargan xom JSON satri (string).

        Raises:
            AIServiceError: AI so'rovida xatolik yuz bersa.
        """
        raise NotImplementedError


class OpenAIProvider(AIProvider):
    """OpenAI Chat Completions API orqali ishlovchi provayder implementatsiyasi."""

    def __init__(self, api_key: str, model: str, timeout: int = 60) -> None:
        """
        Args:
            api_key: OpenAI API kaliti.
            model: Foydalaniladigan model nomi (masalan, "gpt-4o-mini").
            timeout: So'rov uchun maksimal kutish vaqti (soniyalarda).
        """
        self._client = AsyncOpenAI(api_key=api_key, timeout=timeout)
        self._model = model

    async def generate_json(self, user_text: str) -> str:
        """OpenAI modeliga so'rov yuborib, JSON javobni qaytaradi.

        Args:
            user_text: Tahlil qilinadigan xom matn.

        Returns:
            Model qaytargan JSON satri.

        Raises:
            AIServiceError: API so'rovi muvaffaqiyatsiz bo'lsa.
        """
        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": user_text},
                ],
                response_format={"type": "json_object"},
                temperature=0.1,
            )
        except Exception as exc:  # noqa: BLE001
            raise AIServiceError(f"OpenAI API so'rovida xatolik: {exc}") from exc

        content = response.choices[0].message.content
        if not content:
            raise AIServiceError("OpenAI bo'sh javob qaytardi.")
        return content


class QuizExtractionService:
    """Xom matndan `QuizQuestion` obyektlari ro'yxatini quruvchi yuqori darajali servis.

    Bu klass `AIProvider` interfeysiga bog'liq (dependency injection), shuning
    uchun OpenAI o'rniga Claude yoki boshqa provayder bilan almashtirish oson.
    """

    def __init__(self, provider: AIProvider, max_chars: int = 12000) -> None:
        """
        Args:
            provider: Ishlatiladigan AI provayder (OpenAIProvider va h.k.).
            max_chars: Bitta so'rovda AI'ga yuboriladigan matnning maksimal uzunligi.
                Juda uzun matnlar bo'laklarga bo'linadi (chunking).
        """
        self._provider = provider
        self._max_chars = max_chars

    async def extract_questions(self, raw_text: str) -> list[QuizQuestion]:
        """Xom matndan barcha test savollarini aniqlab, QuizQuestion ro'yxatini qaytaradi.

        Uzun matnlar bo'laklarga bo'linib, har biri alohida AI so'rovi orqali
        qayta ishlanadi, so'ng natijalar birlashtiriladi.

        Args:
            raw_text: Fayldan yoki OCR'dan olingan xom matn.

        Returns:
            Aniqlangan QuizQuestion obyektlari ro'yxati (bo'sh bo'lishi ham mumkin).

        Raises:
            AIServiceError: AI so'rovi yoki JSON tahlili muvaffaqiyatsiz bo'lsa.
        """
        chunks = self._split_into_chunks(raw_text)
        all_questions: list[QuizQuestion] = []

        for index, chunk in enumerate(chunks, start=1):
            logger.info("AI'ga %d/%d matn bo'lagi yuborilmoqda (%d belgi).", index, len(chunks), len(chunk))
            raw_json = await self._provider.generate_json(chunk)
            questions = self._parse_response(raw_json)
            all_questions.extend(questions)

        logger.info("Jami %d ta savol aniqlandi.", len(all_questions))
        return all_questions

    def _split_into_chunks(self, text: str) -> list[str]:
        """Uzun matnni AI kontekst chegarasiga sig'adigan bo'laklarga bo'ladi.

        Bo'lish paragraf chegaralari bo'yicha amalga oshiriladi, shunda bitta
        savol ikki bo'lakka bo'lib ketish ehtimoli kamayadi.

        Args:
            text: Bo'linadigan xom matn.

        Returns:
            Matn bo'laklari ro'yxati.
        """
        if len(text) <= self._max_chars:
            return [text]

        paragraphs = text.split("\n")
        chunks: list[str] = []
        current_chunk: list[str] = []
        current_length = 0

        for paragraph in paragraphs:
            paragraph_length = len(paragraph) + 1
            if current_length + paragraph_length > self._max_chars and current_chunk:
                chunks.append("\n".join(current_chunk))
                current_chunk = []
                current_length = 0
            current_chunk.append(paragraph)
            current_length += paragraph_length

        if current_chunk:
            chunks.append("\n".join(current_chunk))

        return chunks

    @staticmethod
    def _parse_response(raw_json: str) -> list[QuizQuestion]:
        """AI qaytargan JSON satrini `QuizQuestion` obyektlariga aylantiradi.

        Args:
            raw_json: AI'dan kelgan xom JSON satri.

        Returns:
            QuizQuestion obyektlari ro'yxati.

        Raises:
            AIServiceError: JSON noto'g'ri formatda bo'lsa.
        """
        try:
            data = json.loads(raw_json)
        except json.JSONDecodeError as exc:
            raise AIServiceError(f"AI javobini JSON sifatida o'qib bo'lmadi: {exc}") from exc

        raw_questions = data.get("questions", [])
        if not isinstance(raw_questions, list):
            raise AIServiceError("AI javobidagi 'questions' maydoni ro'yxat emas.")

        questions: list[QuizQuestion] = []
        for item in raw_questions:
            try:
                question_text = str(item["question"]).strip()
                options = [str(opt).strip() for opt in item["options"]]
                correct_index = item.get("correct_option_index")
                correct_index = int(correct_index) if correct_index is not None else None
                explanation = item.get("explanation")
            except (KeyError, TypeError, ValueError) as exc:
                logger.warning("Noto'g'ri formatdagi savol o'tkazib yuborildi: %s (%s)", item, exc)
                continue

            questions.append(
                QuizQuestion(
                    question=question_text,
                    options=options,
                    correct_option_index=correct_index,
                    explanation=str(explanation).strip() if explanation else None,
                )
            )

        return questions
