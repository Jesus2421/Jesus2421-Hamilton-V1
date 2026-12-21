import tempfile
import unittest
from pathlib import Path

from memory.personal_memory import PersonalMemory


class PersonalMemoryTests(unittest.TestCase):
    def test_add_list_search_and_forget_fact(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            memory = PersonalMemory(Path(temporary_directory) / "memory.sqlite3")

            fact = memory.add_fact("Prefiero respuestas breves", source="command")

            self.assertIsNotNone(fact)
            self.assertEqual(memory.search("respuestas", limit=5)[0].content, "Prefiero respuestas breves")
            self.assertTrue(memory.forget(fact.id))
            self.assertEqual(memory.list_facts(), [])

    def test_duplicate_fact_is_updated_without_creating_a_second_row(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            memory = PersonalMemory(Path(temporary_directory) / "memory.sqlite3")
            first = memory.add_fact("Prefiero Python")
            second = memory.add_fact("prefiero python")

            self.assertIsNotNone(first)
            self.assertIsNotNone(second)
            self.assertEqual(len(memory.list_facts()), 1)


if __name__ == "__main__":
    unittest.main()
