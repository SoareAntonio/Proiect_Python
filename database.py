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
        """Creează tabelul pentru preferințele utilizatorilor dacă nu există deja."""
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

    def set_default_city(self, user_id: int, city: str):
        """Salvează sau actualizează orașul implicit al unui utilizator."""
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
        """Salvează sau actualizează unitățile de măsură ('metric' sau 'imperial')."""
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
        """Returnează preferințele utilizatorului sau valorile implicite."""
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