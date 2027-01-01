from __future__ import annotations

import asyncio
import base64
import json
import sqlite3
import sys
import threading
import time
import urllib.error
from datetime import datetime
from queue import Empty, Queue
import tkinter as tk
from tkinter import messagebox, simpledialog
from typing import Any, Callable, Protocol, runtime_checkable
from pathlib import Path

import aiohttp
import pygame
import speech_recognition as sr
from edge_tts.exceptions import EdgeTTSException

from actuators.speech.engene import TTSEngine
from core.Agent import AgentError
from core.config import APP_NAME, IDLE_TIMEOUT_SECONDS, MODEL_NAME, OLLAMA_URL
from core.controller import HamiltonController
from core.hibernation import idle_timeout_elapsed
from core.lifecycle import get_json
from memory.knowledge_base import KnowledgeBaseError
from memory.personal_memory import PersonalMemoryError
from perception.audio.player import AudioPlayer
from perception.audio.wake_word import WAKE_RESPONSE, listen_for_wake_word, list_input_devices
from perception.vision.Vision import VisionError, capture_screen_png
from tools.AbrirProyecto import (
    ProjectCreationError,
    default_projects_directory,
    launch_git_bash_project_creation,
)
from tools.web_search import WebSearchError, search_web


BACKGROUND = "#030b17"
PANEL = "#061321"
PANEL_DARK = "#040e1c"
BORDER = "#0a3446"
CYAN = "#00e5f4"
CYAN_DIM = "#078ba0"
TEXT = "#bdd1df"
MUTED = "#527184"
GREEN = "#21dc91"
PURPLE = "#bd70ff"
AMBER = "#ffb52e"
BRAND_NAME = "Hamilton"


@runtime_checkable
class GoogleSpeechRecognizer(Protocol):
    def recognize_google(self, audio_data: sr.AudioData, language: str = "en-US") -> str: ...


def find_available_model(configured: str, installed: list[str]) -> str | None:
    if configured in installed:
        return configured
    latest = f"{configured}:latest"
    if latest in installed:
        return latest
    return installed[0] if installed else None


class HamiltonGUI:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title(f"{BRAND_NAME} | v0.0.1")
        self.root.geometry("1440x820")
        self.root.minsize(1120, 680)
        self.root.configure(bg=BACKGROUND)
        self.controller = HamiltonController(MODEL_NAME)
        self.responses: Queue[tuple[bool, str]] = Queue()
        self.project_results: Queue[tuple[bool, str]] = Queue()
        self.model_responses: Queue[tuple[list[str] | None, str | None]] = Queue()
        self.voice_input_results: Queue[tuple[bool, str]] = Queue()
        self.voice_output_results: Queue[tuple[bool, str]] = Queue()
        self.hibernate_results: Queue[tuple[bool, str]] = Queue()
        self.wake_word_results: Queue[tuple[bool, str]] = Queue()
        self.available_models: list[str] = []
        self.models_loading = False
        self.busy = False
        self.hibernating = False
        self.hibernated = False
        self.wake_response_pending = False
        self.wake_word_stop = threading.Event()
        self.wake_word_thread: threading.Thread | None = None
        self.microphone_device_index: int | None = None
        self.last_activity_at = time.monotonic()
        self.voice_enabled = True
        self.speech_stop = threading.Event()
        self.tts_engine = TTSEngine()
        self.audio_player: AudioPlayer | None = None
        self.state = "EN ESPERA"
        self.status_var = tk.StringVar(value="SISTEMA LOCAL")
        self.state_var = tk.StringVar(value=self.state)
        self.clock_var = tk.StringVar()
        self.model_var = tk.StringVar(value=self.controller.model)

        icon_path = Path(__file__).with_name("HAMILTON.png")
        self._icon = tk.PhotoImage(file=str(icon_path))
        self.root.iconphoto(True, self._icon)
        icon_bitmap_path = icon_path.with_suffix(".ico")
        if sys.platform == "win32" and icon_bitmap_path.is_file():
            self.root.iconbitmap(default=str(icon_bitmap_path))

        self._build_header()
        self._build_dashboard()
        self._build_footer()
        self.root.bind_all("<KeyPress>", self._record_activity, add="+")
        self.root.bind_all("<ButtonPress>", self._record_activity, add="+")
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self._show_history()
        self._load_models()
        self._update_clock()
        self.root.after(100, self._process_responses)
        self.root.after(10000, self._check_inactivity)

    def run(self) -> None:
        self.root.mainloop()

    def _frame(self, parent: tk.Widget, **kwargs: Any) -> tk.Frame:
        return tk.Frame(parent, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, **kwargs)

    def _label(
        self,
        parent: tk.Widget,
        text: str = "",
        *,
        color: str = TEXT,
        size: int = 9,
        bold: bool = False,
        bg: str = PANEL,
        **kwargs: Any,
    ) -> tk.Label:
        return tk.Label(
            parent,
            text=text,
            bg=bg,
            fg=color,
            font=("Consolas", size, "bold" if bold else "normal"),
            **kwargs,
        )

    def _button(
        self,
        parent: tk.Widget,
        text: str,
        command: Callable[[], object],
        color: str = CYAN,
    ) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=PANEL_DARK,
            fg=color,
            activebackground="#0a2638",
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            highlightbackground=BORDER,
            highlightthickness=1,
            padx=10,
            pady=7,
            font=("Consolas", 8),
            cursor="hand2",
        )

    def _build_header(self) -> None:
        header = tk.Frame(self.root, bg=BACKGROUND, height=58, highlightbackground=BORDER, highlightthickness=1)
        header.pack(fill="x")
        header.pack_propagate(False)

        brand = tk.Frame(header, bg=BACKGROUND)
        brand.pack(side="left", padx=18)
        self._label(brand, "◉", color=CYAN, size=22, bg=BACKGROUND).pack(side="left", padx=(0, 10))
        title = tk.Frame(brand, bg=BACKGROUND)
        title.pack(side="left")
        self._label(title, BRAND_NAME, color=CYAN, size=14, bold=True, bg=BACKGROUND).pack(anchor="w")
        self._label(title, "v0.0.1  /  IA LOCAL", color=CYAN_DIM, size=7, bg=BACKGROUND).pack(anchor="w")

        self._label(header, "●", color=GREEN, size=8, bg=BACKGROUND).pack(side="left", padx=(24, 5))
        self._label(header, "SISTEMA LOCAL", color=CYAN, size=8, bg=BACKGROUND).pack(side="left")

        info = tk.Frame(header, bg=BACKGROUND)
        info.pack(side="right", padx=18)
        self._label(info, "OLLAMA  •  MODELO LOCAL", color=MUTED, size=8, bg=BACKGROUND).pack(side="left", padx=14)
        self._label(info, textvariable=self.clock_var, color=CYAN, size=10, bg=BACKGROUND).pack(side="left", padx=14)
        self.model_menu = tk.Menu(
            self.root,
            tearoff=False,
            bg=PANEL_DARK,
            fg=TEXT,
            activebackground="#0a2638",
            activeforeground="#ffffff",
        )
        self.model_button = tk.Menubutton(
            info,
            text="CONECTANDO...",
            menu=self.model_menu,
            bg=PANEL_DARK,
            fg=CYAN,
            activebackground="#0a2638",
            activeforeground="#ffffff",
            relief="flat",
            padx=8,
            pady=6,
            font=("Consolas", 8),
            cursor="hand2",
        )
        self.model_button.pack(side="left", padx=(0, 5))
        self._button(info, "↻", self._load_models, color=CYAN_DIM).pack(side="left")

    def _build_dashboard(self) -> None:
        body = tk.Frame(self.root, bg=BACKGROUND)
        body.pack(fill="both", expand=True, padx=12, pady=10)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        left = self._frame(body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 9))
        left.configure(width=250)
        left.grid_propagate(False)
        self._build_monitor(left)

        center = tk.Frame(body, bg=BACKGROUND)
        center.grid(row=0, column=1, sticky="nsew", padx=5)
        center.grid_rowconfigure(1, weight=1)
        center.grid_columnconfigure(0, weight=1)
        self._build_metrics(center)
        self._build_core(center)

        right = self._frame(body)
        right.grid(row=0, column=2, sticky="nsew", padx=(9, 0))
        right.configure(width=300)
        right.grid_propagate(False)
        self._build_console(right)

    def _build_monitor(self, parent: tk.Frame) -> None:
        self._label(parent, "⌁  MONITOR DEL SISTEMA", color=CYAN, size=10, bold=True).pack(
            anchor="w", padx=14, pady=(16, 5)
        )
        self._label(parent, "ESTADO DE HAMILTON", color=MUTED, size=7).pack(anchor="w", padx=16, pady=(12, 4))

        status = tk.Frame(parent, bg=PANEL_DARK, highlightbackground=BORDER, highlightthickness=1)
        status.pack(fill="x", padx=12, pady=(0, 12))
        self._label(status, "●", color=GREEN, size=11, bg=PANEL_DARK).grid(row=0, column=0, rowspan=2, padx=10, pady=10)
        self._label(status, "NÚCLEO", color=TEXT, size=9, bg=PANEL_DARK).grid(row=0, column=1, sticky="w", pady=(9, 0))
        self.status_indicator = self._label(
            status, textvariable=self.status_var, color=GREEN, size=8, bg=PANEL_DARK
        )
        self.status_indicator.grid(
            row=1, column=1, sticky="w", pady=(2, 9)
        )

        self._label(parent, "RECURSOS Y CONEXIONES", color=MUTED, size=7).pack(anchor="w", padx=16, pady=(8, 6))
        self._info_card(parent, "MODELO ACTIVO", self.model_var, CYAN)
        self._info_card(parent, "SERVIDOR LOCAL", OLLAMA_URL, PURPLE)
        self._info_card(parent, "MEMORIA", "Historial guardado localmente", GREEN)

        self._label(parent, "SERVICIOS", color=MUTED, size=7).pack(anchor="w", padx=16, pady=(18, 6))
        for name, detail, color in (
            ("CHAT", "Conversación con Ollama", CYAN),
            ("CONOCIMIENTO", "Base de datos local", PURPLE),
            ("BÚSQUEDA WEB", "Disponible con /buscar", AMBER),
        ):
            row = tk.Frame(parent, bg=PANEL)
            row.pack(fill="x", padx=16, pady=5)
            self._label(row, "●", color=color, size=7).pack(side="left", padx=(0, 7))
            text = tk.Frame(row, bg=PANEL)
            text.pack(side="left", fill="x", expand=True)
            self._label(text, name, color=TEXT, size=8).pack(anchor="w")
            self._label(text, detail, color=MUTED, size=7).pack(anchor="w")

        self._label(
            parent,
            "HAMILTON  •  ASISTENTE LOCAL",
            color=CYAN_DIM,
            size=7,
        ).pack(side="bottom", pady=14)

    def _info_card(self, parent: tk.Frame, title: str, value: str | tk.StringVar, color: str) -> None:
        card = tk.Frame(parent, bg=PANEL_DARK, highlightbackground=BORDER, highlightthickness=1)
        card.pack(fill="x", padx=12, pady=4)
        self._label(card, title, color=color, size=7, bg=PANEL_DARK).pack(anchor="w", padx=10, pady=(8, 3))

        if isinstance(value, tk.StringVar):
            self._label(
                card,
                textvariable=value,
                color=TEXT,
                size=8,
                bg=PANEL_DARK,
                wraplength=205,
                justify="left",
            ).pack(anchor="w", padx=10, pady=(0, 8))
        else:
            self._label(
                card,
                text=value,
                color=TEXT,
                size=8,
                bg=PANEL_DARK,
                wraplength=205,
                justify="left",
            ).pack(anchor="w", padx=10, pady=(0, 8))

    def _build_metrics(self, parent: tk.Frame) -> None:
        bar = self._frame(parent)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        for column, (value, label, color) in enumerate(
            (
                (self.model_var, "MODELO", CYAN),
                ("LOCAL", "EJECUCIÓN", PURPLE),
                ("PRIVADO", "DATOS", GREEN),
                ("v0.0.1", "VERSIÓN", AMBER),
            )
        ):
            item = tk.Frame(bar, bg=PANEL)
            item.grid(row=0, column=column, sticky="ew", padx=6, pady=9)
            bar.grid_columnconfigure(column, weight=1)
            if isinstance(value, tk.StringVar):
                self._label(item, textvariable=value, color=color, size=9, bold=True).pack()
            else:
                self._label(item, value, color=color, size=9, bold=True).pack()
            self._label(item, label, color=MUTED, size=7).pack(pady=(2, 0))

    def _build_core(self, parent: tk.Frame) -> None:
        display = tk.Frame(parent, bg=BACKGROUND)
        display.grid(row=1, column=0, sticky="nsew")
        display.grid_rowconfigure(0, weight=1)
        display.grid_columnconfigure(0, weight=1)
        self.radar = tk.Canvas(display, bg=BACKGROUND, highlightthickness=0)
        self.radar.grid(row=0, column=0, sticky="nsew")
        self.radar.bind("<Configure>", self._draw_radar)

        self._label(display, textvariable=self.model_var, color=MUTED, size=8, bg=BACKGROUND).grid(
            row=1, column=0, pady=(0, 4)
        )
        self._label(display, textvariable=self.state_var, color=CYAN, size=18, bold=True, bg=BACKGROUND).grid(
            row=2, column=0, pady=(0, 5)
        )
        self._label(display, "NÚCLEO DE ASISTENCIA LOCAL", color=MUTED, size=8, bg=BACKGROUND).grid(
            row=3, column=0, pady=(0, 12)
        )
        tk.Frame(display, bg=CYAN, height=2, width=170).grid(row=4, column=0, pady=4)
        self._label(display, "ESCRIBE UN MENSAJE PARA INICIAR", color=CYAN_DIM, size=7, bg=BACKGROUND).grid(
            row=5, column=0, pady=(8, 14)
        )

    def _draw_radar(self, _event: tk.Event) -> None:
        canvas = self.radar
        canvas.delete("all")
        width, height = canvas.winfo_width(), canvas.winfo_height()
        for x in range(0, width, 36):
            canvas.create_line(x, 0, x, height, fill="#071624")
        for y in range(0, height, 36):
            canvas.create_line(0, y, width, y, fill="#071624")

        radius = max(80, min(width * 0.26, height * 0.36, 185))
        cx, cy = width / 2, height / 2
        for factor, color in ((1.0, "#0b3b50"), (0.87, "#0a4457"), (0.72, "#0b5365"), (0.55, CYAN_DIM)):
            ring = radius * factor
            canvas.create_oval(cx - ring, cy - ring, cx + ring, cy + ring, outline=color, width=1)
        canvas.create_oval(cx - radius * 0.4, cy - radius * 0.4, cx + radius * 0.4, cy + radius * 0.4,
                           outline=CYAN, width=2)
        canvas.create_oval(cx - 16, cy - 16, cx + 16, cy + 16, outline=CYAN, width=1)
        canvas.create_oval(cx - 5, cy - 5, cx + 5, cy + 5, fill=CYAN, outline=CYAN)
        canvas.create_line(cx - radius * 0.7, cy, cx + radius * 0.7, cy, fill="#0b4352")
        canvas.create_line(cx, cy - radius * 0.7, cx, cy + radius * 0.7, fill="#0b4352")
        canvas.create_text(cx, cy + 30, text=APP_NAME, fill=CYAN_DIM, font=("Consolas", 8))

    def _build_console(self, parent: tk.Frame) -> None:
        top = tk.Frame(parent, bg=PANEL)
        top.pack(fill="x", padx=12, pady=(14, 8))
        self._label(top, ">  CONSOLA DE HAMILTON", color=CYAN, size=9, bold=True).pack(side="left")
        self._button(top, "⌫", self._clear_history, color=MUTED).pack(side="right")

        conversation = tk.Frame(parent, bg=PANEL)
        conversation.pack(fill="both", expand=True, padx=10)
        scroll = tk.Scrollbar(conversation, orient="vertical")
        self.chat = tk.Text(
            conversation,
            bg=PANEL_DARK,
            fg=TEXT,
            insertbackground=CYAN,
            selectbackground="#124258",
            relief="flat",
            wrap="word",
            font=("Consolas", 9),
            padx=10,
            pady=10,
            spacing1=4,
            spacing3=9,
            yscrollcommand=scroll.set,
            state="disabled",
        )
        scroll.configure(command=self.chat.yview, bg=PANEL)
        self.chat.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.chat.tag_configure("user", foreground=PURPLE, font=("Consolas", 9, "bold"))
        self.chat.tag_configure("assistant", foreground=CYAN, font=("Consolas", 9, "bold"))
        self.chat.tag_configure("body", foreground=TEXT, lmargin1=8, lmargin2=8, rmargin=4)

        actions = tk.Frame(parent, bg=PANEL)
        actions.pack(fill="x", padx=10, pady=(8, 6))
        action_items = (
            ("ESTADO", "/estado"),
            ("AYUDA", "/ayuda"),
            ("ANALIZAR", "Analiza el estado de esta sesión local."),
            ("BUSCAR", "/buscar "),
            ("PROYECTO", "/proyecto"),
            ("VISIÓN", "/vision"),
        )
        for index, (title, prompt) in enumerate(action_items):
            self._button(
                actions,
                title,
                lambda text=prompt: self._insert_prompt(text),
                color=CYAN_DIM,
            ).grid(
                row=index // 3,
                column=index % 3,
                sticky="ew",
                padx=2,
                pady=2,
            )
        for column in range(3):
            actions.grid_columnconfigure(column, weight=1)

        entry_wrap = tk.Frame(parent, bg=PANEL_DARK, highlightbackground=BORDER, highlightthickness=1)
        entry_wrap.pack(fill="x", padx=10, pady=(0, 12))
        self.entry = tk.Entry(
            entry_wrap,
            bg=PANEL_DARK,
            fg=TEXT,
            insertbackground=CYAN,
            relief="flat",
            font=("Consolas", 9),
        )
        self.entry.pack(side="left", fill="x", expand=True, padx=(10, 4), pady=11)
        self.entry.bind("<Return>", self._submit)
        self.entry.insert(0, "Escribe un mensaje...")
        self.entry.configure(fg=MUTED)
        self.entry.bind("<FocusIn>", self._clear_placeholder)
        self._button(entry_wrap, "➤", self._submit).pack(side="right", padx=6, pady=5)

    def _build_footer(self) -> None:
        footer = tk.Frame(self.root, bg=BACKGROUND, height=42, highlightbackground=BORDER, highlightthickness=1)
        footer.pack(fill="x", side="bottom")
        footer.pack_propagate(False)
        self._label(footer, "●  IA LOCAL • VOZ EN LÍNEA", color=GREEN, size=7, bg=BACKGROUND).pack(side="left", padx=16)
        self.voice_button = self._button(footer, "EDGE TTS: ON", self._toggle_voice, color=GREEN)
        self.voice_button.pack(side="left", padx=6, pady=3)
        self.microphone_button = self._button(footer, "MIC • GOOGLE", self._start_listening, color=CYAN)
        self.microphone_button.pack(side="right", padx=12, pady=3)
        self.microphone_select_button = self._button(
            footer,
            "MIC: SISTEMA",
            self._show_microphone_menu,
            color=CYAN_DIM,
        )
        self.microphone_select_button.pack(side="right", padx=4, pady=3)
        self.microphone_menu = tk.Menu(
            self.root,
            tearoff=False,
            bg=PANEL_DARK,
            fg=TEXT,
            activebackground="#0a2638",
            activeforeground="#ffffff",
        )
        self._label(footer, "Hamilton  •  v0.0.1", color=MUTED, size=7, bg=BACKGROUND).pack(side="right", padx=16)
        self._label(footer, "AUDIO A SERVICIOS EXTERNOS", color=AMBER, size=7, bg=BACKGROUND).pack(
            side="right", padx=12
        )

    def _show_history(self) -> None:
        history = self.controller.messages[1:]
        if not history:
            self._append_message(
                "assistant",
                "Hamilton está listo. Tus mensajes se procesan con el modelo local configurado.",
            )
            return
        for message in history:
            self._append_message(message["role"], message["content"])

    def _append_message(self, role: str, content: str) -> None:
        self.chat.configure(state="normal")
        is_user = role == "user"
        self.chat.insert("end", "TÚ" if is_user else APP_NAME, "user" if is_user else "assistant")
        self.chat.insert("end", f"  {datetime.now().strftime('%H:%M')}\n")
        self.chat.insert("end", f"{content}\n\n", "body")
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def _submit(self, _event: tk.Event | None = None) -> str:
        text = self.entry.get().strip()
        if not text or text == "Escribe un mensaje...":
            return "break"
        if self.busy:
            self._set_status("ESPERA LA RESPUESTA ACTUAL")
            return "break"
        if text.startswith("/"):
            self.entry.delete(0, "end")
            self.entry.configure(fg=TEXT)
            self._handle_local_command(text)
            return "break"
        if self.models_loading:
            self._set_status("ESPERA LA CONEXIÓN CON OLLAMA")
            return "break"
        if not self.available_models:
            self._set_status("INSTALA UN MODELO LOCAL")
            return "break"

        self.entry.delete(0, "end")
        self.entry.configure(fg=TEXT)
        self._start_chat(text)
        return "break"

    def _start_chat(self, text: str) -> None:
        self._record_activity()
        if self.hibernated:
            self.wake_word_stop.set()
        self.hibernated = False
        self._append_message("user", text)
        self.busy = True
        self._set_status("PROCESANDO")
        threading.Thread(target=self._send_in_background, args=(text,), daemon=True).start()

    def _start_listening(self) -> None:
        if self.hibernated:
            self._set_status("DI LA FRASE «HAMILTON, ¿ESTÁS AHÍ?» PARA DESPERTAR")
            return
        if self.busy:
            self._set_status("ESPERA LA RESPUESTA ACTUAL")
            return
        if self.models_loading:
            self._set_status("ESPERA LA CONEXIÓN CON OLLAMA")
            return
        if not self.available_models:
            self._set_status("INSTALA UN MODELO LOCAL")
            self._append_message(
                "assistant",
                f"Para usar el micrófono primero instala un modelo: ollama pull {MODEL_NAME}",
            )
            return

        self.busy = True
        self._record_activity()
        self.microphone_button.configure(text="ESCUCHANDO...")
        self._set_status("ESCUCHANDO • GOOGLE")
        threading.Thread(target=self._listen_for_speech, daemon=True).start()

    def _listen_for_speech(self) -> None:
        recognizer = sr.Recognizer()
        try:
            if not isinstance(recognizer, GoogleSpeechRecognizer):
                raise RuntimeError("El reconocedor de Google no está disponible.")
            with sr.Microphone(device_index=self.microphone_device_index) as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.5)
                audio = recognizer.listen(source, timeout=15, phrase_time_limit=20)
            transcript = recognizer.recognize_google(audio, language="es-ES")
            self.voice_input_results.put((True, transcript))
        except sr.WaitTimeoutError:
            self.voice_input_results.put(
                (
                    False,
                    "No detecté voz en 15 segundos. Habla después de pulsar el micrófono "
                    "o selecciona otra entrada con «MIC: SISTEMA».",
                )
            )
        except sr.UnknownValueError:
            self.voice_input_results.put((False, "No pude entender el audio. Inténtalo otra vez."))
        except sr.RequestError as exc:
            self.voice_input_results.put((False, f"Falló el reconocimiento de voz en línea: {exc}"))
        except (OSError, AttributeError, RuntimeError) as exc:
            self.voice_input_results.put((False, f"No se pudo acceder al micrófono: {exc}"))

    def _toggle_voice(self) -> None:
        self.voice_enabled = not self.voice_enabled
        self.voice_button.configure(text="EDGE TTS: ON" if self.voice_enabled else "EDGE TTS: OFF")
        if not self.voice_enabled:
            self.speech_stop.set()
            if self.audio_player is not None:
                self.audio_player.stop()
            self._set_status("VOZ DESACTIVADA")
        else:
            self._set_status("VOZ ACTIVADA")

    def _speak_in_background(self, text: str) -> None:
        try:
            audio = asyncio.run(self.tts_engine.generar_audio(text))
            if not audio:
                self.voice_output_results.put((False, "Edge TTS no devolvió audio."))
                return
            if self.speech_stop.is_set():
                self.voice_output_results.put((True, ""))
                return
            if self.audio_player is None:
                self.audio_player = AudioPlayer()
            self.audio_player.play(audio)
            while self.audio_player.is_busy() and not self.speech_stop.is_set():
                time.sleep(0.1)
            self.voice_output_results.put((True, ""))
        except (
            EdgeTTSException,
            aiohttp.ClientError,
            asyncio.TimeoutError,
            pygame.error,
            OSError,
        ) as exc:
            self.voice_output_results.put((False, str(exc)))

    def _send_in_background(self, text: str) -> None:
        try:
            context = self.controller.motor_cognitivo.construir_contexto(text) or None
            answer = self.controller.send_message(text, context)
            self.responses.put((True, self._persistence_warning(answer)))
        except (KnowledgeBaseError, PersonalMemoryError) as exc:
            self.responses.put((False, f"No se pudo recuperar el contexto: {exc}"))
        except AgentError as exc:
            self.responses.put((False, f"No se pudo completar la acción del agente: {exc}"))
        except WebSearchError as exc:
            self.responses.put((False, f"No se pudo realizar la búsqueda: {exc}"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            self.responses.put((False, f"Error HTTP de Ollama ({exc.code}): {detail}\nComprueba que el modelo esté instalado: ollama pull {self.controller.model}"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            self.responses.put((False, f"No se pudo completar la petición: {exc}"))

    def _load_models(self) -> None:
        if self.models_loading:
            return
        self.models_loading = True
        self.model_button.configure(text="CONECTANDO...")
        self._set_status("CONECTANDO OLLAMA")
        threading.Thread(target=self._load_models_in_background, daemon=True).start()

    def _load_models_in_background(self) -> None:
        try:
            data = get_json(f"{OLLAMA_URL}/api/tags", timeout=5)
            raw_models = data.get("models")
            if not isinstance(raw_models, list):
                raise ValueError("Ollama devolvió una lista de modelos no válida.")
            names: list[str] = []
            for model in raw_models:
                if not isinstance(model, dict):
                    raise ValueError("Ollama devolvió un modelo con formato no válido.")
                name = model.get("name")
                if not isinstance(name, str) or not name:
                    raise ValueError("Ollama devolvió un modelo sin nombre.")
                names.append(name)
            self.model_responses.put((names, None))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
            self.model_responses.put((None, str(exc)))

    def _apply_model_result(self, models: list[str] | None, error: str | None) -> None:
        self.models_loading = False
        if error is not None:
            self.model_button.configure(text="OLLAMA DESCONECTADO")
            self._set_status("OLLAMA DESCONECTADO")
            self._append_message(
                "assistant",
                f"No se pudo consultar Ollama en {OLLAMA_URL}: {error}\n"
                "Inicia Ollama y pulsa ↻ para volver a intentarlo.",
            )
            return

        self.available_models = models or []
        if not self.available_models:
            self.model_menu.delete(0, "end")
            self.model_button.configure(text="SIN MODELOS")
            self._set_status("SIN MODELOS INSTALADOS")
            self._append_message(
                "assistant",
                "No hay modelos instalados en Ollama.\n"
                f"Instala uno con: ollama pull {MODEL_NAME}\n"
                "Cuando termine, pulsa ↻ para actualizar la lista.",
            )
            return

        previous_model = self.controller.model
        selected_model = find_available_model(previous_model, self.available_models)
        if selected_model is None:
            return

        self.controller.model = selected_model
        self.model_var.set(selected_model)
        self.model_button.configure(text=selected_model)
        self.model_menu.delete(0, "end")
        for model in self.available_models:
            self.model_menu.add_command(
                label=model,
                command=lambda name=model: self._select_model(name),
            )
        self._set_status("MODELO LOCAL LISTO")
        if selected_model != previous_model:
            self._append_message(
                "assistant",
                f"El modelo configurado «{previous_model}» no está instalado. "
                f"Se seleccionó «{selected_model}». Puedes cambiarlo desde el menú superior.",
            )

    def _select_model(self, model: str) -> None:
        if self.busy:
            self._set_status("ESPERA LA RESPUESTA ACTUAL")
            return
        if model not in self.available_models:
            self._set_status("ACTUALIZA LA LISTA DE MODELOS")
            return
        self.controller.model = model
        self.model_var.set(model)
        self.model_button.configure(text=model)
        self._set_status("MODELO LOCAL LISTO")

    def _process_responses(self) -> None:
        try:
            success, message = self.hibernate_results.get_nowait()
        except Empty:
            pass
        else:
            self.busy = False
            self.hibernating = False
            if success:
                self.hibernated = True
                self._set_status("HIBERNANDO")
                self.wake_word_stop = threading.Event()
                self.wake_word_thread = threading.Thread(
                    target=listen_for_wake_word,
                    args=(
                        self.wake_word_stop,
                        self.wake_word_results,
                        self.microphone_device_index,
                    ),
                    daemon=True,
                )
                self.wake_word_thread.start()
            else:
                self.last_activity_at = time.monotonic()
                self._append_message("assistant", f"No se pudo hibernar Hamilton: {message}")
                self._set_status("ERROR DE HIBERNACIÓN")
        try:
            wake_detected, message = self.wake_word_results.get_nowait()
        except Empty:
            pass
        else:
            if wake_detected and self.hibernated:
                self.hibernated = False
                self._record_activity()
                self.busy = True
                self._append_message("assistant", WAKE_RESPONSE)
                self._set_status("DESPERTANDO")
                if self.voice_enabled:
                    self.wake_response_pending = True
                    self.speech_stop.clear()
                    threading.Thread(
                        target=self._speak_in_background,
                        args=(WAKE_RESPONSE,),
                        daemon=True,
                    ).start()
                else:
                    self.busy = False
                    self._set_status("LISTO")
                    self._start_listening()
            elif not wake_detected:
                self._append_message("assistant", message)
                self._set_status("ERROR DE VOZ")
        try:
            success, message = self.responses.get_nowait()
        except Empty:
            pass
        else:
            self.busy = False
            self._append_message("assistant", message)
            self._set_status("LISTO" if success else "ERROR DE CONEXIÓN")
            if success and self.voice_enabled:
                self.busy = True
                self.speech_stop.clear()
                self._set_status("GENERANDO VOZ")
                threading.Thread(target=self._speak_in_background, args=(message,), daemon=True).start()
        try:
            models, error = self.model_responses.get_nowait()
        except Empty:
            pass
        else:
            self._apply_model_result(models, error)
        try:
            success, transcript = self.voice_input_results.get_nowait()
        except Empty:
            pass
        else:
            self.microphone_button.configure(text="MIC • GOOGLE")
            if success:
                self._start_chat(transcript)
            else:
                self.busy = False
                self._append_message("assistant", transcript)
                self._set_status("ERROR DE VOZ")
        try:
            success, error = self.voice_output_results.get_nowait()
        except Empty:
            pass
        else:
            self.busy = False
            if success:
                self._set_status("LISTO")
                if self.wake_response_pending:
                    self.wake_response_pending = False
                    self._start_listening()
            else:
                self.wake_response_pending = False
                self._append_message("assistant", f"No se pudo generar la respuesta hablada: {error}")
                self._set_status("ERROR DE VOZ")
        try:
            success, message = self.project_results.get_nowait()
        except Empty:
            pass
        else:
            self.busy = False
            self._append_message("assistant", message)
            self._set_status("PROYECTO CREADO" if success else "ERROR AL CREAR PROYECTO")
        self.root.after(100, self._process_responses)

    def _handle_local_command(self, command: str) -> None:
        operation, _, argument = command.partition(" ")
        operation = operation.lower()
        response = "No se pudo completar el comando."
        if operation in {"/ayuda", "/help"}:
            response = (
                "Comandos disponibles:\n"
                "/estado · ver el modelo y el servidor\n"
                "/limpiar · borrar el historial local\n"
                "/recordar <dato> · guardar una preferencia o dato explícito\n"
                "/actualizar <id> <dato> · corregir un recuerdo conservando su historial\n"
                "/consolidar · unir recuerdos duplicados\n"
                "/memoria · listar datos persistentes\n"
                "/olvidar <id> · eliminar un dato persistente\n"
                "/buscar <consulta> · búsqueda web\n"
                "/proyecto [nombre] · crear proyecto en DesarrolloDeSoftware\n"
                "/vision [pregunta] · capturar y analizar la pantalla"
            )
        elif operation == "/estado":
            response = f"Modelo: {self.controller.model}\nServidor local: {OLLAMA_URL}\nMensajes cargados: {len(self.controller.messages) - 1}"
        elif operation in {"/limpiar", "/clear"}:
            self._clear_history()
            return
        elif operation in {"/recordar", "/actualizar"}:
            if not argument.strip():
                response = (
                    "Uso: /actualizar <id> <dato corregido>"
                    if operation == "/actualizar"
                    else "Uso: /recordar <dato que quieras que Hamilton conserve>"
                )
            else:
                try:
                    replacement_id: int | None = None
                    content = argument.strip()
                    if operation == "/actualizar":
                        parts = content.split(maxsplit=1)
                        if len(parts) != 2 or not parts[0].isdigit():
                            response = "Uso: /actualizar <id numérico> <dato corregido>"
                            parts = []
                        if parts:
                            replacement_id = int(parts[0])
                            content = parts[1].strip()
                    if operation == "/recordar" or replacement_id is not None:
                        information: dict[str, object] = {
                            "content": content,
                            "source": "command",
                        }
                        if replacement_id is not None:
                            information["replace_id"] = replacement_id
                        result = self.controller.motor_cognitivo.actualizar_recuerdo(
                            information
                        )
                        if result.question:
                            response = result.question
                        elif result.fact:
                            self.controller._refresh_personal_context()
                            verb = "Actualicé" if result.status == "updated" else "Recordé"
                            response = f"{verb} el dato [{result.fact.id}]: {result.fact.content}"
                        else:
                            response = "No se pudo guardar el recuerdo."
                except PersonalMemoryError as exc:
                    response = f"No se pudo guardar la memoria personal: {exc}"
        elif operation == "/consolidar":
            try:
                merged = self.controller.motor_cognitivo.consolidar_experiencias()
                self.controller._refresh_personal_context()
                response = f"Consolidé {merged} recuerdos duplicados."
            except PersonalMemoryError as exc:
                response = f"No se pudieron consolidar los recuerdos: {exc}"
        elif operation == "/memoria":
            try:
                facts = self.controller.personal_memory.list_facts()
                if not facts:
                    response = "No tengo datos personales persistentes."
                else:
                    response = "Memoria personal:\n" + "\n".join(
                        f"[{fact.id}] [{fact.category}; confianza {fact.confidence:.2f}] "
                        f"{fact.content}"
                        for fact in facts
                    )
            except PersonalMemoryError as exc:
                response = f"No se pudo consultar la memoria personal: {exc}"
        elif operation == "/olvidar":
            if not argument.strip():
                response = "Uso: /olvidar <id>"
            else:
                try:
                    fact_id = int(argument.strip())
                except ValueError:
                    response = "Uso: /olvidar <id numérico>"
                else:
                    try:
                        if self.controller.personal_memory.forget(fact_id):
                            self.controller._refresh_personal_context()
                            response = f"Olvidé el dato [{fact_id}]"
                        else:
                            response = f"No existe un dato con ID {fact_id}."
                    except PersonalMemoryError as exc:
                        response = f"No se pudo olvidar el dato: {exc}"
        elif operation == "/buscar":
            if not argument.strip():
                response = "Uso: /buscar <tema o pregunta>"
            elif not self.available_models:
                response = f"No hay un modelo local disponible. Instala uno con: ollama pull {MODEL_NAME}"
            else:
                self._append_message("user", command)
                self._set_status("BÚSQUEDA EN CURSO")
                self.busy = True
                thread = threading.Thread(target=self._search_in_background, args=(argument.strip(),), daemon=True)
                thread.start()
                return
        elif operation == "/proyecto":
            name = argument.strip()
            if not name:
                name = simpledialog.askstring(
                    "Nuevo proyecto",
                    "Nombre del proyecto:",
                    parent=self.root,
                ) or ""
            self._request_project_creation(name)
            return
        elif operation == "/vision":
            question = argument.strip()
            if not question:
                question = simpledialog.askstring(
                    "Analizar pantalla",
                    "¿Qué quieres que observe Hamilton?",
                    parent=self.root,
                ) or ""
            self._request_screen_vision(question)
            return
        else:
            response = "Comando desconocido. Escribe /ayuda para ver las opciones."
        self._append_message("user", command)
        self._append_message("assistant", response)

    def _request_project_creation(self, name: str) -> None:
        name = name.strip()
        if not name:
            self._append_message("assistant", "No se indicó un nombre; no se creó ningún proyecto.")
            return
        if self.busy:
            self._set_status("ESPERA LA RESPUESTA ACTUAL")
            return

        destination = default_projects_directory() / name
        if not messagebox.askyesno(
            "Crear proyecto",
            f"Se creará {destination} y un repositorio privado en GitHub. ¿Continuar?",
            parent=self.root,
        ):
            self._append_message("assistant", "Creación de proyecto cancelada.")
            return

        self._append_message("user", f"/proyecto {name}")
        self.busy = True
        self._set_status("CREANDO PROYECTO")
        threading.Thread(
            target=self._create_project_in_background,
            args=(name,),
            daemon=True,
        ).start()

    def _create_project_in_background(self, name: str) -> None:
        try:
            terminal = launch_git_bash_project_creation(name)
            return_code = terminal.wait()
        except ProjectCreationError as exc:
            self.project_results.put((False, f"No se pudo abrir Git Bash: {exc}"))
            return
        except OSError as exc:
            self.project_results.put((False, f"Git Bash finalizó con un error: {exc}"))
            return

        if return_code == 0:
            message = "Proyecto creado correctamente. Git Bash confirmó la operación."
        else:
            message = (
                f"La creación del proyecto falló en Git Bash (código {return_code}). "
                "Consulta la ventana de Git Bash para ver el error."
            )
        self.project_results.put((return_code == 0, message))

    def _request_screen_vision(self, question: str) -> None:
        question = question.strip()
        if not question:
            self._append_message("assistant", "No se indicó qué analizar; no se capturó la pantalla.")
            return
        if self.busy or self.models_loading:
            self._set_status("ESPERA LA RESPUESTA ACTUAL")
            return
        if not self.available_models:
            self._append_message(
                "assistant",
                f"No hay un modelo local disponible. Instala uno con: ollama pull {MODEL_NAME}",
            )
            return

        confirmation = messagebox.askyesno(
            "Permitir captura de pantalla",
            f"Hamilton capturará la pantalla una vez, no guardará la imagen y la enviará a "
            f"{OLLAMA_URL} con el modelo {self.controller.model}. "
            "El modelo debe admitir imágenes. ¿Continuar?",
            parent=self.root,
        )
        if not confirmation:
            self._append_message("assistant", "Captura de pantalla cancelada.")
            return

        self._append_message("user", f"/vision {question}")
        self.busy = True
        self._set_status("ANALIZANDO PANTALLA")
        threading.Thread(
            target=self._analyze_screen_in_background,
            args=(question,),
            daemon=True,
        ).start()

    def _analyze_screen_in_background(self, question: str) -> None:
        try:
            image = base64.b64encode(capture_screen_png()).decode("ascii")
            answer = self.controller.send_message(
                question,
                images=[image],
            )
        except VisionError as exc:
            self.responses.put((False, f"No se pudo capturar la pantalla: {exc}"))
            return
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            self.responses.put(
                (
                    False,
                    f"Ollama no pudo analizar la imagen ({exc.code}): {detail}\n"
                    "Comprueba que el modelo seleccionado admita imágenes.",
                )
            )
            return
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            self.responses.put((False, f"No se pudo analizar la pantalla con Ollama: {exc}"))
            return

        self.responses.put((True, self._persistence_warning(answer)))

    def _search_in_background(self, query: str) -> None:
        try:
            results = search_web(query)
            if not results:
                self.responses.put((True, "No encontré resultados para esa búsqueda."))
                return
            context = HamiltonController._format_search_context(results)
            answer = self.controller.send_message(query, context)
            sources = "\n".join(f"[{index}] {result.title} — {result.url}" for index, result in enumerate(results, 1))
            self.responses.put((True, f"{self._persistence_warning(answer)}\n\nFuentes:\n{sources}"))
        except WebSearchError as exc:
            self.responses.put((False, f"No se pudo realizar la búsqueda: {exc}"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            self.responses.put((False, f"Error HTTP de Ollama ({exc.code}): {detail}"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            self.responses.put((False, f"No se pudo completar la petición: {exc}"))

    def _persistence_warning(self, answer: str) -> str:
        if self.controller.last_persistence_error:
            return f"{answer}\n\nAviso: no se pudo guardar el historial local: {self.controller.last_persistence_error}"
        return answer

    def _clear_history(self) -> None:
        if self.busy:
            self._set_status("ESPERA LA RESPUESTA ACTUAL")
            return
        try:
            self.controller.memory.clear()
        except sqlite3.Error as exc:
            self._append_message("assistant", f"No se pudo borrar el historial local: {exc}")
            return
        self.controller.messages = [self.controller.messages[0]]
        self.chat.configure(state="normal")
        self.chat.delete("1.0", "end")
        self.chat.configure(state="disabled")
        self._append_message("assistant", "Historial local borrado.")

    def _insert_prompt(self, prompt: str) -> None:
        self.entry.delete(0, "end")
        self.entry.configure(fg=TEXT)
        self.entry.insert(0, prompt)
        self.entry.focus_set()

    def _clear_placeholder(self, _event: tk.Event) -> None:
        if self.entry.get() == "Escribe un mensaje...":
            self.entry.delete(0, "end")
            self.entry.configure(fg=TEXT)

    def _set_status(self, status: str) -> None:
        self.status_var.set(status)
        if status in {
            "PROCESANDO",
            "BÚSQUEDA EN CURSO",
            "ESCUCHANDO • GOOGLE",
            "GENERANDO VOZ",
            "CREANDO PROYECTO",
            "ANALIZANDO PANTALLA",
            "DESPERTANDO",
        }:
            self.state_var.set("PROCESANDO")
        elif status == "HIBERNANDO":
            self.state_var.set("HIBERNANDO")
        elif status in {
            "ERROR DE CONEXIÓN",
            "OLLAMA DESCONECTADO",
            "SIN MODELOS INSTALADOS",
            "ERROR DE VOZ",
            "ERROR AL CREAR PROYECTO",
            "ERROR DE HIBERNACIÓN",
        }:
            self.state_var.set("REVISAR CONEXIÓN")
        else:
            self.state_var.set("EN ESPERA")
        if status in {
            "ERROR DE CONEXIÓN",
            "OLLAMA DESCONECTADO",
            "SIN MODELOS INSTALADOS",
            "INSTALA UN MODELO LOCAL",
            "ERROR DE VOZ",
            "ERROR AL CREAR PROYECTO",
            "ERROR DE HIBERNACIÓN",
        }:
            color = AMBER
        elif status in {
            "PROCESANDO",
            "BÚSQUEDA EN CURSO",
            "CONECTANDO OLLAMA",
            "ESPERA LA CONEXIÓN CON OLLAMA",
            "ESCUCHANDO • GOOGLE",
            "GENERANDO VOZ",
            "CREANDO PROYECTO",
            "ANALIZANDO PANTALLA",
            "DESPERTANDO",
        }:
            color = PURPLE
        elif status == "HIBERNANDO":
            color = CYAN
        else:
            color = GREEN
        self.status_indicator.configure(fg=color)

    def _record_activity(self, _event: object | None = None) -> None:
        self.last_activity_at = time.monotonic()

    def _show_microphone_menu(self) -> None:
        self.microphone_menu.delete(0, "end")
        self.microphone_menu.add_command(
            label="Predeterminado del sistema",
            command=lambda: self._select_microphone(None, "SISTEMA"),
        )
        try:
            devices = list_input_devices()
        except OSError as exc:
            messagebox.showerror("Micrófono", f"No se pudieron consultar las entradas de audio: {exc}")
            return
        if devices:
            self.microphone_menu.add_separator()
            for index, name in devices:
                self.microphone_menu.add_command(
                    label=f"{index}: {name}",
                    command=lambda device_index=index, device_name=name: self._select_microphone(
                        device_index,
                        device_name,
                    ),
                )
        else:
            self.microphone_menu.add_command(
                label="No se detectaron entradas de audio",
                state="disabled",
            )
        try:
            self.microphone_menu.tk_popup(
                self.microphone_select_button.winfo_rootx(),
                self.microphone_select_button.winfo_rooty(),
            )
        finally:
            self.microphone_menu.grab_release()

    def _select_microphone(self, device_index: int | None, name: str) -> None:
        self.microphone_device_index = device_index
        label = "SISTEMA" if device_index is None else f"{device_index}: {name[:12]}"
        self.microphone_select_button.configure(text=f"MIC: {label}")
        self._set_status(f"MICRÓFONO: {name}")

    def _check_inactivity(self) -> None:
        if (
            idle_timeout_elapsed(
                self.last_activity_at,
                time.monotonic(),
                IDLE_TIMEOUT_SECONDS,
            )
            and not self.busy
            and not self.hibernating
            and not self.hibernated
            and self.available_models
        ):
            self.busy = True
            self.hibernating = True
            self._set_status("HIBERNANDO")
            threading.Thread(target=self._hibernate_in_background, daemon=True).start()
        self.root.after(10000, self._check_inactivity)

    def _hibernate_in_background(self) -> None:
        try:
            self.controller.hibernate()
        except (RuntimeError, urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            self.hibernate_results.put((False, str(exc)))
        else:
            self.hibernate_results.put((True, ""))

    def _close(self) -> None:
        self.wake_word_stop.set()
        if self.audio_player is not None:
            self.audio_player.stop()
        self.root.destroy()

    def _update_clock(self) -> None:
        self.clock_var.set(datetime.now().strftime("%H:%M:%S  •  %d/%m/%Y"))
        self.root.after(1000, self._update_clock)


def main() -> None:
    HamiltonGUI().run()


if __name__ == "__main__":
    main()
