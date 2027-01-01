import threading
import unittest
from queue import Queue
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import speech_recognition as sr

from actuators.speech.engene import TTSEngine
from interface.gui import HamiltonGUI
from perception.audio.wake_word import WAKE_RESPONSE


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
        self.gui.microphone_device_index = None

    def test_listening_transcribes_in_spanish(self) -> None:
        audio = sr.AudioData(b"\x00\x00", sample_rate=16000, sample_width=2)
        recognizer = FakeRecognizer(audio)
        microphone = MagicMock()
        microphone.__enter__.return_value = object()

        with (
            patch("interface.gui.sr.Recognizer", return_value=recognizer),
            patch("interface.gui.sr.Microphone", return_value=microphone) as microphone_factory,
        ):
            self.gui._listen_for_speech()

        self.assertEqual(self.gui.voice_input_results.get_nowait(), (True, "Hola, Hamilton"))
        self.assertEqual(recognizer.recognition_settings, (audio, "es-ES"))
            assert recognizer.listen_settings is not None
        self.assertEqual(recognizer.listen_settings[1:], (15, 20))
        microphone_factory.assert_called_once_with(device_index=None)

    def test_speech_input_uses_the_selected_microphone(self) -> None:
        audio = sr.AudioData(b"\x00\x00", sample_rate=16000, sample_width=2)
        recognizer = FakeRecognizer(audio)
        microphone = MagicMock()
        microphone.__enter__.return_value = object()
        self.gui.microphone_device_index = 3

        with (
            patch("interface.gui.sr.Recognizer", return_value=recognizer),
            patch("interface.gui.sr.Microphone", return_value=microphone) as microphone_factory,
        ):
            self.gui._listen_for_speech()

        microphone_factory.assert_called_once_with(device_index=3)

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

    @patch("interface.gui.threading.Thread")
    def test_wake_phrase_speaks_the_fixed_response(self, thread_class: Mock) -> None:
        self.gui.hibernate_results = Queue()
        self.gui.wake_word_results = Queue()
        self.gui.wake_word_results.put((True, "Hamilton, ¿estás allí?"))
        self.gui.responses = Queue()
        self.gui.model_responses = Queue()
        self.gui.voice_output_results = Queue()
        self.gui.project_results = Queue()
        self.gui.root = Mock()
        self.gui.hibernated = True
        self.gui.busy = False
        self.gui.voice_enabled = True
        self.gui.wake_response_pending = False
        self.gui.speech_stop = threading.Event()
        self.gui._append_message = Mock()
        self.gui._record_activity = Mock()
        self.gui._set_status = Mock()

        self.gui._process_responses()

        self.gui._append_message.assert_called_once_with("assistant", WAKE_RESPONSE)
        self.assertTrue(self.gui.wake_response_pending)
        thread_class.assert_called_once()
        self.assertEqual(thread_class.call_args.kwargs["args"], (WAKE_RESPONSE,))

    def test_wake_response_completion_starts_voice_input(self) -> None:
        self.gui.hibernate_results = Queue()
        self.gui.wake_word_results = Queue()
        self.gui.responses = Queue()
        self.gui.model_responses = Queue()
        self.gui.voice_output_results = Queue()
        self.gui.voice_output_results.put((True, ""))
        self.gui.project_results = Queue()
        self.gui.root = Mock()
        self.gui.busy = True
        self.gui.wake_response_pending = True
        self.gui._set_status = Mock()
        self.gui._start_listening = Mock()

        self.gui._process_responses()

        self.assertFalse(self.gui.busy)
        self.assertFalse(self.gui.wake_response_pending)
        self.gui._start_listening.assert_called_once()


if __name__ == "__main__":
    unittest.main()
