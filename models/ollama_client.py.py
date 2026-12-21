from typing import Any
import urllib.error
import urllib.request
import json
from main import OLLAMA_URL, MODEL_NAME

def get_json(url: str, timeout: int = 5) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))

def post_json(url: str, payload: dict[str, Any], timeout: int) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))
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
