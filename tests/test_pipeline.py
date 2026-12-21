import unittest
from unittest.mock import Mock, patch

from core.pipeline import VozPipeline


class InlineThread:
    def __init__(self, target, daemon: bool) -> None:
        self.target = target
        self.daemon = daemon

    def start(self) -> None:
        self.target()


class VozPipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = Mock()
        self.player = Mock()
        self.pipeline = VozPipeline(self.engine, self.player)

    def test_hablar_sends_trimmed_text_and_resets_state(self) -> None:
        process_speech = Mock(
            side_effect=lambda text: self.assertTrue(self.pipeline.hablando)
        )

        with patch("core.pipeline.threading.Thread", InlineThread):
            self.pipeline.hablar("  Hola, Hamilton.  ", process_speech)

        process_speech.assert_called_once_with("Hola, Hamilton.")
        self.assertFalse(self.pipeline.hablando)

    def test_hablar_ignores_empty_text(self) -> None:
        process_speech = Mock()

        with patch("core.pipeline.threading.Thread") as thread_class:
            self.pipeline.hablar("   ", process_speech)

        thread_class.assert_not_called()
        process_speech.assert_not_called()
        self.assertFalse(self.pipeline.hablando)

    def test_hablar_stops_current_audio_before_starting_again(self) -> None:
        process_speech = Mock()
        self.pipeline.hablando = True

        with (
            patch("core.pipeline.pygame.mixer.music.stop") as stop_audio,
            patch("core.pipeline.threading.Thread", InlineThread),
        ):
            self.pipeline.hablar("Nueva frase", process_speech)

        stop_audio.assert_called_once_with()
        process_speech.assert_called_once_with("Nueva frase")
        self.assertFalse(self.pipeline.hablando)

    def test_hablando_is_reset_when_speech_processing_fails(self) -> None:
        process_speech = Mock(side_effect=RuntimeError("fallo de prueba"))

        with (
            patch("core.pipeline.threading.Thread", InlineThread),
            self.assertRaisesRegex(RuntimeError, "fallo de prueba"),
        ):
            self.pipeline.hablar("Texto de prueba", process_speech)

        self.assertFalse(self.pipeline.hablando)


if __name__ == "__main__":
    unittest.main()
