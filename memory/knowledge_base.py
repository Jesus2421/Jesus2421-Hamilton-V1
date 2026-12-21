from __future__ import annotations

import hashlib
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path


DEFAULT_DATABASE_PATH = (
    Path(__file__).resolve().parent.parent / "data" / "hamilton_knowledge.sqlite3"
)
SUPPORTED_EXTENSIONS = {".md", ".txt"}
MAX_DOCUMENT_BYTES = 5 * 1024 * 1024
CHUNK_SIZE = 1200


class KnowledgeBaseError(Exception):
    """Raised when a knowledge-base operation cannot be completed."""


@dataclass(frozen=True)
class KnowledgeDocument:
    id: int
    title: str
    source: str
    chunk_count: int


@dataclass(frozen=True)
class KnowledgeResult:
    document_id: int
    title: str
    source: str
    content: str


class KnowledgeBase:
    def __init__(self, database_path: str | Path = DEFAULT_DATABASE_PATH) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with closing(self._connect()) as connection:
                connection.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS knowledge_documents (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        source TEXT NOT NULL UNIQUE,
                        title TEXT NOT NULL,
                        content_hash TEXT NOT NULL,
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    );
                    CREATE TABLE IF NOT EXISTS knowledge_chunks (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        document_id INTEGER NOT NULL
                            REFERENCES knowledge_documents(id) ON DELETE CASCADE,
                        chunk_index INTEGER NOT NULL,
                        content TEXT NOT NULL,
                        UNIQUE(document_id, chunk_index)
                    );
                    CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(
                        chunk_id UNINDEXED,
                        document_id UNINDEXED,
                        title,
                        source,
                        content,
                        tokenize = 'unicode61 remove_diacritics 2'
                    );
                    """
                )
        except sqlite3.Error as exc:
            raise KnowledgeBaseError(f"No se pudo inicializar SQLite: {exc}") from exc

    def import_file(self, file_path: str | Path) -> KnowledgeDocument:
        path = Path(file_path).expanduser()
        try:
            resolved_path = path.resolve(strict=True)
            if not resolved_path.is_file():
                raise KnowledgeBaseError("La ruta indicada no es un archivo.")
            if resolved_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                raise KnowledgeBaseError("Solo se admiten archivos .txt y .md.")
            if resolved_path.stat().st_size > MAX_DOCUMENT_BYTES:
                raise KnowledgeBaseError(
                    f"El archivo supera el límite de {MAX_DOCUMENT_BYTES // (1024 * 1024)} MB."
                )
            text = resolved_path.read_text(encoding="utf-8-sig").strip()
        except (OSError, UnicodeError) as exc:
            raise KnowledgeBaseError(f"No se pudo leer el archivo: {exc}") from exc

        if not text:
            raise KnowledgeBaseError("El archivo está vacío.")

        source = str(resolved_path)
        title = resolved_path.name
        content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
        chunks = self._split_into_chunks(text)
        try:
            with closing(self._connect()) as connection, connection:
                row = connection.execute(
                    "SELECT id FROM knowledge_documents WHERE source = ?",
                    (source,),
                ).fetchone()
                if row:
                    document_id = int(row[0])
                    connection.execute(
                        "DELETE FROM knowledge_fts WHERE document_id = ?",
                        (str(document_id),),
                    )
                    connection.execute(
                        "UPDATE knowledge_documents "
                        "SET title = ?, content_hash = ?, updated_at = CURRENT_TIMESTAMP "
                        "WHERE id = ?",
                        (title, content_hash, document_id),
                    )
                    connection.execute(
                        "DELETE FROM knowledge_chunks WHERE document_id = ?",
                        (document_id,),
                    )
                else:
                    cursor = connection.execute(
                        "INSERT INTO knowledge_documents (source, title, content_hash) "
                        "VALUES (?, ?, ?)",
                        (source, title, content_hash),
                    )
                    if cursor.lastrowid is None:
                        raise KnowledgeBaseError("No se pudo obtener el ID del documento.")
                    document_id = int(cursor.lastrowid)

                for chunk_index, chunk in enumerate(chunks):
                    cursor = connection.execute(
                        "INSERT INTO knowledge_chunks "
                        "(document_id, chunk_index, content) VALUES (?, ?, ?)",
                        (document_id, chunk_index, chunk),
                    )
                    connection.execute(
                        "INSERT INTO knowledge_fts "
                        "(chunk_id, document_id, title, source, content) "
                        "VALUES (?, ?, ?, ?, ?)",
                        (str(cursor.lastrowid), str(document_id), title, source, chunk),
                    )
            return KnowledgeDocument(document_id, title, source, len(chunks))
        except sqlite3.Error as exc:
            raise KnowledgeBaseError(f"No se pudo guardar el documento: {exc}") from exc

    def list_documents(self) -> list[KnowledgeDocument]:
        try:
            with closing(self._connect()) as connection:
                rows = connection.execute(
                    """
                    SELECT d.id, d.title, d.source, COUNT(c.id)
                    FROM knowledge_documents AS d
                    LEFT JOIN knowledge_chunks AS c ON c.document_id = d.id
                    GROUP BY d.id
                    ORDER BY d.title COLLATE NOCASE, d.id
                    """
                ).fetchall()
            return [
                KnowledgeDocument(int(row[0]), row[1], row[2], int(row[3]))
                for row in rows
            ]
        except sqlite3.Error as exc:
            raise KnowledgeBaseError(f"No se pudo listar la base de conocimiento: {exc}") from exc

    def search(self, query: str, limit: int = 4) -> list[KnowledgeResult]:
        terms = list(dict.fromkeys(re.findall(r"[^\W_]{2,}", query.casefold())))
        if not terms or limit <= 0:
            return []

        match_query = " OR ".join(f'"{term}"' for term in terms[:12])
        try:
            with closing(self._connect()) as connection:
                rows = connection.execute(
                    """
                    SELECT CAST(document_id AS INTEGER), title, source, content
                    FROM knowledge_fts
                    WHERE knowledge_fts MATCH ?
                    ORDER BY bm25(knowledge_fts)
                    LIMIT ?
                    """,
                    (match_query, limit),
                ).fetchall()
            return [
                KnowledgeResult(int(row[0]), row[1], row[2], row[3])
                for row in rows
            ]
        except sqlite3.Error as exc:
            raise KnowledgeBaseError(f"No se pudo buscar en la base de conocimiento: {exc}") from exc

    def remove_document(self, document_id: int) -> bool:
        try:
            with closing(self._connect()) as connection, connection:
                connection.execute(
                    "DELETE FROM knowledge_fts WHERE document_id = ?",
                    (str(document_id),),
                )
                cursor = connection.execute(
                    "DELETE FROM knowledge_documents WHERE id = ?",
                    (document_id,),
                )
                return cursor.rowcount > 0
        except sqlite3.Error as exc:
            raise KnowledgeBaseError(f"No se pudo borrar el documento: {exc}") from exc

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=5)
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @staticmethod
    def _split_into_chunks(text: str) -> list[str]:
        paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
        chunks: list[str] = []
        current = ""
        for paragraph in paragraphs:
            paragraph = " ".join(paragraph.split())
            while paragraph:
                separator = 1 if current else 0
                available = CHUNK_SIZE - len(current) - separator
                if len(paragraph) <= available:
                    current = f"{current}\n{paragraph}" if current else paragraph
                    break
                if current:
                    chunks.append(current)
                    current = ""
                    continue
                split_at = paragraph.rfind(" ", 0, CHUNK_SIZE + 1)
                if split_at <= 0:
                    split_at = CHUNK_SIZE
                chunks.append(paragraph[:split_at])
                paragraph = paragraph[split_at:].lstrip()
        if current:
            chunks.append(current)
        return chunks