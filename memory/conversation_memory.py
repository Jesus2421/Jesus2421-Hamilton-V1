from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path


DEFAULT_DATABASE_PATH = (
    Path(__file__).resolve().parent.parent / "data" / "hamilton_history.sqlite3"
)


class ConversationMemory:
    def __init__(self, database_path: str | Path = DEFAULT_DATABASE_PATH) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS conversation_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.commit()

    def load_messages(self, limit: int) -> list[dict[str, str]]:
        if limit <= 0:
            return []

        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT role, content
                FROM conversation_messages
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            {"role": role, "content": content}
            for role, content in reversed(rows)
        ]

    def save_exchange(self, user_text: str, assistant_text: str, limit: int) -> None:
        with closing(self._connect()) as connection, connection:
            connection.executemany(
                "INSERT INTO conversation_messages (role, content) VALUES (?, ?)",
                [("user", user_text), ("assistant", assistant_text)],
            )
            if limit <= 0:
                connection.execute("DELETE FROM conversation_messages")
            else:
                connection.execute(
                    """
                    DELETE FROM conversation_messages
                    WHERE id NOT IN (
                        SELECT id
                        FROM conversation_messages
                        ORDER BY id DESC
                        LIMIT ?
                    )
                    """,
                    (limit,),
                )

    def clear(self) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute("DELETE FROM conversation_messages")

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.database_path, timeout=5)