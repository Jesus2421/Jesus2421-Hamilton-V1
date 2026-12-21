from __future__ import annotations

import json
import platform
import sys
import time
import urllib.error
import urllib.request
from typing import Any

from core.config import APP_NAME, MODEL_NAME, OLLAMA_URL


def print_header() -> None:
    print("=" * 64)
    print(f" {APP_NAME} | Primer arranque y banco de pruebas")
    print("=" * 64)


def get_json(url: str, timeout: int = 5) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def check_python() -> None:
    print("\n[1/4] Python y sistema")
    print(f"  Python : {sys.version.split()[0]}")
    print(f"  Sistema: {platform.system()} {platform.release()} ({platform.machine()})")
    print(f"  Ruta   : {sys.executable}")


def check_torch_cuda() -> None:
    print("\n[2/4] PyTorch y CUDA")
    try:
        import torch  # type: ignore
    except ImportError:
        print("  PyTorch no está instalado en este entorno de Python.")
        print("  La conversación con Ollama puede funcionar igualmente.")
        return

    print(f"  PyTorch instalado : {torch.__version__}")
    cuda_build = getattr(getattr(torch, "version", None), "cuda", None)
    print(f"  CUDA compilado    : {cuda_build}")
    cuda_ok = torch.cuda.is_available()
    print(f"  CUDA disponible   : {cuda_ok}")

    if not cuda_ok:
        print("  No se detecta CUDA desde PyTorch. Revisa la instalación si esperabas usarlo.")
        return

    try:
        device_index = torch.cuda.current_device()
        props = torch.cuda.get_device_properties(device_index)
        total_gib = props.total_memory / (1024 ** 3)
        free_bytes, _total_bytes = torch.cuda.mem_get_info(device_index)
        print(f"  GPU               : {props.name}")
        print(f"  VRAM total        : {total_gib:.2f} GiB")
        print(f"  VRAM libre        : {free_bytes / (1024 ** 3):.2f} GiB")
        print(f"  Compute capability: {props.major}.{props.minor}")

        size = 1024
        start = time.perf_counter()
        a = torch.randn((size, size), device=f"cuda:{device_index}")
        b = torch.randn((size, size), device=f"cuda:{device_index}")
        c = a @ b
        torch.cuda.synchronize()
        elapsed = time.perf_counter() - start
        print(f"  Prueba tensor     : OK ({size}x{size}, {elapsed:.3f} s)")
        print(f"  Comprobación      : resultado finito = {bool(torch.isfinite(c).all().item())}")
        del a, b, c
        torch.cuda.empty_cache()
    except Exception as exc:
        print(f"  Error al consultar/probar la GPU: {type(exc).__name__}: {exc}")


def check_ollama() -> list[str]:
    print("\n[3/4] Ollama y modelos locales")
    try:
        data = get_json(f"{OLLAMA_URL}/api/tags", timeout=5)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"  No se pudo conectar con Ollama en {OLLAMA_URL}")
        print(f"  Detalle: {exc}")
        print("  Comprueba que Ollama esté instalado y en ejecución.")
        print(f"  Después descarga un modelo: ollama pull {MODEL_NAME}")
        return []

    models = data.get("models", [])
    names = [model.get("name", "") for model in models if model.get("name")]
    print(f"  API               : disponible ({OLLAMA_URL})")
    if not names:
        print("  Modelos locales   : ninguno")
        print(f"  Para descargar uno: ollama pull {MODEL_NAME}")
    else:
        print("  Modelos locales:")
        for name in names:
            print(f"    - {name}")
    return names