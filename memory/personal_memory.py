from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path


DEFAULT_DATABASE_PATH = (
    Path(__file__).resolve().parent.parent / "data" / "hamilton_personal_memory.sqlite3"
)


class PersonalMemoryError(Exception):
    """Raised when durable personal memory cannot be read or changed."""


@dataclass(frozen=True)
class PersonalFact:
    id: int
    content: str
    source: str
    created_at: str


class PersonalMemory:
    def __init__(self, database_path: str | Path = DEFAULT_DATABASE_PATH) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with closing(self._connect()) as connection:
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS personal_facts (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        content TEXT NOT NULL,
                        content_normalized TEXT NOT NULL UNIQUE,
                        source TEXT NOT NULL,
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
                connection.commit()
        except sqlite3.Error as exc:
            raise PersonalMemoryError(f"No se pudo inicializar la memoria personal: {exc}") from exc

    def add_fact(self, content: str, source: str = "explicit") -> PersonalFact | None:
        content = content.strip()
        if not content:
            return None
        normalized = re.sub(r"\s+", " ", content.casefold()).strip()
        try:
            with closing(self._connect()) as connection, connection:
                connection.execute(
                    """
                    INSERT INTO personal_facts (content, content_normalized, source)
                    VALUES (?, ?, ?)
                    ON CONFLICT(content_normalized) DO UPDATE SET
                        content = excluded.content,
                        source = excluded.source
                    """,
                    (content, normalized, source),
                )
                row = connection.execute(
                    """
                    SELECT id, content, source, created_at
                    FROM personal_facts
                    WHERE content_normalized = ?
                    """,
                    (normalized,),
                ).fetchone()
            if row is None:
                return None
            return PersonalFact(int(row[0]), row[1], row[2], row[3])
        except sqlite3.Error as exc:
            raise PersonalMemoryError(f"No se pudo guardar la memoria personal: {exc}") from exc

    def list_facts(self, limit: int = 50) -> list[PersonalFact]:
        if limit <= 0:
            return []
        try:
            with closing(self._connect()) as connection:
                rows = connection.execute(
                    """
                    SELECT id, content, source, created_at
                    FROM personal_facts
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            return [PersonalFact(int(row[0]), row[1], row[2], row[3]) for row in rows]
        except sqlite3.Error as exc:
            raise PersonalMemoryError(f"No se pudo listar la memoria personal: {exc}") from exc

    def search(self, query: str, limit: int = 8) -> list[PersonalFact]:
        terms = list(dict.fromkeys(re.findall(r"[^\W_]{3,}", query.casefold())))
        facts = self.list_facts(limit=100)
        if not terms:
            return facts[:limit]

        def score(fact: PersonalFact) -> int:
            text = fact.content.casefold()
            return sum(1 for term in terms if term in text)

        ranked = sorted(
            (fact for fact in facts if score(fact) > 0),
            key=lambda fact: (-score(fact), -fact.id),
        )
        return ranked[:limit]

    def forget(self, fact_id: int) -> bool:
        try:
            with closing(self._connect()) as connection, connection:
                cursor = connection.execute(
                    "DELETE FROM personal_facts WHERE id = ?",
                    (fact_id,),
                )
                return cursor.rowcount > 0
        except sqlite3.Error as exc:
            raise PersonalMemoryError(f"No se pudo olvidar el dato: {exc}") from exc

    def clear(self) -> None:
        try:
            with closing(self._connect()) as connection, connection:
                connection.execute("DELETE FROM personal_facts")
        except sqlite3.Error as exc:
            raise PersonalMemoryError(f"No se pudo borrar la memoria personal: {exc}") from exc

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.database_path, timeout=5)
