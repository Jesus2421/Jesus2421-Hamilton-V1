import unittest

from interface.gui import find_available_model


class AvailableModelSelectionTests(unittest.TestCase):
    def test_prefers_configured_model_when_installed(self) -> None:
        self.assertEqual(find_available_model("qwen2.5:15b", ["llama3:8b", "qwen2.5:15b"]), "qwen2.5:15b")

    def test_accepts_latest_tag_for_configured_model(self) -> None:
        self.assertEqual(find_available_model("qwen2.5:15b", ["qwen2.5:15b:latest"]), "qwen2.5:15b:latest")

    def test_uses_first_installed_model_when_preferred_is_missing(self) -> None:
        self.assertEqual(find_available_model("qwen2.5:15b", ["llama3:8b"]), "llama3:8b")

    def test_returns_none_when_no_model_is_installed(self) -> None:
        self.assertIsNone(find_available_model("qwen2.5:15b", []))


if __name__ == "__main__":
    unittest.main()
