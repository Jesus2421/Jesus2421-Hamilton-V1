import threading
import unittest
from queue import Queue
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import speech_recognition as sr

from actuators.speech.engene import TTSEngine
from interface.gui import HamiltonGUI


class FakeRecognizer:
    def __init__(
        self,
        audio: sr.AudioData,
        transcript: str = "Hola, Hamilton",
        listen_error: Exception | None = None,
    ) -> None:
        self.audio = audio
        self.transcript = transcript
        self.listen_error = listen_error
        self.ambient_settings: tuple[object, float] | None = None
        self.listen_settings: tuple[object, float, float] | None = None
        self.recognition_settings: tuple[sr.AudioData, str] | None = None

    def adjust_for_ambient_noise(self, _source: object, duration: float) -> None:
        self.ambient_settings = (_source, duration)

    def listen(
        self,
        _source: object,
        timeout: float,
        phrase_time_limit: float,
    ) -> sr.AudioData:
        self.listen_settings = (_source, timeout, phrase_time_limit)
        if self.listen_error:
            raise self.listen_error
        return self.audio

    def recognize_google(self, audio_data: sr.AudioData, language: str = "en-US") -> str:
        self.recognition_settings = (audio_data, language)
        return self.transcript


class HamiltonGUIVoiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.gui = HamiltonGUI.__new__(HamiltonGUI)
        self.gui.voice_input_results = Queue()

    def test_listening_transcribes_in_spanish(self) -> None:
        audio = sr.AudioData(b"\x00\x00", sample_rate=16000, sample_width=2)
        recognizer = FakeRecognizer(audio)
        microphone = MagicMock()
        microphone.__enter__.return_value = object()

        with (
            patch("interface.gui.sr.Recognizer", return_value=recognizer),
            patch("interface.gui.sr.Microphone", return_value=microphone),
        ):
            self.gui._listen_for_speech()

        self.assertEqual(self.gui.voice_input_results.get_nowait(), (True, "Hola, Hamilton"))
        self.assertEqual(recognizer.recognition_settings, (audio, "es-ES"))

    def test_speech_output_plays_generated_audio(self) -> None:
        player = Mock()
        player.is_busy.return_value = False
        self.gui.tts_engine = TTSEngine()
        self.gui.audio_player = None
        self.gui.speech_stop = threading.Event()
        self.gui.voice_output_results = Queue()

        with (
            patch.object(self.gui.tts_engine, "generar_audio", new=AsyncMock(return_value=b"audio")),
            patch("interface.gui.AudioPlayer", return_value=player),
        ):
            self.gui._speak_in_background("Hola")

        player.play.assert_called_once_with(b"audio")
        self.assertEqual(self.gui.voice_output_results.get_nowait(), (True, ""))

    def test_microphone_timeout_is_shown_to_the_user(self) -> None:
        audio = sr.AudioData(b"\x00\x00", sample_rate=16000, sample_width=2)
        recognizer = FakeRecognizer(audio, listen_error=sr.WaitTimeoutError())
        microphone = MagicMock()
        microphone.__enter__.return_value = object()

        with (
            patch("interface.gui.sr.Recognizer", return_value=recognizer),
            patch("interface.gui.sr.Microphone", return_value=microphone),
        ):
            self.gui._listen_for_speech()

        success, message = self.gui.voice_input_results.get_nowait()
        self.assertFalse(success)
        self.assertIn("No detecté voz", message)


if __name__ == "__main__":
    unittest.main()
