import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from memory.MotorCognitivo import MotorCognitivo
from memory.knowledge_base import KnowledgeBase
from memory.personal_memory import PersonalMemory


class MotorCognitivoTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        directory = Path(self.temporary_directory.name)
        self.memory = PersonalMemory(directory / "personal.sqlite3")
        self.knowledge = KnowledgeBase(directory / "knowledge.sqlite3")
        self.motor = MotorCognitivo(self.memory, self.knowledge)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_classifies_memory_types_and_scores_confidence_by_source(self) -> None:
        assessment = self.motor.evaluar_recuerdo(
            {"content": "Prefiero respuestas breves", "source": "command"}
        )
        uncertain = self.motor.evaluar_recuerdo(
            {"content": "Creo que vive en Madrid", "source": "inferred"}
        )

        self.assertEqual(assessment.category, "preferencia")
        self.assertEqual(assessment.confidence, 1.0)
        self.assertTrue(assessment.accepted)
        self.assertEqual(uncertain.category, "perfil")
        self.assertFalse(uncertain.accepted)
        self.assertIsNotNone(uncertain.question)

    def test_uncertain_and_ambiguous_corrections_require_confirmation(self) -> None:
        uncertain = self.motor.actualizar_recuerdo("Quizá prefiere té")
        correction = self.motor.actualizar_recuerdo(
            {"content": "En realidad prefiero café", "source": "command"}
        )

        self.assertEqual(uncertain.status, "needs_confirmation")
        self.assertEqual(correction.status, "needs_confirmation")
        self.assertEqual(self.memory.list_facts(), [])

    def test_explicit_correction_updates_existing_fact_and_keeps_history(self) -> None:
        original = self.motor.actualizar_recuerdo(
            {"content": "Prefiero té", "source": "command"}
        ).fact
        assert original is not None

        result = self.motor.actualizar_recuerdo(
            {
                "content": "En realidad prefiero café",
                "source": "command",
                "replace_id": original.id,
            }
        )

        self.assertEqual(result.status, "updated")
        assert result.fact is not None
        self.assertEqual(result.fact.content, "En realidad prefiero café")
        with closing(sqlite3.connect(self.memory.database_path)) as connection, connection:
            history = connection.execute(
                "SELECT content, action FROM personal_fact_history WHERE fact_id = ?",
                (original.id,),
            ).fetchall()
        self.assertEqual(history, [("Prefiero té", "updated")])

    def test_forgetting_a_fact_also_erases_its_revision_history(self) -> None:
        original = self.motor.actualizar_recuerdo(
            {"content": "Prefiero té", "source": "command"}
        ).fact
        assert original is not None
        self.motor.actualizar_recuerdo(
            {
                "content": "En realidad prefiero café",
                "source": "command",
                "replace_id": original.id,
            }
        )

        self.assertTrue(self.memory.forget(original.id))
        with closing(sqlite3.connect(self.memory.database_path)) as connection:
            history = connection.execute(
                "SELECT COUNT(*) FROM personal_fact_history WHERE fact_id = ?",
                (original.id,),
            ).fetchone()[0]
        self.assertEqual(history, 0)

    def test_context_retrieval_includes_trusted_personal_and_local_knowledge(self) -> None:
        self.motor.actualizar_recuerdo(
            {"content": "Prefiero Python", "source": "command"}
        )
        self.motor.actualizar_recuerdo(
            {"content": "Quizá prefiero Java", "source": "inferred"}
        )
        document_path = Path(self.temporary_directory.name) / "notes.md"
        document_path.write_text("Python utiliza tipado dinámico.", encoding="utf-8")
        self.knowledge.import_file(document_path)

        context = self.motor.recuperar_contexto("Python")
        built = self.motor.construir_contexto("Python")

        self.assertEqual([entry.citation for entry in context], ["M1", "K1"])
        self.assertNotIn("Quizá prefiero Java", built)
        self.assertIn("[M1]", built)
        self.assertIn("[K1]", built)

    def test_consolidation_merges_normalized_duplicates_and_is_idempotent(self) -> None:
        with closing(sqlite3.connect(self.memory.database_path)) as connection, connection:
            connection.execute(
                """
                INSERT INTO personal_facts
                    (content, content_normalized, source, category, confidence)
                VALUES ('Prefiero Python', 'legacy-a', 'inferred', 'preferencia', 0.4)
                """
            )
            connection.execute(
                """
                INSERT INTO personal_facts
                    (content, content_normalized, source, category, confidence)
                VALUES ('prefiero   python', 'legacy-b', 'command', 'preferencia', 1.0)
                """
            )

        self.assertEqual(self.motor.consolidar_experiencias(), 1)
        self.assertEqual(self.motor.consolidar_experiencias(), 0)
        facts = self.memory.list_facts()
        self.assertEqual(len(facts), 1)
        self.assertEqual(facts[0].confidence, 1.0)

    def test_migrates_existing_personal_memory_schema(self) -> None:
        path = Path(self.temporary_directory.name) / "legacy.sqlite3"
        with closing(sqlite3.connect(path)) as connection, connection:
            connection.execute(
                """
                CREATE TABLE personal_facts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    content_normalized TEXT NOT NULL UNIQUE,
                    source TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                """
                INSERT INTO personal_facts (content, content_normalized, source)
                VALUES ('Me llamo Ana', 'me llamo ana', 'explicit')
                """
            )

        migrated = PersonalMemory(path).list_facts()[0]

        self.assertEqual(migrated.category, "conocimiento")
        self.assertEqual(migrated.confidence, 1.0)
        self.assertTrue(migrated.updated_at)


if __name__ == "__main__":
    unittest.main()
