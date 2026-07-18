"""
utils/keyboards.py

Botning barcha inline va reply klaviaturalarini quruvchi funksiyalar.
Klaviaturalarni bir joyda ushlab turish handlerlarni toza va o'qishga oson qiladi.
"""

from __future__ import annotations

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

# Callback data konstantalari - handlerlar bilan bir xilligini saqlash uchun
CB_CREATE_QUIZ = "menu:create_quiz"
CB_HELP = "menu:help"
CB_CONFIRM_YES = "confirm:yes"
CB_CONFIRM_NO = "confirm:no"
CB_CANCEL = "action:cancel"


def main_menu_keyboard() -> InlineKeyboardMarkup:
    """Botning asosiy menyusi uchun inline klaviaturani yaratadi.

    Returns:
        "Test yaratish" va "Yordam" tugmalarini o'z ichiga olgan klaviatura.
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📝 Test yaratish", callback_data=CB_CREATE_QUIZ)],
            [InlineKeyboardButton(text="ℹ️ Yordam", callback_data=CB_HELP)],
        ]
    )


def confirmation_keyboard() -> InlineKeyboardMarkup:
    """Aniqlangan savollarni tasdiqlash uchun "Ha / Yo'q" klaviaturasini yaratadi.

    Returns:
        ✅ Ha va ❌ Yo'q tugmalarini o'z ichiga olgan klaviatura.
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Ha", callback_data=CB_CONFIRM_YES),
                InlineKeyboardButton(text="❌ Yo'q", callback_data=CB_CONFIRM_NO),
            ]
        ]
    )


def cancel_keyboard() -> InlineKeyboardMarkup:
    """Joriy amalni bekor qilish uchun klaviatura yaratadi.

    Returns:
        Bitta "Bekor qilish" tugmasidan iborat klaviatura.
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🚫 Bekor qilish", callback_data=CB_CANCEL)]]
    )


def back_to_menu_keyboard() -> InlineKeyboardMarkup:
    """Asosiy menyuga qaytish tugmasini yaratadi.

    Returns:
        Bitta "Bosh menyu" tugmasidan iborat klaviatura.
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🏠 Bosh menyu", callback_data=CB_HELP + ":back")]]
    )
