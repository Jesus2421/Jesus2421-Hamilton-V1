import threading
import unittest
from queue import Queue
from unittest.mock import MagicMock, patch

import speech_recognition as sr

from perception.audio.wake_word import (
    WAKE_RESPONSE,
    is_wake_phrase,
    listen_for_wake_word,
    list_input_devices,
)


class WakeWordTests(unittest.TestCase):
    def test_phrase_matching_ignores_accents_and_punctuation(self) -> None:
        self.assertTrue(is_wake_phrase("Hamilton, ¿estás allí?"))
        self.assertTrue(is_wake_phrase("Oye Hamilton estas ahi"))
        self.assertFalse(is_wake_phrase("Hamilton, ¿estás aquí?"))

    def test_wake_response_is_the_requested_fixed_phrase(self) -> None:
        self.assertEqual(WAKE_RESPONSE, "Siempre a sus órdenes, señor.")

    def test_listener_reports_the_wake_phrase_once(self) -> None:
        audio = sr.AudioData(b"\x00\x00", sample_rate=16000, sample_width=2)
        recognizer = MagicMock()
        recognizer.listen.return_value = audio
        recognizer.recognize_google.return_value = "Hamilton, ¿estás allí?"
        microphone = MagicMock()
        microphone.__enter__.return_value = object()
        results: Queue[tuple[bool, str]] = Queue()

        with (
            patch("perception.audio.wake_word.sr.Recognizer", return_value=recognizer),
            patch("perception.audio.wake_word.sr.Microphone", return_value=microphone) as microphone_factory,
        ):
            listen_for_wake_word(threading.Event(), results)

        self.assertEqual(results.get_nowait(), (True, "Hamilton, ¿estás allí?"))
        recognizer.recognize_google.assert_called_once_with(audio, language="es-ES")
        microphone_factory.assert_called_once_with(device_index=None)

    def test_input_device_listing_returns_only_devices_with_microphone_channels(self) -> None:
        audio = MagicMock()
        audio.get_device_count.return_value = 2
        audio.get_device_info_by_index.side_effect = [
            {"maxInputChannels": 0, "name": "Altavoces"},
            {"maxInputChannels": 1, "name": "Micrófono USB"},
        ]
        pyaudio = MagicMock()
        pyaudio.PyAudio.return_value = audio

        with patch("perception.audio.wake_word.sr.Microphone.get_pyaudio", return_value=pyaudio):
            devices = list_input_devices()

        self.assertEqual(devices, [(1, "Micrófono USB")])
        audio.terminate.assert_called_once()


if __name__ == "__main__":
    unittest.main()
