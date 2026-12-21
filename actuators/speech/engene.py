import edge_tts


class TTSEngine:
    def __init__(self, voz="es-ES-AlvaroNeural"):
        self.voz = voz

    async def generar_audio(self, texto: str) -> bytes:
        communicate = edge_tts.Communicate(texto, self.voz)
        audio_data = b""
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                data = chunk.get("data")
                if data is not None:
                    audio_data += data
        return audio_data