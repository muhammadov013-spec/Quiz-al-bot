"""
database/db.py

SQLite ma'lumotlar bazasi bilan asinxron ishlash uchun repository qatlami.
`aiosqlite` kutubxonasidan foydalanadi, shunda bot event loop bloklanmaydi.

Bu modul faqat ma'lumotlar bazasi bilan bog'liq operatsiyalarni bajaradi -
biznes-logika (masalan, quiz generatsiyasi) bu yerda emas, services/ da bo'ladi.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import aiosqlite

from database.models import UserRecord
from utils.logger import get_logger

logger = get_logger(__name__)


_CREATE_USERS_TABLE = """
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    full_name TEXT NOT NULL,
    total_quizzes_created INTEGER NOT NULL DEFAULT 0,
    total_questions_generated INTEGER NOT NULL DEFAULT 0,
    first_seen TEXT NOT NULL
);
"""

_CREATE_QUIZ_LOG_TABLE = """
CREATE TABLE IF NOT EXISTS quiz_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    source_type TEXT NOT NULL,
    question_count INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (user_id)
);
"""


class Database:
    """SQLite ma'lumotlar bazasi bilan ishlovchi asinxron repository klassi.

    Ushbu klass ilova butun umri davomida bitta ulanish (connection) ushlab
    turadi va barcha CRUD operatsiyalarini shu ulanish orqali bajaradi.
    """

    def __init__(self, db_path: Path) -> None:
        """
        Args:
            db_path: SQLite fayl manzili.
        """
        self._db_path = db_path
        self._connection: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        """Ma'lumotlar bazasiga ulanadi va kerakli jadvallarni yaratadi."""
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = await aiosqlite.connect(self._db_path)
        self._connection.row_factory = aiosqlite.Row
        await self._connection.execute(_CREATE_USERS_TABLE)
        await self._connection.execute(_CREATE_QUIZ_LOG_TABLE)
        await self._connection.commit()
        logger.info("Ma'lumotlar bazasiga muvaffaqiyatli ulanildi: %s", self._db_path)

    async def close(self) -> None:
        """Ma'lumotlar bazasi ulanishini yopadi."""
        if self._connection is not None:
            await self._connection.close()
            logger.info("Ma'lumotlar bazasi ulanishi yopildi.")

    def _require_connection(self) -> aiosqlite.Connection:
        """Ulanish mavjudligini tekshiradi va uni qaytaradi.

        Raises:
            RuntimeError: Agar `connect()` chaqirilmagan bo'lsa.
        """
        if self._connection is None:
            raise RuntimeError("Database ulanmagan. Avval `connect()` ni chaqiring.")
        return self._connection

    async def upsert_user(self, user_id: int, username: str | None, full_name: str) -> None:
        """Foydalanuvchini bazaga qo'shadi (mavjud bo'lsa, o'zgartirmaydi).

        Args:
            user_id: Telegram foydalanuvchi ID'si.
            username: Telegram username.
            full_name: Foydalanuvchining to'liq ismi.
        """
        conn = self._require_connection()
        await conn.execute(
            """
            INSERT INTO users (user_id, username, full_name, first_seen)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                username = excluded.username,
                full_name = excluded.full_name
            """,
            (user_id, username, full_name, datetime.utcnow().isoformat()),
        )
        await conn.commit()

    async def log_quiz_creation(self, user_id: int, source_type: str, question_count: int) -> None:
        """Yaratilgan quiz haqida statistik yozuvni saqlaydi va foydalanuvchi
        statistikasini yangilaydi.

        Args:
            user_id: Telegram foydalanuvchi ID'si.
            source_type: Manba turi ("docx", "pdf", "image", "text").
            question_count: Yaratilgan savollar soni.
        """
        conn = self._require_connection()
        await conn.execute(
            """
            INSERT INTO quiz_log (user_id, source_type, question_count, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, source_type, question_count, datetime.utcnow().isoformat()),
        )
        await conn.execute(
            """
            UPDATE users
            SET total_quizzes_created = total_quizzes_created + 1,
                total_questions_generated = total_questions_generated + ?
            WHERE user_id = ?
            """,
            (question_count, user_id),
        )
        await conn.commit()

    async def get_user(self, user_id: int) -> UserRecord | None:
        """Foydalanuvchi haqidagi to'liq ma'lumotni qaytaradi.

        Args:
            user_id: Telegram foydalanuvchi ID'si.

        Returns:
            UserRecord obyekti yoki topilmasa None.
        """
        conn = self._require_connection()
        cursor = await conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        row = await cursor.fetchone()
        if row is None:
            return None
        return UserRecord(
            user_id=row["user_id"],
            username=row["username"],
            full_name=row["full_name"],
            total_quizzes_created=row["total_quizzes_created"],
            total_questions_generated=row["total_questions_generated"],
            first_seen=datetime.fromisoformat(row["first_seen"]),
        )
