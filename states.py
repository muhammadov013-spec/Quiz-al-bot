"""
utils/states.py

aiogram FSM (Finite State Machine) uchun holatlar (states) shu yerda e'lon qilinadi.
Foydalanuvchi bilan bo'ladigan ko'p bosqichli suhbat (fayl yuborish -> tasdiqlash ->
quiz yaratish) shu holatlar orqali boshqariladi.
"""

from aiogram.fsm.state import State, StatesGroup


class QuizCreationStates(StatesGroup):
    """Test (quiz) yaratish jarayonining bosqichlari."""

    # Foydalanuvchi fayl yoki matn yuborishini kutish holati
    waiting_for_source = State()

    # AI tomonidan aniqlangan savollarni foydalanuvchi tasdiqlashini kutish holati
    waiting_for_confirmation = State()

    # Quiz Telegram'ga yuborilayotgan holat (bandlikni bildirish uchun)
    generating_quiz = State()
