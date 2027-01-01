from io import BytesIO
from email.message import Message
import sqlite3
import tempfile
import urllib.error
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from core.controller import HamiltonController
from memory.MotorCognitivo import MotorCognitivo
from memory.personal_memory import PersonalMemory
from tools.web_search import SearchResult, WebSearchError


class HamiltonControllerMessageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.controller = HamiltonController("test-model")
        self.controller.messages = [{"role": "system", "content": "system prompt"}]
        self.controller.memory = Mock()
        self.save_exchange = Mock()
        self.controller.memory.save_exchange = self.save_exchange

    @patch("core.controller.post_json", return_value={})
    def test_hibernate_unloads_the_active_ollama_model(self, post_json: Mock) -> None:
        self.controller.hibernate()

        post_json.assert_called_once_with(
            "http://localhost:11434/api/generate",
            {"model": "test-model", "keep_alive": 0},
            timeout=5,
        )

    @patch(
        "core.controller.post_json",
        return_value={"message": {"content": "Hola"}},
    )
    def test_identity_configuration_is_sent_as_system_prompt(self, post_json: Mock) -> None:
        with (
            patch("core.controller.ConversationMemory") as conversation_memory,
            patch("core.controller.PersonalMemory") as personal_memory,
        ):
            conversation_memory.return_value.load_messages.return_value = []
            personal_memory.return_value.search.return_value = []
            controller = HamiltonController("test-model")

        controller.send_message("Hola")

        messages = post_json.call_args.args[1]["messages"]
        self.assertEqual(messages[0]["role"], "system")
        self.assertIn("## PERSONALIDAD", messages[0]["content"])
        self.assertIn("- temperament: equilibrado", messages[0]["content"])
        self.assertIn(
            "- address: de usted, salvo que el usuario pida lo contrario",
            messages[0]["content"],
        )
        self.assertIn("Responde en español", messages[0]["content"])
        self.assertNotIn(
            "Tu personalidad es la de un asistente tecnológico",
            messages[0]["content"],
        )

    @patch(
        "core.controller.post_json",
        return_value={
            "message": {"content": "  Hola  "},
            "eval_count": 8,
            "eval_duration": 1_000_000_000,
        },
    )
    def test_send_message_returns_answer_and_persists_exchange(self, post_json: Mock) -> None:
        answer = self.controller.send_message("Hola")

        self.assertEqual(answer, "Hola")
        self.assertEqual(
            self.controller.messages[-2:],
            [
                {"role": "user", "content": "Hola"},
                {"role": "assistant", "content": "Hola"},
            ],
        )
        self.save_exchange.assert_called_once()
        self.assertEqual(self.controller.last_generation, (8, 1_000_000_000))
        post_json.assert_called_once()

    @patch(
        "core.controller.post_json",
        side_effect=[
            {
                "message": {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "function": {
                                "name": "buscar_en_internet",
                                "arguments": {"query": "Hamilton novedades"},
                            }
                        }
                    ],
                }
            },
            {
                "message": {"content": "Encontré una fuente."},
                "eval_count": 12,
                "eval_duration": 2_000_000_000,
            },
        ],
    )
    def test_agent_searches_and_sends_results_back_to_ollama(
        self, post_json: Mock
    ) -> None:
        result = SearchResult("Hamilton", "https://example.com", "Resumen.")
        with patch("core.Agent.search_web", return_value=[result]) as search:
            answer = self.controller.send_message("¿Qué novedades hay de Hamilton?")

        self.assertEqual(answer, "Encontré una fuente.")
        search.assert_called_once_with("Hamilton novedades")
        self.assertEqual(post_json.call_count, 2)
        first_payload = post_json.call_args_list[0].args[1]
        second_payload = post_json.call_args_list[1].args[1]
        self.assertEqual(
            first_payload["tools"][0]["function"]["name"],
            "buscar_en_internet",
        )
        self.assertEqual(second_payload["messages"][-1]["role"], "tool")
        self.assertIn("https://example.com", second_payload["messages"][-1]["content"])
        self.assertEqual(self.controller.last_generation, (12, 2_000_000_000))

    @patch(
        "core.controller.post_json",
        side_effect=[
            urllib.error.HTTPError(
                "http://localhost:11434/api/chat",
                400,
                "Bad Request",
                Message(),
                BytesIO(b'{"error":"qwen2.5vl:3b does not support tools"}'),
            ),
            {"message": {"content": "Hola, ¿en qué puedo ayudarle?"}},
            {"message": {"content": "La conversación continúa normalmente."}},
        ],
    )
    def test_model_without_tool_support_retries_as_regular_chat(
        self, post_json: Mock
    ) -> None:
        answer = self.controller.send_message("Hola")

        self.assertEqual(answer, "Hola, ¿en qué puedo ayudarle?")
        self.assertEqual(post_json.call_count, 2)
        self.assertIn("tools", post_json.call_args_list[0].args[1])
        self.assertNotIn("tools", post_json.call_args_list[1].args[1])

        answer = self.controller.send_message("Continúa")

        self.assertEqual(answer, "La conversación continúa normalmente.")
        self.assertNotIn("tools", post_json.call_args_list[2].args[1])

    @patch(
        "core.controller.post_json",
        return_value={
            "message": {
                "role": "assistant",
                "tool_calls": [
                    {
                        "function": {
                            "name": "buscar_en_internet",
                            "arguments": {"query": "test"},
                        }
                    }
                ],
            }
        },
    )
    def test_failed_agent_search_removes_unsent_user_message(
        self, _post_json: Mock
    ) -> None:
        with (
            patch(
                "core.Agent.search_web",
                side_effect=WebSearchError("offline"),
            ),
            self.assertRaisesRegex(WebSearchError, "offline"),
        ):
            self.controller.send_message("Busca algo")

        self.assertEqual(
            self.controller.messages,
            [{"role": "system", "content": "system prompt"}],
        )
        self.save_exchange.assert_not_called()

    @patch("core.controller.post_json", side_effect=urllib.error.URLError("offline"))
    def test_failed_send_removes_unsent_user_message(self, _post_json: Mock) -> None:
        with self.assertRaises(urllib.error.URLError):
            self.controller.send_message("Hola")

        self.assertEqual(self.controller.messages, [{"role": "system", "content": "system prompt"}])
        self.save_exchange.assert_not_called()

    @patch(
        "core.controller.post_json",
        return_value={"message": {"content": "Hola"}},
    )
    def test_persistence_failure_does_not_discard_answer(self, _post_json: Mock) -> None:
        self.controller.memory.save_exchange = Mock(side_effect=sqlite3.OperationalError("database locked"))

        answer = self.controller.send_message("Hola")

        self.assertEqual(answer, "Hola")
        self.assertEqual(self.controller.last_persistence_error, "database locked")

    @patch(
        "core.controller.post_json",
        return_value={"message": {"content": "Veo una ventana."}},
    )
    def test_send_message_attaches_images_without_storing_them(self, post_json: Mock) -> None:
        image = "aGVsbG8="

        answer = self.controller.send_message("Describe la pantalla", images=[image])

        payload = post_json.call_args.args[1]
        self.assertEqual(payload["messages"][-1]["images"], [image])
        self.assertNotIn("images", self.controller.messages[-2])
        self.assertNotIn(image, self.save_exchange.call_args.args[0])
        self.assertEqual(answer, "Veo una ventana.")

    @patch(
        "core.controller.post_json",
        return_value={"message": {"content": "Lo tendré en cuenta."}},
    )
    def test_explicit_instruction_creates_durable_fact(self, _post_json: Mock) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            self.controller.personal_memory = PersonalMemory(
                Path(temporary_directory) / "memory.sqlite3"
            )
            self.controller.motor_cognitivo = MotorCognitivo(
                self.controller.personal_memory,
                self.controller.knowledge_base,
            )

            answer = self.controller.send_message("Recuerda que prefiero respuestas breves")

            facts = self.controller.personal_memory.list_facts()
            self.assertEqual(answer, "Lo tendré en cuenta.")
            self.assertEqual(len(facts), 1)
            self.assertEqual(facts[0].content, "prefiero respuestas breves")


if __name__ == "__main__":
    unittest.main()
