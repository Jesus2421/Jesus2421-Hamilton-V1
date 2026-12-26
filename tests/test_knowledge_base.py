import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.controller import HamiltonController
from memory.knowledge_base import KnowledgeBase, KnowledgeBaseError, KnowledgeResult


class KnowledgeBaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary_directory.name)
        self.database_path = self.directory / "knowledge.sqlite3"
        self.knowledge_base = KnowledgeBase(self.database_path)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_imports_and_searches_a_text_file(self) -> None:
        source = self.directory / "Hamilton.md"
        source.write_text(
            "# Hamilton\n\nEl historial de Hamilton se guarda con SQLite.",
            encoding="utf-8",
        )

        document = self.knowledge_base.import_file(source)
        results = self.knowledge_base.search("historial SQLite")

        self.assertEqual(document.title, "Hamilton.md")
        self.assertEqual(len(results), 1)
        self.assertIn("SQLite", results[0].content)
        self.assertEqual(results[0].source, str(source.resolve()))

    def test_reimport_updates_the_document_instead_of_duplicating_it(self) -> None:
        source = self.directory / "notes.txt"
        source.write_text("La primera nota es sobre memoria.", encoding="utf-8")
        first = self.knowledge_base.import_file(source)
        source.write_text("La segunda nota es sobre Ollama.", encoding="utf-8")
        second = self.knowledge_base.import_file(source)

        documents = self.knowledge_base.list_documents()
        self.assertEqual(first.id, second.id)
        self.assertEqual(len(documents), 1)
        self.assertEqual(self.knowledge_base.search("memoria"), [])
        self.assertEqual(len(self.knowledge_base.search("Ollama")), 1)

    def test_rejects_unsupported_and_empty_files(self) -> None:
        unsupported = self.directory / "notes.pdf"
        unsupported.write_text("not a supported file", encoding="utf-8")
        empty = self.directory / "empty.md"
        empty.write_text("", encoding="utf-8")

        with self.assertRaises(KnowledgeBaseError):
            self.knowledge_base.import_file(unsupported)
        with self.assertRaises(KnowledgeBaseError):
            self.knowledge_base.import_file(empty)

    def test_chunks_long_text_without_losing_content(self) -> None:
        text = ("palabra " * 400).strip()
        chunks = KnowledgeBase._split_into_chunks(text)

        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk) <= 1200 for chunk in chunks))
        self.assertEqual(" ".join(chunks).split(), text.split())

    def test_removes_document_and_search_index(self) -> None:
        source = self.directory / "notes.txt"
        source.write_text("La memoria persistente usa SQLite.", encoding="utf-8")
        document = self.knowledge_base.import_file(source)

        self.assertTrue(self.knowledge_base.remove_document(document.id))
        self.assertFalse(self.knowledge_base.remove_document(document.id))
        self.assertEqual(self.knowledge_base.search("memoria"), [])
        self.assertEqual(self.knowledge_base.list_documents(), [])

    def test_controller_adds_retrieved_knowledge_to_the_model_context(self) -> None:
        result = KnowledgeResult(
            1,
            "Hamilton.md",
            "C:/notes/Hamilton.md",
            "Hamilton usa una base SQLite.",
        )
        with (
            patch("core.controller.ConversationMemory") as memory_class,
            patch("core.controller.KnowledgeBase") as knowledge_class,
            patch("core.controller.PersonalMemory") as personal_memory_class,
            patch("builtins.input", side_effect=["¿Qué base usa Hamilton?", "/salir"]),
            patch.object(HamiltonController, "_send_message") as send_message,
        ):
            memory_class.return_value.load_messages.return_value = []
            knowledge_class.return_value.search.return_value = [result]
            personal_memory_class.return_value.search.return_value = []
            HamiltonController("qwen2.5:15b").run()

        args = send_message.call_args.args
        self.assertEqual(args[0], "¿Qué base usa Hamilton?")
        self.assertIn("[K1]", args[1])
        self.assertIn("Hamilton usa una base SQLite.", args[1])


if __name__ == "__main__":
    unittest.main()
