"""
handlers/quiz.py

Quiz yaratish oqimining asosiy qismi:
1. Foydalanuvchidan fayl (DOCX/PDF/rasm) yoki matn qabul qilish.
2. QuizService orqali savollarni aniqlash.
3. Oldindan ko'rish va tasdiqlashni so'rash.
4. Tasdiqlangandan so'ng har bir savolni alohida Telegram Quiz Poll sifatida yuborish.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Document, Message, PhotoSize

from config.config import AppConfig
from database.db import Database
from database.models import QuizBatch
from services.quiz_service import QuizGenerationError, QuizService
from utils.keyboards import CB_CANCEL, CB_CONFIRM_NO, CB_CONFIRM_YES, confirmation_keyboard, main_menu_keyboard
from utils.logger import get_logger
from utils.states import QuizCreationStates

logger = get_logger(__name__)

router = Router(name="quiz")

# FSM konteksti ichida QuizBatch'ni saqlash uchun kalit
_STATE_KEY_BATCH = "quiz_batch"

_UNRECOGNIZED_TEXT = (
    "❌ Tushunarli test aniqlanmadi.\n\n"
    "Iltimos, tarkibida savol va javob variantlari (A, B, C, D kabi) bo'lgan "
    "fayl yoki matn yuboring."
)

_SUPPORTED_DOCX_MIME = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)
_SUPPORTED_PDF_MIME = "application/pdf"


def _batch_to_state_dict(batch: QuizBatch) -> dict:
    """QuizBatch obyektini FSM storage'da saqlash uchun oddiy dict ko'rinishiga o'giradi.

    aiogram FSM storage odatda JSON-serializable ma'lumotlarni saqlaydi, shuning
    uchun dataclass obyektni to'g'ridan-to'g'ri saqlashning o'rniga dict'ga aylantiramiz.

    Args:
        batch: Saqlanadigan QuizBatch obyekti.

    Returns:
        FSM konteksti uchun mos dict.
    """
    return {
        "user_id": batch.user_id,
        "source_type": batch.source_type.value,
        "questions": [
            {
                "question": q.question,
                "options": q.options,
                "correct_option_index": q.correct_option_index,
                "explanation": q.explanation,
            }
            for q in batch.valid_questions
        ],
    }


async def _download_telegram_file(message: Message, file_id: str, suffix: str) -> Path:
    """Telegram serverida saqlangan faylni vaqtinchalik lokal faylga yuklab oladi.

    Args:
        message: Faylni yuborgan xabar (bot obyektiga kirish uchun).
        file_id: Telegram fayl identifikatori.
        suffix: Vaqtinchalik fayl uchun kengaytma (masalan, ".docx").

    Returns:
        Yuklab olingan faylning lokal manzili.
    """
    bot = message.bot
    assert bot is not None  # aiogram har doim message.bot'ni to'ldiradi

    file_info = await bot.get_file(file_id)
    assert file_info.file_path is not None

    tmp_file = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    tmp_path = Path(tmp_file.name)
    tmp_file.close()

    await bot.download_file(file_info.file_path, destination=tmp_path)
    return tmp_path


async def _process_batch_result(
    message: Message,
    state: FSMContext,
    batch: QuizBatch,
) -> None:
    """Aniqlangan QuizBatch natijasini foydalanuvchiga ko'rsatadi (oldindan ko'rish).

    Agar yaroqli savol topilmasa, xatolik xabarini chiqaradi va holatni tozalaydi.
    Aks holda, savollar sonini ko'rsatib, tasdiqlashni so'raydi.

    Args:
        message: Javob yuboriladigan xabar konteksti.
        state: Joriy FSM konteksti.
        batch: Aniqlangan savollar to'plami.
    """
    valid_count = len(batch.valid_questions)
    total_count = len(batch.questions)

    if valid_count == 0:
        await message.answer(_UNRECOGNIZED_TEXT, reply_markup=main_menu_keyboard())
        await state.clear()
        return

    skipped = total_count - valid_count
    preview_lines = [f"✅ <b>{valid_count} ta savol topildi.</b>"]
    if skipped > 0:
        preview_lines.append(
            f"⚠️ {skipped} ta savol noto'liq formatda bo'lgani uchun o'tkazib yuborildi."
        )
    preview_lines.append("\nBirinchi savol namunasi:")
    first = batch.valid_questions[0]
    options_preview = "\n".join(
        f"{chr(65 + i)}) {opt}" for i, opt in enumerate(first.options)
    )
    preview_lines.append(f"\n<b>{first.question}</b>\n{options_preview}")
    preview_lines.append("\nUshbu savollar asosida Telegram Quiz yaratilsinmi?")

    await state.update_data(**{_STATE_KEY_BATCH: _batch_to_state_dict(batch)})
    await state.set_state(QuizCreationStates.waiting_for_confirmation)

    await message.answer("\n".join(preview_lines), reply_markup=confirmation_keyboard())


@router.message(QuizCreationStates.waiting_for_source, F.document)
async def handle_document(
    message: Message, state: FSMContext, quiz_service: QuizService, config: AppConfig
) -> None:
    """DOCX yoki PDF fayl sifatida yuborilgan hujjatni qayta ishlaydi.

    Args:
        message: Fayl biriktirilgan xabar.
        state: Joriy FSM konteksti.
        quiz_service: Quiz yaratish orkestratori.
        config: Ilova konfiguratsiyasi (limitlar uchun).
    """
    document: Document = message.document  # type: ignore[assignment]
    mime_type = document.mime_type or ""
    file_name = document.file_name or ""

    status_message = await message.answer("⏳ Fayl qayta ishlanmoqda, biroz kuting...")

    try:
        if mime_type == _SUPPORTED_DOCX_MIME or file_name.lower().endswith(".docx"):
            tmp_path = await _download_telegram_file(message, document.file_id, ".docx")
            try:
                batch = await quiz_service.build_batch_from_docx(message.from_user.id, tmp_path)
            finally:
                tmp_path.unlink(missing_ok=True)
        elif mime_type == _SUPPORTED_PDF_MIME or file_name.lower().endswith(".pdf"):
            tmp_path = await _download_telegram_file(message, document.file_id, ".pdf")
            try:
                batch = await quiz_service.build_batch_from_pdf(message.from_user.id, tmp_path)
            finally:
                tmp_path.unlink(missing_ok=True)
        else:
            await status_message.edit_text(
                "❌ Fayl formati qo'llab-quvvatlanmaydi. Iltimos, DOCX yoki PDF fayl yuboring."
            )
            return
    except QuizGenerationError as exc:
        logger.warning("Fayl qayta ishlashda xatolik: %s", exc)
        await status_message.edit_text(f"❌ Xatolik: {exc}")
        return
    except Exception:  # noqa: BLE001
        logger.exception("Kutilmagan xatolik fayl qayta ishlashda.")
        await status_message.edit_text("❌ Kutilmagan xatolik yuz berdi. Qaytadan urinib ko'ring.")
        return

    await status_message.delete()
    await _process_batch_result(message, state, batch)


@router.message(QuizCreationStates.waiting_for_source, F.photo)
async def handle_photo(message: Message, state: FSMContext, quiz_service: QuizService) -> None:
    """Rasm (JPG/PNG) sifatida yuborilgan testni OCR orqali qayta ishlaydi.

    Args:
        message: Rasm biriktirilgan xabar.
        state: Joriy FSM konteksti.
        quiz_service: Quiz yaratish orkestratori.
    """
    photo_sizes: list[PhotoSize] = message.photo  # type: ignore[assignment]
    largest_photo = photo_sizes[-1]  # Telegram rasmlarni o'sish tartibida beradi

    status_message = await message.answer("⏳ Rasmdan matn o'qilmoqda (OCR), biroz kuting...")

    tmp_path: Path | None = None
    try:
        tmp_path = await _download_telegram_file(message, largest_photo.file_id, ".jpg")
        batch = await quiz_service.build_batch_from_image(message.from_user.id, tmp_path)
    except QuizGenerationError as exc:
        logger.warning("Rasm qayta ishlashda xatolik: %s", exc)
        await status_message.edit_text(f"❌ Xatolik: {exc}")
        return
    except Exception:  # noqa: BLE001
        logger.exception("Kutilmagan xatolik rasm qayta ishlashda.")
        await status_message.edit_text("❌ Kutilmagan xatolik yuz berdi. Qaytadan urinib ko'ring.")
        return
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)

    await status_message.delete()
    await _process_batch_result(message, state, batch)


@router.message(QuizCreationStates.waiting_for_source, F.document.mime_type.startswith("image/"))
async def handle_image_as_document(
    message: Message, state: FSMContext, quiz_service: QuizService
) -> None:
    """Rasm fayl sifatida (siqilmagan holda, "Document" ko'rinishida) yuborilganda qayta ishlaydi.

    Telegram'da rasmlarni ba'zan foydalanuvchilar sifatni saqlash uchun "File"
    (Document) sifatida yuboradi - bu handler shu holatni qamrab oladi.

    Args:
        message: Rasm-hujjat biriktirilgan xabar.
        state: Joriy FSM konteksti.
        quiz_service: Quiz yaratish orkestratori.
    """
    document: Document = message.document  # type: ignore[assignment]
    status_message = await message.answer("⏳ Rasmdan matn o'qilmoqda (OCR), biroz kuting...")

    tmp_path: Path | None = None
    try:
        suffix = ".png" if "png" in (document.mime_type or "") else ".jpg"
        tmp_path = await _download_telegram_file(message, document.file_id, suffix)
        batch = await quiz_service.build_batch_from_image(message.from_user.id, tmp_path)
    except QuizGenerationError as exc:
        logger.warning("Rasm-hujjatni qayta ishlashda xatolik: %s", exc)
        await status_message.edit_text(f"❌ Xatolik: {exc}")
        return
    except Exception:  # noqa: BLE001
        logger.exception("Kutilmagan xatolik rasm-hujjatni qayta ishlashda.")
        await status_message.edit_text("❌ Kutilmagan xatolik yuz berdi. Qaytadan urinib ko'ring.")
        return
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)

    await status_message.delete()
    await _process_batch_result(message, state, batch)


@router.message(QuizCreationStates.waiting_for_source, F.text)
async def handle_plain_text(message: Message, state: FSMContext, quiz_service: QuizService) -> None:
    """Foydalanuvchi to'g'ridan-to'g'ri yuborgan matnni qayta ishlaydi.

    Args:
        message: Matnli xabar.
        state: Joriy FSM konteksti.
        quiz_service: Quiz yaratish orkestratori.
    """
    status_message = await message.answer("⏳ Matn tahlil qilinmoqda, biroz kuting...")

    try:
        batch = await quiz_service.build_batch_from_plain_text(message.from_user.id, message.text or "")
    except QuizGenerationError as exc:
        logger.warning("Matnni qayta ishlashda xatolik: %s", exc)
        await status_message.edit_text(f"❌ Xatolik: {exc}")
        return
    except Exception:  # noqa: BLE001
        logger.exception("Kutilmagan xatolik matnni qayta ishlashda.")
        await status_message.edit_text("❌ Kutilmagan xatolik yuz berdi. Qaytadan urinib ko'ring.")
        return

    await status_message.delete()
    await _process_batch_result(message, state, batch)


@router.message(QuizCreationStates.waiting_for_source)
async def handle_unsupported_content(message: Message) -> None:
    """`waiting_for_source` holatida qo'llab-quvvatlanmaydigan kontent kelganda ishlaydi.

    Args:
        message: Qo'llab-quvvatlanmaydigan turdagi xabar (masalan, video, ovozli xabar).
    """
    await message.answer(
        "❌ Bu turdagi kontentni qayta ishlay olmayman.\n"
        "Iltimos, DOCX, PDF, JPG/PNG fayl yoki oddiy matn yuboring."
    )


@router.callback_query(QuizCreationStates.waiting_for_confirmation, F.data == CB_CONFIRM_YES)
async def handle_confirm_yes(
    callback: CallbackQuery, state: FSMContext, database: Database
) -> None:
    """Foydalanuvchi savollarni tasdiqlaganda, har birini alohida Quiz Poll sifatida yuboradi.

    Args:
        callback: "✅ Ha" tugmasi bosilgan callback.
        state: Joriy FSM konteksti (QuizBatch shu yerda saqlangan).
        database: Statistika yozish uchun repository.
    """
    data = await state.get_data()
    batch_dict = data.get(_STATE_KEY_BATCH)

    if not batch_dict or not batch_dict.get("questions"):
        if callback.message is not None:
            await callback.message.edit_text(
                "❌ Ma'lumot topilmadi, iltimos qaytadan boshlang.",
                reply_markup=main_menu_keyboard(),
            )
        await state.clear()
        await callback.answer()
        return

    if callback.message is not None:
        await callback.message.edit_text("🚀 Quiz yaratilmoqda, iltimos kuting...")

    chat_id = callback.message.chat.id if callback.message else callback.from_user.id
    bot = callback.bot
    assert bot is not None

    sent_count = 0
    for question in batch_dict["questions"]:
        try:
            await bot.send_poll(
                chat_id=chat_id,
                question=question["question"],
                options=question["options"],
                type="quiz",
                correct_option_id=question["correct_option_index"],
                explanation=question.get("explanation") or None,
                is_anonymous=False,
            )
            sent_count += 1
        except Exception:  # noqa: BLE001
            logger.exception("Poll yuborishda xatolik: %s", question.get("question"))

    await database.log_quiz_creation(
        user_id=callback.from_user.id,
        source_type=batch_dict.get("source_type", "text"),
        question_count=sent_count,
    )

    if callback.message is not None:
        await callback.message.answer(
            f"✅ {sent_count} ta Quiz Poll muvaffaqiyatli yaratildi!",
            reply_markup=main_menu_keyboard(),
        )

    await state.clear()
    await callback.answer()


@router.callback_query(QuizCreationStates.waiting_for_confirmation, F.data == CB_CONFIRM_NO)
async def handle_confirm_no(callback: CallbackQuery, state: FSMContext) -> None:
    """Foydalanuvchi savollarni rad etganda, jarayonni bekor qiladi.

    Args:
        callback: "❌ Yo'q" tugmasi bosilgan callback.
        state: Joriy FSM konteksti (tozalanadi).
    """
    if callback.message is not None:
        await callback.message.edit_text(
            "🚫 Bekor qilindi. Qaytadan boshlash uchun bosh menyudan foydalaning.",
            reply_markup=main_menu_keyboard(),
        )
    await state.clear()
    await callback.answer()


@router.callback_query(F.data == CB_CANCEL)
async def handle_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    """Har qanday holatda umumiy "Bekor qilish" tugmasini qayta ishlaydi.

    Args:
        callback: "🚫 Bekor qilish" tugmasi bosilgan callback.
        state: Joriy FSM konteksti (tozalanadi).
    """
    await state.clear()
    if callback.message is not None:
        await callback.message.edit_text("🚫 Bekor qilindi.", reply_markup=main_menu_keyboard())
    await callback.answer()
