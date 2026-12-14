import datetime
import sqlite3
from typing import Optional


class Database:
    def __init__(self, db_path: str = "weather_bot.db"):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        """Creează tabelele necesare dacă nu există deja."""
        with self._get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    default_city TEXT,
                    units TEXT NOT NULL DEFAULT 'metric'
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS query_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    command TEXT NOT NULL,
                    city TEXT NOT NULL,
                    queried_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS subscriptions (
                    user_id INTEGER PRIMARY KEY,
                    channel_id INTEGER NOT NULL
                )
                """
            )

    # === Faza 2: Preferințe ===
    def set_default_city(self, user_id: int, city: str):
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO users (user_id, default_city)
                VALUES (?, ?)
                ON CONFLICT(user_id) DO UPDATE SET default_city = excluded.default_city
                """,
                (user_id, city),
            )

    def set_units(self, user_id: int, units: str):
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO users (user_id, units)
                VALUES (?, ?)
                ON CONFLICT(user_id) DO UPDATE SET units = excluded.units
                """,
                (user_id, units),
            )

    def get_user_settings(self, user_id: int) -> dict[str, Optional[str]]:
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT default_city, units FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()

        if row is None:
            return {"default_city": None, "units": "metric"}

        return {
            "default_city": row["default_city"],
            "units": row["units"],
        }

    def log_query(self, user_id: int, command: str, city: str):
        """Salvează o căutare în istoric cu data și ora curentă."""
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO query_history (user_id, command, city, queried_at)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, command, city, timestamp),
            )

    def get_user_history(self, user_id: int, limit: int = 10) -> list[dict[str, str]]:
        """Returnează ultimele `limit` căutări ale utilizatorului."""
        with self._get_connection() as conn:
            rows = conn.execute(
                """
                SELECT command, city, queried_at
                FROM query_history
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()

        return [dict(row) for row in rows]

    def add_subscription(self, user_id: int, channel_id: int):
        """Abonează utilizatorul la notificări zilnice pe canalul dat."""
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO subscriptions (user_id, channel_id)
                VALUES (?, ?)
                ON CONFLICT(user_id) DO UPDATE SET channel_id = excluded.channel_id
                """,
                (user_id, channel_id),
            )

    def remove_subscription(self, user_id: int) -> bool:
        """Elimină abonamentul. Returnează true dacă utilizatorul era abonat."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                "DELETE FROM subscriptions WHERE user_id = ?",
                (user_id,),
            )
            return cursor.rowcount > 0

    def get_all_subscribers(self) -> list[dict]:
        """Returnează toți utilizatorii abonați care au un oraș implicit setat."""
        with self._get_connection() as conn:
            rows = conn.execute(
                """
                SELECT u.user_id, u.default_city, u.units, s.channel_id
                FROM subscriptions s
                JOIN users u ON s.user_id = u.user_id
                WHERE u.default_city IS NOT NULL
                """
            ).fetchall()

        return [dict(row) for row in rows]