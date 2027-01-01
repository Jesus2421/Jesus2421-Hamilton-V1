import tempfile
import unittest
from pathlib import Path

from identity.personality import Personality
from identity.personality_manager import PersonalityManager


class PersonalityTests(unittest.TestCase):
    def test_describe_uses_personality_fields(self) -> None:
        personality = Personality(name="ALEX", role="asistente", temperament="Sereno")

        description = personality.describe()

        self.assertIn("Soy ALEX, asistente.", description)
        self.assertIn("Mi carácter es sereno.", description)

    def test_instances_have_independent_values_lists(self) -> None:
        first = Personality()
        second = Personality()

        first.values.append("Nuevo valor")

        self.assertNotIn("Nuevo valor", second.values)


class PersonalityManagerTests(unittest.TestCase):
    def test_loads_repository_configuration(self) -> None:
        manager = PersonalityManager()

        self.assertEqual(manager.get_identity()["name"], "HAMILTON")
        self.assertEqual(manager.get_personality()["personality"]["temperament"], "equilibrado")
        self.assertEqual(
            manager.get_personality()["personality"]["address"],
            "de usted, salvo que el usuario pida lo contrario",
        )
        self.assertTrue(
            manager.get_behavioral_rules()["behavior"]["interaction"]["admit_mistakes"]
        )

    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.config_dir = Path(self.temporary_directory.name)
        self._write_config()

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def _write_config(
        self,
        identity: str = "name: HAMILTON\nrole: companion\n",
        personality: str = "personality:\n  temperament: equilibrado\n  traits:\n    - analytical\n",
        rules: str = "behavior:\n  interaction:\n    admit_mistakes: true\n",
    ) -> None:
        (self.config_dir / "identity.yaml").write_text(identity, encoding="utf-8")
        (self.config_dir / "personality.yaml").write_text(personality, encoding="utf-8")
        (self.config_dir / "behavioral_rules.yaml").write_text(rules, encoding="utf-8")

    def test_loads_configuration_and_builds_system_prompt(self) -> None:
        manager = PersonalityManager(self.config_dir)

        self.assertEqual(manager.get_identity()["name"], "HAMILTON")
        self.assertEqual(manager.get_personality()["personality"]["temperament"], "equilibrado")
        prompt = manager.build_system_prompt()
        self.assertIn("## IDENTIDAD", prompt)
        self.assertIn("- name: HAMILTON", prompt)
        self.assertIn("## PERSONALIDAD", prompt)
        self.assertIn("- analytical", prompt)
        self.assertIn("## REGLAS DE COMPORTAMIENTO", prompt)
        self.assertIn("Distingue los hechos de las hipótesis.", prompt)

    def test_getters_return_independent_top_level_dictionaries(self) -> None:
        manager = PersonalityManager(self.config_dir)

        identity = manager.get_identity()
        identity["name"] = "CHANGED"

        self.assertEqual(manager.get_identity()["name"], "HAMILTON")

    def test_reload_reads_updated_configuration(self) -> None:
        manager = PersonalityManager(self.config_dir)
        self._write_config(personality="personality:\n  temperament: sereno\n")

        manager.reload()

        self.assertEqual(manager.get_personality()["personality"]["temperament"], "sereno")

    def test_reload_keeps_previous_state_when_yaml_is_invalid(self) -> None:
        manager = PersonalityManager(self.config_dir)
        previous_personality = manager.get_personality()
        self._write_config(personality="personality: [unterminated\n")

        with self.assertRaisesRegex(ValueError, "Error leyendo personality.yaml"):
            manager.reload()

        self.assertEqual(manager.get_personality(), previous_personality)

    def test_missing_configuration_file_is_reported(self) -> None:
        (self.config_dir / "behavioral_rules.yaml").unlink()

        with self.assertRaisesRegex(FileNotFoundError, "behavioral_rules.yaml"):
            PersonalityManager(self.config_dir)


if __name__ == "__main__":
    unittest.main()
