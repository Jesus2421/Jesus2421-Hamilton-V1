import threading

import pygame
from perception.audio.player import AudioPlayer
from actuators.speech.engene import TTSEngine
class VozPipeline:
    def __init__(self, engine: TTSEngine, player: AudioPlayer):
        self.engine = engine
        self.player = player
        self.stop_event = threading.Event()
        self.hablando = False

    def hablar(self, texto: str, proceso_hablar):
        if self.hablando:
            pygame.mixer.music.stop() # Si le das otra vez, se detiene y reinicia

        texto = texto.strip()
        if texto:
            self.hablando = True

            def ejecutar():
                try:
                    proceso_hablar(texto)
                finally:
                    self.hablando = False

            threading.Thread(target=ejecutar, daemon=True).start()
