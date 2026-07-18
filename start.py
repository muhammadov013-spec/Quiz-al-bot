"""
handlers/start.py

Botning kirish nuqtasi bo'lgan `/start` buyrug'i va asosiy menyu bilan bog'liq
callback'larni boshqaruvchi router.
"""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from database.db import Database
from utils.keyboards import CB_CREATE_QUIZ, CB_HELP, main_menu_keyboard
from utils.logger import get_logger
from utils.states import QuizCreationStates

logger = get_logger(__name__)

router = Router(name="start")

_WELCOME_TEXT = (
    "👋 Assalomu alaykum, {name}!\n\n"
    "Men <b>AI Quiz Bot</b>man. Sizga Word, PDF, rasm yoki oddiy matndagi "
    "testlarni avtomatik aniqlab, ular asosida Telegram Quiz (so'rovnoma) "
    "yaratishda yordam beraman.\n\n"
    "Boshlash uchun quyidagi tugmalardan birini tanlang 👇"
)

_HELP_TEXT = (
    "ℹ️ <b>Botdan qanday foydalanish mumkin</b>\n\n"
    "1️⃣ \"📝 Test yaratish\" tugmasini bosing.\n"
    "2️⃣ Testlar yozilgan faylni yuboring: <b>DOCX</b>, <b>PDF</b>, <b>JPG/PNG</b> "
    "yoki shunchaki matn ko'rinishida yozib yuboring.\n"
    "3️⃣ Men fayldan matnni ajratib, sun'iy intellekt yordamida savol va "
    "javob variantlarini aniqlayman.\n"
    "4️⃣ Nechta savol topilganini ko'rsataman, siz tasdiqlaysiz.\n"
    "5️⃣ Tasdiqdan so'ng har bir savol alohida Telegram Quiz Poll sifatida yuboriladi.\n\n"
    "Har qanday vaqtda /start buyrug'i orqali asosiy menyuga qaytishingiz mumkin."
)


@router.message(CommandStart())
async def handle_start(message: Message, state: FSMContext, database: Database) -> None:
    """`/start` buyrug'ini qayta ishlaydi: foydalanuvchini bazaga yozadi va menyuni chiqaradi.

    Args:
        message: Kiruvchi Telegram xabari.
        state: Joriy FSM konteksti (holatni tozalash uchun).
        database: Ma'lumotlar bazasi bilan ishlash uchun repository.
    """
    await state.clear()

    user = message.from_user
    if user is not None:
        await database.upsert_user(
            user_id=user.id,
            username=user.username,
            full_name=user.full_name,
        )

    display_name = user.full_name if user else "foydalanuvchi"
    await message.answer(
        _WELCOME_TEXT.format(name=display_name),
        reply_markup=main_menu_keyboard(),
    )
    logger.info("Foydalanuvchi %s (%s) botni ishga tushirdi.", display_name, user.id if user else "?")


@router.callback_query(F.data == CB_HELP)
async def handle_help_callback(callback: CallbackQuery) -> None:
    """"Yordam" tugmasi bosilganda yordam matnini ko'rsatadi.

    Args:
        callback: Foydalanuvchi bosgan inline tugma callback'i.
    """
    if callback.message is not None:
        await callback.message.edit_text(_HELP_TEXT, reply_markup=main_menu_keyboard())
    await callback.answer()


@router.callback_query(F.data == CB_CREATE_QUIZ)
async def handle_create_quiz_callback(callback: CallbackQuery, state: FSMContext) -> None:
    """"Test yaratish" tugmasi bosilganda foydalanuvchidan fayl/matn kutish holatiga o'tadi.

    Args:
        callback: Foydalanuvchi bosgan inline tugma callback'i.
        state: Joriy FSM konteksti.
    """
    await state.set_state(QuizCreationStates.waiting_for_source)

    prompt_text = (
        "📤 Testlar yozilgan faylni yuboring:\n\n"
        "• <b>DOCX</b> (Word hujjati)\n"
        "• <b>PDF</b>\n"
        "• <b>JPG / PNG</b> (rasm)\n"
        "• yoki shunchaki testni matn ko'rinishida yozib yuboring\n\n"
        "Bekor qilish uchun /start buyrug'ini yuboring."
    )
    if callback.message is not None:
        await callback.message.edit_text(prompt_text)
    await callback.answer()
