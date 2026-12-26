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
    category: str = "conocimiento"
    confidence: float = 1.0
    updated_at: str = ""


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
                        category TEXT NOT NULL DEFAULT 'conocimiento',
                        confidence REAL NOT NULL DEFAULT 1.0,
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS personal_fact_history (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        fact_id INTEGER NOT NULL,
                        content TEXT NOT NULL,
                        source TEXT NOT NULL,
                        category TEXT NOT NULL,
                        confidence REAL NOT NULL,
                        action TEXT NOT NULL,
                        changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
                columns = {
                    row[1]
                    for row in connection.execute(
                        "PRAGMA table_info(personal_facts)"
                    ).fetchall()
                }
                if "category" not in columns:
                    connection.execute(
                        "ALTER TABLE personal_facts ADD COLUMN "
                        "category TEXT NOT NULL DEFAULT 'conocimiento'"
                    )
                if "confidence" not in columns:
                    connection.execute(
                        "ALTER TABLE personal_facts ADD COLUMN "
                        "confidence REAL NOT NULL DEFAULT 1.0"
                    )
                if "updated_at" not in columns:
                    connection.execute(
                        "ALTER TABLE personal_facts ADD COLUMN "
                        "updated_at TEXT NOT NULL DEFAULT ''"
                    )
                    connection.execute(
                        "UPDATE personal_facts SET updated_at = created_at "
                        "WHERE updated_at = ''"
                    )
                connection.commit()
        except sqlite3.Error as exc:
            raise PersonalMemoryError(f"No se pudo inicializar la memoria personal: {exc}") from exc

    def add_fact(
        self,
        content: str,
        source: str = "explicit",
        category: str = "conocimiento",
        confidence: float = 1.0,
    ) -> PersonalFact | None:
        content = content.strip()
        if not content:
            return None
        if not 0.0 <= confidence <= 1.0:
            raise ValueError("La confianza debe estar entre 0 y 1.")
        normalized = re.sub(r"\s+", " ", content.casefold()).strip()
        try:
            with closing(self._connect()) as connection, connection:
                connection.execute(
                    """
                    INSERT INTO personal_facts
                        (content, content_normalized, source, category, confidence)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(content_normalized) DO UPDATE SET
                        content = excluded.content,
                        source = excluded.source,
                        category = excluded.category,
                        confidence = excluded.confidence,
                        updated_at = CURRENT_TIMESTAMP
                    """,
                    (content, normalized, source, category, confidence),
                )
                row = connection.execute(
                    """
                    SELECT id, content, source, created_at, category, confidence, updated_at
                    FROM personal_facts
                    WHERE content_normalized = ?
                    """,
                    (normalized,),
                ).fetchone()
            if row is None:
                return None
            return self._fact_from_row(row)
        except sqlite3.Error as exc:
            raise PersonalMemoryError(f"No se pudo guardar la memoria personal: {exc}") from exc

    def update_fact(
        self,
        fact_id: int,
        content: str,
        source: str,
        category: str,
        confidence: float,
    ) -> PersonalFact | None:
        content = content.strip()
        if not content:
            return None
        if not 0.0 <= confidence <= 1.0:
            raise ValueError("La confianza debe estar entre 0 y 1.")
        normalized = re.sub(r"\s+", " ", content.casefold()).strip()
        try:
            with closing(self._connect()) as connection, connection:
                old = connection.execute(
                    """
                    SELECT id, content, source, category, confidence
                    FROM personal_facts
                    WHERE id = ?
                    """,
                    (fact_id,),
                ).fetchone()
                if old is None:
                    return None
                connection.execute(
                    """
                    INSERT INTO personal_fact_history
                        (fact_id, content, source, category, confidence, action)
                    VALUES (?, ?, ?, ?, ?, 'updated')
                    """,
                    (old[0], old[1], old[2], old[3], old[4]),
                )
                connection.execute(
                    """
                    UPDATE personal_facts
                    SET content = ?, content_normalized = ?, source = ?,
                        category = ?, confidence = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (content, normalized, source, category, confidence, fact_id),
                )
                row = connection.execute(
                    """
                    SELECT id, content, source, created_at, category, confidence, updated_at
                    FROM personal_facts
                    WHERE id = ?
                    """,
                    (fact_id,),
                ).fetchone()
            if row is None:
                return None
            return self._fact_from_row(row)
        except sqlite3.Error as exc:
            raise PersonalMemoryError(f"No se pudo actualizar la memoria personal: {exc}") from exc

    def list_facts(self, limit: int = 50) -> list[PersonalFact]:
        if limit <= 0:
            return []
        try:
            with closing(self._connect()) as connection:
                rows = connection.execute(
                    """
                    SELECT id, content, source, created_at, category, confidence, updated_at
                    FROM personal_facts
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            return [self._fact_from_row(row) for row in rows]
        except sqlite3.Error as exc:
            raise PersonalMemoryError(f"No se pudo listar la memoria personal: {exc}") from exc

    def consolidate_facts(self) -> int:
        try:
            with closing(self._connect()) as connection, connection:
                rows = connection.execute(
                    """
                    SELECT id, content, content_normalized, source, category,
                           confidence, created_at, updated_at
                    FROM personal_facts
                    ORDER BY id
                    """
                ).fetchall()
                groups: dict[str, list[tuple[object, ...]]] = {}
                for row in rows:
                    normalized = re.sub(r"\s+", " ", str(row[1]).casefold()).strip()
                    groups.setdefault(normalized, []).append(row)

                merged = 0
                for normalized, group in groups.items():
                    if len(group) > 1:
                        keeper = max(
                            group,
                            key=lambda row: (
                                self._as_confidence(row[5]),
                                self._as_id(row[0]),
                            ),
                        )
                        for row in group:
                            if row[0] == keeper[0]:
                                continue
                            connection.execute(
                                """
                                INSERT INTO personal_fact_history
                                    (fact_id, content, source, category, confidence, action)
                                VALUES (?, ?, ?, ?, ?, 'consolidated')
                                """,
                                (row[0], row[1], row[3], row[4], row[5]),
                            )
                            connection.execute(
                                "DELETE FROM personal_facts WHERE id = ?",
                                (row[0],),
                            )
                            merged += 1
                        connection.execute(
                            """
                            UPDATE personal_facts
                            SET content_normalized = ?, updated_at = CURRENT_TIMESTAMP
                            WHERE id = ?
                            """,
                            (normalized, keeper[0]),
                        )
                    else:
                        row = group[0]
                        if row[2] != normalized:
                            connection.execute(
                                """
                                UPDATE personal_facts
                                SET content_normalized = ?, updated_at = CURRENT_TIMESTAMP
                                WHERE id = ?
                                """,
                                (normalized, row[0]),
                            )
            return merged
        except sqlite3.Error as exc:
            raise PersonalMemoryError(f"No se pudieron consolidar los recuerdos: {exc}") from exc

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
                connection.execute(
                    "DELETE FROM personal_fact_history WHERE fact_id = ?",
                    (fact_id,),
                )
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
                connection.execute("DELETE FROM personal_fact_history")
                connection.execute("DELETE FROM personal_facts")
        except sqlite3.Error as exc:
            raise PersonalMemoryError(f"No se pudo borrar la memoria personal: {exc}") from exc

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.database_path, timeout=5)

    @staticmethod
    def _as_id(value: object) -> int:
        if not isinstance(value, int) or isinstance(value, bool):
            raise PersonalMemoryError("Se encontró un ID de memoria inválido.")
        return value

    @staticmethod
    def _as_confidence(value: object) -> float:
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise PersonalMemoryError("Se encontró una confianza de memoria inválida.")
        return float(value)

    @staticmethod
    def _fact_from_row(row: tuple[object, ...]) -> PersonalFact:
        return PersonalFact(
            id=PersonalMemory._as_id(row[0]),
            content=str(row[1]),
            source=str(row[2]),
            created_at=str(row[3]),
            category=str(row[4]),
            confidence=PersonalMemory._as_confidence(row[5]),
            updated_at=str(row[6]),
        )
