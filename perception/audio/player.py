import pygame
import io
class AudioPlayer:
    def __init__(self):
        pygame.mixer.init(frequency=24000, buffer=512)

    def play(self, audio_bytes: bytes):
        fp = io.BytesIO(audio_bytes)
        pygame.mixer.music.load(fp)
        pygame.mixer.music.play()

    def is_busy(self) -> bool:
        return pygame.mixer.music.get_busy()

    def stop(self):
        pygame.mixer.music.stop()