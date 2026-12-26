from __future__ import annotations

import re
import threading
import unicodedata
from queue import Queue

import speech_recognition as sr


WAKE_RESPONSE = "Siempre a sus órdenes, señor."
WAKE_PHRASE_PATTERN = re.compile(r"\bhamilton\s+estas\s+(?:alli|ahi)\b")


def list_input_devices() -> list[tuple[int, str]]:
    pyaudio = sr.Microphone.get_pyaudio()
    audio = pyaudio.PyAudio()
    try:
        devices: list[tuple[int, str]] = []
        for index in range(audio.get_device_count()):
            info = audio.get_device_info_by_index(index)
            if float(info["maxInputChannels"]) > 0:
                devices.append((index, str(info["name"])))
        return devices
    finally:
        audio.terminate()


def normalize_speech(text: str) -> str:
    without_accents = unicodedata.normalize("NFD", text.casefold())
    without_accents = "".join(
        character
        for character in without_accents
        if unicodedata.category(character) != "Mn"
    )
    return re.sub(r"[^a-z0-9\s]", " ", without_accents)


def is_wake_phrase(text: str) -> bool:
    return bool(WAKE_PHRASE_PATTERN.search(normalize_speech(text)))


def listen_for_wake_word(
    stop_event: threading.Event,
    results: Queue[tuple[bool, str]],
    device_index: int | None = None,
) -> None:
    recognizer = sr.Recognizer()
    request_error_reported = False
    try:
        with sr.Microphone(device_index=device_index) as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.3)
            while not stop_event.is_set():
                try:
                    audio = recognizer.listen(
                        source,
                        timeout=1,
                        phrase_time_limit=5,
                    )
                except sr.WaitTimeoutError:
                    continue
                try:
                    transcript = getattr(recognizer, "recognize_google")(
                        audio, language="es-ES"
                    )
                except sr.UnknownValueError:
                    continue
                except sr.RequestError as exc:
                    if not stop_event.is_set() and not request_error_reported:
                        results.put(
                            (False, f"Falló el reconocimiento de la frase de activación: {exc}")
                        )
                        request_error_reported = True
                    if stop_event.wait(5):
                        return
                    continue

                if is_wake_phrase(transcript):
                    if not stop_event.is_set():
                        results.put((True, transcript))
                    return
    except (OSError, AttributeError, RuntimeError) as exc:
        if not stop_event.is_set():
            results.put((False, f"No se pudo escuchar la frase de activación: {exc}"))