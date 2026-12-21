"""
HAMILTON — primer banco de pruebas local
-----------------------------------------
- Comprueba Python, PyTorch, CUDA y la VRAM de NVIDIA (si PyTorch está instalado).
- Comprueba si Ollama responde y qué modelos locales hay disponibles.
- Permite conversar con un modelo local mediante la API de Ollama.
- Guarda el historial de conversación localmente.
- Permite importar y consultar documentos Markdown y texto con /kb.

Comandos de conocimiento:
  /kb ayuda
  /kb importar "C:\\ruta\\al\\documento.md"
  /kb listar
  /kb buscar <consulta>
  /kb borrar <id>

Requisitos:
  1. Instala Ollama desde https://ollama.com/
  2. Descarga un modelo, por ejemplo:
       ollama pull qwen2.5:15b
  3. Ejecuta:
       python main.py
     Para iniciar la versión de consola:
       python main.py --cli

Configuración opcional en PowerShell:
  $env:HAMILTON_MODEL="qwen2.5:15b"
  $env:HAMILTON_OLLAMA_URL="http://localhost:11434"
  python main.py

Este programa no descarga modelos automáticamente ni ejecuta comandos del sistema
propuestos por el modelo.
"""
from __future__ import annotations

import argparse

from core.controller import HamiltonController, choose_model
from core.lifecycle import check_ollama, check_python, check_torch_cuda, print_header


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Inicia Hamilton.")
    parser.add_argument(
        "--cli",
        action="store_true",
        help="Inicia Hamilton en modo consola en lugar de abrir la interfaz gráfica.",
    )
    args = parser.parse_args(argv)

    if not args.cli:
        from interface.gui import main as gui_main

        gui_main()
        return

    print_header()
    check_python()
    check_torch_cuda()
    available_models = check_ollama()
    if not available_models:
        print("\nDiagnóstico terminado. Resuelve la conexión/modelo de Ollama y vuelve a ejecutar.")
        return
    model = choose_model(available_models)
    HamiltonController(model).run()


if __name__ == "__main__":
    main()