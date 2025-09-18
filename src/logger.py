import os
import sqlite3
from typing import Optional


class SQLiteLogger:
    """Logs conversations into a SQLite DB.

    Table: chat_logs(session_id TEXT, user_text TEXT, bot_text TEXT, language TEXT, timestamp TEXT)
    """

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._ensure_db()

    def _ensure_db(self) -> None:
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT,
                    user_text TEXT,
                    bot_text TEXT,
                    language TEXT,
                    timestamp TEXT
                )
                """
            )
            conn.commit()

    def log(self, session_id: str, user_text: str, bot_text: str, language: str, timestamp: str) -> None:
        # Privacy: do not store sensitive data. The app does not collect any.
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO chat_logs(session_id, user_text, bot_text, language, timestamp) VALUES (?, ?, ?, ?, ?)",
                (session_id, user_text, bot_text, language, timestamp),
            )
            conn.commit()
