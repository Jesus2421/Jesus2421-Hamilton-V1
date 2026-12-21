import tempfile
import unittest
from pathlib import Path

from memory.conversation_memory import ConversationMemory


class ConversationMemoryTests(unittest.TestCase):
    def test_saves_and_reloads_messages_with_a_limit(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            database_path = Path(temporary_directory) / "history.sqlite3"
            memory = ConversationMemory(database_path)
            memory.save_exchange("Hola", "Buenos días.", limit=3)
            memory.save_exchange("¿Cómo está?", "Muy bien, gracias.", limit=3)

            reloaded_memory = ConversationMemory(database_path)
            self.assertEqual(
                reloaded_memory.load_messages(limit=3),
                [
                    {"role": "assistant", "content": "Buenos días."},
                    {"role": "user", "content": "¿Cómo está?"},
                    {"role": "assistant", "content": "Muy bien, gracias."},
                ],
            )

    def test_clear_removes_persisted_messages(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            memory = ConversationMemory(Path(temporary_directory) / "history.sqlite3")
            memory.save_exchange("Hola", "Buenos días.", limit=20)

            memory.clear()

            self.assertEqual(memory.load_messages(limit=20), [])

    def test_non_positive_limit_does_not_retain_messages(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            memory = ConversationMemory(Path(temporary_directory) / "history.sqlite3")
            memory.save_exchange("Hola", "Buenos días.", limit=0)

            self.assertEqual(memory.load_messages(limit=20), [])


if __name__ == "__main__":
    unittest.main()
